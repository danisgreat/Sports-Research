import sys,re; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.'); g.stopfile='../STOPPED_HOSTS.txt'
for u in ['https://sanfl.com.au/robots.txt']: pass
for u in ['https://sanfl.com.au/league/matches/','https://sanfl.com.au/league/player-stats/']:
    print(u,g.check(u))
    st,b=g.get(u); print(st,len(b))
    if st!=200: continue
    t=b.decode('utf8','ignore'); b2=re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=re.S)
    print(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',b2))[:1200])
    h=sorted(set(re.findall(r'href="([^"#]*(?:match|round|season|stats)[^"#]*)"',t))); print(len(h),h[:25])
    print(re.findall(r'<script[^>]*src="([^"]+)"',t)[:15])
