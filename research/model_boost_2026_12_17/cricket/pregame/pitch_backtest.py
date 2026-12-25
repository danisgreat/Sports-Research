"""P1-P3: do pitch reports improve the walk-forward model?

Research script, kept as it was run. It needs the private Cricsheet tables (validate.PRIV) and PREGAME_WORK, the folder that holds
work/cri (a copy of the cricket folder), work/art (the collected articles) and work/reports.parquet. The forecast does not need it."""
import os
WORK = os.environ["PREGAME_WORK"]
import sys,json,os; S=WORK; sys.path[:0]=[S+'/work/cri',S+'/work/cri/free',S+'/proj']
import numpy as np,pandas as pd, validate as V, free_lab as L
from ml.boost.cricket_live import merge_pitch
t=V.prepare(V.load_table()); mu=np.load(V.PRIV/'wf_small.npz'); D=json.load(open(S+'/work/cri/params/model_params.json'))['targets']
R=pd.read_parquet(S+'/work/reports.parquet'); F=['behaviour','suited','avg_first','par','chase_win_pct','bat_words','bowl_words','spin_words','seam_words','slow_words','dew']
rng=np.random.default_rng(0)
def table(R):
    out={}
    for mid,g in R.groupby('match_id'):
        fs=[{'fields':{k:r[k] for k in F if k in r and pd.notna(r[k])}} for r in g.to_dict('records')]
        out[mid]=merge_pitch(fs)
    return out
def boot(d,g,n=2000):
    u,ix=np.unique(g,return_inverse=True); s=np.bincount(ix,d);c=np.bincount(ix)
    w=rng.multinomial(len(u),np.ones(len(u))/len(u),size=n); b=(w@s)/(w@c); return d.mean(),*np.percentile(b,[2.5,97.5])
def feats(q,m,P):
    f=[P[i] for i in q.match_id]; g=lambda k:np.array([float(x.get(k,0) or 0) for x in f])
    beh=np.array([{'batting':1,'bowling':-1}.get(x.get('behaviour'),0) for x in f],float)
    suit=np.array([{'spin':1,'pace':-1}.get(x.get('suited'),0) for x in f],float)
    c=lambda k:np.minimum(g(k),3)/1.5
    words=np.column_stack([beh,c('bat_words')-c('bowl_words'),c('bowl_words'),c('spin_words'),c('seam_words'),c('slow_words'),g('dew'),suit])
    first=q.mu_first.to_numpy(float)
    def rel(k): v=np.array([float(x.get(k) or np.nan) for x in f]); r=np.log(v/first); r[~np.isfinite(r)]=0; return np.clip(r,-.35,.35)*5
    return dict(P1=words,P2=np.column_stack([rel('avg_first'),rel('par')]))
def run(R,label,keys=('T20_total','T20_p','ODI_total','ODI_o10'),lam=60.):
    P=table(R)
    for key,inns in [(k,i) for k in keys for i in ((1,) if 'total' in k else (1,2))]:
        y,ok,*_=V.target_arrays(t,key); m=mu[key]; r=ok&np.isfinite(m)&(t.inns==inns).to_numpy()&t.match_id.isin(P).to_numpy()
        q=t[r].copy(); y=y[r];m=m[r]
        # model's own first-innings mean of this match (to compare a stated par with), whichever innings this row is
        tk='ODI_total' if 'ODI' in key else 'T20_total'; a=t.assign(z=mu[tk])[t.inns==1].set_index('match_id').z; q['mu_first']=q.match_id.map(a)
        good=np.isfinite(q.mu_first.to_numpy(float)); q=q[good];y=y[good];m=m[good]
        X=feats(q,m,P); X['P3']=np.column_stack([X['P1'],X['P2']]); per=q.date.dt.year.to_numpy()*12+q.date.dt.month.to_numpy(); rel=np.clip(y/m-1,-.8,.8)
        d=D[key]['dist']; tab=L.dist_table(d); sd=L.sd_of(d,m); z=np.array([L.Q(tab,u) for u in (.2,.35,.5,.65,.8)]); LN=np.floor(m[:,None]+sd[:,None]*z[None])+.5; h=y[:,None]>LN
        ll=lambda mm:-np.where(h,np.log(np.clip(1-L.F(tab,(LN-mm[:,None])/sd[:,None]),1e-4,1)),np.log(np.clip(L.F(tab,(LN-mm[:,None])/sd[:,None]),1e-4,1))).mean(1)
        base=ll(m)
        for nm in ('P1','P2','P3'):
            x=X[nm]; new=m.copy(); e=np.zeros(len(m),bool)
            for u in np.unique(per):
                tr=per<u; te=per==u
                if tr.sum()<100: continue
                A=np.column_stack([np.ones(tr.sum()),x[tr]]); b=np.linalg.solve(A.T@A+np.diag([0]+[lam]*x.shape[1]),A.T@rel[tr]); new[te]=m[te]*(1+(x[te]-x[tr].mean(0))@b[1:]); e|=te
            if e.sum()<80: print(label,key,inns,nm,'too few',len(m),e.sum()); continue
            o=boot(ll(new)[e]-base[e],q.match_id.to_numpy()[e]); 
            print(f'{label:12s}{key:10s} inns{inns} {nm} n={len(m):5d} scored={e.sum():5d}  ll {base[e].mean():.4f}  d {o[0]:+.5f} ({o[1]:+.5f},{o[2]:+.5f})  mean|shift| {np.abs(new-m)[e].mean():.2f} runs')
        if inns==1 and 'total' in key and label=='all':
            r_=lambda v: ' '.join(f'{k}:{(y-m)[v==k].mean():+.1f}({(v==k).sum()})' for k in np.unique(v))
            print('   runs above model by described behaviour (1 batting,-1 bowling, 0 balanced/none):',r_(X['P1'][:,0]),'| corr(stated avg, residual)',round(np.corrcoef(X['P2'][:,0],rel)[0,1],3))
if __name__=='__main__':
    R=R[R.lag>=0]; run(R,'all'); run(R[R.lag>=1],'day before'); run(R[(R.upd-R['pub']).dt.days<=1],'not updated',('T20_total','ODI_total'))
