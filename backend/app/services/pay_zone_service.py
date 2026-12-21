from typing import Any
import numpy as np
import pandas as pd


def detect_pay_intervals(df: pd.DataFrame, max_vsh=.40, min_porosity=.10,
                         max_sw=.60, reservoir_max_vsh=.45,
                         reservoir_min_porosity=.10, max_gap_samples=2,
                         min_thickness=2.0, *, depth_unit='m',
                         max_gap_m=0.0, sample_step=None,
                         max_spacing_factor=1.5) -> dict[str, Any]:
    """Thicknesses in metres; top/base are sample centres in input units.

    sample_step is in input units. Unknown coverage is never bridged.
    Minimum thickness and gap limit are in metres.
    """
    if depth_unit not in ('m', 'ft'):
        raise ValueError('depth_unit must be m or ft')
    if not np.isfinite([min_thickness, max_gap_m, max_spacing_factor]).all() or min(min_thickness, max_gap_m, max_gap_samples) < 0 or max_spacing_factor < 1:
        raise ValueError('Invalid interval settings')
    if sample_step is not None and (not np.isfinite(sample_step) or sample_step <= 0):
        raise ValueError('sample_step must be positive')
    scale = .3048 if depth_unit == 'ft' else 1.
    data = df[['DEPTH','VSH','POROSITY','SW']].apply(pd.to_numeric, errors='raise').sort_values('DEPTH')
    z = data.DEPTH.to_numpy(dtype=float) * scale
    if not np.isfinite(z).all() or (np.diff(z) <= 0).any():
        raise ValueError('Depths must be finite and unique')
    if not len(z):
        return {'pay': [], 'reservoir': []}
    if len(z) == 1 and sample_step is None:
        raise ValueError('Single sample requires sample_step')
    d = np.diff(z)
    step = sample_step * scale if sample_step is not None else float(np.median(d))
    breaks = d > max_spacing_factor * step
    half = np.where(breaks, step, d) / 2
    left = z - np.r_[step/2, half]
    right = z + np.r_[half, step/2]
    widths = right-left
    v,p,s = (data[c].to_numpy(dtype=float) for c in ('VSH','POROSITY','SW'))
    known_r = np.isfinite(v)&np.isfinite(p)
    known_p = known_r & np.isfinite(s)
    reservoir = known_r & (v<=reservoir_max_vsh)&(p>=reservoir_min_porosity)
    pay = known_p & (v<=max_vsh)&(p>=min_porosity)&(s<=max_sw)
    def build(flags, known, kind):
        grouped = flags.copy()
        i = 0
        while i < len(z):
            if flags[i]:
                i += 1
                continue
            a = i
            while i < len(z) and not flags[i]:
                i += 1
            if a>0 and i<len(z) and i-a<=max_gap_samples and known[a:i].all() and not breaks[a-1:i].any() and widths[a:i].sum() <= max_gap_m + 1e-9:
                grouped[a:i] = True
        starts = np.flatnonzero(grouped & np.r_[True, ~grouped[:-1] | breaks])
        ends = np.flatnonzero(grouped & np.r_[~grouped[1:] | breaks, True])
        out = []
        for a,b in zip(starts,ends):
            gross = float(right[b]-left[a])
            if gross + 1e-9 < min_thickness:
                continue
            idx = np.arange(a,b+1)[flags[a:b+1]]
            net = float(widths[idx].sum())
            def avg(x):
                valid = idx[np.isfinite(x[idx])]
                return float(np.average(x[valid],weights=widths[valid])) if len(valid) else None
            out.append(dict(type=kind, top=float(z[a]/scale), base=float(z[b]/scale),
                top_boundary=float(left[a]/scale), base_boundary=float(right[b]/scale),
                depth_unit=depth_unit, thickness_unit='m', gross_thickness=gross,
                net_pay=net if kind=='pay' else 0., net_reservoir=net if kind=='reservoir' else None,
                net_to_gross=net/gross, average_vsh=avg(v), average_porosity=avg(p),
                average_sw=avg(s), samples=len(idx), interval_id=len(out)+1))
        out.sort(key=lambda x:x['net_pay'] if kind=='pay' else x['gross_thickness'],reverse=True)
        for rank, item in enumerate(out,1): item['rank']=rank
        return out
    return {'pay':build(pay,known_p,'pay'), 'reservoir':build(reservoir,known_r,'reservoir')}
