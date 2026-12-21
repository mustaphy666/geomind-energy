from typing import Any
from .pay_zone_service import detect_pay_intervals


def build_formation_summary(dataframe, well_name: str | None = None, *, intervals=None, **interval_options) -> dict[str, Any]:
    df = dataframe
    zones = intervals if intervals is not None else detect_pay_intervals(df, **interval_options)
    pay = zones['pay']
    gross = sum(x['gross_thickness'] for x in pay)
    net = sum(x['net_pay'] for x in pay)
    def number(x):
        return None if x != x else float(x)
    return dict(well_name=well_name, depth_start=number(df.DEPTH.min()),
        depth_end=number(df.DEPTH.max()), samples=len(df),
        average_vsh=number(df.VSH.mean()), average_porosity=number(df.POROSITY.mean()),
        average_sw=number(df.SW.mean()), pay_samples=sum(x['samples'] for x in pay),
        pay_start=min((x['top'] for x in pay),default=None),
        pay_end=max((x['base'] for x in pay),default=None),
        pay_thickness=net, net_pay=net, gross_pay_thickness=gross,
        net_to_gross=net/gross if gross else None, pay_interval_count=len(pay),
        depth_unit=interval_options.get('depth_unit','m'), thickness_unit='m',
        pay_intervals=pay, reservoir_intervals=zones['reservoir'])
