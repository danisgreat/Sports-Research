import re,time,html,urllib.request,csv,json
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
UA={'User-Agent':'Mozilla/5.0 (research data download)'}
urls=[]
for l in open(R+'raw/hits.psv'):
    p=l.rstrip('\n').split('|')
    u=p[5-1+0] if False else p[4]
    if re.match(r'https://www\.(nhl|rugbypass)\.com/(news|[a-z]+/news)/',u): urls.append(u)
urls=sorted(set(urls)); print(len(urls),'urls')
out=[]
for u in urls:
    try:
        req=urllib.request.Request(u,headers=UA)
        with urllib.request.urlopen(req,timeout=30) as r: st=r.status; t=r.read().decode('utf8','ignore')
    except Exception as e:
        out.append(dict(url=u,status=str(e)[:60],title='',author='',pub='')); 
        if '403' in str(e) or '429' in str(e): print('STOP',e); break
        time.sleep(2); continue
    ti=re.search(r'<title>([^<]*)',t); dp=re.search(r'"datePublished":"([^"]+)"',t) or re.search(r'article:published_time" content="([^"]+)"',t)
    au=re.search(r'"author":\{"@type":"Person","name":"([^"]+)"',t) or re.search(r'nhl-c-article__author">\s*<span>By</span>\s*<span>([^<]+)</span>',t) or re.search(r'"author":\s*\{[^}]*"name":\s*"([^"]+)"',t)
    out.append(dict(url=u,status=st,title=html.unescape(ti.group(1)).strip() if ti else '',author=au.group(1) if au else '',pub=dp.group(1)[:10] if dp else ''))
    time.sleep(2)
with open(R+'raw/enrich.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['url','status','title','author','pub']); w.writeheader(); w.writerows(out)
print('done',len(out))
