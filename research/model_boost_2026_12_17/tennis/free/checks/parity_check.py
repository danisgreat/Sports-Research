"""Serving parity: features and serve moments of predict_free on past matches against the training pass."""
import sys
from pathlib import Path as _P
F=str(_P(__file__).resolve().parents[1]); sys.path[:0]=[F,F+"/.."]
import numpy as np, pandas as pd, json
from datetime import date
import predict_free as P, free_core as C, model as M
from train_free import OUT
f=pd.read_parquet(OUT/"feats_exact.parquet"); t=pd.read_parquet(OUT/"table.parquet",columns=["tour","pa","pb","surface","level","row_id","day","best_of"]).set_index("row_id")
z=np.load(OUT/"gbm_exact.npz"); f["gbm_m"],f["gbm_t"]=z["m"],z["t"]
q=f[f.usable&(f.day_ord>=date(2026,7,2).toordinal())&(f.bo5==0)].sample(200,random_state=3).sort_values("day_ord")
bad={}; n=0; cols=list(M.FEATURES)+[s+c for s in("a_","b_") for c in C.EXT+C.SCHED]+["a_rank","b_rank","rank_known","a_age","b_age","W","lg","surf","bo5"]
for r in q.itertuples():
    m=t.loc[r.row_id]
    P.event=lambda text,tour,m=m:(m.level,m.surface or "","table")
    g=dict(competition="ATP x" if m.tour=="M" else "WTA x",home=m.pa,away=m.pb,surface=m.surface or None,best_of=int(m.best_of),scheduled_start=str(date.fromordinal(r.day_ord)))
    try: x,info,notes,miss=P._setup(g,None)
    except P.Refusal as e: bad.setdefault("REFUSED "+str(e)[:60],[]).append(0); continue
    n+=1
    for c in cols:
        a,b=float(x[c][0]),float(getattr(r,c)); 
        if not (abs(a-b)<=1e-3*max(1,abs(b)) or (a!=a and b!=b)): bad.setdefault(c,[]).append(round(a-b,4))
print(n,"matches"); [print(k,len(v),v[:8]) for k,v in sorted(bad.items(),key=lambda i:-len(i[1]))]
