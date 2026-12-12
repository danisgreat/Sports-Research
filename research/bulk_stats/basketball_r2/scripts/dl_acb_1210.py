"""Liga ACB game pages from live.acb.com (robots ALLOWED for the full path, audited per request by gaplib).
Scans game ids outwards from known anchors (105375 = 26 Sep 2026 round 1; 104500 = 2 Nov 2025) until 25 consecutive
'Partido no encontrado' pages. Server-rendered HTML holds the player box (min, pts, shooting, rebounds, assists, ...)."""
import sys, os, gzip, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gaplib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = gaplib.Fetcher(ROOT, delay=2.2, tag="basketball_r2")
def url(i): return f"https://live.acb.com/es/partidos/x-{i}/estadisticas"
def found(i):
    st, b, _ = F.get(url(i))
    if st != 200: return None
    t = re.search(rb"<title>(.*?)</title>", b, re.S)
    return bool(t) and b"no encontrado" not in t.group(1)
def scan(start, step, limit=25):
    miss, i, n = 0, start, 0
    while miss < limit:
        r = found(i)
        if r: miss, n = 0, n + 1
        else: miss += 1
        i += step
        if n and n % 50 == 0: print("progress", start, step, i, n, flush=True)
    print("scan done", start, step, "last", i, "found", n, flush=True)
try:
    scan(105375, +1); scan(105374, -1, 10)
    scan(104500, +1); scan(104499, -1)
except (gaplib.HostStopped, gaplib.Refused) as e:
    print("STOP", e, flush=True)
print("finished", flush=True)
