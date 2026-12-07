import urllib.request,re,time,csv,html,sys
H={'User-Agent':'Mozilla/5.0 (research data download)'}
O='/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/reports_r2/raw/nbl_news_meta.csv'
s=urllib.request.urlopen(urllib.request.Request('https://www.nbl.com.au/sitemap.xml',headers=H),timeout=30).read().decode()
items=re.findall(r'<loc>(https://www.nbl.com.au/news/[^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>',s)
items=[(u,l) for u,l in items if l>='2026-09-10']
print(len(items),flush=True)
w=csv.writer(open(O,'w',newline=''))
w.writerow(['url','lastmod','title','description','fetched'])
for u,l in items:
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30)
        b=r.read().decode('utf8','replace')
        t=re.findall(r'property="og:title" content="([^"]*)"',b); d=re.findall(r'name="description" content="([^"]*)"',b)
        w.writerow([u,l,html.unescape(t[0]) if t else '',html.unescape(d[0]) if d else '',time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())])
    except urllib.error.HTTPError as e:
        w.writerow([u,l,'','HTTP %s'%e.code,''])
        if e.code in (403,429): print('STOP',e.code); break
    except Exception as e:
        w.writerow([u,l,'','ERR %s'%e,''])
    time.sleep(2.2)
print('done')
