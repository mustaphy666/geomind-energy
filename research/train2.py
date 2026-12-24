import numpy as np,pandas as pd,sys,itertools,json,pickle
sys.path.insert(0,'/home/claude/mustaphy666/geomind-energy/backend')
from app.services import trust_service as T
from xgboost import XGBClassifier
from sklearn.utils.class_weight import compute_sample_weight
from features import *
d=pd.read_pickle('d.pkl'); z=np.load('user.npz'); fold,yi=z['fold'],z['yi']; kn=yi>=0; w=d.WELL.to_numpy(); F=feature_names()
R=np.zeros((len(d),3),'float32')
for q in np.unique(w): i=np.flatnonzero(w==q); R[i]=T.relative_gamma(d.GR.to_numpy()[i],.304)
X=np.column_stack([d[F].to_numpy('float32'),R]); np.save('X2.npy',X)
cw=d[CONF].map({1:1.,2:.6,3:.3}).fillna(.5).to_numpy('float32')
def fit(m,name):
    u=np.unique(yi[m]); yy=np.searchsorted(u,yi[m]); c=XGBClassifier(n_estimators=150,max_depth=6,learning_rate=.1,tree_method='hist',n_jobs=2,random_state=42).fit(X[m],yy,sample_weight=compute_sample_weight('balanced',yy)**.5*cw[m])
    c.save_model(f'm_{name}.json'); np.save(f'u_{name}.npy',u); print(name,flush=True)
    def p(t): o=np.zeros((t.sum(),10),'float32'); o[:,u]=c.predict_proba(X[t]); return o
    return p
O=np.zeros((len(d),10),'float32'); I=np.full((5,len(d),10),np.nan,'float32')
for k in range(5): O[fold==k]=fit((fold!=k)&kn,f'o{k}')(fold==k)
for j,k in itertools.combinations(range(5),2):
    p=fit((fold!=j)&(fold!=k)&kn,f'i{j}{k}'); I[k][fold==j]=p(fold==j); I[j][fold==k]=p(fold==k)
fit(kn,'final'); np.savez('rel.npz',O=O,I=I); print('done')
