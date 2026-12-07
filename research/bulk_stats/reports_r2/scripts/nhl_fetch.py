import re,time,json,html,sys,datetime,urllib.request
import pandas as pd
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
UA={'User-Agent':'Mozilla/5.0 (research data download)'}
def get(u):
    req=urllib.request.Request(u,headers=UA)
    with urllib.request.urlopen(req,timeout=30) as r: return r.status,r.read().decode('utf8','ignore')
def slug(s): return re.sub(r'[^a-z0-9]+','-',s.lower().replace('.','')).strip('-')
S=pd.read_csv(R+'data/sample_frame.csv'); S=S[S.competition=='NHL']
st,t=get('https://www.nhl.com/news/topic/game-recaps/'); time.sleep(2)
hrefs=sorted(set(re.findall(r'href="(/news/[^"#?]*game-recap-[a-z]+-\d+-2026)"',t)))
hrefs=[h for h in hrefs]
mon={11:'november',12:'december'}
out=[]; log=[]
for r in S.itertuples():
    d=datetime.date.fromisoformat(r.game_date)
    key=f"{slug(r.away)}-{slug(r.home)}-game-recap-{mon[d.month]}-{d.day}-2026"
    m=[h for h in hrefs if h.endswith('/'+key)]
    if not m: continue
    u='https://www.nhl.com'+m[0]
    try: st,p=get(u)
    except Exception as e:
        log.append((r.sample_no,u,str(e))); 
        if '403' in str(e) or '429' in str(e): print('STOP',e); break
        time.sleep(2); continue
    time.sleep(2)
    title=html.unescape(re.search(r'<title>([^<]*)',p).group(1)).replace(' | NHL.com','').strip()
    dp=re.search(r'"datePublished":"([^"]+)"',p); au=re.search(r'"author":\{"@type":"Person","name":"([^"]+)"',p)
    out.append(dict(sample_no=r.sample_no,url=u,headline=title,author=au.group(1) if au else '',pub=dp.group(1)[:10] if dp else '',status=st))
pd.DataFrame(out).to_csv(R+'raw/nhl_fetch.csv',index=False)
print(len(hrefs),'listing links;',len(out),'matched+fetched;',log)
