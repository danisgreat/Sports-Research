"""Resumable crawler for www.11v11.com (robots ALLOWED for every agent; RULES_v2 rule 2).
Phase 1: season match lists; phase 2: match pages in priority order. Usage: crawl_11v11.py DIR"""
import gzip, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, Refused, HostStopped
D = sys.argv[1]
F = Fetcher(D, delay=1.3)
B = "https://www.11v11.com"
COMPS = ["uefa-champions-league", "premier-league", "league-championship"]
YEARS = [2027, 2022, 2023, 2024, 2025, 2026]
lists = {}
for c in COMPS:
    for y in YEARS:
        u = f"{B}/competitions/{c}/{y}/matches/"
        time.sleep(1.0)  # big pages: >= 2 s spacing in total
        try:
            st, body = F.get(u, f"11v11/lists/{c}_{y}.html")
        except HostStopped as e:
            print("STOPPED", e, flush=True); sys.exit(1)
        if st != 200 or not body:
            print("list", st, u, flush=True); continue
        ids = sorted(set(re.findall(r'href="(/matches/[^"]+-\d+/)"', body.decode("utf-8", "replace"))))
        lists[(c, y)] = ids
        print("list", c, y, len(ids), flush=True)
order = [("uefa-champions-league", 2027), ("premier-league", 2027)] + \
        [("premier-league", y) for y in (2026, 2025, 2024, 2023, 2022)] + \
        [("uefa-champions-league", y) for y in (2026, 2025, 2024, 2023, 2022)] + \
        [("league-championship", y) for y in (2027, 2026, 2025, 2024, 2023, 2022)]
n = 0
for key in order:
    for path in lists.get(key, []):
        u = B + path
        if u in F.done:
            continue
        try:
            st, body = F.get(u, f"11v11/matches/{key[0]}_{key[1]}/{path.strip('/').split('/')[-1]}.html")
        except HostStopped as e:
            print("STOPPED", e, flush=True); sys.exit(1)
        except Refused as e:
            print("REFUSED", e, flush=True); continue
        except Exception as e:
            print("ERR", type(e).__name__, u, flush=True); time.sleep(5); continue
        n += 1
        if n % 100 == 0:
            print("fetched", n, key, flush=True)
print("DONE", n, flush=True)
