import sys,numpy as np,pandas as pd,lasio
sys.path.insert(0,'/home/claude/mustaphy666/geomind-energy/backend')
from app.services import trust_service as T
M=T.load_model(); names=np.array([T.NAMES[int(c)] for c in M['classes']])
d=pd.read_csv('/mnt/user-data/uploads/9da2422e-allWells.txt',sep='\t'); d.columns=[c.strip() for c in d.columns]; d.LITO=d.LITO.str.strip()
# fixed before seeing predictions. strict: same rock name. fair: also accept near-equivalents
S={'clay':'Shale','claystone':'Shale','shale':'Shale','shale/claystone':'Shale','sand':'Sandstone','sandstone':'Sandstone','chalk':'Chalk','limestone':'Limestone','marl':'Marl','anhydrite':'Anhydrite','tuff':'Tuff'}
FAIR={'Shale':{'Shale','Sand/Shale'},'Sandstone':{'Sandstone','Sand/Shale'},'Chalk':{'Chalk','Limestone'},'Limestone':{'Chalk','Limestone'}}
R=[]
for w,g in d.groupby('WELL'):
    g=g.sort_values('DEPT'); L=lasio.LASFile(); L.append_curve('DEPT',g.DEPT.values,unit='m')
    for a,b,u in(('GR','GR','gAPI'),('DT','DT','us/ft'),('RHOB','RHOB','g/cm3'),('NPHI','NPHI','v/v')): L.append_curve(b,g[a].values,unit=u)
    app=T.assess_trust(L,'m')
    raw,_=T.curves_from_las(L); logs,z,_=T.to_model_spacing(raw,'m'); X,f=T.features(logs); P=T.predict_proba(X,M); nv=T.unfamiliarity(f,M)
    few=logs[['RHOB','NPHI','DTC','PEF']].isna().all(axis=1).to_numpy(); l,e,n=T.traffic_lights(P,nv,few,M['table'])
    assert abs((l==0).mean()-app['shares']['green'])<1e-9
    D=g.DEPT.values; j=np.clip(np.searchsorted(D,z),1,len(g)-1); i=np.where(z-D[j-1]<D[j]-z,j-1,j); real=(abs(D[i]-z)<=.11)&logs[['GR','RHOB','NPHI','DTC']].notna().all(axis=1).to_numpy(); r=pd.DataFrame(dict(w=w,z=z,lith=g.LITO.values[i],p=names[P.argmax(1)],c=P.max(1),l=l,e=e,n=n))[real]; R.append(r); print(w,app['warnings'])
r=pd.concat(R,ignore_index=True); r['t']=r.lith.map(S); k=r[r.t.notna()].copy(); k['strict']=k.p==k.t; k['fair']=[p in FAIR.get(t,{t}) for p,t in zip(k.p,k.t)]
r.to_pickle('dutch.pkl')
print('scored',len(k),'of',len(r)); print('overall',k[['strict','fair','c']].mean().round(3).to_dict())
q=k.groupby('l')[['strict','fair']].agg(['mean','size']).round(3); q.index=['green','yellow','red'][:len(q)]; print(q)
print('shares all',r.l.value_counts(normalize=True).round(3).to_dict())
print(k.groupby('w').apply(lambda g:pd.Series(dict(n=len(g),strict=g.strict.mean(),fair=g.fair.mean(),conf=g.c.mean(),exp=g.e.mean(),green=(g.l==0).mean(),green_fair=g.fair[g.l==0].mean(),red=(g.l==2).mean(),red_fair=g.fair[g.l==2].mean(),novel=g.n.mean()))).round(2).to_string())
print(pd.crosstab(r.lith,r.p,normalize='index').round(2).to_string())
print(pd.crosstab(k.t,k.l,normalize='index').round(2).to_string()); gg=k[(k.l==0)&~k.fair]; print('green errors',gg.groupby(['w','lith','p']).size().sort_values(ascending=False).head(8))
print('mudstone called carbonate',r[r.lith=='mudstone'].p.isin(['Chalk','Limestone','Marl','Dolomite']).mean())

print('gaps',{w:int((g.sort_values('DEPT').DEPT.diff()>.5).sum()) for w,g in d.groupby('WELL')})
print('green calls',k[k.l==0].p.value_counts(normalize=True).round(3).to_dict(),'true',k[k.l==0].t.value_counts(normalize=True).round(3).to_dict(),'shale base rate',(k.t=='Shale').mean())
print('green by well',k[k.l==0].groupby('w').fair.agg(['size','mean']).round(2).T.to_string())
u=np.unique(k.w); rg=np.random.default_rng(0); B=[]
for _ in range(2000):
    b=pd.concat([k[(k.w==x)&(k.l==0)] for x in rg.choice(u,len(u))]) if _<400 else None
    if b is not None: B.append(b.fair.mean())
print('green well bootstrap',np.percentile(B,[2.5,97.5]).round(3))
print('red among shale predicted as',k[(k.l==2)&(k.t=='Shale')].p.value_counts(normalize=True).head(3).round(2).to_dict())
print('conf>=.9 fair',k.fair[k.c>=.9].mean(),'strict',k.strict[k.c>=.9].mean(),(k.c>=.9).mean())
