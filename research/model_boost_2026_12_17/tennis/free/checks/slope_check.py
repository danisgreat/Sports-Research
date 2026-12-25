"""Calibration of each model at the half-point lines around ITS OWN centre (the lines a request will carry).
Slope of a logistic fit of the outcome on logit p, with a match-clustered 95% interval."""
from pathlib import Path as _P
import sys
F=str(_P(__file__).resolve().parents[1]); sys.path[:0]=[F,F+"/.."]
import numpy as np, pandas as pd
import score_free as S
def slope(p,y,u):
    X=np.column_stack([np.log(p/(1-p)),np.ones(len(p))]); b=np.array([1.,0.])
    for _ in range(12):
        q=1/(1+np.exp(-X@b)); A=(X*(q*(1-q))[:,None]).T@X; b=b+np.linalg.solve(A,X.T@(y-q))
    s=X*(y-1/(1+np.exp(-X@b)))[:,None]; c=np.column_stack([np.bincount(u,s[:,j]) for j in (0,1)]); V=np.linalg.inv(A)@(c.T@c)@np.linalg.inv(A)
    return b[0],1.96*V[0,0]**.5
out=[]
for tag,yr in (("B0",(2018,2022)),("B0",(2023,2026)),("C5",(2018,2022)),("C5",(2023,2026)),("C5_exact",(2025,2026))):
    Z={tag:S.pred(tag)}
    for fam in ("HANDICAP","TOTAL"):
        mi,y,P,k,g=S.rows(Z,tag,fam,yr); p=P[tag]; o=np.lexsort((np.abs(p-.5),mi)); f=np.r_[True,mi[o][1:]!=mi[o][:-1]]; r=np.empty(len(o),int); r[o]=np.arange(len(o))-np.maximum.accumulate(np.where(f,np.arange(len(o)),0))
        for nm,s in (("nearest line",r==0),("nearest 3",r<3),("nearest 5",r<5),("all 0.2-0.8",r>=0)):
            sl,e=slope(p[s],y[s],mi[s]); out.append(dict(model=tag,years=f"{yr[0]}-{yr[1]}",family=fam,lines=nm,rows=int(s.sum()),mean_p=p[s].mean(),hit=y[s].mean(),slope=sl,lo=sl-e,hi=sl+e))
d=pd.DataFrame(out).round(4); d.to_csv(F+"/results/slope_near_centre.csv",index=False); print(d.to_string())
