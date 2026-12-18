import numpy as np,pandas as pd
rng=np.random.default_rng(7)
F=pd.read_parquet("F.parquet"); F["absmv"]=(F.Lc-F.L).abs()
F["d"]=pd.to_datetime(F.date)
start=F.groupby("season").d.transform("min"); F["wk"]=(F.d-start).dt.days
def boot(x,B=100000):
    r=x.ret.to_numpy(); n=len(r)
    if n<5: return (np.nan,np.nan)
    idx=rng.integers(0,n,(B//1000,1000,n)) if False else None
    m=np.empty(B)
    for i in range(0,B,2000):
        ii=rng.integers(0,n,(min(2000,B-i),n)); m[i:i+len(ii)]=r[ii].mean(1)
    return np.quantile(m,[.025,.975])
def sm(x,name):
    lo,hi=boot(x)
    print(f"{name:45s} bets {len(x):4d} hit {x.win.mean():.3f} ret {x.ret.mean():+.3f} [{lo:+.3f},{hi:+.3f}] ret@-110 {x.ret110.mean():+.3f}")
T=F[F.period=="test"]; B=T[T.tk]
sm(B,"all")
for s,x in B.groupby("season"): sm(x,f"season {s}")
sm(B[B.side==1],"overs"); sm(B[B.side==0],"unders")
sm(B[B.absmv<=4],"|open-close|<=4 (ex post)")
sm(B[B.absmv<=2],"|open-close|<=2 (ex post)")
sm(B[B.wk>=14],"exclude first 14 days of season")
sm(B[(B.wk>=14)&(B.absmv<=4)],"excl first 14d and |mv|<=4")
sm(B[B.source=="ESPN"],"ESPN pickcenter DK")
sm(B[(B.season!=2024)],"exclude 2024-25 (ESPN BET-only opener)")
sm(B[B.okprice],"opening price present")
for s,x in B[B.absmv<=4].groupby("season"): sm(x,f"  |mv|<=4 season {s}")
# Months
B2=B.assign(m=B.d.dt.month)
for s,x in B2.groupby(["season","m"]): 
    if len(x)>=10: print(s, len(x), round(x.win.mean(),3), round(x.ret.mean(),3), round(x.absmv.mean(),2))
