import numpy as np,pandas as pd,json
rng=np.random.default_rng(2026)
F=pd.read_parquet("F.parquet")
F["year"]=F.date.str[:4].astype(int); F["absmv"]=(F.Lc-F.L).abs()
T=F[F.period=="test"].reset_index(drop=True)
res=(T.tot-T.L).to_numpy()
def rets(side,take,dec_o,dec_u):
    win=np.where(res==0,np.nan,np.where(side==1,res>0,res<0).astype(float))
    dec=np.where(side==1,dec_o,dec_u)
    r=np.where(np.isnan(win),0,np.where(win==1,dec-1,-1.))
    return r[take].mean()
obs=rets(T.side.values,T.tk.values,T["do"].values,T.du.values)
print("observed",obs)
# null 1: keep bet set, randomize direction within season (flip with prob .5)
N=20000; o1=np.empty(N); o2=np.empty(N)
seas=T.season.values; pred=T.pred.values
groups=[np.where(seas==s)[0] for s in np.unique(seas)]
for i in range(N):
    sd=rng.integers(0,2,len(T))
    o1[i]=rets(sd,T.tk.values,T["do"].values,T.du.values)
    p2=pred.copy()
    for gi in groups: p2[gi]=pred[rng.permutation(gi)]
    o2[i]=rets((p2>0).astype(int),np.abs(p2)>=1.5,T["do"].values,T.du.values)
for nm,o in (("random side, same bets",o1),("pred permuted within season",o2)):
    print(nm,"mean",o.mean().round(4),"95%",np.quantile(o,[.025,.975]).round(4),"p(>=obs)",(o>=obs).mean())
# also: 'bet toward the model's lp sign' baseline vs "always over" in test
print("always over on bet set", rets(np.ones(len(T),int),T.tk.values,T["do"].values,T.du.values))
print("always over all test games", rets(np.ones(len(T),int),np.ones(len(T),bool),T["do"].values,T.du.values), "always under", rets(np.zeros(len(T),int),np.ones(len(T),bool),T["do"].values,T.du.values))

# DEV placebo: inner walk-forward ridge (lam 50) by calendar year, k=1.5, -110
D=F[(F.period=="dev")&F.Lc.notna()].reset_index(drop=True)
X=np.column_stack([np.ones(len(D)),D.lp,D.absL,np.zeros(len(D)),D.early,D.b2b_h,D.b2b_a,D.rest_d,D.av])
mv=(D.Lc-D.L).to_numpy(); pr=np.full(len(D),np.nan)
for y in range(2016,2023):
    tr=(D.year<y).to_numpy()&np.isfinite(mv)
    A=X[tr]; b=np.linalg.solve(A.T@A+50*np.eye(9),A.T@mv[tr]); te=(D.year==y).to_numpy(); pr[te]=X[te]@b
D["pr"]=pr
fz=json.load(open("/home/user/Sports-Research/research/model_boost_2026_12_17/basketball/market/results/market_frozen.json"))
D["pr_final"]=X@np.array(fz["rules"]["NBA|T|move"]["coef_final"])
r=(D.tot-D.L).to_numpy()
for col,lab in (("pr","inner walk-forward"),("pr_final","final coefs (in-sample)")):
    d=D[np.isfinite(D[col])].copy(); rr=(d.tot-d.L).to_numpy()
    side=(d[col]>0).astype(int).to_numpy(); tk=(d[col].abs()>=1.5).to_numpy()
    win=np.where(rr==0,np.nan,np.where(side==1,rr>0,rr<0).astype(float))
    d["win"]=win; d["ret"]=np.where(np.isnan(win),0,np.where(win==1,100/110,-1.)); d["tk"]=tk; d["side"]=side
    b=d[d.tk]
    print(f"DEV {lab}: bets {len(b)} hit {b.win.mean():.3f} ret {b.ret.mean():+.3f}")
    print(b.groupby("season").agg(bets=("ret","size"),hit=("win","mean"),ret=("ret","mean"),over=("side","mean"),absmv=("absmv","mean")).round(3).to_string())
    print(" dev |mv|<=4:", round(b[b.absmv<=4].ret.mean(),3), len(b[b.absmv<=4]))
