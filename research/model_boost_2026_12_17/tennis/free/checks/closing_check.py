"""After the model was frozen: is it suspiciously good against closing match odds? Evaluation and leak check only."""
import sys
from pathlib import Path as _P
F=str(_P(__file__).resolve().parents[1]); sys.path[:0]=[F,F+"/.."]
import numpy as np, pandas as pd
from pathlib import Path
import score_free as S, score as H
from train_free import OUT
from scipy.optimize import minimize
j=pd.read_parquet(OUT.parent/"closing_eval_only/joined_pred.parquet"); j=j[j.matched&(j.Comment=="Completed")&(j.PSW>1)&(j.PSL>1)].copy()
t=pd.read_parquet(OUT/"table.parquet",columns=["row_id","tour","pa","pb","tdate","day","ga","gb","a_won","level"])
print("columns to match on:",j[["wk","lk","row_id","a_is_td_winner","w_games","l_games","Date"]].head(2).to_dict("records"))
m=j.merge(t,on="row_id",suffixes=("_j","")); g=np.where(m.a_is_td_winner,(m.ga==m.w_games)&(m.gb==m.l_games),(m.gb==m.w_games)&(m.ga==m.l_games))
name=np.array([bool(set(str(a).split("|")[0].split())&set(str(p).split())) for a,p in zip(m.wk,np.where(m.a_is_td_winner,m.pa,m.pb))])
print("rows",len(j),"joined",len(m),"games agree",g.mean(),"winner surname agrees",name.mean())
m=m[g&name]
qw=1/m.PSW; ql=1/m.PSL; m["mk_w"]=qw/(qw+ql); m["mk_a"]=np.where(m.a_is_td_winner,m.mk_w,1-m.mk_w)
for tag in ("B0","C5","C5_exact"):
    z=S.pred(tag); m[tag]=m.row_id.map(pd.Series(z["w"].astype(float),index=z["row_id"]))
lg=lambda p:np.log(p/(1-p))
def reg(X,y):
    X=np.column_stack([np.ones(len(y)),*X]); f=lambda b:(np.logaddexp(0,X@b)-y*(X@b)).sum(); r=minimize(f,np.zeros(X.shape[1]),method="BFGS"); p=1/(1+np.exp(-X@r.x)); se=np.sqrt(np.diag(np.linalg.inv((X*(p*(1-p))[:,None]).T@X))); return np.round(r.x,3),np.round(se,3)
for nm,q in (("2016-2026",m),("2018-2022",m[m.test_year.between(2018,2022)]),("2023-2026",m[m.test_year>=2023]),("2025-2026",m[m.test_year>=2025]),("day=true match day",m[(m.day-m.Date).dt.days.eq(0)]),("day later than true",m[(m.day-m.Date).dt.days.gt(0)]),("day earlier than true",m[(m.day-m.Date).dt.days.lt(0)])):
    q=q.dropna(subset=["B0","C5"]); y=q.a_won.to_numpy(float); i=np.arange(len(q))
    r=H.paired(q.C5.to_numpy(),q.mk_a.to_numpy(),y,i,reps=500)
    out={k:round(float(H.logloss(q[k].to_numpy(),y).mean()),4) for k in ("B0","C5","mk_a")}
    if nm=="2025-2026": out["C5_exact"]=round(float(H.logloss(q.C5_exact.to_numpy(),y).mean()),4)
    print(nm,len(q),out,"C5-market",round(r["diff"],4),(round(r["lo"],4),round(r["hi"],4)),"| logit reg [1,market,C5]",*reg([lg(q.mk_a),lg(q.C5)],y),"[1,market,B0]",*reg([lg(q.mk_a),lg(q.B0)],y))
