import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, HostStopped, Refused
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = Fetcher(D, delay=3.0)
for u in sys.argv[1:]:
    try:
        st, b = F.get(u, "probe_orig/" + u.split("//")[1].replace("/", "_").replace("?", "_")[:140] + ".html")
        print(st, len(b) if b else 0, u, flush=True)
    except (HostStopped, Refused) as e: print("REFUSED/STOPPED", e, u, flush=True)
    except Exception as e: print("ERR", repr(e)[:150], u, flush=True)
