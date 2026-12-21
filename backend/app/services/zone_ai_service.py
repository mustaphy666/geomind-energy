import json


def build_zone_prompt(zones: list[dict], pay_intervals: list[dict],
                      well_name: str | None = None) -> str:
    """Use the same numeric fields and units as the report, including nulls."""
    payload = json.dumps({
        "well": well_name, "zones": zones, "candidate_pay": pay_intervals,
    }, allow_nan=False)
    return f"""You are GeoMind Energy. Evaluate each zone independently, using only
the supplied data. Treat missing values as unknown. Never infer continuity over
a gap. Depth coordinates use depth_unit. All thicknesses are in metres (m)
along the measured well path. Use net_pay for qualifying support and
gross_thickness for the retained interval. Do not derive either from endpoints.
Reservoir zones describe raw classification. Pay intervals have separate
cutoffs and a thickness filter. Discuss shale, porosity, saturation, evidence
quality and uncertainties. Identify candidates only where supported, and
suggest a next check. Do not claim confirmed hydrocarbons, producibility or
a substitute for professional interpretation.

{payload}"""
