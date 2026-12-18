"""Rugby Europe official site (www.rugbyeurope.eu; server-rendered HTML; robots allows; terms read 12 Dec 2026: no automated-access
clause, general no-commercial-use / personal-use-with-credit). Seasons 2021-22 .. 2026-27 from /competition-archives/ + /competitions/.
Stage 1 competition pages, stage 2 their match pages (XV competitions first, then sevens). Resumable (raw/reurope_1212/RECEIPTS.csv).
Cap: 6000 pages. Usage: dl_rugbyeurope_1212.py"""
import sys, re, gzip, csv, os, time
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
ROOT = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/rugby_r2"
f = gapx.Fetcher("rugby_r2", "reurope_1212", delay=2.3)
BASE = "https://www.rugbyeurope.eu"
SEASONS = ("season-202122", "season-2223", "season-2324", "season-2425", "season-2526", "season-2627")
def links(url):
    st, body, _ = f.get(url)
    if st != 200: return None
    return sorted(set(re.findall(r'href="(/competitions/[^"#]+)"', body.decode("utf8", "replace"))))
comps = set()
for u in (BASE + "/competition-archives/", BASE + "/competitions/"):
    for h in links(u) or []:
        if h.split("/")[2] in SEASONS: comps.add(h)
print("competition links:", len(comps), flush=True)
is7 = lambda h: "7s" in h or "sevens" in h or "beach" in h
order = sorted(comps, key=lambda h: (is7(h), h))
matches = {}
for h in order:
    ls = links(BASE + h)
    if ls is None: print("comp fail", h, flush=True); continue
    for m in ls:
        if m.startswith(h) and m != h and re.search(r"-v-", m.rsplit("/", 2)[-2]): matches[m] = h
    print("comp", h, "matches so far", len(matches), flush=True)
with open(ROOT + "/gap_1212/data/_reurope_match_index.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["match_path", "competition_path"]); w.writerows(sorted(matches.items()))
todo = sorted(matches, key=lambda m: (is7(m), m))[:6000]
print("match pages to fetch:", len(todo), flush=True)
for n, m in enumerate(todo, 1):
    try: st, body, _ = f.get(BASE + m, max_hops=2)
    except gapx.Refused as e: print("REFUSED", m, flush=True); continue
    if st != 200: print("FAIL", m, st, flush=True)
    if n % 100 == 0: print("progress", n, "/", len(todo), flush=True)
print("DONE", flush=True)
