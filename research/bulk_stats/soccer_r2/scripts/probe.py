"""Probe URLs through the Fetcher (audit + receipts). Usage: probe.py DIR rawprefix url..."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, Refused, HostStopped
D = sys.argv[1]; pre = sys.argv[2]
F = Fetcher(D)
for u in sys.argv[3:]:
    name = pre + "/" + u.split("://",1)[1].replace("/", "_").replace("?", "_")[:180]
    try:
        st, body = F.get(u, name)
        print(st, len(body or b""), u)
    except (Refused, HostStopped) as e:
        print("REFUSED/STOPPED", e)
    except Exception as e:
        print("ERR", type(e).__name__, e, u)
