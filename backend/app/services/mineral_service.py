"""Spot salt and coal before porosity is calculated.

Both have low density, so the density equation reads them as very porous rock,
and both are resistive, so Archie reads that porosity as oil. Limits were
checked on 118 labelled FORCE 2020 wells: where density, sonic and gamma ray
were present they found most salt, and nearly every sample they flagged as salt
or coal was labelled that way. Gas sand is the main lookalike for salt, which
is why sonic is required unless neutron is almost zero.
"""
import numpy as np
import pandas as pd


def _curve(df, name):
    return df[name] if name in df else pd.Series(np.nan, index=df.index)


def flag_minerals(df):
    """Return "Salt", "Coal" or None for each sample."""
    gr, rhob, nphi, sonic, rt = (_curve(df, c) for c in ("GR", "RHOB", "NPHI", "SONIC", "RT"))
    salt_density = (gr < 40) & rhob.between(1.95, 2.25)
    salt = salt_density & (
        (sonic.between(60, 75) & ~(nphi >= 0.12)) | (sonic.isna() & (nphi < 0.03)))
    coal = (rhob < 1.7) & (nphi > 0.40) & (gr < 60) & (sonic > 100) & (rt > 5)
    out = pd.Series(None, index=df.index, dtype=object)
    out[salt] = "Salt"
    out[coal] = "Coal"
    return out


def excluded_intervals(grid, mineral, minimum_m=0.5):
    """Continuous salt or coal, in the depth unit of the log."""
    mineral = np.asarray(mineral, dtype=object)
    out = []
    for name in ("Salt", "Coal"):
        flags = mineral == name
        for start, stop in grid.runs(flags):
            thickness = float(grid.widths[start:stop].sum())
            if flags[start] and thickness >= minimum_m:
                depth = grid.frame["DEPTH"]
                out.append({"mineral": name, "top": float(depth.iloc[start]),
                            "base": float(depth.iloc[stop - 1]), "thickness_m": thickness})
    return sorted(out, key=lambda i: i["top"])
