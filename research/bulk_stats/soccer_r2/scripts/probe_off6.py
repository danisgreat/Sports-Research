import sys; sys.path.insert(0,'/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/scripts')
from off_lib import *
for u,n in [("https://ligue1.com/en/calendar/ligue1","official/ligue1_calendar_ligue1.html")]:
    try:
        st,b=get(u,n); print(st,len(b or b''),u)
    except Exception as e: print("ERR",type(e).__name__,e)
