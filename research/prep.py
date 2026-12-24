import pandas as pd, numpy as np, zipfile
from features import *
D='/home/claude/ext/force_comp/lithology_competition/data/'
z=zipfile.ZipFile(D+'train.zip'); n=[x for x in z.namelist() if x.endswith('train.csv') and 'MACOSX' not in x][0]
use=['WELL','DEPTH_MD','X_LOC','Y_LOC','GROUP']+BASE+[TARGET,CONF]
f=lambda c:c in use
tr=pd.read_csv(z.open(n),sep=';',usecols=f)
hi=pd.read_csv(D+'hidden_test.csv',sep=';',usecols=f)
lb=pd.read_csv(D+'leaderboard_test_features.csv',sep=';',usecols=f)
lt=pd.read_csv(D+'leaderboard_test_target.csv',sep=';')
print(lt.columns.tolist())
lb=lb.merge(lt[['WELL','DEPTH_MD']+[c for c in lt if c.startswith('FORCE')]],on=['WELL','DEPTH_MD'],how='left',validate='1:1')
a=pd.concat([tr.assign(SRC='train'),lb.assign(SRC='lb'),hi.assign(SRC='hidden')],ignore_index=True)
print(a.groupby('SRC').agg(w=('WELL','nunique'),n=('WELL','size'),lab=(TARGET,'count')))
if CONF not in a: a[CONF]=np.nan
a,fe=build_features(a)          # features on full depth series, like the user's pipeline
a=a[a[TARGET].notna()]
a=a[a.groupby('WELL').cumcount()%2==0].reset_index(drop=True)  # STEP=2
print(len(a),a.WELL.nunique()); g=a.groupby(TARGET).WELL.agg(['size','nunique']); g.index=[LITH_NAMES[int(i)] for i in g.index]; print(g)
print(a[BASE].isna().mean().round(3))
a.to_pickle('d.pkl')
