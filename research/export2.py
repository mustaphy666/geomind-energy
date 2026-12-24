"""Validate the lights for every set of absent logs, then export the final model."""
import numpy as np,pandas as pd,sys,itertools,json
sys.path.insert(0,'/home/claude/mustaphy666/geomind-energy/backend')
from app.services import trust_service as T
from xgboost import XGBClassifier
from sklearn.neighbors import NearestNeighbors
from features import *
d=pd.read_pickle('d.pkl'); z=np.load('user.npz'); fold,yi=z['fold'],z['yi']; kn=yi>=0; w=d.WELL.to_numpy(); q=np.load('rel.npz'); I=q['I']; X=np.load('X2.npy'); F=feature_names(); hal=(d[TARGET]==88000).to_numpy()
B=['GR','RHOB','NPHI','DTC','RDEP']; N=40000
def table(P,y,wl):
    p=P.argmax(1);b=np.digitize(P.max(1),T.BANDS)-1;df=pd.DataFrame(dict(p=p,b=b,ok=p==y,w=wl)); g=df.groupby('b').ok.mean().reindex(range(7)).fillna(.3); A=np.zeros((10,7)); s=df.groupby(['p','b']).agg(a=('ok','mean'),n=('w','nunique'))
    for i in range(10):
        for j in range(7):
            a,n=s.loc[(i,j)] if (i,j) in s.index else (0,0); A[i,j]=(a*n+g[j]*5)/(n+5)
    return A
def zs(D,med,iqr): A=D[B].to_numpy(float,copy=True); A[:,0]=np.clip(A[:,0],0,300); return ((np.where(np.isnan(A),med,A)-med)/iqr).astype('float32')
def ref(m):
    r=np.random.default_rng(0); A=d.loc[m,B].to_numpy(float); A[:,0]=np.clip(A[:,0],0,300); med=np.nanmedian(A,0); p=np.nanpercentile(A,[25,75],axis=0); iqr=p[1]-p[0]; Z=((np.where(np.isnan(A),med,A)-med)/iqr)[r.choice(len(A),N+6000,replace=False)].astype('float32')
    nn=NearestNeighbors(n_neighbors=5,n_jobs=2,algorithm='kd_tree').fit(Z[:N]); return dict(median=med,iqr=iqr,reference=Z[:N],distances=np.sort(nn.kneighbors(Z[N:])[0].mean(1))),nn
S=[]
for k in range(5):
    tr=(fold!=k)&kn; M,nn=ref(tr); c=XGBClassifier(); c.load_model(f'm_o{k}.json'); c.set_params(n_jobs=2); S.append((M,nn,table(I[k][tr],yi[tr],w[tr]),c,np.load(f'u_o{k}.npy')))
V=np.full((32,3),np.nan)
for key in range(32):
    miss=[c for i,c in enumerate(T.OPTIONAL) if key>>i&1]
    if {'RHOB','NPHI','DTC','PEF'}<=set(miss): continue
    A=X.copy(); D=d[B+['PEF']].copy()
    for c in miss:
        A[:,[i for i,f in enumerate(F) if (f==c or f.startswith(c+'_')) and not f.startswith('NPHI_RHOB')]]=np.nan; D[c]=np.nan
        if c in('RHOB','NPHI'): A[:,[i for i,f in enumerate(F) if f.startswith('NPHI_RHOB')]]=np.nan
    few=D[['RHOB','NPHI','DTC','PEF']].isna().all(axis=1).to_numpy(); L=np.zeros(len(d),int); ok=np.zeros(len(d),bool); E=np.zeros(len(d))
    for k in range(5):
        M,nn,tb,c,u=S[k]; te=np.flatnonzero(fold==k); P=np.zeros((len(te),10)); P[:,u]=c.predict_proba(A[te]); ok[te]=P.argmax(1)==yi[te]
        nv=np.searchsorted(M['distances'],nn.kneighbors(zs(D.iloc[te],M['median'],M['iqr']))[0].mean(1))/N*N/len(M['distances'])
        for a in np.unique(w[te]): j=np.flatnonzero(w[te]==a); L[te[j]],E[te[j]],_=T.traffic_lights(P[j],nv[j],few[te[j]],tb,.304)
    for i in range(3):
        m=kn&(L==i)
        if m.sum()>2000: V[key,i]=ok[m].mean()
    print(key,miss,V[key].round(3),'green share',(L[kn]==0).mean().round(3),flush=True)
    if key==0:
        g=pd.DataFrame(dict(w=w,ok=ok,E=E))[kn].groupby('w').mean(); f=g.E<T.WELL_WARNING; gg=pd.DataFrame(dict(w=w,ok=ok))[kn&(L==0)].groupby('w').ok.agg(['mean','size']); gg=gg[gg['size']>=50]
        print('acc',ok[kn].mean(),'shares',[(L[kn]==i).mean().round(3) for i in range(3)],'halite',[(L[hal]==i).mean().round(4) for i in range(3)],'warn',f.sum(),'worst15',f[g.ok.nsmallest(15).index].sum(),'worst',g.ok.idxmin(),bool(f[g.ok.idxmin()]),'green<70',(gg['mean']<.7).sum(),len(gg),flush=True)
np.save('V.npy',V)
m=XGBClassifier(); m.load_model('m_final.json'); J=json.loads(m.get_booster().save_raw('json')); assert len(np.load('u_final.npy'))==10
bs=J['learner']['learner_model_param']['base_score']; base=np.zeros(10)+(json.loads(bs) if '[' in bs else float(bs)); roots=[];Fe=[];Va=[];Le=[];Ri=[];De=[];o=0
for t in J['learner']['gradient_booster']['model']['trees']:
    l=np.array(t['left_children']);r=np.array(t['right_children']);roots.append(o);lf=l<0; Fe.append(np.where(lf,-1,t['split_indices']));Va.append(np.array(t['split_conditions'],'float32'));Le.append(np.where(lf,0,l+o));Ri.append(np.where(lf,0,r+o));De.append(np.array(t['default_left'],bool));o+=len(l)
Mx,_=ref(kn); Mx.update(base=base,roots=np.array(roots,'int32'),feature=np.concatenate(Fe).astype('int8'),value=np.concatenate(Va),left=np.concatenate(Le).astype('int32'),right=np.concatenate(Ri).astype('int32'),default_left=np.concatenate(De),depth=np.array(6),classes=np.array([30000,65000,65030,70000,70032,74000,80000,86000,90000,99000]),table=table(q['O'][kn],yi[kn],w[kn]),validated=V)
np.savez_compressed(T.MODEL,**Mx); s=X[::97]; print('parity',abs(T.predict_proba(s,Mx)-m.predict_proba(s)).max())
