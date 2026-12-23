"""Monte Carlo propagation of petrophysical parameter uncertainty into net pay.

The deterministic workflow returns one net-pay number from point values of Rw,
Archie exponents, GR endpoints and matrix density. Those inputs are never known
exactly, so this module repeats the *same* deterministic workflow many times
with parameters drawn from stated ranges and reports the spread of outcomes.

Nothing here is a hydrocarbon probability. It answers one narrow question:
how much does the candidate-pay result move when the inputs move within the
ranges the analyst declared? Cutoffs are decisions, not uncertainties, so they
stay fixed across draws.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .depth_grid import DepthGrid
from .pay_zone_service import intervals_on_grid
from .petrophysics_service import run_petrophysical_analysis

MAX_DRAWS = 1000
MIN_GR_SPAN = 10.0  # API. Narrower endpoint pairs make Vsh meaningless.


@dataclass(frozen=True)
class Spread:
    """Triangular distribution: minimum, mode (the base value), maximum."""

    low: float
    high: float


def default_spreads(base: dict) -> dict[str, Spread]:
    """Conservative defaults around the analyst's base values."""
    return {
        "rw": Spread(base["rw"] * 0.75, base["rw"] * 1.25),
        "m": Spread(base["m"] - 0.2, base["m"] + 0.2),
        "n": Spread(base["n"] - 0.2, base["n"] + 0.2),
        "gr_clean": Spread(base["gr_clean"] - 10, base["gr_clean"] + 10),
        "gr_shale": Spread(base["gr_shale"] - 10, base["gr_shale"] + 10),
        "rho_matrix": Spread(base["rho_matrix"] - 0.03, base["rho_matrix"] + 0.03),
    }


def _validated(base: dict, spreads: dict[str, Spread]) -> dict[str, Spread]:
    for name, spread in spreads.items():
        if name not in base:
            raise ValueError(f"Unsupported uncertainty parameter: {name}")
        if not np.isfinite([spread.low, spread.high]).all():
            raise ValueError(f"Range for {name} must be finite")
        if not spread.low <= base[name] <= spread.high:
            raise ValueError(f"Base value of {name} must lie within its range")
        if name in {"rw", "m", "n"} and spread.low <= 0:
            raise ValueError(f"Range for {name} must stay positive")
    return spreads


def _retained_mask(depth: np.ndarray, intervals: list[dict]) -> np.ndarray:
    mask = np.zeros(len(depth), dtype=bool)
    for interval in intervals:
        mask[depth.searchsorted(interval["top"]):
             depth.searchsorted(interval["base"], side="right")] = True
    return mask


def _percentiles(values: np.ndarray) -> dict[str, float]:
    # Industry convention: P10 is the *low* case, P90 the high case, so the
    # reported order is P10 <= P50 <= P90 for a quantity where more is better.
    p10, p50, p90 = np.percentile(values, [10, 50, 90])
    return {"p10": float(p10), "p50": float(p50), "p90": float(p90),
            "mean": float(values.mean()), "min": float(values.min()),
            "max": float(values.max())}


def run_net_pay_uncertainty(
    raw: pd.DataFrame,
    settings: dict,
    *,
    depth_unit: str,
    sample_step: float | None,
    draws: int = 300,
    seed: int = 42,
    spreads: dict[str, Spread] | None = None,
    min_thickness: float = 2.0,
    max_gap_m: float = 0.0,
    max_gap_samples: int = 2,
) -> dict:
    """Run the deterministic workflow ``draws`` times with sampled parameters.

    ``settings`` holds the keyword options accepted by
    ``run_petrophysical_analysis`` plus the three cutoffs.
    """
    if not isinstance(draws, (int, np.integer)) or not 10 <= draws <= MAX_DRAWS:
        raise ValueError(f"draws must be an integer from 10 to {MAX_DRAWS}")
    options = {k: v for k, v in settings.items()
               if k not in {"vsh_cutoff", "porosity_cutoff", "sw_cutoff"}}
    cut = {"max_vsh": settings["vsh_cutoff"], "min_porosity": settings["porosity_cutoff"],
           "max_sw": settings["sw_cutoff"]}
    spreads = _validated(settings, spreads or default_spreads(settings))
    # A parameter with zero width is simply held at its base value.
    names = sorted(spreads)
    rng = np.random.default_rng(seed)

    def gate(frame):
        grid = DepthGrid.from_log(frame, depth_unit, sample_step)
        return grid, intervals_on_grid(
            grid, min_thickness=min_thickness, max_gap_m=max_gap_m,
            max_gap_samples=max_gap_samples, **cut)

    base_frame = run_petrophysical_analysis(raw.copy(), **options, **{
        k: settings[k] for k in ("vsh_cutoff", "porosity_cutoff", "sw_cutoff")})
    base_grid, base_intervals = gate(base_frame)
    depth = base_frame["DEPTH"].to_numpy()
    base_net = float(sum(i["net_pay"] for i in base_intervals["pay"]))

    sampled, nets = [], []
    pay_counts = np.zeros(len(depth))
    per_interval = {i["interval_id"]: [] for i in base_intervals["pay"]}
    attempts = 0
    while len(nets) < draws and attempts < draws * 20:
        attempts += 1
        drawn = {}
        for name in names:
            s = spreads[name]
            drawn[name] = (settings[name] if s.high == s.low else
                           float(rng.triangular(s.low, settings[name], s.high)))
        if drawn.get("gr_shale", settings["gr_shale"]) - drawn.get(
                "gr_clean", settings["gr_clean"]) < MIN_GR_SPAN:
            continue
        if drawn.get("rho_matrix", settings["rho_matrix"]) <= settings["rho_fluid"]:
            continue
        frame = run_petrophysical_analysis(
            raw.copy(), **{**options, **drawn}, **{
                k: settings[k] for k in ("vsh_cutoff", "porosity_cutoff", "sw_cutoff")})
        grid, found = gate(frame)
        net = float(sum(i["net_pay"] for i in found["pay"]))
        retained = _retained_mask(depth, found["pay"])
        pay_counts += (frame["PAY"].to_numpy() & retained)
        nets.append(net)
        sampled.append(drawn)
        for interval in base_intervals["pay"]:
            lo = depth.searchsorted(interval["top"])
            hi = depth.searchsorted(interval["base"], side="right")
            inside = (frame["PAY"].to_numpy() & retained)[lo:hi]
            per_interval[interval["interval_id"]].append(
                float(grid.widths[lo:hi][inside].sum()))
    if len(nets) < draws:
        raise ValueError("Parameter ranges leave too few physically valid draws")

    nets = np.array(nets)
    table = pd.DataFrame(sampled).assign(net_pay=nets)
    # Spearman = Pearson on ranks. Robust to the nonlinear Archie response and
    # avoids a scipy dependency.
    sensitivity = sorted(
        ({"parameter": name,
          "rank_correlation": float(table[name].rank().corr(table["net_pay"].rank()))}
         for name in names if table[name].nunique() > 1
         and table["net_pay"].nunique() > 1),
        key=lambda row: -abs(row["rank_correlation"]))

    intervals = []
    for interval in base_intervals["pay"]:
        values = np.array(per_interval[interval["interval_id"]])
        intervals.append({
            "interval_id": interval["interval_id"], "top": interval["top"],
            "base": interval["base"], "base_net_pay": interval["net_pay"],
            "net_pay": _percentiles(values),
            "probability_any_pay": float((values > 0).mean()),
        })

    return {
        "method": "Monte Carlo, triangular ranges, fixed cutoffs",
        "draws": int(draws), "seed": int(seed),
        "depth_unit": base_grid.unit, "thickness_unit": "m",
        "parameters": {n: {"low": spreads[n].low, "base": settings[n], "high": spreads[n].high}
                       for n in names},
        "base_net_pay": base_net,
        "net_pay": _percentiles(nets),
        "probability_any_pay": float((nets > 0).mean()),
        "sensitivity": sensitivity,
        "intervals": intervals,
        "sample_pay_probability": [float(p) for p in pay_counts / len(nets)],
        "depth": [float(d) for d in depth],
        "notes": [
            "Spread reflects only the declared parameter ranges. It does not cover "
            "model error, tool or borehole effects, or geological heterogeneity.",
            "Probabilities describe candidate-pay criteria, not hydrocarbon presence.",
        ],
    }
