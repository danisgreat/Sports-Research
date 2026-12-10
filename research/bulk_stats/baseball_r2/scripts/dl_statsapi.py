"""statsapi.mlb.com: schedules (results) for all competitions, then game feeds (box score, line score, plays, pitches).
Resumable: every URL is skipped if raw/ and RECEIPTS.csv already hold it. One connection, >=1.0 s gap.
No raw-size cap (the earlier 4 GB stop was lifted by the owner 2026-12-09: data size is unlimited). Stops only on 403/429.
Order: 2026 calendar + 2025-26 winter feeds first (priority queue in main), then older seasons."""
import json, sys, os, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, fetch
B = "https://statsapi.mlb.com/api/v1"
D = 1.0
# competition key -> (sportId, leagueIds)
COMPS = {
 "MLB": (1, "103,104"),
 "WBC": (51, "160"), "WBC26": (51, "160,159"),
 "AAA_IL": (11, "117"), "AAA_PCL": (11, "112"),
 "NCAA_D1": (22, "107"),
 "LMB": (23, "125"),
 "ABL": (17, "595"),
 "LMP": (17, "132"), "LVBP": (17, "135"), "LBPRC": (17, "133"), "LIDOM": (17, "131"), "CARIBBEAN_SERIES": (17, "162"), "AFL": (17, "119"),
}
def months(y0=2021, end=dt.date(2026, 12, 9)):  # owner cutoff 2026-12-09
    for y in range(y0, end.year + 1):
        for m in range(1, 13):
            a = dt.date(y, m, 1)
            if a > end: return
            b = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))
            yield a, min(b, end)
def sched_url(sport, leagues, a, b, comp):
    # MLB: all game types except exhibition noise is kept; hydrate has no odds/tickets
    return f"{B}/schedule?sportId={sport}&leagueId={leagues}&startDate={a}&endDate={b}&hydrate=linescore,decisions,venue,team"
def run_schedules(comps):
    for comp in comps:
        sport, leagues = COMPS[comp]
        for a, b in months():
            if comp == "WBC" and a.year != 2023: continue
            if comp == "WBC" and a.month not in (2, 3, 4): continue
            if comp == "WBC26" and (a.year not in (2025, 2026) or a.month not in (2, 3, 4)): continue  # 2026 WBC + 2025 qualifiers, added 2026-12-09
            if comp in ("MLB", "AAA_IL", "AAA_PCL", "NCAA_D1", "LMB") and a.month in (12, 1): continue
            if comp == "ABL" and a.month in (5, 6, 7, 8, 9): continue
            u = sched_url(sport, leagues, a, b, comp)
            s, body = common.fetch_url(u, delay=D)
            if s != 200: common.log("download_statsapi.log", f"schedule {comp} {a} status {s}")
def games_from_schedules():
    """yields (comp, season, gamePk, gameType, date, status, url_feed) from raw schedules"""
    out = []
    for comp, (sport, leagues) in COMPS.items():
        for a, b in months():
            u = sched_url(sport, leagues, a, b, comp)
            if not common.have(u): continue
            d = json.loads(common.read_raw(u))
            for dd in d.get("dates", []):
                for g in dd["games"]:
                    out.append((comp, g.get("season"), g["gamePk"], g.get("gameType"), g.get("officialDate"), g["status"]["abstractGameState"], g["status"].get("detailedState")))
    return out
def feed_url(pk): return f"https://statsapi.mlb.com/api/v1.1/game/{pk}/feed/live"
def not_found_urls():
    """feed URLs that already answered 404 (no feed exists); not asked again"""
    import csv
    try:
        with open(common.fetch.REC) as f: return {r["url"] for r in csv.DictReader(f) if r["http_status"] == "404"}
    except FileNotFoundError: return set()
def run_feeds(queue):
    n = 0
    nf = not_found_urls()
    for comp, season, pk, gt, date, st, det in queue:
        if st != "Final" or det in ("Postponed", "Cancelled"): continue
        u = feed_url(pk)
        if common.have(u) or u in nf: continue
        try:
            s, b = common.fetch_url(u, delay=D)
        except fetch.Stop as e:
            common.log("download_statsapi.log", f"STOP {e}"); return
        if s != 200: common.log("download_statsapi.log", f"feed {comp} {pk} status {s}")
        n += 1
        if n % 200 == 0: common.log("download_statsapi.log", f"feeds fetched this run: {n} (last {comp} {date})")
def interleave(a, b):
    ia, ib = iter(a), iter(b)
    done_a = done_b = False
    while not (done_a and done_b):
        for it, flag in ((ia, 'a'), (ib, 'b')):
            try: yield next(it)
            except StopIteration:
                if flag == 'a': done_a = True
                else: done_b = True

def run_ref():
    B2 = B
    urls = [f"{B2}/sports", f"{B2}/venues?hydrate=location,fieldInfo"]
    for sp in (1, 11, 17, 22, 23, 31, 32, 51): urls.append(f"{B2}/leagues?sportId={sp}")
    for y in range(2021, 2027):
        for sp in (1, 11, 22, 23, 17, 51, 31, 32):
            urls.append(f"{B2}/teams?sportId={sp}&season={y}")
        urls.append(f"{B2}/standings?leagueId=103,104&season={y}&standingsTypes=regularSeason&hydrate=team")
        urls.append(f"{B2}/standings?leagueId=117,112&season={y}&standingsTypes=regularSeason&hydrate=team")
        urls.append(f"{B2}/standings?leagueId=125&season={y}&standingsTypes=regularSeason&hydrate=team")
        urls.append(f"{B2}/standings?leagueId=595&season={y}&standingsTypes=regularSeason&hydrate=team")
        for grp in ("hitting", "pitching", "fielding"):
            for sp in (1, 11):
                urls.append(f"{B2}/stats?stats=season&group={grp}&playerPool=all&season={y}&sportIds={sp}&limit=5000&gameType=R")
            urls.append(f"{B2}/stats?stats=season&group={grp}&playerPool=all&season={y}&sportIds=1&limit=5000&gameType=P")
            urls.append(f"{B2}/teams/stats?stats=season&group={grp}&season={y}&sportIds=1&gameType=R")
            urls.append(f"{B2}/teams/stats?stats=season&group={grp}&season={y}&sportIds=11&gameType=R")
            for sp in (23, 22, 31, 32): urls.append(f"{B2}/stats?stats=season&group={grp}&playerPool=all&season={y}&sportIds={sp}&limit=5000")
            if y == 2023: urls.append(f"{B2}/stats?stats=season&group={grp}&playerPool=all&season=2023&sportIds=51&limit=5000")
        urls.append(f"{B2}/draft/{y}")
        for a, b in months(y):
            if a.year == y: urls.append(f"{B2}/transactions?startDate={a}&endDate={b}&sportId=1")
    for u in urls:
        try: s, b = common.fetch_url(u, delay=D)
        except fetch.Stop as e: common.log("download_statsapi.log", f"STOP {e}"); return
        if s != 200: common.log("download_statsapi.log", f"ref {u[-100:]} status {s}")
    # rosters and coaches for every MLB team and season
    for y in range(2021, 2027):
        u = f"{B2}/teams?sportId=1&season={y}"
        if not common.have(u): continue
        for tm in json.loads(common.read_raw(u)).get("teams", []):
            for u2 in (f"{B2}/teams/{tm['id']}/roster?rosterType=fullSeason&season={y}", f"{B2}/teams/{tm['id']}/coaches?season={y}"):
                try: s, b = common.fetch_url(u2, delay=D)
                except fetch.Stop as e: common.log("download_statsapi.log", f"STOP {e}"); return
                if s != 200: common.log("download_statsapi.log", f"ref {u2[-80:]} status {s}")
    common.log("download_statsapi.log", "reference done")

def main():
    common.log("download_statsapi.log", "start")
    # stage 1: results for every competition
    run_schedules(["MLB", "WBC", "WBC26", "NCAA_D1", "LMB", "ABL", "AAA_IL", "AAA_PCL", "LMP", "LVBP", "LBPRC", "LIDOM", "CARIBBEAN_SERIES", "AFL"])
    common.log("download_statsapi.log", "schedules done")
    games = games_from_schedules()
    key = lambda g: (g[4] or "", g[2])
    wbc = sorted([g for g in games if g[0] == "WBC"], key=key)
    mlb_post = sorted([g for g in games if g[0] == "MLB" and g[3] in ("F", "D", "L", "W")], key=lambda g: (-int(g[1]), key(g)))
    mlb_reg = sorted([g for g in games if g[0] == "MLB" and g[3] == "R"], key=lambda g: (-int(g[1]), key(g)))
    small_order = ["ABL", "NCAA_D1", "CARIBBEAN_SERIES", "WBC26"]
    big_order = ["LMB", "AAA_IL", "AAA_PCL", "LMP", "LVBP", "LIDOM", "LBPRC", "AFL"]
    gt_ok = ("R", "F", "D", "L", "W", "P", "C", "E", "I", "A")
    small = [g for g in games if g[0] in small_order and g[3] in gt_ok]
    small.sort(key=lambda g: (-int(g[1]), small_order.index(g[0]), key(g)))
    # order: Triple-A (IL + PCL, newest season first), then Liga Mexicana, then winter leagues
    rr = []
    for tier in (("AAA_IL", "AAA_PCL"), ("LMB",), ("LMP", "LVBP", "LIDOM", "LBPRC", "AFL")):
        groups = {}
        for g in games:
            if g[0] in tier and g[3] in gt_ok: groups.setdefault((g[0], g[1]), []).append(g)
        for season in sorted({k[1] for k in groups}, key=lambda s: -int(s)):
            lists = [sorted(groups[(c, season)], key=key) for c in tier if (c, season) in groups]
            while any(lists):
                for l in lists:
                    if l: rr.append(l.pop(0))
    # PRIORITY (owner 2026-12-09): 2026 calendar + 2025-26 winter feeds first
    winter = ("LMP", "LVBP", "LIDOM", "LBPRC", "AFL", "CARIBBEAN_SERIES")
    dkey = lambda g: g[4] or ""
    def pri(g):
        c, d_, gt = g[0], dkey(g), g[3]
        if c == "MLB": return 0 if (d_ >= "2026-01-01" and gt in ("R", "F", "D", "L", "W")) else None
        if gt not in gt_ok: return None
        if c == "LMB" and d_ >= "2026-01-01": return 1
        if c in winter and "2025-09-01" <= d_ < "2026-07-01": return 2
        if c in winter and d_ >= "2026-07-01": return 3
        if d_ >= "2026-01-01": return 0          # AAA, NCAA, ABL 2026 (already complete, cheap check)
        return None
    prio = []
    for tier in range(4):
        grp = {}
        for g in games:
            if pri(g) == tier: grp.setdefault(g[0], []).append(g)
        lists = [sorted(v, key=key) for v in grp.values()]
        while any(lists):
            for l in lists:
                if l: prio.append(l.pop(0))
    run_feeds(prio)
    common.log("download_statsapi.log", "priority queue (2026 + 2025-26 winter) done")
    run_feeds(wbc + mlb_post)
    run_ref()
    run_feeds(mlb_reg)
    run_feeds(small)
    run_feeds(rr)
    # added 2026-12-10: MLB spring-training (S/E) and All-Star (A) games, newest season first (owner: every Final game gets a feed)
    mlb_extra = sorted([g for g in games if g[0] == "MLB" and g[3] in ("S", "E", "A")], key=lambda g: (-int(g[1]), key(g)))
    run_feeds(mlb_extra)
    common.log("download_statsapi.log", "all queued feeds done")
if __name__ == "__main__": main()
