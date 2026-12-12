import sys,re; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.'); g.stopfile='../STOPPED_HOSTS.txt'; g.stopped_hosts.add('www.wtatennis.com')
for u in ['https://www.daviscup.com/','https://www.billiejeankingcup.com/','https://www.unitedcup.com/']:
    st,b=g.get(u); print(u,st,len(b))
    t=b.decode('utf8','ignore')
    print(' title',re.findall(r'<title>(.*?)</title>',t,re.S)[:1])
    hrefs=sorted(set(re.findall(r'href="([^"#]+)"',t)))
    print(len(hrefs),[h for h in hrefs if re.search(r'result|draw|score|tie|stat|schedule|archive|2026|2025',h,re.I)][:40])
    print(' apis',sorted(set(re.findall(r'https?://[a-z0-9.\-]*(?:api|data|feed|cdn)[a-z0-9.\-]*/[^"\' ]{0,80}',t)))[:15])
