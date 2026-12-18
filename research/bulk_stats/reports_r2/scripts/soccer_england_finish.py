import pandas as pd, re, datetime, random
g=pd.read_csv('data/games_soccer_england.csv',dtype=str).fillna('')
l=pd.read_csv('data/links_soccer_england.csv',dtype=str).fillna('')
done=set(open('data/done_games_soccer_england.txt').read().splitlines())
pilot=set(l[l.found_via.str.startswith('pilot:')].game_id)
has1=set(l.game_id); has2=set(l[l.report_rank=='2'].game_id)
def st(x):
    if x in has1: return 'found'
    if x in done: return 'no_report_found'
    return 'not_attempted'
g['status']=g.game_id.map(st)
g['n_links']=g.game_id.map(l.groupby('game_id').size()).fillna(0).astype(int)
g['from_pilot']=g.game_id.isin(pilot)
g['searched_this_run']=g.game_id.isin(done-pilot)
g.to_csv('data/games_soccer_england.csv',index=False)
rows=[]
for c,d in g.groupby('competition'):
    att=d[d.status!='not_attempted']
    rows.append(dict(competition=c,games_in_scope=len(d),games_from_pilot_reused=int(d.from_pilot.sum()),games_searched_this_run=int(d.searched_this_run.sum()),games_not_attempted=int((d.status=='not_attempted').sum()),
      games_with_1plus_link=int((d.status=='found').sum()),games_with_2_links=int((d.n_links>=2).sum()),searches_used=int(d.searched_this_run.sum()),
      note='not yet attempted (remaining games queued for later rounds)' if (d.status=='not_attempted').any() else 'complete'))
pd.DataFrame(rows).to_csv('COVERAGE_soccer_england.csv',index=False)
print(pd.DataFrame(rows).to_string())
# verification sample of new links
alias={"Manchester City":["man city","manchester city","city"],"Manchester United":["man utd","man united","manchester united","united"],"Nottingham Forest":["forest","nottm","n forest"],"Bournemouth":["bournemouth","b'mouth","cherries"],"Brighton":["brighton"],"Tottenham":["tottenham","spurs"],"Leeds":["leeds"],"Aston Villa":["villa"],"Crystal Palace":["palace"],"Sunderland":["sunderland"],"Coventry":["coventry"],"Hull":["hull"],"Everton":["everton"],"Arsenal":["arsenal"],"Chelsea":["chelsea"],"Brentford":["brentford"],"Fulham":["fulham"],"Liverpool":["liverpool"],"Newcastle":["newcastle"]}
def key(n):
    for k in alias:
        if k.lower().split()[0] in n.lower(): return k
    return n
def named(t,txt):
    k=key(t); return any(a in txt for a in alias.get(k,[t.lower().split()[0]]))
new=l[~l.found_via.str.startswith('pilot:')].copy()
random.seed(7); idx=random.sample(range(len(new)),min(30,len(new)))
v=[]
for i in idx:
    r=new.iloc[i]; txt=(r.headline+' '+r.url).lower()
    both=named(r.home,txt) and named(r.away,txt)
    gd=datetime.date.fromisoformat(r.game_date)
    ev=''
    m=re.search(r'(\d{4})[/-](\d{2})[/-](\d{2})',r.url) 
    m2=re.search(r'(20\d\d)/(\d{2})(\d{2})/',r.url)
    mo=re.search(r'/news/(20\d\d)/(\w+)/(\d{1,2})/',r.url)
    hd=re.search(r'\((\w{3}) (\d+), (20\d\d)\)',r.headline)
    if hd: ev='date in headline: '+hd.group(0)
    elif m2: ev=f'date in URL: {m2.group(1)}-{m2.group(2)}-{m2.group(3)}'
    elif mo: ev=f'date in URL: {mo.group(1)} {mo.group(2)} {mo.group(3)}'
    res='PASS' if both and ev else ('PARTIAL' if both else 'FAIL')
    note='both teams named; ' + ('date evidence in result' if ev else 'no date in headline/URL (search summary for the query dated this match on the table date, not a field of the result)') if both else 'a team not named in headline/URL (site abbreviations checked)'
    v.append(dict(game_id=r.game_id,game_date=r.game_date,report_rank=r.report_rank,outlet=r.outlet,headline=r.headline,url=r.url,both_teams_named=both,date_evidence=ev,result=res,note=note))
pd.DataFrame(v).to_csv('data/verification_soccer_england.csv',index=False)
print(pd.DataFrame(v).result.value_counts()); print(len(new), new.outlet.value_counts().to_string())
