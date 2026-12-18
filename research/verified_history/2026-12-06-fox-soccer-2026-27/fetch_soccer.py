import urllib.request, datetime, os, time, hashlib, csv, sys
S=os.path.dirname(os.path.abspath(__file__)); out=S+'/soccer_raw'
leagues=['bundesliga','premier-league','la-liga','serie-a','ligue-1']
rec=S+'/soccer_RECEIPTS.csv'; done=set()
if os.path.exists(rec): done={r['url'] for r in csv.DictReader(open(rec))}
f=open(rec,'a',newline=''); w=csv.DictWriter(f,fieldnames=['url','retrieved_at','http_status','bytes','sha256','raw_path'])
if not done: w.writeheader()
d=datetime.date(2026,8,1)
while d<=datetime.date(2026,12,5):
    for l in leagues:
        url=f'https://www.foxsports.com/soccer/{l}/scores?date={d}'
        if url in done: continue
        p=f'{out}/{l}_{d}.html'
        try:
            r=urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (research data download)'}),timeout=60); b=r.read(); st=r.status
        except urllib.error.HTTPError as e:
            b=b''; st=e.code
            if st in (403,429): print('STOP',st,url); sys.exit(1)
        open(p,'wb').write(b)
        w.writerow(dict(url=url,retrieved_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),http_status=st,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),raw_path=p)); f.flush()
        time.sleep(1.5)
    d+=datetime.timedelta(days=1)
print('done')
