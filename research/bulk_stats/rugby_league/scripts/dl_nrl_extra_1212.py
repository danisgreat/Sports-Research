"""nrl.com match-centre JSON ('<matchCentreUrl>data', the same feed as the NRL tables) for the competitions on nrl.com's /draw/data filter list that are NOT in the
first-round tables: Pacific Championships, RL World Cup (men, women), Internationals (men, women), World Club Challenge, NSW Cup, Hostplus Cup (QLD),
NSW Women's Premiership, BMD Premiership, All Stars, Pre-Season Challenge, Women's National Championship ... 2021-2026 (gap fill 12 Dec 2026).
robots ALLOWED (audited per request by gapx). Draw pages -> rounds -> FullTime matches dated <= 2026-12-09 -> JSON. Resumable (RECEIPTS in raw/nrl_extra_1212).
The nswrl.com.au / qrl.com.au matchCentre URLs are fetched from www.nrl.com (identical path, identical JSON, verified on one NSW Cup match)."""
import sys, json, time, re, urllib.parse
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("rugby_league", "nrl_extra_1212", delay=2.2)
COMPS = [(195, "Pacific Championships"), (196, "Pacific Championships Women"), (131, "Rugby League World Cup"), (157, "Women's Rugby League World Cup"),
         (133, "Internationals"), (135, "Women's Internationals"), (134, "World Club Challenge"), (113, "NSW Cup"), (114, "Hostplus Cup"),
         (162, "NSW Women's Premiership"), (179, "BMD Premiership"), (145, "All Stars"), (169, "Women's All Stars"), (119, "Pre-Season Challenge"),
         (167, "Women's National Championship"), (115, "NRL State Championship"), (130, "Wheelchair RL World Cup"), (148, "Australian Schoolboys"),
         (104, "State of Origin U21s"), (105, "Women's State Of Origin U21")]
SEASONS = (2026, 2025, 2024, 2023, 2022, 2021)
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
try:
    for c, name in COMPS:
        urls = []
        for s in SEASONS:
            st, b, _ = F.get(f"https://www.nrl.com/draw/data?competition={c}&season={s}")
            if st != 200: log(name, s, "draw", st); continue
            d = json.loads(b)
            if d.get("selectedCompetitionId") != c: log(name, s, "competition not served (selected %s)" % d.get("selectedCompetitionId")); continue
            rounds = [r["value"] for r in d.get("filterRounds", [])]
            n0 = len(urls)
            for r in (sorted(rounds) if rounds else [None]):
                d2 = d
                if r is not None:
                    st, b, _ = F.get(f"https://www.nrl.com/draw/data?competition={c}&season={s}&round={r}")
                    if st != 200: continue
                    d2 = json.loads(b)
                for fx in d2.get("fixtures", []):
                    if fx.get("type") == "Match" and fx.get("matchState") == "FullTime" and fx.get("matchCentreUrl"):
                        path = urllib.parse.urlparse(fx["matchCentreUrl"]).path
                        if path.startswith("/draw/"): urls.append((s, "https://www.nrl.com" + path + "data", fx["matchCentreUrl"].rstrip("/") + "/data" if not fx["matchCentreUrl"].startswith("/") else None))
            log(name, s, "rounds", len(rounds), "fulltime matches", len(urls) - n0)
        urls = list({x[1]: x for x in urls}.values()); k = 0
        for s, u, orig in urls:
            st, b, _ = F.get(u); k += 1
            if st == 404 and orig and orig.startswith("https://") and not orig.startswith("https://www.nrl.com"):
                st, b, _ = F.get(orig)  # same match-centre JSON on the competition's own host (nswrl.com.au / qrl.com.au), robots audited by gapx
            if st != 200: log("FAIL", st, u)
            if k % 50 == 0: log(name, "fetched", k, "/", len(urls))
        log(name, "done", len(urls))
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e)); sys.exit(0)
log("finished")
