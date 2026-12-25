"""Match the curve names in a LAS file to the logs GeoMind needs.

Every company names curves differently. A match is made by known name only, and
is always reported to the user, who can change it. Units are converted. A blank
unit is read from the size of the values only where that cannot be confused
(density near 2.4 or near 2400), and the assumption is reported.
"""
import re

import numpy as np
import pandas as pd

LABELS = {"GR": "gamma ray", "RHOB": "density", "RT": "deep resistivity",
          "NPHI": "neutron porosity", "DTC": "sonic", "PEF": "photoelectric"}
REQUIRED = ("GR", "RHOB", "RT")
# Best first. CGR leaves out uranium, so it is used only when nothing else exists.
# Shallow and medium resistivity are never matched, because they read mud filtrate.
ALIASES = {
    "GR": ["GR", "SGR", "HSGR", "GRC", "GRGC", "ECGR", "EHGR", "HGR", "GRD", "GRS",
           "GR_EDTC", "GAMMA", "GAMMARAY", "GAMMA_RAY", "CGR"],
    "RHOB": ["RHOB", "RHOZ", "DEN", "DENS", "DENSITY", "ZDEN", "ZDNC", "HDEN", "DENB", "RHO8", "BDCFM", "ROBB"],
    "NPHI": ["NPHI", "TNPH", "NPOR", "CNL", "CNC", "CNCF", "CN", "HNPO", "TNPL", "APLC", "NEU", "NEUT", "NPHI_LS"],
    "RT": ["RT", "RDEP", "ILD", "LLD", "RILD", "RLLD", "RD", "RESD", "RDEEP", "RES_DEEP", "RESDEEP",
           "HLLD", "HDRS", "AT90", "AHT90", "AF90", "AE90", "AO90", "M2R9", "M2RX", "RLA5"],
    "DTC": ["DTC", "DT", "DTCO", "AC", "DT4P", "DTLN", "DT24"],
    "PEF": ["PEF", "PE", "PEFZ", "PEF8"],
}
# unit -> factor to API, g/cc, ohm m, v/v, us/ft and b/e
UNITS = {
    "GR": dict.fromkeys(("gapi", "api", "apiunits", "gammaapi", "gr-api", ""), 1),
    "RHOB": {**dict.fromkeys(("g/c3", "g/cc", "g/cm3", "gm/cc", "gm/cm3", "gr/cc", "gr/cm3", "gcc", "g/cc3"), 1),
             **dict.fromkeys(("kg/m3", "k/m3", "kgm3"), 0.001)},
    "RT": dict.fromkeys(("ohm.m", "ohmm", "ohm-m", "ohm*m", "ohm/m", "ohm.meter", "ohm-meter", ""), 1),
    "NPHI": {**dict.fromkeys(("v/v", "m3/m3", "dec", "fraction", "frac", "v/v.dec", "v/v_decimal", "cfcf", "ft3/ft3"), 1),
             **dict.fromkeys(("%", "percent", "pu", "p.u.", "p.u", "lspu"), 0.01)},
    "DTC": {**dict.fromkeys(("us/f", "us/ft", "usec/ft", "us/feet"), 1),
            **dict.fromkeys(("us/m", "usec/m"), 0.3048)},
    "PEF": {},
}
NOT_DENSITY = re.compile(r"^(DRHO|HDRA|DCOR|ZCOR|DRH|HDRH|RHOM|RHGA|RHOF)", re.I)


def clean_unit(unit):
    text = str(unit or "").strip().lower().replace("^", "").replace("³", "3").replace("µ", "u").replace("μ", "u")
    return text.replace(" ", "").replace("ohmsm", "ohmm")


def base_name(name):
    """lasio adds ":1" to repeated names."""
    return str(name).split(":")[0].strip().upper()


def find(las, role):
    names = [str(c.mnemonic) for c in list(las.curves)[1:]]
    for alias in ALIASES[role]:
        for name in names:
            if base_name(name) == alias:
                return name
    return None


def convert(role, values, unit, name):
    """Return values in standard units and a note when a unit was assumed."""
    values = pd.to_numeric(pd.Series(values), errors="coerce").replace([np.inf, -np.inf], np.nan)
    text = clean_unit(unit)
    if role == "PEF" or text in UNITS[role]:
        note = f"{name} has no unit. Read as ohm m." if role == "RT" and not text else None
        return values * UNITS[role].get(text, 1), note
    if not text and role in ("RHOB", "NPHI") and values.notna().any():
        middle = float(values.median())
        guess = None
        if role == "RHOB":
            guess = (1, "g/cc") if 1 <= middle <= 3.5 else (0.001, "kg/m3") if 1000 <= middle <= 3500 else None
        elif -0.1 <= middle <= 0.8:
            guess = (1, "a fraction")
        elif 2 <= middle <= 80:
            guess = (0.01, "percent")
        if guess:
            return values * guess[0], f"{name} has no unit. Read as {guess[1]}, because its values are around {middle:.3g}."
    raise ValueError(f"Unsupported {LABELS[role]} unit on {name}: {text or 'none'}")


def match_curves(las):
    """What was found for each log, and what the user may choose instead."""
    out = {}
    for role in LABELS:
        found = find(las, role)
        options = []
        for curve in list(las.curves)[1:]:
            name, unit = str(curve.mnemonic), clean_unit(curve.unit)
            known = base_name(name) in ALIASES[role]
            fits = bool(unit) and unit in UNITS[role] and not (role == "RHOB" and NOT_DENSITY.match(name))
            if known or fits:
                options.append({"curve": name, "unit": str(curve.unit or "")})
        out[role] = {"label": LABELS[role], "curve": found, "options": options, "required": role in REQUIRED}
    return out
