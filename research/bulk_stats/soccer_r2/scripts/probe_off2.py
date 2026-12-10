import sys; sys.path.insert(0,'/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/scripts')
from off_lib import *
S="https://sdp-prem-prod.premier-league-prod.pulselive.com/api"
for u,n in [(S+"/v1/competitions/8/seasons/2026/matchweeks/15/matches","official/pl_sdp_probe_mw15.json")]:
    try:
        st,b = get(u,n); print(st,len(b or b''),u); print((b or b'')[:800])
    except Exception as e: print("ERR",type(e).__name__,e)
