import numpy as np,pandas as pd
rng=np.random.default_rng(11)
it=pd.read_parquet("prov_bets.parquet"); F=pd.read_parquet("F.parquet")
test_ids=set(F[F.period=="test"].game_id)
def bt(r,B=100000):
    n=len(r); m=np.empty(B)
    for i in range(0,B,2000):
        ii=rng.integers(0,n,(min(2000,B-i),n)); m[i:i+len(ii)]=r[ii].mean(1)
    return np.quantile(m,[.025,.975])
def sm(x,name):
    lo,hi=bt(x.ret.to_numpy())
    print(f"{name:50s} bets {len(x):4d} hit {x.win.mean():.3f} ret {x.ret.mean():+.3f} [{lo:+.3f},{hi:+.3f}] realp {x.realp.mean():.2f} |mv| {x.mv.abs().mean():.2f}")
DK=it[(it.provider=="DraftKings")&it.tk&it.game_id.isin(test_ids)]
sm(DK,"DraftKings core opener, all seasons")
sm(DK[DK.realp],"DraftKings core opener, real price")
sm(DK[DK.mv.abs()<=4],"DraftKings, |mv|<=4")
for s,x in DK.groupby("season"): sm(x,f" DK season {s}")
# pickcenter DK vs core DK opener agreement
a=pd.read_parquet("allsrc.parquet")
e=a[a.source=="ESPN"][["game_id","total_open","total","dec_over_open","dec_under_open"]]
d=it[it.provider=="DraftKings"][["game_id","to_open","to_close","do","du"]].merge(e,on="game_id")
print("DK core vs pickcenter overlap",len(d),"open equal",(d.to_open==d.total_open).mean(),"close equal",(d.to_close==d.total).mean(), "price equal", (np.isclose(d["do"],d.dec_over_open,atol=0.01)).mean())
# rule at the CLOSE: same frozen move model, line = consensus close
import json
P="/root/sports_private_data/model_boost_2026_12_17/basketball/market/"
g=a.copy()
prec={"dev":{"SBR":0,"KYLE":1},"test":{"ESPN":0,"CORE":1,"SBR":2,"KYLE":3}}
g=g.sort_values(["game_id","prec"]).drop_duplicates("game_id")
g=g[(g.period=="test")&g.total.notna()&g.pt_close.notna()]
fz=json.load(open("/home/user/Sports-Research/research/model_boost_2026_12_17/basketball/market/results/market_frozen.json"))
beta=np.array(fz["rules"]["NBA|T|move"]["coef_final"])
lg=lambda p: np.log(np.clip(p,1e-4,1-1e-4)/(1-np.clip(p,1e-4,1-1e-4)))
f=F.set_index("game_id")
X=np.column_stack([np.ones(len(g)),lg(g.pt_close.values),(g.total.values-g.x_comp_mu.values)/10,np.zeros(len(g)),
   (np.minimum(g.x_n_h.fillna(0),g.x_n_a.fillna(0))<8).astype(float),g.x_b2b_h.fillna(0),g.x_b2b_a.fillna(0),
   (g.x_rest_h.clip(0,4).fillna(2)-g.x_rest_a.clip(0,4).fillna(2)),f.av.reindex(g.game_id).fillna(0).values])
pr=X@beta; side=(pr>0); tk=np.abs(pr)>=1.5
res=g.tot_pts.values-g.total.values
win=np.where(res==0,np.nan,np.where(side,res>0,res<0).astype(float))
do,du=g.dec_over.values.astype(float),g.dec_under.values.astype(float)
okp=(do>=1.6)&(do<=2.4)&(du>=1.6)&(du<=2.4)
dec=np.where(okp,np.where(side,do,du),1+100/110)
ret=np.where(np.isnan(win),0,np.where(win==1,dec-1,-1))
C=pd.DataFrame({"win":win,"ret":ret,"season":g.season.values,"realp":okp,"mv":0.0})[tk]
sm(C,"SAME RULE AT CONSENSUS CLOSE (test)")
for s,x in C.groupby("season"): sm(x,f" close season {s}")
