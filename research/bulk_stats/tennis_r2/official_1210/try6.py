import sys,re,json; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.'); g.stopfile='../STOPPED_HOSTS.txt'; g.stopped_hosts.add('www.wtatennis.com')
for u in ['https://www.daviscup.com/en/draws-results/2026','https://www.daviscup.com/en/draws-results/2026/world-group-i','https://www.billiejeankingcup.com/en/draws-results/2026/finals','https://www.unitedcup.com/en/scores/results']:
    st,b=g.get(u); print(u,st,len(b))
    t=b.decode('utf8','ignore')
    m=re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',t,re.S)
    print(' next_data',bool(m), len(m.group(1)) if m else 0, 'self.__next_f' in t)
    for k in ['rubber','Rubber','tieId','aces','Aces','matchId','score']:
        print('  ',k,t.count(k))
    print(' hosts', sorted(set(re.findall(r'https?://([a-z0-9.\-]+)/',t)))[:25])
