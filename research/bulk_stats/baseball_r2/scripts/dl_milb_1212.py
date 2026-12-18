"""MiLB (Double-A, High-A, Single-A, Rookie/complex/DSL), independent leagues (non-LMB), MLB Draft League, Appalachian, Cape Cod,
Futures Game, 18U-amateur: statsapi.mlb.com schedules, then game feeds. Gap fill 12 Dec 2026. Resumable (RECEIPTS in raw/milb_1212).
Audited by gapx per request (statsapi.mlb.com NO_RULES_FILE). >= 2.0 s between requests, one connection, stop host on 403/429.
Compact save: boxscore players' seasonStats, boxscore topPerformers and liveData.leaders are removed BY NAME before saving (derived
season rates / model scores); everything else is kept as received. Receipt sha256/bytes are of the body as received.
Stops (exit 2) if free disk < 3.5 GB. Exit 0 when the queue is finished."""
import sys, os, json, csv, shutil, time, datetime as dt, collections
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
FOLDER = "baseball_r2"; SUB = "milb_1212"
BR = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2"
SPORTS = [51, 12, 13, 14, 16, 21, 22, 23, 6005, 586, 509, 510]
HYD = "hydrate=linescore,decisions,venue,team"
END = dt.date(2026, 12, 9)
MIN_FREE = 3.5 * 1024 ** 3
SKIP_LEAGUES = {125}  # Liga Mexicana: already held (baseball_r2 statsapi)
LOG = os.path.join(BR, "milb_dl_1212.log")
def log(m):
    with open(LOG, "a") as f: f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + m + "\n")
def compact(body):
    try:
        d = json.loads(body)
        bx = d["liveData"]["boxscore"]
        for side in ("away", "home"):
            for p in bx["teams"][side]["players"].values(): p.pop("seasonStats", None)
        bx.pop("topPerformers", None); d["liveData"].pop("leaders", None)
        return json.dumps(d, separators=(",", ":"), ensure_ascii=False).encode()
    except Exception:
        return body
def months():
    y, m = 2021, 1
    while dt.date(y, m, 1) <= END:
        a = dt.date(y, m, 1); b = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
        yield a, min(b, END)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
def sched_url(sp, a, b): return f"https://statsapi.mlb.com/api/v1/schedule?sportId={sp}&startDate={a}&endDate={b}&{HYD}"
def feed_url(pk): return f"https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live"
def held_or_404():
    s = set()
    for p in (os.path.join(BR, "RECEIPTS.csv"),):
        for r in csv.DictReader(open(p, newline="")):
            if r["http_status"] in ("200", "404") and "/feed/live" in r["url"]: s.add(r["url"])
    return s
def disk_ok():
    return shutil.disk_usage("/tmp").free > MIN_FREE
def main():
    f = gapx.Fetcher(FOLDER, SUB, delay=2.0, source_type="original", transform=compact)
    # stage 1: schedules
    for sp in SPORTS:
        for a, b in months():
            if sp in (12, 13, 14, 16) and a.month in (12, 1): continue
            if sp in (586, 509, 510) and a.month in (12, 1, 2): continue
            u = sched_url(sp, a, b)
            if u in f.done: continue
            try: st, body, _ = f.get(u)
            except (gapx.HostStopped, gapx.Refused) as e: log(f"STOP schedule {e}"); return 2
            if st != 200: log(f"schedule {sp} {a} status {st}")
    log("schedules done")
    # queue
    skip = held_or_404()
    nf = set()
    for r in csv.DictReader(open(f.receipts, newline="")):
        if r["http_status"] == "404" and "/feed/live" in r["url"]: nf.add(r["url"])
    games = {}
    for sp in SPORTS:
        for a, b in months():
            u = sched_url(sp, a, b)
            if u not in f.done: continue
            d = json.loads(gapx.gzip.open(os.path.join(f.folder, f.done[u])).read())
            for dd in d.get("dates", []):
                for g in dd["games"]:
                    if g["status"]["abstractGameState"] != "Final" or g["status"]["detailedState"] in ("Postponed", "Cancelled"): continue
                    lg = (g["teams"]["home"]["team"].get("league") or {}).get("id")
                    if lg in SKIP_LEAGUES: continue
                    pk = g["gamePk"]; fu = feed_url(pk)
                    if fu in skip or fu in nf: continue
                    games.setdefault(pk, (int(g.get("season") or 0), sp, lg, g.get("officialDate") or "", pk))
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for pk, (season, sp, lg, date, _) in games.items(): by[season][(sp, lg)].append((date, pk))
    order = []
    for season in sorted(by, reverse=True):
        lists = [sorted(v) for k, v in sorted(by[season].items(), key=lambda kv: -len(kv[1]))]
        while any(lists):
            for l in lists:
                if l: order.append(l.pop(0)[1])
    log(f"queue {len(order)} games")
    n = 0
    for pk in order:
        u = feed_url(pk)
        if u in f.done: continue
        if n % 50 == 0 and not disk_ok(): log("STOP low disk"); return 2
        try: st, body, _ = f.get(u)
        except (gapx.HostStopped, gapx.Refused) as e: log(f"STOP feed {e}"); return 2
        n += 1
        if st != 200: log(f"feed {pk} status {st}")
        if n % 200 == 0: log(f"feeds fetched this run {n}; free GB {shutil.disk_usage('/tmp').free/1024**3:.1f}")
    log("all queued feeds done")
    return 0
if __name__ == "__main__": sys.exit(main())
