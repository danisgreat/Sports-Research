import re,time,html,urllib.request,csv,datetime
R='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/'
UA={'User-Agent':'Mozilla/5.0 (research data download)'}
rows=[];seen=set()
for n in range(1,8):
    u='https://www.rugbypass.com/news/' + (f'page/{n}/' if n>1 else '')
    try:
        req=urllib.request.Request(u,headers=UA)
        with urllib.request.urlopen(req,timeout=30) as r: t=r.read().decode('utf8','ignore')
    except Exception as e:
        print('ERR',n,e); 
        if '403' in str(e) or '429' in str(e): break
        time.sleep(3); continue
    arts=re.findall(r'<article class="simple-grid-article">(.*?)</article>',t,re.S)
    dates=[]
    for a in arts:
        m=re.search(r'<h3>\s*<a href="([^"]+)"[^>]*>\s*(.*?)\s*</a>',a,re.S)
        if not m: continue
        url,title=m.group(1),html.unescape(re.sub(r'\s+',' ',m.group(2))).strip()
        au=re.search(r'class="author"[^>]*>.*?<span>\s*(.*?)\s*<span class="date">([^<]*)</span>',a,re.S)
        comp=re.search(r'<div class="tag[^"]*">([^<]*)</div>',a)
        d=au.group(2).strip() if au else ''
        dates.append(d)
        if url in seen: continue
        seen.add(url)
        rows.append(dict(url=url,title=title,author=(au.group(1).strip() if au else ''),date=d,comp=comp.group(1).strip() if comp else '',page=n))
    print(n,len(arts),dates[:1],dates[-1:],flush=True)
    last=dates[-1] if dates else ''
    try:
        dt=datetime.datetime.strptime(last[:11],'%d %b %Y')
        if dt<datetime.datetime(2026,11,28): break
    except: pass
    time.sleep(2)
with open(R+'raw/cr_rugbypass_news_index.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['url','title','author','date','comp','page']); w.writeheader(); w.writerows(rows)
print(len(rows))
