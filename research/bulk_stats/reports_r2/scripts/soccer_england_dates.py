# applies outlet-date overrides: data/date_overrides_soccer_england.csv (n,outlet_date) -> games file game_date + date_note
import pandas as pd
g=pd.read_csv('data/games_soccer_england.csv',dtype=str).fillna('')
o=pd.read_csv('data/date_overrides_soccer_england.csv',dtype=str)
for _,r in o.iterrows():
    i=int(r.n)
    if g.loc[i,'date_note']=='' or 'newly found' in g.loc[i,'date_note']:
        g.loc[i,'date_note']=f"table date {g.loc[i,'table_date']}; outlets (Sky/ESPN) date the match {r.outlet_date} (found this run)"
        g.loc[i,'game_date']=r.outlet_date
g.to_csv('data/games_soccer_england.csv',index=False)
