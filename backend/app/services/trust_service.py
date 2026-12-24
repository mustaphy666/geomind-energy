"""Traffic-light check: how far can the lithology model be believed on this well?

green   samples like these were predicted correctly about nine times in ten
yellow  a geologist should review the call
red     the logs look unlike the training wells, too few logs are present, or
        the model is usually wrong when it makes this call

The model saw 118 Norwegian North Sea wells (FORCE 2020). The accuracies in
``trust_model.npz`` were measured on wells held out of training. Nothing here
has been tested in another basin, and a green light is not a guarantee.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from .depth_grid import depth_unit_name

MODEL = Path(__file__).resolve().parents[1] / "models" / "trust_model.npz"
STEP_M = 0.152            # spacing the model was trained on
MAX_STEP_M = 0.31         # coarser logs cannot support the 2 m texture features
WINDOW = 15               # samples, rolling features
SMOOTH_M = 2.7            # traffic lights are smoothed over this length
GREEN, RED, NOVEL = 0.80, 0.50, 0.95
WELL_WARNING = 0.60
BANDS = np.array([0, .4, .5, .6, .7, .8, .9, 1.01])
CURVES = ["GR", "RHOB", "NPHI", "DTC", "RDEP", "PEF"]
OPTIONAL = ["RHOB", "NPHI", "DTC", "RDEP", "PEF"]
ALIASES = {
    "GR": ["GR", "GRC", "GAMMA"], "RHOB": ["RHOB", "RHOZ", "DEN"],
    "NPHI": ["NPHI", "TNPH", "NPOR", "CNL"], "DTC": ["DTC", "DT", "DTCO", "AC"],
    "RDEP": ["RDEP", "RT", "ILD", "LLD", "RESD"], "PEF": ["PEF", "PE", "PEFZ"],
}
NAMES = {30000: "Sandstone", 65030: "Sand/Shale", 65000: "Shale", 80000: "Marl",
         74000: "Dolomite", 70000: "Limestone", 70032: "Chalk", 86000: "Anhydrite",
         99000: "Tuff", 90000: "Coal"}
LIGHTS = np.array(["green", "yellow", "red"])


@lru_cache(maxsize=1)
def load_model():
    with np.load(MODEL) as z:
        return {k: z[k] for k in z.files}


def curves_from_las(las, rt_curve=None, nphi_curve=None):
    """Pick the six model curves and convert units. Unknown units are refused."""
    data = las.df()
    present = {str(c).upper(): c for c in data.columns}
    chosen, out = {}, pd.DataFrame({"DEPTH": np.asarray(las.index, float)})
    for target in CURVES:
        first = {"RDEP": rt_curve, "NPHI": nphi_curve}.get(target)
        names = ([first] if first else []) + ALIASES[target]
        source = next((present[n.upper()] for n in names if n.upper() in present), None)
        if source is None:
            out[target] = np.nan
            continue
        unit = str(las.curves[source].unit or "").strip().lower()
        values = pd.to_numeric(data[source], errors="coerce").to_numpy(float)
        if target == "RHOB":
            if unit in {"kg/m3", "kg/m^3"}:
                values = values / 1000
            elif unit not in {"g/c3", "g/cc", "g/cm3", "g/cm^3", "gm/cc"}:
                raise ValueError(f"Unsupported density unit on {source}: {unit or 'none'}")
        elif target == "NPHI":
            if unit in {"%", "percent", "pu", "p.u."}:
                values = values / 100
            elif unit not in {"v/v", "m3/m3", "dec", "fraction", "frac", "v/v.dec"}:
                raise ValueError(f"Unsupported neutron unit on {source}: {unit or 'none'}")
        elif target == "DTC":
            if unit in {"us/m", "usec/m", "µs/m"}:
                values = values * 0.3048
            elif unit not in {"us/f", "us/ft", "usec/ft", "µs/ft"}:
                raise ValueError(f"Unsupported sonic unit on {source}: {unit or 'none'}")
        elif target == "RDEP" and unit not in {"ohm.m", "ohmm", "ohm-m", "ohm m", "ohm*m"}:
            raise ValueError(f"Unsupported resistivity unit on {source}: {unit or 'none'}")
        chosen[target] = str(source)
        out[target] = values
    if "GR" not in chosen:
        raise ValueError("The trust check needs a gamma ray (GR) curve.")
    return out.replace([np.inf, -np.inf], np.nan), chosen


def to_model_spacing(df, unit):
    """Put logs on the 0.152 m training grid without filling logging gaps."""
    metres = 0.3048 if depth_unit_name(unit) == "ft" else 1.0
    df = df.sort_values("DEPTH").reset_index(drop=True)
    z = df.DEPTH.to_numpy() * metres
    if len(z) < 2 or not np.isfinite(z).all() or (np.diff(z) <= 0).any():
        raise ValueError("The trust check needs at least two finite, unique depths.")
    step = float(np.median(np.diff(z)))
    if step > MAX_STEP_M:
        raise ValueError(f"Samples are {step:.2f} m apart. The model needs logs sampled "
                         f"every {MAX_STEP_M:.2f} m or finer.")
    if abs(step / STEP_M - 1) <= 0.1:
        grid = z
        out = df[CURVES].copy()
    else:
        grid = np.arange(z[0], z[-1] + 1e-9, STEP_M)
        out = pd.DataFrame(index=range(len(grid)))
        for c in CURVES:
            v = df[c].to_numpy(); good = np.isfinite(v)
            out[c] = np.nan
            if good.sum() > 1:
                zg = z[good]
                right = np.clip(np.searchsorted(zg, grid), 1, len(zg) - 1)
                close = (zg[right] - zg[right - 1]) <= 1.5 * max(step, STEP_M)
                inside = (grid >= zg[0]) & (grid <= zg[-1]) & close
                out.loc[inside, c] = np.interp(grid[inside], zg, v[good])
    return out, grid, metres


def relative_gamma(gr, step_m=STEP_M):
    """Gamma ray judged against this well's own clean and shaly levels.

    A reading of 60 API is sand in one well and shale in another. The columns are
    position between the well's 10th and 90th percentiles, the same within a
    150 m window, and distance below the local shale level.
    """
    s = pd.Series(np.asarray(gr, float)).clip(0, 300)
    low, high = s.quantile(.1), s.quantile(.9)
    window = s.rolling(int(150 / step_m) | 1, center=True, min_periods=int(15 / step_m))
    near_low, near_high = window.quantile(.1), window.quantile(.9)
    return np.column_stack([
        (s - low) / max(high - low, 10), (s - near_low) / (near_high - near_low).clip(lower=10),
        s - near_high]).astype("float32")


def features(logs):
    d = logs[CURVES].copy()
    d["RDEP"] = np.log10(d.RDEP.clip(lower=0.01))
    d["NPHI_RHOB"] = d.NPHI - (2.65 - d.RHOB) / 1.65
    cols = []
    for c in CURVES + ["NPHI_RHOB"]:
        r = d[c].rolling(WINDOW, center=True, min_periods=1)
        cols += [d[c], r.mean(), r.std(), d[c].diff().fillna(0)]
    X = np.column_stack(cols).astype("float32")
    return np.column_stack([X, relative_gamma(logs.GR)]), d


def predict_proba(X, model):
    """Evaluate the exported XGBoost trees (missing values follow the default branch)."""
    margin = np.tile(model["base"].astype(float), (len(X), 1))
    rows = np.arange(len(X))
    for t, root in enumerate(model["roots"]):
        node = np.full(len(X), root)
        for _ in range(int(model["depth"])):
            f = model["feature"][node]
            v = X[rows, np.maximum(f, 0)]
            left = np.where(np.isnan(v), model["default_left"][node], v < model["value"][node])
            node = np.where(f < 0, node, np.where(left, model["left"][node], model["right"][node]))
        margin[:, t % margin.shape[1]] += model["value"][node]
    margin -= margin.max(1, keepdims=True)
    p = np.exp(margin)
    return p / p.sum(1, keepdims=True)


def unfamiliarity(d, model):
    """Distance to the nearest training samples, as a percentile of training data."""
    X = d[["GR", "RHOB", "NPHI", "DTC", "RDEP"]].to_numpy(float, copy=True)
    X[:, 0] = np.clip(X[:, 0], 0, 300)
    Z = ((np.where(np.isnan(X), model["median"], X) - model["median"]) / model["iqr"]).astype("float32")
    ref = model["reference"]; ref2 = (ref ** 2).sum(1); out = np.empty(len(Z))
    # Small batches keep peak memory near 50 MB. Batches of 1000 needed over 600 MB,
    # which crashes a 512 MB server and loses the uploaded wells.
    for i in range(0, len(Z), 64):
        q = Z[i:i + 64]
        dist = q @ ref.T
        dist *= -2
        dist += (q ** 2).sum(1)[:, None]
        dist += ref2
        dist.partition(4, axis=1)
        out[i:i + 64] = np.sqrt(np.maximum(dist[:, :5], 0)).mean(1)
    return np.searchsorted(model["distances"], out) / len(model["distances"])


def _smooth(x, n, how):
    return getattr(pd.Series(x).rolling(n, center=True, min_periods=1), how)().to_numpy()


def traffic_lights(proba, novelty, few_logs, table, step_m=STEP_M):
    """Return light codes (0 green, 1 yellow, 2 red), expected accuracy, novelty flag."""
    n = max(1, int(round(SMOOTH_M / step_m))) | 1
    expected = _smooth(table[proba.argmax(1), np.digitize(proba.max(1), BANDS) - 1], n, "mean")
    novel = _smooth(novelty, n, "median") > NOVEL
    red = novel | few_logs | (expected < RED)
    return np.where(red, 2, np.where(expected >= GREEN, 0, 1)), expected, novel


def tested_accuracy(logs, model):
    """Accuracy by light on held-out wells with the same logs hidden."""
    absent = [c for c in OPTIONAL if logs[c].notna().mean() < 0.5]
    key = sum(1 << i for i, c in enumerate(OPTIONAL) if c in absent)
    return model["validated"][key], absent


def assess_trust(las, unit, rt_curve=None, nphi_curve=None):
    model = load_model()
    raw, chosen = curves_from_las(las, rt_curve, nphi_curve)
    logs, metres_md, metres = to_model_spacing(raw, unit)
    X, d = features(logs)
    proba = predict_proba(X, model)
    no_gr = logs.GR.isna().to_numpy()
    few = logs[["RHOB", "NPHI", "DTC", "PEF"]].isna().all(axis=1).to_numpy() | no_gr
    light, expected, novel = traffic_lights(proba, unfamiliarity(d, model), few, model["table"])
    rock = proba.argmax(1); names = [NAMES[int(c)] for c in model["classes"]]
    reason = np.where(few, 1, np.where(novel, 2, np.where(light == 2, 3, np.where(light == 1, 4, 0))))
    text = ["Similar cases were usually predicted correctly",
            "Too few logs to judge the rock", "Logs look unlike the training wells",
            "Model is often wrong on calls like this", "Uncertain call, review it"]
    depth = metres_md / metres
    # New run when light, reason or predicted rock changes, or logging stops.
    gap = np.diff(metres_md) > 1.5 * max(STEP_M, float(np.median(np.diff(metres_md))))
    cut = np.flatnonzero((np.diff(light) != 0) | (np.diff(reason) != 0) | gap) + 1
    intervals = []
    for a, b in zip(np.r_[0, cut], np.r_[cut, len(light)]):
        calls = np.bincount(rock[a:b], minlength=len(names))
        intervals.append({
            "top": float(depth[a]), "base": float(depth[b - 1]),
            "thickness_m": float((b - a) * STEP_M), "light": str(LIGHTS[light[a]]),
            "reason": text[reason[a]], "predicted": names[int(calls.argmax())],
            "expected_accuracy": None if reason[a] in (1, 2) else float(expected[a:b].mean()),
        })
    tested, absent = tested_accuracy(logs, model)
    average = float(expected.mean()); missing = [c for c in CURVES if c not in chosen]
    warnings = []
    if average < WELL_WARNING:
        warnings.append("The model is likely to struggle on this whole well. Review every interval.")
    if novel.mean() > 0.25:
        warnings.append(f"{novel.mean():.0%} of this well looks unlike the training wells.")
    if missing:
        warnings.append("Missing logs: " + ", ".join(missing) + ".")
    return {
        "shares": {str(n): float((light == i).mean()) for i, n in enumerate(LIGHTS)},
        "expected_accuracy": average, "warnings": warnings, "intervals": intervals,
        "depth_unit": depth_unit_name(unit), "curves_used": chosen,
        "validation": {str(n): None if np.isnan(v) else float(v) for n, v in zip(LIGHTS, tested)},
        "tested_without": absent,
        "notes": [
            "Trained on Norwegian wells and checked on Dutch ones. Not tested outside the North Sea.",
            "Percentages come from wells kept out of training. Some bad wells still pass: "
            "in testing, the worst well was not caught by the whole-well warning.",
        ],
    }
