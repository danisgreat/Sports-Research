"""T1, T2: does who chose, and how unusual the choice was, add anything once the batting order is known?

Research script, kept as it was run. It needs the private Cricsheet tables (validate.PRIV) and PREGAME_WORK, the folder that holds
work/cri (a copy of the cricket folder), work/art (the collected articles) and work/reports.parquet. The forecast does not need it."""
import os
WORK = os.environ["PREGAME_WORK"]
import sys,json; sys.path[:0]=[WORK+'/work/cri',WORK+'/work/cri/free']
import numpy as np,pandas as pd, validate as V, free_lab as L, model as M
t=V.prepare(V.load_table()); mu=np.load(V.PRIV/'wf_small.npz'); D=json.load(open(WORK+'/work/cri/params/model_params.json'))['targets']
t['elected']=(t.toss_winner==t.bat).astype(float); t.loc[t.toss_winner.isin(['',None]),'elected']=np.nan
t['cb']=t.toss_decision.eq('bat').astype(float); t['vk']=[M.venue_key(v) for v in t.venue]
# captains' lagged choice rate: by competition, then ground (same format group), shrunk; days strictly before
t['fg']=np.where(t.fmt.eq('ODI'),'O','T')
one=t[t.inns==1].copy(); r_v={};r_c={};exp=np.zeros(len(one)); k=0
for d,g in one.groupby('date',sort=True):
    for i,(v,c,f) in zip(g.index,zip(g.vk,g.comp,g.fg)):
        a=r_c.get(c,(0,0)); pc=(a[0]+20*.42)/(a[1]+20); b=r_v.get((v,f),(0,0)); exp[one.index.get_loc(i)]=(b[0]+8*pc)/(b[1]+8)
    for v,c,f,y in zip(g.vk,g.comp,g.fg,g.cb):
        for R,key in((r_c,c),(r_v,(v,f))):
            a=R.get(key,(0,0)); R[key]=(a[0]*.985+y,a[1]*.985+1)
one['exp']=exp; t=t.merge(one[['match_id','exp']],on='match_id',how='left'); t['sur']=t.cb-t.exp
print('choose to bat rate by group/yr'); print(one[one.date.dt.year>=2018].assign(y=one.date.dt.year).pivot_table(index='comp',columns='y',values='cb').loc[["BBL","WBBL","IPL","Men's T20I","Women's T20I","Men's ODI","CPL","PSL","SMAT"]].round(2).to_string())
rng=np.random.default_rng(0)
def boot(d,g,n=1000):
    u,ix=np.unique(g,return_inverse=True); s=np.bincount(ix,d);c=np.bincount(ix)
    w=rng.multinomial(len(u),np.ones(len(u))/len(u),size=n); b=(w@s)/(w@c); return d.mean(),*np.percentile(b,[2.5,97.5])
def test(key,inns,feats,sub=None,name=''):
    y,ok,*_=V.target_arrays(t,key); m=mu[key]; r=ok&np.isfinite(m)&t.elected.notna().to_numpy()&(t.inns==inns).to_numpy()
    if sub is not None: r&=sub
    q=t[r]; y=y[r];m=m[r];yr=q.year.to_numpy(); rel=y/m-1
    X=np.column_stack([q[f].to_numpy(float) for f in feats]); d=D[key]['dist']; tab=L.dist_table(d); sd=L.sd_of(d,m)
    z=np.array([L.Q(tab,u) for u in (.2,.35,.5,.65,.8)]); LN=np.floor(m[:,None]+sd[:,None]*z[None])+.5
    new=m.copy()
    for Y in range(2018,2027):
        tr=yr<Y;te=yr==Y
        if te.sum()==0: continue
        A=np.column_stack([np.ones(tr.sum()),X[tr]]); P=np.diag([0]+[30.]*X.shape[1])
        b=np.linalg.solve(A.T@A+P,A.T@np.clip(rel[tr],-.8,.8)); new[te]=m[te]*(1+X[te]@b[1:]-(X[tr]@b[1:]).mean())
    e=yr>=2018; h=(y[:,None]>LN)
    ll=lambda mm:-np.where(h,np.log(np.clip(1-L.F(tab,(LN-mm[:,None])/sd[:,None]),1e-4,1)),np.log(np.clip(L.F(tab,(LN-mm[:,None])/sd[:,None]),1e-4,1))).mean(1)
    a=ll(new)[e];c=ll(m)[e]; g=q.match_id.to_numpy()[e]
    o=boot(a-c,g); 
    s=X[:,0]; hi=e&(s>0);lo=e&(s<=0)
    dr=y[hi].mean()-m[hi].mean()-(y[lo].mean()-m[lo].mean())
    print(f'{name:14s}{key:10s} inns{inns} {"+".join(feats):14s} n={e.sum():6d} run gap chosen-bat vs sent-in {dr:+.2f}  ll {c.mean():.4f} d {o[0]:+.5f} ({o[1]:+.5f},{o[2]:+.5f})')
for key in('T20_total','T20_p','ODI_total','ODI_o10'):
    for f in(['cb'],['sur'],['cb','sur']): test(key,1,f)
for key in('T20_p','ODI_o10'): test(key,2,['cb','sur'])
for g in("BBL","WBBL","Men's T20I","Women's T20I","IPL"): test('T20_total',1,['cb','sur'],t.comp.eq(g).to_numpy(),g)
