"""Second, separate count of the two-pick holdout: rebuild R0 and S3 from the single-line chances and results, not from the study's code."""
import numpy as np,pandas as pd,glob,os
import sys;D=(sys.argv[1] if len(sys.argv)>1 else 'work').rstrip('/')+'/'
rows=[]
for f in sorted(glob.glob(D+'*.parquet')):
    s=os.path.basename(f)[:-8]
    if s.startswith('c2_'): continue
    d=pd.read_parquet(f);d=d[d['set'].astype(str).str.contains('2')].reset_index(drop=True);k=[i for i in(1,2,3) if f'y{i}' in d]
    R=np.column_stack([d[f'r{i}'].astype(float) for i in k]);N=np.column_stack([d[f'n{i}'].astype(float) for i in k]);Y=np.column_stack([d[f'y{i}'].astype(float) for i in k])
    def two(P):
        c=np.where(np.isfinite(P),np.maximum(P,1-P),-1);o=np.argsort(-c,axis=1,kind='stable')[:,:2]
        side=np.take_along_axis(P,o,1)>=.5;y=np.take_along_axis(Y,o,1);return (side==(y>.5)).sum(1),np.take_along_axis(c,o,1)
    a,_=two(R);b,c=two(N);t=pd.to_datetime(d.date);rows.append(pd.DataFrame(dict(sport=s,week=t.dt.to_period('W-SUN').astype(str),w0=a,w3=b,said=c.sum(1),date=t)))
g=pd.concat(rows,ignore_index=True);print(len(g),g.date.min().date(),g.date.max().date())
f=lambda x:(x>=1,x==2)
for n,x in(('R0',g.w0),('S3',g.w3)): print(n,'any',int((x>=1).sum()),round((x>=1).mean()*100,1),'both',int((x==2).sum()),round((x==2).mean()*100,1))
g['da']=(g.w3>=1).astype(int)-(g.w0>=1);g['db']=(g.w3==2).astype(int)-(g.w0==2)
W=g.groupby('week')[['da','db']].agg(['sum']).droplevel(1,axis=1).assign(n=g.groupby('week').size()).to_numpy(float);rng=np.random.default_rng(7);i=rng.integers(0,len(W),(10000,len(W)));S=W[i].sum(1)
for j,n in enumerate(('any','both')): v=S[:,j]/S[:,2]*100;print('S3-R0',n,round(g['d'+n[0]].mean()*100,2),np.round(np.percentile(v,[2.5,97.5]),2),'weeks',len(W))
print(g.groupby('sport')[['da','db']].mean().mul(100).round(2).assign(n=g.sport.value_counts()).to_string())
p=pd.read_parquet(D+'c2_picks.parquet');q=p.pivot(index='game',columns='rule',values='w');print('study: R0',(q.R0>=1).sum(),(q.R0==2).sum(),'S3',(q.S3>=1).sum(),(q.S3==2).sum())
pr=p.pivot(index='game',columns='rule',values='pair');print('same pair as S9: S3',round((pr.S3==pr.S9).mean()*100,1))
print('against S9, points:',{r:(round(((q[r]>=1).mean()-(q.S9>=1).mean())*100,2),round(((q[r]==2).mean()-(q.S9==2).mean())*100,2)) for r in q})
s=p[p.rule=='S3'];r=p[p.rule=='R0'];B=lambda x,o:((x.both_p-(x.w==2))**2).mean() if o else ((x.ref_both-(x.w==2))**2).mean()
print('Brier both S3 own',round(B(s,1),4),'| R0 pair with reference',round(B(r,0),4),'| R0 pair with new model',round(B(r,1),4),'| S3 pair with reference',round(B(s,0),4))
