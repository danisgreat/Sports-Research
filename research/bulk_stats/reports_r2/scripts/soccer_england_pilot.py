import pandas as pd
g=pd.read_csv('data/games_soccer_england.csv',dtype=str).fillna('')
l=pd.read_csv('data/match_report_links.csv',dtype=str).fillna('')
p=l[l.game_id.isin(g.game_id)].copy()
print(len(p),p.game_id.nunique())
gm=g.set_index('game_id')
p['game_date']=p.game_id.map(gm.game_date)
p['found_via']='pilot:'+p.found_via
p['quality_flag']=''
for i,r in p.iterrows():
    n=gm.date_note[r.game_id]
    if n: p.loc[i,'quality_flag']='date_diff: '+n
    if r.headline.strip().lower()=='report': p.loc[i,'quality_flag']=(p.loc[i,'quality_flag']+'; ' if p.loc[i,'quality_flag'] else '')+'headline_only_Report (pilot FAIL, cannot be tied to match)'
cols='game_id,source_table,sport,competition,game_date,home,away,report_rank,outlet,author,headline,published_date,url,found_via,paywall,quality_flag,checked_at'.split(',')
p[cols].to_csv('data/links_soccer_england.csv',index=False)
open('data/done_games_soccer_england.txt','w').write('\n'.join(sorted(p.game_id.unique()))+'\n')
print(p[['game_id','report_rank','outlet','headline','quality_flag']].to_string())
