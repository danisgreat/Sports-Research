import numpy as np,pandas as pd
d=pd.read_parquet("core_items.parquet")
a=pd.read_parquet("allsrc.parquet")
m=a[a.source=="CORE"][["game_id","date","season"]].drop_duplicates("game_id")
m["event"]=m.game_id.str.replace("espn:","")
d=d.merge(m,on="event",how="inner")
d=d[~d.provider.str.lower().str.contains("live")&(d.provider!="accuscore")]
d["has_open_to"]=d.to_open.notna()
print(d.pivot_table(index="provider",columns="season",values="has_open_to",aggfunc="sum").fillna(0).astype(int).to_string())
print(d.pivot_table(index="provider",columns="season",values="event",aggfunc="count").fillna(0).astype(int).to_string())
# how many books with opener per game, per season
nb=d[d.has_open_to&(d.to_open>100)].groupby(["season","event"]).size()
print(nb.groupby("season").describe())
d.to_parquet("core_items_dated.parquet")
