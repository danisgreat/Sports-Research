import sys,re,json; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.'); g.stopfile='../STOPPED_HOSTS.txt'
st,b=g.get('https://aflapi.afl.com.au/afl/v2/competitions?page=1&pageSize=10'); print(b[:1500])
st,b=g.get('https://aflapi.afl.com.au/afl/v2/matches?competitionId=3&compSeasonId=96&pageSize=100'); print(st,len(b))
d=json.loads(b); print(d['meta']); m=d['matches'][0]; print(json.dumps(m)[:2500])
