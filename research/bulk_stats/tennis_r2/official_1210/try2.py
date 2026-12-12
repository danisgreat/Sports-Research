import sys,json; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.')
g.stopfile='../STOPPED_HOSTS.txt'; g.stopped_hosts.add('www.wtatennis.com')
st,b=g.get('https://api.wtatennis.com/tennis/tournaments/?page=0&pageSize=100&excludeLevels=ITF&from=2026-01-01&to=2026-12-31')
d=json.loads(b)
for t in d['content'][:8]: print(t['tournamentGroup'],t['year'],t['title'],t['startDate'],t['status'])
tid=[t for t in d['content'] if t['status']=='past'][5]
print(tid['tournamentGroup'])
u=f"https://api.wtatennis.com/tennis/tournaments/{tid['tournamentGroup']['id']}/{tid['year']}/matches"
st,b=g.get(u); print(st,len(b)); print(b[:1500])
