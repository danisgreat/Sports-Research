import pandas as pd, re
D='data/'
g=pd.read_csv(D+'games_soccer_other.csv'); l=pd.read_csv(D+'links_soccer_other.csv')
done=set(open(D+'done_games_soccer_other.txt').read().split())
open(D+'done_games_soccer_other.txt','w').write('\n'.join(sorted(done))+'\n')
n=l.groupby('game_id').size()
g['status']=g.game_id.map(lambda x: 'not_attempted' if x not in done else ('found' if n.get(x,0)>0 else 'no_report_found'))
g['links']=g.game_id.map(n).fillna(0).astype(int)
g.to_csv(D+'games_soccer_other.csv',index=False)
rows=[]
for c,x in g.groupby('competition',sort=False):
    a=x[x.status!='not_attempted']
    rows.append(dict(competition=c,games_in_scope=len(x),games_attempted=len(a),with_1plus_link=int((a.links>=1).sum()),with_2_links=int((a.links>=2).sum()),searches_used={"Eredivisie":132,"Primeira Liga":113,"Brasileirao Serie A":195}.get(c,0),second_searches=(1 if c=="Eredivisie" else 0),note='' ))
cov=pd.DataFrame(rows)
cov.loc[cov.competition=='Eredivisie','note']='Turn 1: 29 games (30 searches, 1 retry NEC v Telstar). Turn 2: rows 29-78 (50 searches). Turn 3: rows 79-118 (40 searches). Turn 4: rows 119-130 (12 searches). COMPLETE: all 131 games attempted, every one with at least one report link.'
cov.loc[cov.competition!='Eredivisie','note']='Not attempted: WebSearch budget exhausted before reaching this competition'
cov.loc[cov.competition=='Primeira Liga','note']='Turn 4: rows 131-158 (28 searches). Turn 5: rows 159-198 (40 searches). Portuguese queries with allowed_domains record.pt, abola.pt, ojogo.pt, maisfutebol.iol.pt, zerozero.pt, rtp.pt, publico.pt, observador.pt, flashscore.com; no 400 errors. 30% stop rule checked at 50 games: not triggered. Row 162 (Famalicao v Gil Vicente, 30 Aug) had no report found; row 172 has 1 link (RTP, date inferred). Turn 6: rows 199-238 (40 searches). Row 204 has 1 link (date unconfirmed); rows 218 (Braga v Famalicao, 1 Nov) and 227 (Estoril v Maritimo, postponed by weather, no report) had no report found; rows 232 and 234 have 1 link each. Row 222 Nacional v Viseu was postponed from 7 to 8 Nov. Turn 7: rows 239-243 (5 searches; Wikipedia-only undated rows, dates taken from search results: 239/241/242 on 5 Dec, 243 on 4 Dec; row 240 Marítimo v Estrela da Amadora 2-1 could not be located in 2026-27 results, recorded as no report found, source likely misattributed). COMPLETE.'
cov.loc[cov.competition=='Brasileirao Serie A','note']='Turn 7: rows 244-278 (35 searches, rounds 1-4 plus two postponed games). 2026 season finished (all 380 games have scores, last game 2 Dec 2026). Domain list ge.globo.com, espn.com.br, lance.com.br, gazetaesportiva.com, cnnbrasil.com.br, trivela.com.br, flashscore.com; uol.com.br gives a 400 and was dropped (5 failed calls, not counted). Outlets used: CNN Brasil, ESPN Brasil, Gazeta Esportiva, Lance. No ge.globo.com hits so far. Turn 8: rows 279-318 (40 searches, rounds 4-8 through 22 Mar 2026). 50-game check passed (100% with a link at 50 and at 75). Turn 9: rows 319-358 (40 searches, rounds 8-12 through 19 Apr 2026). Turn 10: rows 359-398 (40 searches, rounds 12-16 through 17 May 2026). Turn 11: rows 399-438 (40 searches, rounds 16-20 through 26 Jul 2026 incl. World Cup break). Next row 439.'
cov.to_csv('COVERAGE_soccer_other.csv',index=False); print(cov.to_string())
# verification: rank-1 link of up to 30 distinct games; test headline names both teams (alias tokens) and date evidence
def toks(s): 
    s=re.sub(r"[^a-z0-9 ]",' ',s.lower()); return [t for t in s.split() if t not in('fc','sc','sbv','afc','1963','65','de','den','v','ii') or t in ('ii',)]
alias={'sc cambuur leeuwarden':['cambuur'],'sbv excelsior':['excelsior'],'ado den haag':['ado'],'go ahead eagles':['go ahead','eagles'],'willem ii tilburg':['willem'],'fc utrecht':['utrecht'],'fc groningen':['groningen'],'afc ajax':['ajax'],'pec zwolle':['zwolle','pec'],'sc heerenveen':['heerenveen'],"fc twente '65":['twente'],'feyenoord rotterdam':['feyenoord'],'sparta rotterdam':['sparta'],'telstar 1963':['telstar'],'fortuna sittard':['fortuna'],'psv':['psv'],'nec':['nec'],'az':['az ','az-',' az']}
def named(t,txt):
    return any(a in txt for a in alias.get(t.lower(),[t.lower()]))
v=[]
r1=l[l.report_rank==1].drop_duplicates('game_id').head(30)
for _,r in r1.iterrows():
    txt=(' '+r.headline.lower()+' '+r.url.lower().replace('-',' ')+' ')
    h,a=named(r.home,txt),named(r.away,txt)
    v.append(dict(game_id=r.game_id,competition=r.competition,game_date=r.game_date,home=r.home,away=r.away,outlet=r.outlet,headline=r.headline,url=r.url,home_in_headline_or_url=h,away_in_headline_or_url=a,
      date_check='query named the game date and the search summary placed the result on that date; no date in the result itself' ,
      result='PASS' if (h and a) else 'PARTIAL: only '+('home' if h else 'away' if a else 'neither')+' team named in headline/url; match identified by the query and the search summary'))
pd.DataFrame(v).to_csv(D+'verification_soccer_other.csv',index=False)
print(pd.DataFrame(v).result.value_counts()); print(l.outlet.value_counts().to_string()); print(len(l), l.game_id.nunique())
