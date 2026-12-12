#!/usr/bin/env python3
"""superleague.co.uk (robots ALLOWED for the exact paths): match centre season page -> week lists (the page's own htmx GET
?week=ID&cat=men&compId=1&seasonId=X) -> /match-centre/report/<id> (server-rendered line-ups, events, per-player Opta stats
T TA TK MT MI TB AT C M AG CB DR E FT G MG OF P DG KGP YC RC). Men's Super League 2026..2021. One connection, 2.5 s.
Stops on first 403/429/challenge. Predictions widgets on the pages are labels only and are never parsed."""
import sys, os, re, gzip
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "gap_common"))
from gapfetch import Gap
ROOT = os.path.join(HERE, "..", "official_1210"); os.makedirs(ROOT, exist_ok=True)
g = Gap(ROOT, delay=2.5); g.stopfile = os.path.join(ROOT, "..", "STOPPED_HOSTS.txt")
S = "https://www.superleague.co.uk"
SEASONS = {2026: 565, 2025: 528, 2024: 485, 2023: 445, 2022: 405, 2021: 354}
def get(u):
    if u in g.f.done: return 200, gzip.open(os.path.join(ROOT, g.f.done[u])).read()
    if g.f.status.get(u) in ("404", "400"): return 404, b""
    st, b = g.get(u)
    if st is None and b in (b"STOPPED", b"STOPPED_HOST", b"CHALLENGE") or (st is None and b.startswith(b"AUDIT_")):
        print("STOP", u, b, flush=True); sys.exit(2)
    return st, b
reports = {}
for y, sid in SEASONS.items():
    st, b = get(f"{S}/match-centre?compId=1&seasonId={sid}&teamId=&filter=matches&cat=men")
    if st != 200: print(y, "season page", st, flush=True); continue
    t = b.decode("utf8", "ignore")
    weeks = re.findall(r'data-week="(\d+)"', t)
    rs = set(re.findall(r'href="/match-centre/report/(\d+)"', t))
    for w in weeks:
        st, b = get(f"{S}/match-centre?week={w}&cat=men&compId=1&seasonId={sid}")
        if st == 200: rs |= set(re.findall(r'href="/match-centre/report/(\d+)"', b.decode("utf8", "ignore")))
    reports[y] = sorted(rs)
    print(y, "weeks", len(weeks), "reports", len(rs), flush=True)
for y in SEASONS:
    n = 0
    for r in reports.get(y, []):
        get(f"{S}/match-centre/report/{r}"); n += 1
        if n % 50 == 0: print(y, "reports fetched", n, flush=True)
    print(y, "done", n, flush=True)
print("DONE", flush=True)
