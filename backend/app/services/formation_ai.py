from math import fsum
from typing import Any

import numpy as np
import pandas as pd

from .depth_grid import depth_unit_name
from .pay_zone_service import detect_pay_intervals


def build_formation_summary(
    dataframe, well_name: str | None = None, *, intervals=None, **interval_options
) -> dict[str, Any]:
    """Summarize retained intervals. Outer sample depths are display bounds only."""
    if intervals is None:
        intervals = detect_pay_intervals(dataframe, **interval_options)
    pay = intervals["pay"]
    gross = fsum(i["gross_thickness"] for i in pay)
    net = fsum(i["net_pay"] for i in pay)
    units = {i["depth_unit"] for group in intervals.values() for i in group}
    if "depth_unit" in interval_options:
        units.add(depth_unit_name(interval_options["depth_unit"]))
    if len(units) > 1:
        raise ValueError("Inconsistent interval depth units")
    data = dataframe[["DEPTH", "VSH", "POROSITY", "SW"]].apply(pd.to_numeric)
    data = data.replace([np.inf, -np.inf], np.nan)

    def number(value):
        return None if pd.isna(value) else float(value)

    return {
        "well_name": well_name,
        "depth_start": number(data.DEPTH.min()),
        "depth_end": number(data.DEPTH.max()),
        "samples": len(data),
        "average_vsh": number(data.VSH.mean()),
        "average_porosity": number(data.POROSITY.mean()),
        "average_sw": number(data.SW.mean()),
        "pay_samples": sum(i["samples"] for i in pay),
        "pay_start": min((i["top"] for i in pay), default=None),
        "pay_end": max((i["base"] for i in pay), default=None),
        "pay_thickness": net,
        "net_pay": net,
        "gross_pay_thickness": gross,
        "net_to_gross": net / gross if gross else None,
        "pay_interval_count": len(pay),
        "depth_unit": next(iter(units), "m"),
        "thickness_unit": "m",
        "pay_intervals": pay,
        "reservoir_intervals": intervals["reservoir"],
    }
