import sys,re; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.'); g.stopfile='../STOPPED_HOSTS.txt'
for u in ['https://www.vfl.com.au/','https://www.wafl.com.au/','https://www.sanfl.com.au/']:
    st,b=g.get(u); print(u,st,len(b))
    if st!=200: continue
    t=b.decode('utf8','ignore')
    print(' title',re.findall(r'<title>(.*?)</title>',t,re.S)[:1])
    h=sorted(set(re.findall(r'href="([^"#]+)"',t)))
    print(len(h),[x for x in h if re.search(r'match|fixture|result|stat|ladder|season|score|team',x,re.I)][:40])
    print(' apis',sorted(set(re.findall(r'https?://([a-z0-9.\-]*(?:api|data|feed|stats)[a-z0-9.\-]*)/',t)))[:15])
