import pandas as pd
B='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/'
m=pd.read_csv(B+'tennis/data/matches.csv',low_memory=False)
m=m[m.season==2026].copy()
tier_ord={'Grand Slam':0,'Tour Finals':1,'Masters 1000 (inferred)':2,'WTA 1000 (inferred)':2,'500 (inferred)':3,'WTA 500 (inferred)':3,'250 (inferred)':4,'WTA 250 (inferred)':4}
m['tier_rank']=m.tier.map(tier_ord)
rr={'F':0,'SF':1,'QF':2,'R16':3,'R32':4,'3R':4,'R64':5,'2R':5,'R128':6,'1R':6}
m['round_rank']=m['round'].map(rr).fillna(7)
m['competition']=m.tour+' '+m.tier.str.replace(' (inferred)','',regex=False)+' - '+m.tournament
m['tier_level']=m.tour+' '+m.tier.str.replace(' (inferred)','',regex=False)
m['home']=m.winner_name; m['away']=m.loser_name
m=m.sort_values(['tier_rank','tour','tier','round_rank','date','tournament'])
out=pd.DataFrame({'game_id':m.match_id,'source_table':'tennis/data/matches.csv','sport':'tennis','competition':m.competition,'game_date':m.date,'home':m.home,'away':m.away,'round':m['round'],'tier_level':m.tier_level,'table_status':m.status,'surface':m.surface,'score':m.score,'status':'not_attempted'})
out.to_csv(B+'reports_r2/data/games_tennis.csv',index=False)
print(out.groupby('tier_level').size()); print(out['round'].value_counts())
