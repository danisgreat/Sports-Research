"""Refresh www.11v11.com current-season (2026-27, URL year 2027) lists and match pages up to the data cutoff 2026-12-09.
Resumable: list pages stored under a dated raw name; a match page is (re)fetched if never fetched or fetched before the day after its date.
Usage: refresh_11v11.py   (exit 2 on host stop; prints DONE at the end)"""
import os, re, sys, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, Refused, HostStopped
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CUT = datetime.date(2026, 12, 9)
STAMP = "20261210"
F = Fetcher(D, delay=2.5)
B = "https://www.11v11.com"
COMPS = [("uefa-champions-league", 2027), ("premier-league", 2027), ("uefa-europa-league", 2027), ("league-championship", 2027)]
MON = {m: i + 1 for i, m in enumerate("january february march april may june july august september october november december".split())}
def mdate(path):
    m = re.search(r"-(\d{1,2})-([a-z]+)-(\d{4})-\d+/?$", path)
    return datetime.date(int(m.group(3)), MON[m.group(2)], int(m.group(1))) if m and m.group(2) in MON else None
def guard(fn, *a, **k):
    try:
        return fn(*a, **k)
    except HostStopped as e:
        print("STOPPED", e, flush=True); sys.exit(2)
    except Refused as e:
        print("REFUSED", e, flush=True); return None, None
    except Exception as e:
        print("ERR", type(e).__name__, flush=True); return None, None
n = 0
for c, y in COMPS:
    u = f"{B}/competitions/{c}/{y}/matches/"
    listfile = os.path.join(D, "raw", f"11v11/lists/{c}_{y}_{STAMP}.html.gz")
    st, body = guard(F.get, u, f"11v11/lists/{c}_{y}_{STAMP}.html", refetch=not os.path.exists(listfile))
    if not body and os.path.exists(listfile):
        import gzip; body = gzip.open(listfile).read()
    if not body:
        print("list failed", c, y, st, flush=True); continue
    paths = sorted(set(re.findall(r'href="(/matches/[^"]+-\d+/)"', body.decode("utf-8", "replace"))))
    todo = []
    for p in paths:
        d = mdate(p)
        if d is None or d > CUT: continue
        url = B + p
        r = F.done.get(url)
        if r and r["http_status"] == "200" and r["retrieved_at"][:10] > str(d + datetime.timedelta(days=1)):
            continue
        todo.append((p, url, d))
    print("list", c, y, len(paths), "to fetch", len(todo), flush=True)
    for p, url, d in todo:
        st, b = guard(F.get, url, f"11v11/matches/{c}_{y}/{p.strip('/').split('/')[-1]}.html", refetch=url in F.done)
        n += 1
        if n % 50 == 0: print("fetched", n, c, flush=True)
print("DONE", n, flush=True)
