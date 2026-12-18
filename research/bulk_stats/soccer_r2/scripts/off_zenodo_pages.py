import sys,time; sys.path.insert(0,'/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/scripts')
import off_lib
from off_lib import *
off_lib.F.delay = 10.5
ids = sys.argv[1:]
for i in ids:
    u=f"https://zenodo.org/records/{i}"
    try: st,b=get(u,f"official/zenodo/record_{i}.html"); print(st,len(b or b''),u,flush=True)
    except HostStopped as e: print("STOP",e); break
    except Exception as e: print("ERR",u,e,flush=True)
