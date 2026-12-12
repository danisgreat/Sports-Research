#!/usr/bin/env python3
"""WTA official public JSON (api.wtatennis.com, robots NO_RULES_FILE, no key/login: the endpoints wtatennis.com's own pages call).
Phases per year (2026 first): tournaments list -> /tennis/tournaments/{id}/{year}/matches -> per-match /stats (singles).
Then doubles stats, then ITF-level lists+matches. Resumable (RECEIPTS in official_1210/), one connection, >= 2.2 s.
Stops on first 403/429/challenge. Data cutoff 2026-12-09. Never reads odds (none in these feeds)."""
import sys, os, json, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "gap_common"))
from gapfetch import Gap
ROOT = os.path.join(HERE, "..", "official_1210")
os.makedirs(ROOT, exist_ok=True)
g = Gap(ROOT, delay=2.2)
g.stopfile = os.path.join(ROOT, "..", "STOPPED_HOSTS.txt")
g.stopped_hosts.add("www.wtatennis.com")
API = "https://api.wtatennis.com"
CUT = "2026-12-09"
errs = 0

def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)

def get(url):
    global errs
    if url in g.f.done:
        return 200, open_done(url)
    if g.f.status.get(url) in ("404", "400"):
        return 404, b""
    st, b = g.get(url)
    if st is None:
        if b in (b"STOPPED", b"STOPPED_HOST", b"CHALLENGE") or b.startswith(b"AUDIT_"):
            log("HOST STOPPED/REFUSED", b); sys.exit(2)
        errs += 1
        if errs >= 8:
            log("too many errors, sleeping 120"); time.sleep(120); errs = 0
        return None, b""
    errs = 0
    return st, b

def open_done(url):
    import gzip
    return gzip.open(os.path.join(ROOT, g.f.done[url])).read()

def tournaments(year, exclude_itf=True):
    out, page = [], 0
    while True:
        u = f"{API}/tennis/tournaments/?page={page}&pageSize=100{'&excludeLevels=ITF' if exclude_itf else ''}&from={year}-01-01&to={year}-12-31"
        st, b = get(u)
        if st != 200: break
        d = json.loads(b); out += d["content"]
        if len(d["content"]) < 100 or len(out) >= d["pageInfo"]["numEntries"]: break
        page += 1
    return out

def matches(t):
    u = f"{API}/tennis/tournaments/{t['tournamentGroup']['id']}/{t['year']}/matches"
    st, b = get(u)
    if st != 200: return []
    return json.loads(b).get("matches", [])

def do_year(year, stats_types=("S",), itf=False, levels=("M", "Q", "X")):
    ts = [t for t in tournaments(year, exclude_itf=not itf) if t["startDate"] <= CUT and (itf == (t["tournamentGroup"]["level"] == "ITF") or itf is None)]
    if itf:
        ts = [t for t in ts if t["tournamentGroup"]["level"] == "ITF"]
    log(year, "tournaments", len(ts), "itf" if itf else "")
    allm = []
    for t in ts:
        ms = matches(t)
        for m in ms: allm.append((t, m))
    log(year, "matches listed", len(allm))
    if itf: return
    n = 0
    for t, m in allm:
        if m.get("MatchState") != "F" or m.get("DrawMatchType") not in stats_types or m.get("DrawLevelType") not in levels: continue
        u = f"{API}/tennis/tournaments/{t['tournamentGroup']['id']}/{t['year']}/matches/{m['MatchID']}/stats"
        st, _ = get(u); n += 1
        if n % 100 == 0: log(year, "stats requested", n)
    log(year, "stats done", n)

if __name__ == "__main__":
    years = [2026, 2025, 2024, 2023, 2022, 2021]
    for y in years:   # results first: tournament lists + every match list for all years (about 125 events a year), then the stats passes
        for t in [t for t in tournaments(y) if t["startDate"] <= CUT]: matches(t)
        log(y, "match lists saved")
    for y in years: do_year(y, ("S", "X"), levels=("M", "X"))   # main-draw singles (+mixed) first, newest year first
    for y in years: do_year(y, ("S",), levels=("Q",))           # then qualifying singles
    for y in years: do_year(y, ("D",), levels=("M", "Q"))       # then doubles
    for y in years: do_year(y, ("S",), itf=True)
    log("ALL DONE")
