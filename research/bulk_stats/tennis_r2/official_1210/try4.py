import sys,json,collections; sys.path.insert(0,'../../gap_common')
from gapfetch import Gap
g=Gap('.')
g.stopfile='../STOPPED_HOSTS.txt'; g.stopped_hosts.add('www.wtatennis.com')
st,b=g.get('https://api.wtatennis.com/tennis/tournaments/?page=0&pageSize=100&from=2026-01-01&to=2026-12-31')
d=json.loads(b); print(d['pageInfo'])
print(collections.Counter(t['tournamentGroup']['level'] for t in d['content']))
print([ (t['tournamentGroup']['name'],t['tournamentGroup']['level']) for t in d['content'] if 'CUP' in t['tournamentGroup']['name'].upper() or 'BILLIE' in t['title'].upper()])
