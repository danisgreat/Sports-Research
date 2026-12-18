import numpy as np,pandas as pd
F=pd.read_parquet("F.parquet")
F["absmv"]=(F.Lc-F.L).abs()
def s(x): return pd.Series({"n":len(x),"bets":int(x.tk.sum()),"mean|mv|":x.absmv.mean(),"med|mv|":x.absmv.median(),"p|mv|>=4":(x.absmv>=4).mean(),"p|mv|>6":(x.absmv>6).mean(),"sd_mv":(x.Lc-x.L).std(),"mean_mv":(x.Lc-x.L).mean()})
print("ALL games by period/season/source"); print(F.groupby(["period","season","source"]).apply(s).round(3).to_string())
B=F[F.tk]
print("BETS by period/season"); print(B.groupby(["period","season"]).apply(s).round(3).to_string())
T=F[F.period=="test"]
print("test all vs bets |mv| quantiles"); print(T.absmv.quantile([.5,.75,.9,.95,.99]).values, T[T.tk].absmv.quantile([.5,.75,.9,.95,.99]).values)
big=T[T.tk&(T.absmv>6)]
print("bets with |mv|>6:",len(big),"hit",big.win.mean(),"ret",big.ret.mean(), "tow>0",(big.tow>0).mean())
print(big[["game_id","date","source","L","Lc","tot","side","pred","win","ret"]].to_string())
