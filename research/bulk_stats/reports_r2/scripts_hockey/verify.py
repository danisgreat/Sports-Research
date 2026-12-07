import pandas as pd,random,re,datetime
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
L=pd.read_csv(R+'data/links_hockey.csv',dtype=str).fillna('')
pil=set(pd.read_csv(R+'data/match_report_links.csv',dtype=str).game_id)
N=L[~L.game_id.isin(pil)]
random.seed(7)
firsts=N.groupby('game_id').head(1); rest=N.drop(firsts.index)
S=N.groupby('game_id').sample(1,random_state=7).sample(30,random_state=7)
mon={'jan':1,'feb':2,'mar':3,'apr':4,'may':5,'jun':6,'jul':7,'aug':8,'sep':9,'oct':10,'nov':11,'dec':12,'january':1,'november':11,'december':12,'october':10}
def nick(t): return t.split()[-1].lower()
out=[]
for r in S.itertuples():
    txt=(r.headline+' '+r.url).lower().replace('-',' ')
    hn=[nick(r.home) in txt, nick(r.away) in txt]
    # utah mammoth / team nick variants
    gd=datetime.date.fromisoformat(r.game_date)
    dd=None
    m=re.search(r'(november|december|october) (\d+),? 2026',txt)
    if m: dd=datetime.date(2026,mon[m.group(1)],int(m.group(2)))
    m2=re.search(r'\((nov|dec|oct) (\d+), 2026\)',txt)
    if m2: dd=datetime.date(2026,mon[m2.group(1)],int(m2.group(2)))
    m3=re.search(r'nhl_(2026)(\d\d)(\d\d)_',r.url)
    if m3: dd=datetime.date(2026,int(m3.group(2)),int(m3.group(3)))
    if r.published_date: dd=datetime.date.fromisoformat(r.published_date)
    ok_date = dd is not None and dd>=gd
    teams = 'both' if all(hn) else ('one' if any(hn) else 'none')
    res='PASS' if teams=='both' and ok_date else ('PARTIAL' if teams!='none' else 'FAIL')
    out.append(dict(game_id=r.game_id,game_date=r.game_date,home=r.home,away=r.away,outlet=r.outlet,headline=r.headline,url=r.url,teams_named=teams,date_evidence=str(dd) if dd else 'none',result=res))
V=pd.DataFrame(out); V.to_csv(R+'data/verification_hockey.csv',index=False)
print(V.result.value_counts()); print(V[V.result!='PASS'][['outlet','headline','teams_named','date_evidence']].to_string())
