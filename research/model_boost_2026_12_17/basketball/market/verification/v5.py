# per-provider openers: recompute lp at each provider's own opener and apply the frozen rule at that provider's price
import json,numpy as np,pandas as pd
P="/root/sports_private_data/model_boost_2026_12_17/basketball/market/"
z=np.load(P+"banks.npz")
fz=json.load(open("/home/user/Sports-Research/research/model_boost_2026_12_17/basketball/market/results/market_frozen.json"))
beta=np.array(fz["rules"]["NBA|T|move"]["coef_final"])
def pbank(mu,sd,k,zs):
    cdf=lambda x: np.searchsorted(zs,x,side="right")/len(zs)
    integer=np.floor(k)==k
    hi_int=1-cdf((k+0.5-mu)/sd); push=cdf((k+0.5-mu)/sd)-cdf((k-0.5-mu)/sd); hi_half=1-cdf((k-mu)/sd)
    p=np.where(integer,hi_int,hi_half); pu=np.where(integer,push,0.)
    return p/np.maximum(1-pu,1e-9)
def lg(p): p=np.clip(p,1e-4,1-1e-4); return np.log(p/(1-p))
a=pd.read_parquet("allsrc.parquet")
F=pd.read_parquet("F.parquet")
core=a[a.source=="CORE"].drop_duplicates("game_id").set_index("game_id")
# sanity: recompute pt_open for CORE rows
c=core[core.total_open.notna()]
pp=np.array([pbank(r.gbm_t,r.sd_t,r.total_open,z[f"{r.year}|nba|1"]) for r in c.itertuples()])
print("pt_open reproduce max abs diff", np.nanmax(np.abs(pp-c.pt_open.values)))
it=pd.read_parquet("core_items_dated.parquet")
it=it[it.to_open.notna()&(it.to_open>100)&it.to_close.notna()]
dec=lambda am: np.where(am>0,1+am/100,1+100/np.abs(am))
it["do"]=dec(it.do_open); it["du"]=dec(it.du_open)
it["game_id"]="espn:"+it.event
it=it.merge(core[["gbm_t","sd_t","year","x_comp_mu","tot_pts"]].reset_index(),on="game_id")
it["pt"]=[pbank(r.gbm_t,r.sd_t,r.to_open,z[f"{r.year}|nba|1"]) for r in it.itertuples()]
f=F.set_index("game_id")
for c_ in ["early","b2b_h","b2b_a","rest_d","av"]:
    it[c_]=f[c_].reindex(it.game_id).values
it["lp"]=lg(it.pt); it["absL"]=(it.to_open-it.x_comp_mu)/10
X=np.column_stack([np.ones(len(it)),it.lp,it.absL,np.zeros(len(it)),it.early,it.b2b_h,it.b2b_a,it.rest_d,it.av])
it["pred"]=X@beta; it["side"]=(it.pred>0).astype(int); it["tk"]=it.pred.abs()>=1.5
res=it.tot_pts-it.to_open
it["win"]=np.where(res==0,np.nan,np.where(it.side==1,res>0,res<0).astype(float))
okp=np.isfinite(it.do)&np.isfinite(it.du)&it.do.between(1.6,2.4)&it.du.between(1.6,2.4)
it["dec"]=np.where(okp,np.where(it.side==1,it.do,it.du),1+100/110)
it["realp"]=okp
it["ret"]=np.where(np.isnan(it.win),0,np.where(it.win==1,it.dec-1,-1.))
it["mv"]=it.to_close-it.to_open
it["tow"]=np.where(it.side==1,it.mv,-it.mv)
it.to_parquet("prov_bets.parquet")
B=it[it.tk&it.game_id.isin(F[F.period=="test"].game_id)]
def sm(x): return pd.Series({"games":x.game_id.nunique(),"bets":len(x),"hit":x.win.mean(),"ret":x.ret.mean(),"realp":x.realp.mean(),"mean|mv|":x.mv.abs().mean(),"tow>0":(x.tow>0).mean()})
print(B.groupby(["provider","season"]).apply(sm).round(3).to_string())
# all games per provider/season: mean |open-close|
A=it[it.game_id.isin(F[F.period=="test"].game_id)]
print(A.groupby(["provider","season"]).apply(lambda x: pd.Series({"n":len(x),"mean|mv|":x.mv.abs().mean(),"p>6":(x.mv.abs()>6).mean()})).round(3).to_string())
