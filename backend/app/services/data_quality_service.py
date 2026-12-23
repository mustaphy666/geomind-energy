import numpy as np
import pandas as pd


REQUIRED_CURVES = [
    "GR",
    "RT",
    "RHOB",
    "NPHI",
]

# Physical plausibility windows in the units the pipeline standardises to
# (API, ohm.m, g/cc, v/v). Outside these, values are almost always bad data
# (null sentinels, unit errors, tool failure) rather than real formations.
PLAUSIBLE_RANGE = {
    "GR": (0.0, 500.0),
    "RT": (0.0, 100000.0),
    "RHOB": (1.0, 3.2),
    "NPHI": (-0.15, 1.0),
}

STATUS_ORDER = ["poor", "limited", "good", "excellent"]


def _cap(status: str, ceiling: str) -> str:
    return STATUS_ORDER[min(STATUS_ORDER.index(status), STATUS_ORDER.index(ceiling))]


def _spike_fraction(values: pd.Series) -> float:
    """Share of samples whose step change is extreme relative to the curve's own noise."""
    step = values.dropna().diff().dropna()
    if len(step) < 20:
        return 0.0
    scale = float((step - step.median()).abs().median()) * 1.4826
    if scale == 0:
        return 0.0
    return float(((step - step.median()).abs() > 10 * scale).mean())


def assess_data_quality(
    df: pd.DataFrame,
) -> dict:
    """Completeness plus plausibility checks.

    The score stays the mean curve completeness (a stable, explainable number).
    The status is further capped by missing curves and by physically
    implausible or constant data, because a log that is complete but wrong must
    not be rated excellent.
    """

    total = len(df)

    available = []
    missing = []
    quality = {}
    issues = []
    curve_checks = {}

    for curve in REQUIRED_CURVES:

        if curve in df.columns:

            available.append(curve)

            series = pd.to_numeric(df[curve], errors="coerce").replace([np.inf, -np.inf], np.nan)
            missing_values = int(series.isna().sum())

            completeness = (
                (1 - missing_values / total) * 100 if total else 0.0
            )

            quality[curve] = round(
                completeness,
                1,
            )

            finite = series.dropna()
            low, high = PLAUSIBLE_RANGE[curve]
            out_of_range = float(
                ((finite < low) | (finite > high)).mean()
            ) if len(finite) else 0.0
            constant = bool(len(finite) > 1 and finite.nunique() == 1)
            spikes = _spike_fraction(series)
            curve_checks[curve] = {
                "out_of_range_pct": round(out_of_range * 100, 1),
                "spike_pct": round(spikes * 100, 1),
                "constant": constant,
            }
            if out_of_range > 0.02:
                issues.append({
                    "curve": curve, "severity": "high",
                    "message": f"{curve}: {out_of_range:.0%} of samples fall outside "
                               f"{low:g} to {high:g}. Check units and null values.",
                })
            if constant:
                issues.append({
                    "curve": curve, "severity": "high",
                    "message": f"{curve} holds a single constant value. It carries no information.",
                })
            if spikes > 0.01:
                issues.append({
                    "curve": curve, "severity": "medium",
                    "message": f"{curve}: {spikes:.1%} of step changes are extreme. "
                               "Look for spikes, tool glitches or depth-shift artefacts.",
                })

        else:

            missing.append(curve)

            quality[curve] = 0.0
            issues.append({
                "curve": curve, "severity": "high",
                "message": f"{curve} is missing, so results that depend on it are degraded.",
            })


    overall = (
        sum(quality.values())
        / len(quality)
    )


    if overall >= 90:
        status = "excellent"

    elif overall >= 75:
        status = "good"

    elif overall >= 50:
        status = "limited"

    else:
        status = "poor"

    if missing:
        status = _cap(status, "limited")
    if any(i["severity"] == "high" for i in issues):
        status = _cap(status, "limited")
    elif issues:
        status = _cap(status, "good")


    return {
        "status": status,
        "score": round(overall, 1),
        "available_curves": available,
        "missing_curves": missing,
        "curve_completeness": quality,
        "curve_checks": curve_checks,
        "issues": issues,
        "sample_count": total,
    }
