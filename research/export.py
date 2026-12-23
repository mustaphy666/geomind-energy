"""Validate the shipped rules fold by fold with the app's own code, then export the model."""
import sys,json,numpy as np,pandas as pd
sys.path.insert(0,'/home/claude/mustaphy666/geomind-energy/backend')
from app.services import trust_service as T
from features import *
d=pd.read_pickle('d.pkl'); z=np.load('user.npz'); O,I,fold,yi=(z[k] for k in('O','I','fold','yi')); w=d.WELL.to_numpy(); kn=yi>=0
def table(P,y,wl):
    p=P.argmax(1);b=np.digitize(P.max(1),T.BANDS)-1;df=pd.DataFrame(dict(p=p,b=b,ok=p==y,w=wl)); g=df.groupby('b').ok.mean().reindex(range(7)).fillna(.3); A=np.zeros((10,7)); q=df.groupby(['p','b']).agg(a=('ok','mean'),n=('w','nunique'))
    for i in range(10):
        for j in range(7):
            a,n=q.loc[(i,j)] if (i,j) in q.index else (0,0); A[i,j]=(a*n+g[j]*5)/(n+5)
    return A
N=int(sys.argv[1])
B=['GR','RHOB','NPHI','DTC','RDEP']
def ref(m,seed=0):
    r=np.random.default_rng(seed); X=d.loc[m,B].to_numpy(float); X[:,0]=np.clip(X[:,0],0,300); med=np.nanmedian(X,0); q=np.nanpercentile(X,[25,75],axis=0); iqr=q[1]-q[0]
    i=r.choice(len(X),N+6000,replace=False); Z=((np.where(np.isnan(X),med,X)-med)/iqr)[i].astype('float32'); M=dict(median=med,iqr=iqr,reference=Z[:N],distances=np.array([0.,1.]))
    dist=[]
    for s in range(N,N+6000,1000):
        a=Z[s:s+1000]; D=(a**2).sum(1)[:,None]+(Z[:N]**2).sum(1)-2*a@Z[:N].T; dist.append(np.sqrt(np.maximum(np.partition(D,4,1)[:,:5],0)).mean(1))
    M['distances']=np.sort(np.concatenate(dist)); return M
L=np.zeros(len(d),int); E=np.zeros(len(d)); few=d[['RHOB','NPHI','DTC','PEF']].isna().all(axis=1).to_numpy()
for k in range(5):
    tr=(fold!=k)&kn; M=ref(tr); A=table(I[k][tr],yi[tr],w[tr])
    for q in np.unique(w[fold==k]):
        i=np.flatnonzero(w==q); L[i],E[i],_=T.traffic_lights(O[i],T.unfamiliarity(d.iloc[i],M),few[i],A,.304)
ok=O.argmax(1)==yi; val=[ok[kn&(L==i)].mean() for i in range(3)]; hal=(d[TARGET]==88000).to_numpy()
print('validated G/Y/R',np.round(val,3),'share',[round((L[kn]==i).mean(),3) for i in range(3)],'halite',[round((L[hal]==i).mean(),4) for i in range(3)])
g=pd.DataFrame(dict(w=w,ok=ok,E=E))[kn].groupby('w').mean(); f=g.E<T.WELL_WARNING
print('well warning',f.sum(),g.ok[f].mean().round(3),g.ok[~f].mean().round(3),'worst15 caught',f[g.ok.nsmallest(15).index].sum(), 'worst',g.ok.idxmin(),bool(f[g.ok.idxmin()]))
gg=pd.DataFrame(dict(w=w,ok=ok))[kn&(L==0)].groupby('w').ok.agg(['mean','size']);gg=gg[gg['size']>=50];print('green wells <70%',(gg['mean']<.7).sum(),len(gg))
# user's own shipped model -> arrays
from xgboost import XGBClassifier
import xgboost as xgb
m=XGBClassifier(); m.load_model('/home/claude/mustaphy666/force/model/xgb_lithology.json'); J=json.loads(m.get_booster().save_raw('json')); meta=json.load(open('/home/claude/mustaphy666/force/model/meta.json')); assert meta['features']==feature_names()
trees=J['learner']['gradient_booster']['model']['trees']; roots=[];F=[];V=[];Lf=[];R=[];D=[];o=0
for t in trees:
    n=len(t['left_children']); l=np.array(t['left_children']); r=np.array(t['right_children']); roots.append(o); leaf=l<0
    F.append(np.where(leaf,-1,t['split_indices'])); V.append(np.array(t['split_conditions'],'float32')); Lf.append(np.where(leaf,0,l+o)); R.append(np.where(leaf,0,r+o)); D.append(np.array(t['default_left'],bool)); o+=n
assert J['learner']['gradient_booster']['model']['tree_info'][:12]==[0,1,2,3,4,5,6,7,8,9,0,1]
bs=J['learner']['learner_model_param']['base_score']; bs=json.loads(bs) if '[' in bs else float(bs); base=np.zeros(10)+bs
oof=np.zeros_like(O); Mx=ref(kn)
Mx.update(base=base,roots=np.array(roots,'int32'),feature=np.concatenate(F).astype('int8'),value=np.concatenate(V),left=np.concatenate(Lf).astype('int32'),right=np.concatenate(R).astype('int32'),default_left=np.concatenate(D),depth=np.array(6),classes=np.array(meta['classes']),table=table(O[kn],yi[kn],w[kn]),validated=np.array(val))
np.savez_compressed(T.MODEL,**Mx)
S=d[F_:=feature_names()].to_numpy('float32')[::97]; a=T.predict_proba(S,Mx); b=m.predict_proba(S); print('parity max diff',abs(a-b).max(),len(S))
print(pd.DataFrame(Mx['table'].round(2),index=[LITH_NAMES[c] for c in meta['classes']]))
