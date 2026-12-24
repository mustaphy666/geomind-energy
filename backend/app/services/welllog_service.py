from pathlib import Path

import lasio
import numpy as np
import pandas as pd

from .depth_grid import depth_unit_name


def load_las_file(file_path: str) -> lasio.LASFile:
    """
    Load a LAS well-log file.
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(
            f"LAS file not found: {file_path}"
        )

    if path.suffix.lower() != ".las":
        raise ValueError(
            "Only LAS files are supported."
        )

    return lasio.read(file_path)


def get_well_metadata(las: lasio.LASFile) -> dict:
    """
    Extract basic metadata from a LAS file.
    """

    well = las.well

    return {
        "well_name": str(well.WELL.value)
        if "WELL" in well
        else None,

        "field": str(well.FLD.value)
        if "FLD" in well
        else None,

        "company": str(well.COMP.value)
        if "COMP" in well
        else None,

        "depth_unit": depth_unit_name(las.curves[0].unit),
        "start_depth": float(las.index.min()),

        "end_depth": float(las.index.max()),

        "curve_count": len(las.curves),
    }


def get_curve_information(
    las: lasio.LASFile
) -> list[dict]:
    """
    Return information about every curve
    contained in the LAS file.
    """

    curves = []

    for curve in las.curves:

        curves.append(
            {
                "mnemonic": curve.mnemonic,
                "unit": curve.unit,
                "description": curve.descr,
            }
        )

    return curves


def depth_settings(las):
    if not las.curves or las.curves[0].mnemonic.upper() not in {"DEPT", "DEPTH", "MD"}:
        raise ValueError("The first LAS curve must be a depth index (DEPT, DEPTH or MD)")
    if len(las.index) == 0 or not np.isfinite(las.index).all():
        raise ValueError("A nonempty, finite depth index is required")
    unit = depth_unit_name(las.curves[0].unit)
    step = None
    if "STEP" in las.well and las.well.STEP.value not in (None, ""):
        step = abs(float(las.well.STEP.value)) or None
        step_unit = str(las.well.STEP.unit or "").strip()
        if step and step_unit and depth_unit_name(step_unit) != unit:
            raise ValueError("LAS STEP and depth index units disagree")
    return unit, step


def las_to_dataframe(las: lasio.LASFile, *, rt_curve="RT", nphi_curve=None) -> pd.DataFrame:
    """Normalize the depth index and only explicitly selected curve aliases."""
    depth_settings(las)
    data = las.df()
    if "DEPTH" in data:
        raise ValueError("Ambiguous depth column")
    data = data.rename_axis("DEPTH").reset_index()
    sources = {"RT": rt_curve, "NPHI": nphi_curve or "NPHI"}
    if len(set(sources.values())) < 2:
        raise ValueError("Choose separate resistivity and neutron curves")
    for target, source in sources.items():
        if source == target and source not in data and target == "NPHI" and not nphi_curve:
            continue
        if source not in data or source in {"DEPTH", "GR", "RHOB"}:
            raise ValueError(f"Select a valid {target} curve. Missing or invalid: {source}")
        if source != target and target in data:
            raise ValueError(f"Cannot overwrite an existing {target} curve")
        unit = str(las.curves[source].unit).strip().lower()
        if target == "RT" and unit not in {"ohm.m", "ohmm", "ohm-m", "ohm m", "ohm*m"}:
            raise ValueError(f"Unsupported resistivity unit on {source}: {unit}")
        if target == "NPHI":
            if unit in {"%", "percent", "pu", "p.u."}:
                data[source] = data[source] / 100
            elif unit not in {"v/v", "m3/m3", "dec", "fraction", "frac", "v/v.dec"}:
                raise ValueError(f"Unsupported neutron porosity unit on {source}: {unit}")
        data = data.rename(columns={source: target})
    if "RHOB" in data:
        unit = str(las.curves["RHOB"].unit).strip().lower()
        if unit in {"kg/m3", "kg/m^3"}:
            data["RHOB"] = data.RHOB / 1000
        elif unit not in {"g/c3", "g/cc", "g/cm3", "g/cm^3", "gm/cc"}:
            raise ValueError(f"Unsupported density unit: {unit}")
    # Sonic helps to recognise salt. An unknown unit is ignored, never guessed.
    sonic = next((c for c in ("DTC", "DT", "DTCO", "AC") if c in data), None)
    if sonic and "SONIC" not in data:
        unit = str(las.curves[sonic].unit or "").strip().lower()
        scale = {"us/f": 1, "us/ft": 1, "usec/ft": 1, "µs/ft": 1,
                 "us/m": 0.3048, "usec/m": 0.3048, "µs/m": 0.3048}.get(unit)
        if scale:
            data["SONIC"] = data[sonic] * scale
    return data.replace([np.inf, -np.inf], np.nan)
