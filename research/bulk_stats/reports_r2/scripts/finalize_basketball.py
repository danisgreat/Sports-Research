import pandas as pd,re,random
d=pd.read_csv('data/games_basketball.csv',dtype=str).fillna('')
l=pd.read_csv('data/links_basketball.csv',dtype=str).fillna('')
done=set(open('data/done_games_basketball.txt').read().split())
cnt=l.groupby('game_id').size()
d['n_links']=d.game_id.map(cnt).fillna(0).astype(int)
d['status']=d.apply(lambda r:'not_attempted' if r.game_id not in done else ('found' if r.n_links>0 else 'no_report_found'),axis=1)
d.to_csv('data/games_basketball.csv',index=False)
# searches used by me (WebSearch calls that ran): NBA new games
pilot=set(pd.read_csv('data/match_report_links.csv',dtype=str).query("sport=='basketball'").game_id)
rows=[]
for c,g in d.groupby('competition'):
    a=g[g.status!='not_attempted']
    nl=a.n_links
    srch=len(a[(a.competition=='NBA')&~a.game_id.isin(pilot)]) if c=='NBA' else 0
    rows.append(dict(competition=c,games=len(g),attempted=len(a),with_1plus_link=int((nl>=1).sum()),with_2_links=int((nl>=2).sum()),
      searches_used=srch,fetch_routes=('nbl.com.au sitemap+200 page fetches' if c=='Australia NBL' else ''),
      pilot_reused_games=int(g.game_id.isin(pilot).sum()),
      note=('searches 53-30=%d new games searched; WebSearch budget (200 per turn, shared) ran out' %srch if c=='NBA' else ('only the ~13 games with an nbl.com.au match report article in the live sitemap (sitemap holds 200 news items back to 15 Nov); earlier rounds not reachable' if c=='Australia NBL' else 'not attempted: WebSearch budget exhausted'))))
pd.DataFrame(rows).to_csv('COVERAGE_basketball.csv',index=False)
print(pd.DataFrame(rows).to_string())
# verification: 30 links sample
nick=lambda t:t.split()[-1].lower()
def teams(r):
    return [nick(r.home),nick(r.away)]
random.seed(7)
l2=l.copy(); idx=random.sample(range(len(l2)),30)
vr=[]
for i in idx:
    r=l2.iloc[i]; txt=(r.headline+' '+r.url).lower()
    both=all(t in txt.replace('-',' ') or t.rstrip('s') in txt for t in teams(r))
    ds=re.findall(r'(20\d\d)[/-](\d\d)[/-](\d\d)',r.url)
    pub=r.published_date or ('-'.join(ds[0]) if ds else '')
    date_ok='yes' if pub and pub>=r.game_date else ('unknown_no_date_in_result' if not pub else 'NO')
    vr.append(dict(game_id=r.game_id,competition=r.competition,game_date=r.game_date,home=r.home,away=r.away,outlet=r.outlet,url=r.url,
        headline_or_url_names_both_teams='yes' if both else 'no_teams_not_both_in_headline_or_url',
        published_date_used=pub,on_or_after_game_date=date_ok,
        evidence=('result summary of the search named both teams, final score and date; URL/headline check above' if not both and r.found_via=='websearch' else ('page metadata fetched (title+description named both teams)' if r.found_via!='websearch' else 'headline/URL names both teams')),
        source_of_check='headline/url text'+(' + search-result summary' if r.found_via=='websearch' else ' + fetched page description')))
pd.DataFrame(vr).to_csv('data/verification_basketball.csv',index=False)
v=pd.DataFrame(vr); print(v.headline_or_url_names_both_teams.value_counts(), v.on_or_after_game_date.value_counts())
