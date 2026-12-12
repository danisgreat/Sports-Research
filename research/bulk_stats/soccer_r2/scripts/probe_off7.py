import sys; sys.path.insert(0,'/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/scripts')
from off_lib import *
for u,n in [("https://sportapi.mlssoccer.com/api/matches?culture=en-us&dateFrom=2026-11-25&dateTo=2026-12-09&competition=98","official/mls_probe_matches.json")]:
    try:
        st,b=get(u,n); print(st,len(b or b''),u); print((b or b'')[:1200])
    except Exception as e: print("ERR",type(e).__name__,e)
