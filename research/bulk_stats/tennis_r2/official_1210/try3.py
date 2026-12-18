import sys,json; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.')
g.stopfile='../STOPPED_HOSTS.txt'; g.stopped_hosts.add('www.wtatennis.com')
st,b=g.get('https://api.wtatennis.com/tennis/tournaments/2014/2026/matches')
d=json.loads(b); ms=d['matches']; print(len(ms), sorted(ms[0].keys()))
m=[x for x in ms if x['DrawLevelType']=='M' and x['MatchState']=='F'][0]; print(m['MatchID'],m['ResultString'])
for p in [f"/tennis/tournaments/2014/2026/matches/{m['MatchID']}/stats", f"/tennis/tournaments/2014/2026/matches/{m['MatchID']}", f"/tennis/matches/2014/2026/{m['MatchID']}/stats"]:
    st,b=g.get('https://api.wtatennis.com'+p); print(p,st,b[:700])
