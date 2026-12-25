from pathlib import Path

import lasio
import numpy as np
import pandas as pd

from .curve_service import LABELS, convert, find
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


def las_to_dataframe(las: lasio.LASFile, *, rt_curve="RT", nphi_curve=None,
                     gr_curve=None, rhob_curve=None) -> pd.DataFrame:
    """Rename and convert the logs GeoMind uses. ``attrs`` records what was read.

    Resistivity must be named by the caller. The others fall back to known names.
    """
    depth_settings(las)
    data = las.df()
    if "DEPTH" in data:
        raise ValueError("Ambiguous depth column")
    data = data.rename_axis("DEPTH").reset_index()
    present = {str(c).upper(): c for c in data.columns}
    picks = {"GR": gr_curve or find(las, "GR"), "RHOB": rhob_curve or find(las, "RHOB"),
             "RT": rt_curve, "NPHI": nphi_curve or ("NPHI" if "NPHI" in present else None)}
    used = {}
    for role, name in picks.items():
        if name is None:
            if role == "NPHI":
                continue
            raise ValueError(f"No {LABELS[role]} curve was recognised. Choose it under Logs in this file.")
        source = present.get(str(name).upper())
        if source is None or source == "DEPTH":
            raise ValueError(f"Select a valid {LABELS[role]} curve. Missing or invalid: {name}")
        if source in used.values():
            raise ValueError(f"{source} is chosen for two different logs. Choose separate curves.")
        used[role] = source
    notes, columns = [], {}
    for role, source in used.items():
        values, note = convert(role, data[source], las.curves[source].unit, source)
        columns[role] = values.to_numpy()
        if note:
            notes.append(note)
    # A different curve already holding a standard name is kept under a new one.
    clash = {role: f"{role}_IN_FILE" for role, source in used.items() if source != role and role in data}
    data = data.drop(columns=[s for r, s in used.items() if s != r and s not in used]).rename(columns=clash)
    data = data.assign(**columns)
    # Sonic helps to recognise salt. An unknown unit is ignored, never guessed.
    sonic = find(las, "DTC")
    if sonic and sonic in data and "SONIC" not in data:
        try:
            data["SONIC"] = convert("DTC", data[sonic], las.curves[sonic].unit, sonic)[0]
        except ValueError:
            notes.append(f"{sonic} has an unknown unit, so sonic was not used.")
    data = data.replace([np.inf, -np.inf], np.nan)
    data.attrs = {"notes": notes, "curves": used}
    return data
