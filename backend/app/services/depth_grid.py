"""One depth convention for all single-well interval calculations."""

from dataclasses import dataclass

import numpy as np
import pandas as pd


def depth_unit_name(unit: str) -> str:
    value = str(unit).strip().lower()
    if value in {"m", "meter", "meters", "metre", "metres"}:
        return "m"
    if value in {"ft", "f", "feet", "foot"}:
        return "ft"
    raise ValueError(f"Expected LAS depth in metres or feet, received {unit!r}")


@dataclass(frozen=True)
class DepthGrid:
    """Sample centres and boundaries in source units, support widths in metres."""

    frame: pd.DataFrame
    unit: str
    left: np.ndarray
    right: np.ndarray
    widths: np.ndarray
    breaks: np.ndarray

    @classmethod
    def from_log(cls, df, depth_unit="m", sample_step=None, max_spacing_factor=1.5):
        unit = depth_unit_name(depth_unit)
        if not np.isfinite(max_spacing_factor) or max_spacing_factor < 1:
            raise ValueError("max_spacing_factor must be finite and at least 1")
        if sample_step is not None and (not np.isfinite(sample_step) or sample_step <= 0):
            raise ValueError("sample_step must be positive and finite")
        if "WELL" in df and df["WELL"].nunique(dropna=False) > 1:
            raise ValueError("Evaluate only one well at a time")
        required = ["DEPTH", "VSH", "POROSITY", "SW"]
        missing = set(required).difference(df.columns)
        if missing:
            raise ValueError(f"Missing columns: {sorted(missing)}")
        frame = df[required].apply(pd.to_numeric, errors="raise").astype(float)
        frame = frame.sort_values("DEPTH").reset_index(drop=True)
        z = frame["DEPTH"].to_numpy()
        delta = np.diff(z)
        if not np.isfinite(z).all() or (delta <= 0).any():
            raise ValueError("Depths must be finite and unique")
        if not len(z):
            return cls(frame, unit, z, z, z, np.array([], dtype=bool))
        if not len(delta) and sample_step is None:
            raise ValueError("Single sample requires sample_step")

        # Midpoints inside coverage. Endpoints and either side of a logging
        # break get half a nominal increment, never half the unlogged span.
        step = sample_step if sample_step is not None else float(np.median(delta))
        breaks = delta > max_spacing_factor * step + 1e-9
        half = np.where(breaks, step, delta) / 2
        left = z - np.r_[step / 2, half]
        right = z + np.r_[half, step / 2]
        widths = (right - left) * (0.3048 if unit == "ft" else 1.0)
        if not np.isfinite(widths).all() or (widths <= 0).any():
            raise ValueError("Invalid depth support")
        return cls(frame, unit, left, right, widths, breaks)

    def runs(self, labels):
        """Half-open runs, split at label changes and physical discontinuities."""
        if not len(labels):
            return
        cuts = np.flatnonzero(self.breaks | (labels[1:] != labels[:-1])) + 1
        yield from zip(np.r_[0, cuts], np.r_[cuts, len(labels)])

    def reservoir_flags(self, max_vsh, min_porosity):
        vsh, phi = (self.frame[col].to_numpy() for col in ("VSH", "POROSITY"))
        known = np.isfinite(vsh) & np.isfinite(phi)
        return known, known & (vsh <= max_vsh) & (phi >= min_porosity)

    def describe(self, start, stop, indices):
        """Boundaries cover the gross interval. Means use qualifying support."""
        def mean(column):
            values = self.frame[column].to_numpy()[indices]
            good = np.isfinite(values)
            if not good.any():
                return None
            return float(np.average(values[good], weights=self.widths[indices][good]))

        depth = self.frame["DEPTH"].to_numpy()
        return {
            "top": float(depth[start]),
            "base": float(depth[stop - 1]),
            "top_boundary": float(self.left[start]),
            "base_boundary": float(self.right[stop - 1]),
            "depth_unit": self.unit,
            "thickness_unit": "m",
            "samples": len(indices),
            "average_vsh": mean("VSH"),
            "average_porosity": mean("POROSITY"),
            "average_sw": mean("SW"),
        }
