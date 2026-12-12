import pandas as pd, requests, re, time, sys
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
L=pd.read_csv(R+'raw_fb/links_mlb_part.csv')
n=int(sys.argv[1]) if len(sys.argv)>1 else 30
# stratified: postseason first 10 + random regular
ps=L[~L.competition.str.contains('regular')].sample(min(10,n),random_state=7)
rg=L[L.competition.str.contains('regular')].sample(n-len(ps),random_state=7)
S=pd.concat([ps,rg])
s=requests.Session(); s.headers['User-Agent']='Mozilla/5.0 (research data download)'
out=[]
for _,r in S.iterrows():
    h=r.home.split()[-1]; a=r.away.split()[-1]
    if r.home.split()[-2:]==['White','Sox'] or r.home.endswith('Sox'): h=' '.join(r.home.split()[-2:])
    if r.away.endswith('Sox'): a=' '.join(r.away.split()[-2:])
    try:
        x=s.get(r.url,timeout=40); t=x.text; code=x.status_code
    except Exception as e: t='';code='ERR'
    og=re.search(r'<meta property="og:title" content="([^"]*)"',t); ogt=og.group(1) if og else ''
    dp=re.search(r'"datePublished":"([^"]*)"',t); pd_=dp.group(1) if dp else r.published_date
    hn=h.lower() in t.lower(); an=a.lower() in t.lower()
    dok=str(pd_)[:10]>=str(r.game_date)
    hl_names=(h.lower() in r.headline.lower()) and (a.lower() in r.headline.lower())
    res='PASS' if (code==200 and hn and an and dok) else ('FAIL' if (code!=200 or not dok) else 'PARTIAL')
    out.append(dict(game_id=r.game_id,sport='baseball',competition=r.competition,game_date=r.game_date,home=r.home,away=r.away,url=r.url,headline=r.headline,http=code,both_teams_in_page=bool(hn and an),both_teams_in_headline=hl_names,published_date=pd_,date_on_or_after_game=dok,fetched_page=True,result=res,note='mlb.com ALLOWED, page fetched (not stored); team check = nickname appears in page text'))
    time.sleep(2.5)
pd.DataFrame(out).to_csv(R+'raw_fb/verification_mlb_part.csv',index=False)
print(pd.DataFrame(out).result.value_counts())
