import sys; sys.path.insert(0,'/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/scripts')
from off_lib import *
for u,n in [("https://ligue1.com/api/sitemap/sitemap-matchs","official/ligue1_sitemap_matchs.xml")]:
    try:
        st,b=get(u,n); print(st,len(b or b''),u); print((b or b'')[:1500])
    except Exception as e: print("ERR",type(e).__name__,e)
