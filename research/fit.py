import pandas as pd,numpy as np,time,itertools
from sklearn.model_selection import StratifiedGroupKFold,train_test_split
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier
from features import *
d=pd.read_pickle('d.pkl'); F=feature_names()
X=d[F].to_numpy('float32'); y=d[TARGET].astype(int).to_numpy(); w=d.WELL.to_numpy()
K=np.array([30000,65000,65030,70000,70032,74000,80000,86000,90000,99000]); known=np.isin(y,K)
yi=np.searchsorted(K,y); yi[~known]=-1
cw=d[CONF].map({1:1.,2:.6,3:.3}).fillna(.5).to_numpy('float32')
fold=np.zeros(len(d),int)
for k,(_,t) in enumerate(StratifiedGroupKFold(5,shuffle=True,random_state=42).split(X,y,w)): fold[t]=k
def fit(m,weighted):
    m=m&known; u=np.unique(yi[m]); yy=np.searchsorted(u,yi[m]); sw=None
    if weighted: sw=compute_sample_weight('balanced',yy)**.5*cw[m]
    c=XGBClassifier(n_estimators=150,max_depth=6,learning_rate=.1,tree_method='hist',n_jobs=2,random_state=42).fit(X[m],yy,sample_weight=sw)
    def p(t):
        o=np.zeros((t.sum(),10),'float32'); o[:,u]=c.predict_proba(X[t]); return o
    return p
t0=time.time()
for name,wt in (('user',True),('plain',False)):
    O=np.zeros((len(d),10),'float32'); I=np.full((5,len(d),10),np.nan,'float32')
    for k in range(5):
        O[fold==k]=fit(fold!=k,wt)(fold==k)
        print(name,'outer',k,int(time.time()-t0),flush=True)
    for j,k in itertools.combinations(range(5),2):   # trained without j AND k
        p=fit((fold!=j)&(fold!=k),wt)
        I[k][fold==j]=p(fold==j); I[j][fold==k]=p(fold==k)
        print(name,'inner',j,k,int(time.time()-t0),flush=True)
    a,b=train_test_split(np.arange(len(d)),test_size=.2,random_state=42)
    m=np.zeros(len(d),bool);m[a]=1; R=np.zeros((len(d),10),'float32'); R[~m]=fit(m,wt)(~m)
    np.savez(f'{name}.npz',O=O,I=I,R=R,rt=~m,fold=fold,yi=yi)
print('done',time.time()-t0)
