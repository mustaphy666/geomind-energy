import pandas as pd
import pytest
from app.services.pay_zone_service import detect_pay_intervals as detect
from app.services.formation_ai import build_formation_summary

def frame(z, flags):
    return pd.DataFrame(dict(DEPTH=z,VSH=[.2 if f else .8 for f in flags],POROSITY=.2,SW=.3))

def test_separate():
    df=frame(range(1000,1013),[1]*3+[0]*7+[1]*3)
    p=detect(df)['pay']; assert len(p)==2
    assert [x['gross_thickness'] for x in p]==[3,3]
    s=build_formation_summary(df); assert s['pay_thickness']==s['gross_pay_thickness']==6
    assert s['net_to_gross']==1

def test_bridge():
    p=detect(frame(range(5),[1,1,0,1,1]),max_gap_m=1)['pay'][0]
    assert p['gross_thickness']==5 and p['net_pay']==4 and p['net_to_gross']==.8

def test_default_no_bridge():
    assert len(detect(frame(range(5),[1,1,0,1,1]))['pay'])==2

def test_missing():
    df=frame(range(5),[1]*5); df.loc[2,'SW']=float('nan')
    assert len(detect(df,max_gap_m=2)['pay'])==2

def test_discontinuity():
    assert len(detect(frame([0,1,2,10,11,12],[1]*6))['pay'])==2

def test_irregular():
    assert detect(frame([0,1,2.2,3.2],[1]*4))['pay'][0]['net_pay']==pytest.approx(4.2)

def test_feet():
    assert detect(frame([0,1/.3048,2/.3048],[1]*3),depth_unit='ft')['pay'][0]['net_pay']==pytest.approx(3)

def test_duplicate():
    with pytest.raises(ValueError): detect(frame([0,0],[1,1]))

def test_single():
    with pytest.raises(ValueError): detect(frame([0],[1]))
    assert detect(frame([0],[1]),sample_step=2)['pay'][0]['net_pay']==2

def test_no_pay():
    s=build_formation_summary(frame(range(4),[0]*4)); assert s['net_pay']==0 and s['net_to_gross'] is None

def test_empty():
    assert detect(frame([],[]))=={'pay':[],'reservoir':[]}

def test_unsorted():
    assert detect(frame([2,0,1],[1]*3))['pay'][0]['net_pay']==3

def test_shared_cutoffs():
    df=frame(range(4),[1]*4)
    zones=detect(df,max_vsh=.1)
    assert build_formation_summary(df,intervals=zones)['net_pay']==0
