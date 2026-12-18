import pandas as pd, requests, time, csv, os, sys, json
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2'
B=R+'/..'
b=pd.read_csv(B+'/baseball_r2/data/games.csv.gz')
b=b[(b.season==2026)&(b.competition=='MLB')&(b.game_type.isin(['D','F','L','W','A','R']))].drop_duplicates('game_pk')
order={'W':0,'L':1,'D':2,'F':3,'A':4,'R':5}
b['o']=b.game_type.map(order); b=b.sort_values(['o','game_date_local'])
out=R+'/raw_fb/mlb_content.csv'
done=set()
if os.path.exists(out): done=set(pd.read_csv(out).game_pk)
f=open(out,'a',newline=''); w=csv.writer(f)
if not done: w.writerow(['game_pk','http','keys','headline','date','slug','author','checked_at']); f.flush()
s=requests.Session(); s.headers['User-Agent']='Mozilla/5.0 (research data download)'
stop=False
for pk in b.game_pk:
    if pk in done: continue
    try:
        r=s.get(f'https://statsapi.mlb.com/api/v1/game/{pk}/content',timeout=30)
    except Exception as e:
        w.writerow([pk,'ERR','','','','','',time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())]); f.flush(); time.sleep(5); continue
    if r.status_code in (403,429): print('STOP',r.status_code); break
    h=d=sl=a=''; keys=''
    if r.status_code==200:
        try:
            rc=(r.json().get('editorial') or {}).get('recap') or {}
            keys='|'.join(rc.keys())
            m=rc.get('mlb') or {}
            h=m.get('headline','') ; d=m.get('date',''); sl=m.get('slug','')
            a=';'.join(c.get('name','') for c in (m.get('contributors') or []) if c.get('name'))
        except Exception as e: keys='PARSEERR'
    w.writerow([pk,r.status_code,keys,h,d,sl,a,time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())]); f.flush()
    time.sleep(2)
