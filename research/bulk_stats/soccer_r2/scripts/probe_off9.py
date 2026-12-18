import sys; sys.path.insert(0,'/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/scripts')
from off_lib import *
for u,n in [("https://www.mlssoccer.com/sitemap.xml","official/mls_sitemap.xml"),("https://www.mlssoccer.com/competitions/mls-regular-season/2026/schedule/","official/mls_probe_sched2026.html")]:
    try:
        st,b=get(u,n); print(st,len(b or b''),u); print((b or b'')[:500])
    except Exception as e: print("ERR",type(e).__name__,e)
