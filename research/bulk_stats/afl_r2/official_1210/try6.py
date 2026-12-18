import sys,re; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.'); g.stopfile='../STOPPED_HOSTS.txt'
u='https://www.wafl.com.au/fixtures-and-results?season=e613b027-deea-493c-89d8-9c5cbce9b47e'
st,b=g.get(u); print(st,len(b))
t=b.decode('utf8','ignore'); print(re.findall(r'League - \d{4}',t)[:2], re.findall(r'(?:Sat|Fri) [A-Z][a-z]{2} \d+',t)[:3], t.count('Round 1<'))
u='https://www.wafl.com.au/match/league-peel-thunder-v-east-fremantle-round-1-2026'
st,b=g.get(u); print(st,len(b))
