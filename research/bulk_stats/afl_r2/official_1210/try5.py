import sys,re; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.'); g.stopfile='../STOPPED_HOSTS.txt'
def txt(b):
    t=b.decode('utf8','ignore'); b2=re.sub(r'<script.*?</script>|<style.*?</style>','',t,flags=re.S)
    return t,re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',b2))
for u in ['https://www.wafl.com.au/match/league-peel-thunder-v-claremont-grand-final-2026','https://www.wafl.com.au/fixtures-and-results','https://www.wafl.com.au/stats/players']:
    st,b=g.get(u); print('\n###',u,st,len(b))
    if st!=200: continue
    t,s=txt(b); print(s[:1500])
    h=sorted(set(re.findall(r'href="([^"#]*(?:/match/|round|season|year)[^"#]*)"',t))); print(len(h),h[:12])
