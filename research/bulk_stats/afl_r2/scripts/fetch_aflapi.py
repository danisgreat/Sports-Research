#!/usr/bin/env python3
"""aflapi.afl.com.au /afl/v2 public JSON (robots NO_RULES_FILE; no key/token; the fixture/results feed afl.com.au pages use).
competitions -> compSeasons -> matches (fixture + results: teams, goals/behinds/total, venue, UTC start, status, round).
Only competitions with 2021-2026 seasons. api.afl.com.au (match stats, 403) is NOT touched. One connection, 2.2 s."""
import sys, os, json, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "gap_common"))
from gapfetch import Gap
ROOT = os.path.join(HERE, "..", "official_1210"); os.makedirs(ROOT, exist_ok=True)
g = Gap(ROOT, delay=2.2); g.stopfile = os.path.join(ROOT, "..", "STOPPED_HOSTS.txt")
A = "https://aflapi.afl.com.au/afl/v2"
import gzip
def get(u):
    if u in g.f.done: return 200, gzip.open(os.path.join(ROOT, g.f.done[u])).read()
    if g.f.status.get(u) in ("404", "400"): return 404, b""
    st, b = g.get(u)
    if st is None:
        print("STOP/ERR", u, b, flush=True)
        if b in (b"STOPPED", b"STOPPED_HOSTS", b"STOPPED_HOST", b"CHALLENGE"): sys.exit(2)
    return st, b
def pages(path, key, size=100):
    out, p = [], 0
    sep = "&" if "?" in path else "?"
    while True:
        st, b = get(f"{A}{path}{sep}page={p}&pageSize={size}")
        if st != 200: return out
        d = json.loads(b); out += d.get(key, [])
        if p + 1 >= d["meta"]["pagination"]["numPages"]: return out
        p += 1
comps = pages("/competitions", "competitions")
print(len(comps), "competitions", flush=True)
for c in comps:
    seasons = pages(f"/competitions/{c['id']}/compseasons", "compSeasons")
    want = [s for s in seasons if re.search(r"\b(202[1-6])\b", (s.get("name") or "") + " " + (s.get("shortName") or ""))]
    print(c["id"], c["name"], len(seasons), "seasons;", len(want), "in 2021-26", flush=True)
    for s in want:
        ms = pages(f"/matches?competitionId={c['id']}&compSeasonId={s['id']}", "matches")
        print("  ", s["name"], len(ms), "matches", flush=True)
print("DONE", flush=True)
