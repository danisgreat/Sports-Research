import sys, json; sys.path.insert(0,'/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/scripts')
from off_lib import *
S="https://sdp-prem-prod.premier-league-prod.pulselive.com/api"
st,b=get(S+"/v1/competitions/8/seasons/2026/matchweeks/14/matches","official/pl_sdp_probe_mw14.json")
d=json.loads(b); print(json.dumps(d['data'][0])[:600])
mid=d['data'][0]['matchId']
for p in [f"/v1/competitions/8/seasons/2026/matches/{mid}", f"/v1/matches/{mid}", f"/v2/matches/{mid}", f"/v1/competitions/8/seasons/2026/matches/{mid}/stats", f"/v3/matches/{mid}/stats", f"/v1/matches/{mid}/stats", f"/v1/matches/{mid}/lineups", f"/v1/matches/{mid}/events"]:
    try:
        st,b=get(S+p,"official/pl_sdp_probe_"+p.strip('/').replace('/','_')+".json"); print(st,len(b or b''),p,(b or b'')[:300])
    except Exception as e: print("ERR",type(e).__name__,e); break
