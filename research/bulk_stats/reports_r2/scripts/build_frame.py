import pandas as pd, sys
B='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/'
O=B+'reports_r2/data/sample_frame.csv'
lo,hi='2026-11-21','2026-12-05'
rows=[]
def add(gid,tbl,sport,comp,date,h,a,hs=None,as_=None):
    rows.append(dict(game_id=gid,source_table=tbl,sport=sport,competition=comp,game_date=str(date)[:10],home=h,away=a,home_score=hs,away_score=as_))
def tc(s): return ' '.join(w.capitalize() if w not in('76ERS',) else '76ers' for w in s.split())
for sp,sport in [('nba','basketball'),('nhl','ice hockey')]:
    d=pd.read_csv(B+f'fox_r2/data/{sp}/games.csv'); d=d[(d.date>=lo)&(d.date<=hi)&(d.is_final==True)]
    for r in d.itertuples(): add(r.game_id,f'fox_r2/data/{sp}/games.csv',sport,sp.upper(),r.date,tc(r.home_team),tc(r.away_team),r.home_score,r.away_score)
NFL={'ARI':'Arizona Cardinals','ATL':'Atlanta Falcons','BAL':'Baltimore Ravens','BUF':'Buffalo Bills','CAR':'Carolina Panthers','CHI':'Chicago Bears','CIN':'Cincinnati Bengals','CLE':'Cleveland Browns','DAL':'Dallas Cowboys','DEN':'Denver Broncos','DET':'Detroit Lions','GB':'Green Bay Packers','HOU':'Houston Texans','IND':'Indianapolis Colts','JAX':'Jacksonville Jaguars','KC':'Kansas City Chiefs','LA':'Los Angeles Rams','LAC':'Los Angeles Chargers','LV':'Las Vegas Raiders','MIA':'Miami Dolphins','MIN':'Minnesota Vikings','NE':'New England Patriots','NO':'New Orleans Saints','NYG':'New York Giants','NYJ':'New York Jets','PHI':'Philadelphia Eagles','PIT':'Pittsburgh Steelers','SEA':'Seattle Seahawks','SF':'San Francisco 49ers','TB':'Tampa Bay Buccaneers','TEN':'Tennessee Titans','WAS':'Washington Commanders'}
d=pd.read_csv(B+'american_football/data/games.csv'); d=d[(d.gameday>=lo)&(d.gameday<=hi)&d.home_score.notna()]
for r in d.itertuples(): add(r.game_id,'american_football/data/games.csv','american football','NFL',r.gameday,NFL.get(r.home_team,r.home_team),NFL.get(r.away_team,r.away_team),r.home_score,r.away_score)
w=pd.read_csv(B+'soccer_r2/data/wiki_results.csv'); w=w[(w.date_of_openfootball_fixture>=lo)&(w.date_of_openfootball_fixture<=hi)&w.home_ft.notna()]
cn={'ENG-PL':'Premier League','GER-BL':'Bundesliga','ESP-LL':'La Liga','ITA-SA':'Serie A'}
for r in w[w.competition_code.isin(cn)].itertuples(): add(r.openfootball_game_id,'soccer_r2/data/wiki_results.csv','soccer',cn[r.competition_code],r.date_of_openfootball_fixture,r.home_team_openfootball,r.away_team_openfootball,r.home_ft,r.away_ft)
c=pd.read_csv(B+'soccer_r2/data/wiki_cl_matches.csv'); c=c[(c.date>=lo)&(c.date<=hi)&c.home_score.notna()]
for r in c.itertuples(): add(f'UEFA-CL-{r.season}-{r.date}-{r.home_team}-vs-{r.away_team}','soccer_r2/data/wiki_cl_matches.csv (no id column; composite)','soccer','Champions League',r.date,r.home_team,r.away_team,r.home_score,r.away_score)
r_=pd.read_csv(B+'rugby_union/data/games.csv'); r_=r_[(r_.kickoff_utc>=lo)&(r_.kickoff_utc<'2026-12-06')]
for r in r_.itertuples(): add(r.game_id,'rugby_union/data/games.csv','rugby union',r.competition,r.kickoff_utc,r.home_team,r.away_team,r.home_score,r.away_score)
r_=pd.read_csv(B+'rugby_league/data/games.csv'); r_=r_[(r_.date>=lo)&(r_.date<=hi)]
for r in r_.itertuples(): add(r.match_id,'rugby_league/data/games.csv','rugby league',r.competition,r.date,r.home_team,r.away_team,r.home_score,r.away_score)
c=pd.read_csv(B+'cricket/data/matches.csv'); c=c[(c.start_date>=lo)&(c.start_date<=hi)]
for r in c.itertuples(): add(r.match_id,'cricket/data/matches.csv','cricket',f'{r.competition} ({r.match_type}, {r.gender})',r.start_date,r.team1,r.team2,None,None)
t=pd.read_csv(B+'tennis/data/matches.csv'); t=t[(t.date>=lo)&(t.date<=hi)]
for r in t.itertuples(): add(r.match_id,'tennis/data/matches.csv','tennis',f'{r.tour} {r.tournament} ({r.round})',r.date,r.winner_name,r.loser_name,None,None)
F=pd.DataFrame(rows); F.to_csv(B+'reports_r2/data/frame_all.csv',index=False)
print(F.groupby(['sport','competition']).size().to_string())
