import sys,re; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.'); g.stopfile='../STOPPED_HOSTS.txt'
UA={'User-Agent':'sports-research-bulk-data/1.0 (non-commercial research download; low volume, 1 request per 2+ s)'}
st,b=g.get('https://api.squiggle.com.au/',headers=UA); print(st,len(b))
t=re.sub(r'<script.*?</script>|<style.*?</style>','',b.decode('utf8','ignore'),flags=re.S)
print(re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',t))[:6000])
