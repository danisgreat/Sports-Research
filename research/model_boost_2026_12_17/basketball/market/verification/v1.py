import json, numpy as np, pandas as pd
P="/root/sports_private_data/model_boost_2026_12_17/basketball/market/"
fz=json.load(open("/home/user/Sports-Research/research/model_boost_2026_12_17/basketball/market/results/market_frozen.json"))
beta=np.array(fz["rules"]["NBA|T|move"]["coef_final"]); k=fz["rules"]["NBA|T|move"]["k"]
g=pd.read_parquet(P+"mk_games.parquet")
g=g[(g.competition=="Basketball/NBA")&g.period.isin(["dev","test"])].copy()
v=pd.read_parquet(P+"edge_variants_snapshot.parquet")
v["av_t"]=v.mu_t_lag-v.mu_t_base
g=g.merge(v[["game_id","av_t"]],on="game_id",how="left"); g["av_t"]=g.av_t.fillna(0)
prec={"dev":{"SBR":0,"KYLE":1},"test":{"ESPN":0,"CORE":1,"SBR":2,"KYLE":3}}
g["prec"]=[prec[p].get(s,9) for p,s in zip(g.period,g.source)]
allsrc=g.copy()
g=g.sort_values(["game_id","prec"]).drop_duplicates("game_id")
def lg(p): p=np.clip(p,1e-4,1-1e-4); return np.log(p/(1-p))
def feats(g):
    f=pd.DataFrame({"game_id":g.game_id.values,"date":g.date.values,"season":g.season.values,"period":g.period.values,"source":g.source.values,
       "L":g.total_open.astype(float).values,"Lc":g.total.astype(float).values,"tot":g.tot_pts.values})
    f["lp"]=lg(g.pt_open.values.astype(float))
    f["absL"]=(f.L-g.x_comp_mu.values)/10
    nmin=np.minimum(g.x_n_h.fillna(0),g.x_n_a.fillna(0)).values
    f["early"]=(nmin<8).astype(float); f["nmin"]=nmin
    f["b2b_h"]=g.x_b2b_h.fillna(0).values; f["b2b_a"]=g.x_b2b_a.fillna(0).values
    f["rest_d"]=(g.x_rest_h.clip(0,4).fillna(2)-g.x_rest_a.clip(0,4).fillna(2)).values
    f["av"]=g.av_t.values/5
    do,du=g.dec_over_open.values.astype(float),g.dec_under_open.values.astype(float)
    ok=(do>=1.6)&(do<=2.4)&(du>=1.6)&(du<=2.4)
    f["do"]=np.where(ok,do,1+100/110); f["du"]=np.where(ok,du,1+100/110); f["okprice"]=ok
    f["tpa"]=g.total_price_assumed.values
    f=f[np.isfinite(f.L)&np.isfinite(f.lp)].reset_index(drop=True)
    X=np.column_stack([np.ones(len(f)),f.lp,f.absL,np.zeros(len(f)),f.early,f.b2b_h,f.b2b_a,f.rest_d,f.av])
    f["pred"]=X@beta
    f["mv"]=f.Lc-f.L
    f["side"]=np.where(f.pred>0,1,0)  # 1=over
    f["tk"]=f.pred.abs()>=k
    res=f.tot-f.L
    f["win"]=np.where(res==0,np.nan,np.where(f.side==1,res>0,res<0).astype(float))
    f["dec"]=np.where(f.side==1,f.do,f.du)
    f["ret"]=np.where(np.isnan(f.win),0,np.where(f.win==1,f.dec-1,-1.0))
    f["ret110"]=np.where(np.isnan(f.win),0,np.where(f.win==1,100/110,-1.0))
    f["tow"]=np.where(f.side==1,f.mv,-f.mv)
    return f
F=feats(g)
F.to_parquet("/tmp/claude-0/s/040641852826/scratchpad/verify_nba_opener/F.parquet")
allsrc.to_parquet("/tmp/claude-0/s/040641852826/scratchpad/verify_nba_opener/allsrc.parquet")
T=F[(F.period=="test")]
B=T[T.tk]
print("test rows w/ opener",len(T),"bets",len(B),"wins",np.nansum(B.win),"pushes",B.win.isna().sum(),"hit",np.nanmean(B.win),"ret",B.ret.mean(),"ret110",B.ret110.mean())
print("dup game ids", B.game_id.duplicated().sum())
print(B.source.value_counts())
print("over share", B.side.mean(), "tow>0", (B.tow>0).mean(), "mean tow", B.tow.mean())
