import numpy as np
import pandas as pd

from .depth_grid import DepthGrid


def classify_zones(
    df: pd.DataFrame,
    max_vsh: float = 0.45,
    min_porosity: float = 0.10,
    *,
    depth_unit: str = "m",
    sample_step: float | None = None,
    max_spacing_factor: float = 1.5,
) -> list[dict]:
    grid = DepthGrid.from_log(df, depth_unit, sample_step, max_spacing_factor)
    return zones_on_grid(grid, max_vsh, min_porosity)


def zones_on_grid(grid, max_vsh=0.45, min_porosity=0.10):
    """Show every measured run, before interval filtering or gap bridging."""
    known, reservoir = grid.reservoir_flags(max_vsh, min_porosity)
    labels = np.where(known, np.where(reservoir, "candidate_reservoir", "non_reservoir"),
                      "unclassified")
    return [
        {
            **grid.describe(start, stop, np.arange(start, stop)),
            "zone": number,
            "classification": str(labels[start]),
            "thickness": float(grid.widths[start:stop].sum()),
        }
        for number, (start, stop) in enumerate(grid.runs(labels), 1)
    ]
