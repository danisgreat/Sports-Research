import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = Fetcher(D, delay=2.5)
B = os.environ.get("BASE")
c = sys.argv[1:]
for u in c:
    st, b = F.get(B+u, "probe3/nbastats_"+u.replace("/","_"))
    print(st, len(b) if b else 0, u, flush=True)
