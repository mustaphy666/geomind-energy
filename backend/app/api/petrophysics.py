from typing import Literal
from hashlib import sha256
import logging
from fastapi import Request

import numpy as np
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from app.services.data_quality_service import assess_data_quality
from app.services.depth_grid import DepthGrid
from app.services.formation_ai import build_formation_summary
from app.services.mineral_service import excluded_intervals
from app.services.pay_zone_service import intervals_on_grid
from app.services.pdf_service import generate_formation_pdf
from app.services.petrophysics_service import run_petrophysical_analysis
from app.services.report_service import build_formation_report
from app.services.reservoir_quality_service import calculate_reservoir_quality, score_intervals
from app.services.trust_service import assess_trust
from app.services.uncertainty_service import Spread, run_net_pay_uncertainty
from app.services.welllog_service import depth_settings, las_to_dataframe, load_las_file
from app.services.zonation_service import zones_on_grid


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/petrophysics", tags=["Petrophysics"])


class PetrophysicsSettings(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    vsh_model: Literal["linear", "larionov_older"] = "linear"
    porosity_basis: Literal["total", "effective"] = "total"
    sw_model: Literal["archie", "indonesia"] = "archie"
    phi_sh: float | None = Field(None, ge=0, le=1)
    r_sh: float | None = Field(None, gt=0)
    gr_clean: float = 20.0
    gr_shale: float = 120.0
    rho_matrix: float = Field(2.65, gt=0)
    rho_fluid: float = Field(1.0, gt=0)
    rw: float = Field(0.05, gt=0)
    a: float = Field(1.0, gt=0)
    m: float = Field(2.0, gt=0)
    n: float = Field(2.0, gt=0)
    vsh_cutoff: float = Field(0.40, ge=0, le=1)
    porosity_cutoff: float = Field(0.10, ge=0, le=1)
    sw_cutoff: float = Field(0.60, ge=0, le=1)
    min_thickness: float = Field(2.0, ge=0, description="Minimum gross thickness in m")
    max_gap_m: float = Field(0.0, ge=0)
    max_gap_samples: int = Field(2, ge=0)
    rt_curve: str = "RT"
    nphi_curve: str | None = None
    gr_curve: str | None = Field(None, description="Recognised by name when omitted")
    rhob_curve: str | None = Field(None, description="Recognised by name when omitted")
    include_ai: bool = Field(False, strict=True)


class RangeSpec(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    low: float
    high: float


class UncertaintyRequest(PetrophysicsSettings):
    draws: int = Field(300, ge=10, le=1000)
    seed: int = 42
    ranges: dict[str, RangeSpec] | None = Field(
        None, description="Optional triangular ranges keyed by parameter. "
        "Omitted parameters use the defaults. Base values come from the settings.")


async def interpretations(summary, zones):
    # Only reached after explicit opt-in. Analysis remains usable without an
    # SDK, an API key or a responding provider.
    try:
        from app.services.llm_service import llm_service

        zone_text = await llm_service.interpret_zones(
            zones=zones, pay_intervals=summary["pay_intervals"], well_name=summary["well_name"]
        )
        return await llm_service.interpret_formation(summary), zone_text
    except Exception as exc:
        logger.warning("Optional AI interpretation unavailable (%s)", type(exc).__name__)
        return ("AI interpretation unavailable.",) * 2


@router.post("/analyze/{well_id}")
async def analyze_well(request: Request, well_id: str, settings: PetrophysicsSettings):
    if request.state.account and settings.include_ai:
        raise HTTPException(403, "External AI is disabled in private mode.")
    if not well_id.isascii() or not well_id.replace("-", "").replace("_", "").isalnum():
        raise HTTPException(404, "Well log not found.")
    file_path = request.state.log_dir / f"{well_id}.las"
    if not file_path.is_file():
        raise HTTPException(404, "Well log not found.")

    try:
        las = load_las_file(str(file_path))
        unit, step = depth_settings(las)
        raw = las_to_dataframe(las, rt_curve=settings.rt_curve, nphi_curve=settings.nphi_curve,
                               gr_curve=settings.gr_curve, rhob_curve=settings.rhob_curve)
        read = raw.attrs
        raw = raw.sort_values("DEPTH").reset_index(drop=True)
        quality = assess_data_quality(raw)
        options = settings.model_dump(exclude={
            "min_thickness", "max_gap_m", "max_gap_samples", "rt_curve", "nphi_curve",
            "gr_curve", "rhob_curve", "include_ai"
        })
        result = calculate_reservoir_quality(run_petrophysical_analysis(raw, **options))
        grid = DepthGrid.from_log(result, unit, step)
        zones = zones_on_grid(grid)
        intervals = intervals_on_grid(
            grid, max_vsh=settings.vsh_cutoff, min_porosity=settings.porosity_cutoff,
            max_sw=settings.sw_cutoff, min_thickness=settings.min_thickness,
            max_gap_m=settings.max_gap_m, max_gap_samples=settings.max_gap_samples,
        )
        summary = build_formation_summary(result, well_name=well_id, intervals=intervals,
                                          depth_unit=unit)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    # Highlight only original qualifying samples in retained intervals.
    depth = result.DEPTH.to_numpy()
    retained = np.zeros(len(depth), dtype=bool)
    membership = np.zeros(len(depth), dtype=int)
    for interval in intervals["pay"]:
        start = depth.searchsorted(interval["top"])
        stop = depth.searchsorted(interval["base"], side="right")
        retained[start:stop] = True
        membership[start:stop] = interval["interval_id"]
    result["PAY_ZONE_ID"] = membership
    result["SUPPORT_M"] = grid.widths
    summary["source_sha256"] = sha256(file_path.read_bytes()).hexdigest()
    result["RETAINED_PAY"] = result.PAY & retained
    result["DEPTH_BREAK"] = np.r_[False, grid.breaks]
    summary["raw_pay_samples"] = int(result.PAY.sum())
    summary["settings"] = settings.model_dump(exclude={"include_ai"})
    for role in ("RT", "NPHI", "GR", "RHOB"):
        summary["settings"][f"{role.lower()}_curve"] = read["curves"].get(role)
    summary["unassessed_sw_samples"] = int((result.SW.isna() & result.MINERAL.isna()).sum())
    summary["excluded"] = excluded_intervals(grid, result.MINERAL)
    summary["model_notes"] = [
        "Archie assumes negligible conductive shale. Check Rw at formation temperature."
        if settings.sw_model == "archie" else
        "Indonesia uses effective porosity. Calibrate shale resistivity and porosity locally.",
        "Porosity is a log estimate. Verify matrix, fluid and neutron lithology assumptions.",
    ]
    summary["read_notes"] = read["notes"]
    summary["model_notes"] += read["notes"]
    if settings.vsh_model == "larionov_older":
        summary["model_notes"].append("Larionov older rocks is empirical. Confirm age and GR endpoints.")
    for name in ("Salt", "Coal"):
        found = [i for i in summary["excluded"] if i["mineral"] == name]
        if found:
            summary["model_notes"].append(
                f"{name} recognised in {len(found)} interval(s), {sum(i['thickness_m'] for i in found):.1f} m "
                f"in total, from {found[0]['top']:.1f} {unit}. Left out of reservoir and pay.")
    scored = score_intervals(intervals["reservoir"])
    summary["unranked_reservoirs"] = len(intervals["reservoir"]) - len(scored)

    interpretation = zone_text = "AI interpretation disabled."
    if settings.include_ai:
        interpretation, zone_text = await interpretations(summary, zones)

    report = build_formation_report(
        well_id, summary, quality, zones, scored, intervals["pay"], interpretation, zone_text
    )
    # Object dtype prevents pandas from silently converting None back to NaN.
    numeric = result.select_dtypes("number").columns
    result[numeric] = result[numeric].replace([np.inf, -np.inf], np.nan)
    records = result.astype(object).where(result.notna(), None).to_dict(orient="records")
    return {
        "well_id": well_id, "data_quality": quality, "summary": summary, "zones": zones,
        "pay_intervals": intervals, "reservoir_intervals": intervals["reservoir"],
        "reservoir_quality": scored, "zone_interpretation": zone_text,
        "interpretation": interpretation, "report": report,
        "columns": list(result.columns), "data": records,
    }


# A plain function runs in a worker thread, so a long run does not freeze the server.
@router.post("/uncertainty/{well_id}")
def net_pay_uncertainty(request: Request, well_id: str, settings: UncertaintyRequest):
    """Propagate parameter uncertainty (Rw, m, n, GR endpoints, matrix density) into net pay."""
    if not well_id.isascii() or not well_id.replace("-", "").replace("_", "").isalnum():
        raise HTTPException(404, "Well log not found.")
    file_path = request.state.log_dir / f"{well_id}.las"
    if not file_path.is_file():
        raise HTTPException(404, "Well log not found.")
    try:
        las = load_las_file(str(file_path))
        unit, step = depth_settings(las)
        raw = las_to_dataframe(las, rt_curve=settings.rt_curve, nphi_curve=settings.nphi_curve,
                               gr_curve=settings.gr_curve, rhob_curve=settings.rhob_curve)
        raw = raw.sort_values("DEPTH").reset_index(drop=True)
        base = settings.model_dump(exclude={
            "min_thickness", "max_gap_m", "max_gap_samples", "rt_curve", "nphi_curve",
            "gr_curve", "rhob_curve", "include_ai", "draws", "seed", "ranges"})
        spreads = None
        if settings.ranges:
            from app.services.uncertainty_service import default_spreads
            spreads = default_spreads(base)
            spreads.update({k: Spread(v.low, v.high) for k, v in settings.ranges.items()})
        return {"well_id": well_id, **run_net_pay_uncertainty(
            raw, base, depth_unit=unit, sample_step=step, draws=settings.draws,
            seed=settings.seed, spreads=spreads, min_thickness=settings.min_thickness,
            max_gap_m=settings.max_gap_m, max_gap_samples=settings.max_gap_samples)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class TrustRequest(BaseModel):
    rt_curve: str | None = None
    nphi_curve: str | None = None
    gr_curve: str | None = None
    rhob_curve: str | None = None


@router.post("/trust/{well_id}")
def lithology_trust(request: Request, well_id: str, settings: TrustRequest):
    """Green, yellow and red intervals for the bundled lithology model."""
    if not well_id.isascii() or not well_id.replace("-", "").replace("_", "").isalnum():
        raise HTTPException(404, "Well log not found.")
    file_path = request.state.log_dir / f"{well_id}.las"
    if not file_path.is_file():
        raise HTTPException(404, "Well log not found.")
    try:
        las = load_las_file(str(file_path))
        unit, _ = depth_settings(las)
        return {"well_id": well_id, **assess_trust(
            las, unit, settings.rt_curve, settings.nphi_curve, settings.gr_curve, settings.rhob_curve)}
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/report/pdf")
def download_report_pdf(report: dict):
    try:
        pdf = generate_formation_pdf(report)
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(422, "This report could not be read.") from exc
    return StreamingResponse(
        pdf, media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=GeoMind_Formation_Report.pdf"},
    )
