import sys,re,gzip; sys.path.insert(0,'/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/soccer_r2/scripts')
from off_lib import *
html=gzip.open(ROOT+"/raw/official/ligue1_calendar_ligue1.html.gz").read().decode()
chunks=sorted(set(re.findall(r'/_next/static/[^"]+\.js',html)))
for c in chunks:
    try: st,b=get("https://ligue1.com"+c,"official/ligue1_js/"+c.split('/')[-1])
    except HostStopped as e: print("STOP",e); break
    except Exception as e: print("ERR",c,e)
print("done",len(chunks))
