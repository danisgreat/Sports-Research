"""End-to-end: main's predict.py and predict_free.py called the served way on matches of 2-15 Dec 2026 (code check, not evidence:
both parameter sets were fitted through mid-December)."""
import sys, json
from pathlib import Path as _P
F=str(_P(__file__).resolve().parents[1]); W=str(_P(__file__).resolve().parents[5]); sys.path[:0]=[W,W+"/harness"]
import numpy as np, pandas as pd, ml.boost as boost, score as H
from pathlib import Path
t=pd.read_parquet(Path.home()/"sports_private_data/model_boost_2026_12_17/tennis/free/table.parquet")
t=t[t.complete&(t.day>="2026-12-02")&(t.day<="2026-12-15")]; t=t.sample(min(len(t),900),random_state=1).sort_values("day")
pre={"ITF":"ITF ","CH":"Challenger ","CHQ":"Challenger qualifying ","W125":"WTA 125 ","W125Q":"WTA 125 qualifying "}
cs=[dict(family="WINNER",side="HOME",line="")]+[dict(family="HANDICAP",side="HOME",line=x) for x in np.arange(-9.5,10)]+[dict(family="TOTAL",side="OVER",line=x) for x in np.arange(16.5,30)]
res={}
for nm,folder,mod in (("main",F+"/..","predict"),("free",F,"predict_free")):
    with boost._folder(Path(folder).resolve()):
        fn=__import__(mod).predict; P=[]
        for r in t.itertuples():
            tn=("" if r.level in pre else ("ATP " if r.tour=="M" else "WTA "))+pre.get(r.level,"")+str(r.tourney_name)+(" men" if r.tour=="M" else " women")
            g=dict(sport="Tennis",competition=tn,home=r.pa,away=r.pb,surface=r.surface or None,scheduled_start=str(r.day)[:10])
            P.append([x["p"] if x["p"] is not None else np.nan for x in fn(g,cs)])
        res[nm]=np.array(P,float)
m,tot=(t.ga-t.gb).to_numpy(),(t.ga+t.gb).to_numpy(); Y=np.column_stack([t.a_won]+[m+c["line"]>0 for c in cs[1:21]]+[tot>c["line"] for c in cs[21:]]).astype(float)
print("matches",len(t),"refused",{k:int(np.isnan(v[:,0]).sum()) for k,v in res.items()})
for fam,sl in (("WINNER",slice(0,1)),("HANDICAP",slice(1,21)),("TOTAL",slice(21,None))):
    a,b,y=res["main"][:,sl],res["free"][:,sl],Y[:,sl]; k=np.isfinite(a)&np.isfinite(b)&((a>.2)&(a<.8)|(fam=="WINNER")); i,_=np.nonzero(k)
    r=H.paired(b[k],a[k],y[k],i,reps=1000); print(fam,{q:round(v,4) for q,v in r.items()})
O=Path.home()/"sports_private_data/model_boost_2026_12_17/tennis/free"
d=pd.DataFrame({"row_id":t.row_id.to_numpy(),"tour":t.tour.to_numpy(),"level":t.level.to_numpy(),"y":Y[:,0],"main":res["main"][:,0],"free":res["free"][:,0]})
for k in ("B0","C5_exact"):
    z=np.load(O/f"pred_{k}.npz"); d[k]=d.row_id.map(pd.Series(z["w"].astype(float),index=z["row_id"]))
d=d.dropna(); L=lambda p:float(H.logloss(d[p].to_numpy(),d.y.to_numpy()).mean())
print(len(d),{k:round(L(k),4) for k in ("main","B0","free","C5_exact")},"corr main-B0",round(np.corrcoef(d.main,d.B0)[0,1],3),"free-C5_exact",round(np.corrcoef(d.free,d.C5_exact)[0,1],3))
nf={}
for nm,folder,mod in (("main",F+"/..","predict"),("free",F,"predict_free")):
    with boost._folder(Path(folder).resolve()):
        fn=__import__(mod).predict
        nf[nm]=np.array(["not in the ratings" in fn(dict(sport="Tennis",competition=("ATP" if r.tour=="M" else "WTA"),home=r.pa,away=r.pb,surface=r.surface or None,scheduled_start=str(r.day)[:10]),cs[:1])[0]["basis"] for r in t.itertuples()])
print({k:int(v.sum()) for k,v in nf.items()}); k=~nf["main"][t.row_id.isin(d.row_id).to_numpy()]; q=d[k]; print("both players rated in main:",len(q),{c:round(float(H.logloss(q[c].to_numpy(),q.y.to_numpy()).mean()),4) for c in ("main","B0","C5_exact")})
out=[dict(sample=s,matches=len(x),**{c:round(float(H.logloss(x[k].to_numpy(),x.y.to_numpy()).mean()),4) for c,k in (("main_as_served","main"),("main_walk_forward","B0"),("free_walk_forward","C5_exact"))}) for s,x in (("all",d),("both players in main's saved state",q),("a player missing from main's saved state",d[~k]))]
r=H.paired(d.C5_exact.to_numpy(),d.main.to_numpy(),d.y.to_numpy(),np.arange(len(d)),reps=2000); print(r)
pd.DataFrame(out).to_csv(F+"/results/served_replay_2_15_dec.csv",index=False); print(pd.DataFrame(out))
