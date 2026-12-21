from typing import Any

import numpy as np
import pandas as pd

from .depth_grid import DepthGrid
from .petrophysics_service import pay_mask


def detect_pay_intervals(
    df: pd.DataFrame,
    max_vsh: float = 0.40,
    min_porosity: float = 0.10,
    max_sw: float = 0.60,
    reservoir_max_vsh: float = 0.45,
    reservoir_min_porosity: float = 0.10,
    max_gap_samples: int = 2,
    min_thickness: float = 2.0,
    *,
    depth_unit: str = "m",
    max_gap_m: float = 0.0,
    sample_step: float | None = None,
    max_spacing_factor: float = 1.5,
) -> dict[str, list[dict[str, Any]]]:
    """Min gross and gap are metres. Step is in the incoming depth unit."""
    grid = DepthGrid.from_log(df, depth_unit, sample_step, max_spacing_factor)
    return intervals_on_grid(
        grid, max_vsh, min_porosity, max_sw, reservoir_max_vsh,
        reservoir_min_porosity, max_gap_samples, min_thickness, max_gap_m,
    )


def intervals_on_grid(
    grid, max_vsh=0.40, min_porosity=0.10, max_sw=0.60,
    reservoir_max_vsh=0.45, reservoir_min_porosity=0.10,
    max_gap_samples=2, min_thickness=2.0, max_gap_m=0.0,
):
    if (not isinstance(max_gap_samples, (int, np.integer)) or max_gap_samples < 0
            or not np.isfinite([min_thickness, max_gap_m]).all()
            or min(min_thickness, max_gap_m) < 0):
        raise ValueError("Gap limits and minimum thickness must be finite and nonnegative")
    known, reservoir = grid.reservoir_flags(reservoir_max_vsh, reservoir_min_porosity)
    known_pay = known & np.isfinite(grid.frame["SW"].to_numpy())
    pay = pay_mask(grid.frame, max_vsh, min_porosity, max_sw).to_numpy()

    def build(flags, measured, kind):
        gross_mask = flags.copy()
        if max_gap_m and max_gap_samples:
            for start, stop in grid.runs(flags):
                if (flags[start] or start == 0 or stop == len(flags)
                        or stop - start > max_gap_samples):
                    continue
                if (flags[start - 1] and flags[stop] and measured[start:stop].all()
                        and not grid.breaks[start - 1:stop].any()
                        and grid.widths[start:stop].sum() <= max_gap_m + 1e-9):
                    gross_mask[start:stop] = True

        out = []
        for start, stop in grid.runs(gross_mask):
            if not gross_mask[start]:
                continue
            gross = float(grid.widths[start:stop].sum())
            if gross + 1e-9 < min_thickness:
                continue
            idx = start + np.flatnonzero(flags[start:stop])
            net = float(grid.widths[idx].sum())
            out.append({
                **grid.describe(start, stop, idx),
                "type": kind,
                "interval_id": len(out) + 1,
                "gross_thickness": gross,
                "net_pay": net if kind == "pay" else 0.0,
                "net_reservoir": net if kind == "reservoir" else None,
                "net_to_gross": net / gross,
            })
        key = "net_pay" if kind == "pay" else "gross_thickness"
        out.sort(key=lambda row: (-round(row[key], 9), row["top"]))
        for rank, interval in enumerate(out, 1):
            interval["rank"] = rank
        return out

    return {"pay": build(pay, known_pay, "pay"),
            "reservoir": build(reservoir, known, "reservoir")}
