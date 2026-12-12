import pandas as pd, re
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
L=pd.read_csv(R+'data/links_cricket_rugby.csv',dtype=str).fillna('')
alias={'All Blacks':'new zealand all blacks','Springboks':'south africa springboks boks','Stade Rochelais':'la rochelle','Dragons RFC':'dragons','Glasgow Warriors':'glasgow','Leinster':'leinster','Warrington Wolves':'warrington wolves','Leeds Rhinos':'leeds rhinos','Hurricanes':'hurricanes','Blues':'blues'}
def toks(t):
    t=(alias.get(t,t)).lower(); return [w for w in re.split(r'[^a-z]+',t) if len(w)>=4 and w not in ('rugby','club','team','tour','women')] or [t.lower()]
def named(t,txt):
    return any(w in txt for w in toks(t))
out=[]
for sp,g in L.groupby('sport'):
    for _,r in g.head(30).iterrows():
        txt=(r.headline+' '+r.url).lower().replace('-',' ')
        both=named(r.home,txt) and named(r.away,txt)
        ds=r.published_date or ''
        m=re.search(r'(20\d\d)[/-]?(\d\d)[/-]?(\d\d)',r.url)
        if not ds and m: ds=f'{m.group(1)}-{m.group(2)}-{m.group(3)}'
        datep=bool(ds) and ds>=r.game_date
        res='PASS' if both and datep else ('PARTIAL_teams_ok_no_date' if both else ('PARTIAL_one_team_or_round_up' if (named(r.home,txt) or named(r.away,txt)) and datep else 'PARTIAL_unverified_from_title'))
        out.append(dict(sport=sp,game_id=r.game_id,game_date=r.game_date,home=r.home,away=r.away,outlet=r.outlet,headline=r.headline,url=r.url,date_evidence=ds,names_both_teams=both,result=res,method='token match on stored headline+url and date field/URL date; no page fetched in this check'))
v=pd.DataFrame(out); v.to_csv(R+'data/verification_cricket_rugby.csv',index=False)
print(v.groupby(['sport','result']).size())
