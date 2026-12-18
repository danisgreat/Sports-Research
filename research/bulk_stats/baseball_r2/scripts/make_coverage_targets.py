"""COVERAGE_TARGETS.csv from the built tables (games.csv = schedule rows, game_details.csv = feeds that were parsed). One row per target competition and season.
status: complete = every Final (not postponed/cancelled) game with a schedule row has a feed in the tables; partial = some; none = no game feed (or no game played)."""
import csv, gzip, os, sys, collections, datetime
csv.field_size_limit(1 << 28)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, "data")
CUTOFF = "2026-12-09"
def opn(n):
    p = os.path.join(D, n)
    return gzip.open(p + ".gz", "rt", encoding="utf-8", newline="") if os.path.exists(p + ".gz") else open(p, encoding="utf-8", newline="")
fin = {}      # (comp, season, pk) -> game_type, date
for r in csv.DictReader(opn("games.csv")):
    if r["status"] == "Final" and r["detailed_state"] not in ("Postponed", "Cancelled") and (r["game_date_local"] or "") <= CUTOFF:
        fin[(r["competition"], r["season"], r["game_pk"])] = (r["game_type"], r["game_date_local"])
feeds = set()
for r in csv.DictReader(opn("game_details.csv")): feeds.add((r["competition"], r["season"], r["game_pk"]))
# feed URLs answered 404 (none expected)
nf = set()
for r in csv.reader(open(os.path.join(ROOT, "RECEIPTS.csv"))):
    if len(r) > 2 and r[2] == "404" and "/feed/live" in r[0]: nf.add(r[0].split("/game/")[1].split("/")[0])
GTN = {"S": "spring-training", "E": "exhibition", "A": "all-star", "R": "regular", "F": "postseason", "D": "postseason", "L": "postseason", "W": "postseason", "C": "postseason", "P": "postseason"}
per = collections.defaultdict(lambda: {"final": 0, "saved": 0, "miss": collections.Counter(), "nf": 0, "last": ""})
for k, (gt, d) in fin.items():
    p = per[(k[0], k[1])]; p["final"] += 1; p["last"] = max(p["last"], d or "")
    if k in feeds: p["saved"] += 1
    else:
        p["miss"][GTN.get(gt, "other-" + gt)] += 1
        if k[2] in nf: p["nf"] += 1
def sl(s, winter): s = int(s); return f"{s}-{(s + 1) % 100:02d}" if winter else str(s)
SM = "statsapi.mlb.com sportId %s"
CFG = [  # label, comp key, source text, winter?, seasons
 ("MiLB Triple-A International League", "AAA_IL", SM % "11 league 117", False, range(2021, 2027)),
 ("MiLB Triple-A Pacific Coast League", "AAA_PCL", SM % "11 league 112", False, range(2021, 2027)),
 ("MLB", "MLB", "statsapi.mlb.com schedule + feed/live (box score, lineups, officials, weather, plays, pitches); Statcast, Retrosheet and FanGraphs tables as extras", False, range(2021, 2027)),
 ("NCAA D-I baseball", "NCAA_D1", "statsapi.mlb.com sportId 22 (statsapi itself lists only a subset of D-I games)", False, range(2021, 2027)),
 ("Liga Mexicana (LMB)", "LMB", SM % "23 league 125", False, range(2021, 2027)),
 ("Australian Baseball League", "ABL", SM % "17 league 595", True, range(2020, 2027)),
 ("Arizona Fall League", "AFL", SM % "17 league 119", True, range(2021, 2027)),
 ("Caribbean Series", "CARIBBEAN_SERIES", SM % "17 league 162", True, range(2020, 2026)),
 ("Puerto Rico LBPRC", "LBPRC", SM % "17 league 133", True, range(2020, 2027)),
 ("LIDOM (Dominican)", "LIDOM", SM % "17 league 131", True, range(2020, 2027)),
 ("Mexican Pacific League (LMP)", "LMP", SM % "17 league 132", True, range(2020, 2027)),
 ("Venezuela LVBP", "LVBP", SM % "17 league 135", True, range(2020, 2027)),
]
out = []
def add(label, season, status, saved, source, gap, nxt): out.append([label, season, status, saved, source, gap, nxt])
for label, comp, src, winter, seasons in CFG:
    for s in seasons:
        p = per.get((comp, str(s)))
        sname = sl(s, winter)
        inprog = winter and s == 2026
        if inprog: sname += " (in progress)"
        notes = []
        if winter and s == 2020: notes.append("only games played from 2021-01-01 are in scope (earlier part of the 2020-21 season is before 2021)")
        if inprog: notes.append(f"season still being played; schedule fetched 2026-12-10 for dates up to {CUTOFF} (owner cutoff); rerun scripts/dl_statsapi.py + scripts/rebuild_all.sh to add later finals")
        if comp == "MLB" and p: pass
        if not p or p["final"] == 0:
            if comp == "ABL" and s == 2021: add(label, sname, "none", 0, src, "season not played (statsapi lists no games)", "none")
            else: add(label, sname, "none", 0, src, "; ".join(["no Final games listed in the schedule"] + notes), "none")
            continue
        miss = p["final"] - p["saved"]
        st = "complete" if miss == 0 else ("none" if p["saved"] == 0 else "partial")
        gap = []
        if miss:
            parts = ", ".join(f"{v} {k}" for k, v in sorted(p["miss"].items()))
            if not (set(p["miss"]) & {"regular", "postseason"}): gap.append("every regular-season and postseason Final game has its feed")
            gap.append(f"{miss} of {p['final']} Final games have a schedule row but no feed in the tables ({parts}); " + (f"{p['nf']} returned 404" if p["nf"] else "none returned 404, they are queued/not yet downloaded"))
        gap += notes
        if comp == "NCAA_D1": gap.append("statsapi lists only the D-I games it carries, not all D-I games")
        add(label, sname, st, p["saved"], src, "; ".join(gap), "resume: python3 -I scripts/dl_statsapi.py then scripts/rebuild_all.sh" if miss else ("rerun dl_statsapi.py + rebuild_all.sh to add new finals" if inprog else "none"))
# WBC
for label, comp, s, src in (("World Baseball Classic", "WBC", 2023, "statsapi.mlb.com sportId 51 league 160"), ("World Baseball Classic 2026 qualifiers (2025)", "WBC26", 2025, "statsapi.mlb.com sportId 51 league 159"), ("World Baseball Classic 2026", "WBC26", 2026, "statsapi.mlb.com sportId 51 league 160")):
    pass
for comp, s, label, src in (("WBC", "2023", "World Baseball Classic", "statsapi.mlb.com sportId 51 league 160"), ("WBC26", "2025", "World Baseball Classic 2026 qualifiers", "statsapi.mlb.com sportId 51 league 159"), ("WBC26", "2026", "World Baseball Classic", "statsapi.mlb.com sportId 51 league 160")):
    p = per.get((comp, s))
    if not p: add(label, s, "none", 0, src, "no Final games listed", "none"); continue
    miss = p["final"] - p["saved"]
    add(label, s, "complete" if miss == 0 else ("none" if p["saved"] == 0 else "partial"), p["saved"], src, "" if miss == 0 else f"{miss} of {p['final']} Final games without feed", "none" if miss == 0 else "resume: python3 -I scripts/dl_statsapi.py then scripts/rebuild_all.sh")
# no permitted game-level source
RECHECK = ("Re-checked 2026-12-10: statsapi.mlb.com schedule for sportId 31 (leagues 545, 546), 32 (league 161), 51 (CPBL league 552, Premier12-type leagues 580 and 475, Japan All-Star 420) returns 0 games; "
           "npb.jp, koreabaseball.com, cpbl.com.tw, mykbostats.com, wbsc.org, premier12.wbsc.org fail ml.source_audit (RULES_UNKNOWN, host unreachable from this container) so are refused; "
           "en.wikipedia.org is on the shared stopped-hosts list (HTTP 429 on 2026-12-09, tennis crawl): any further Wikipedia page is BLOCKED (host stopped), only pages already saved are used; "
           "raw.githubusercontent.com (NO_RULES_FILE) has Retrosheet/Chadwick for MLB only and no NPB/KBO/CPBL/Premier12 dataset could be identified; no workaround files added")
WS = {}
for r in csv.DictReader(open(os.path.join(D, "wiki_series_games.csv"), encoding="utf-8")): WS[(r["competition"], r["season"])] = WS.get((r["competition"], r["season"]), 0) + 1
for lab, key, src in (("NPB (Japan)", "NPB", "en.wikipedia.org season/series pages + fangraphs.com season player tables"), ("KBO (Korea)", "KBO", "en.wikipedia.org season/series pages + fangraphs.com season player tables"), ("CPBL (Taiwan)", "CPBL", "en.wikipedia.org season/series pages (fangraphs has no CPBL table)")):
    for s in range(2026, 2020, -1):
        n = WS.get((key, str(s)), 0)
        extra = f"; Wikipedia gives {n} postseason series game results (score, venue, attendance; wiki_series_games.csv), not counted as saved game feeds" if n else ""
        add(lab, str(s), "none", 0, src, "No permitted game-level source (regular-season games, box scores, play-by-play). " + RECHECK + extra, "none")
n12 = sum(v for (c, s), v in WS.items() if c in ("PREMIER12", "Premier12"))
add("WBSC Premier12", "2024", "none", 0, "en.wikipedia.org pages 2024 WBSC Premier12 (+groups, super round, knockout, rosters) saved as raw", "No game-level source: " + RECHECK + (f"; Wikipedia gives {n12} game results (wiki_series_games.csv), not counted as saved game feeds" if n12 else ""), "none")
with open(os.path.join(ROOT, "COVERAGE_TARGETS.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["competition", "season", "status", "games_saved", "source", "gap_reason", "next_action"]); w.writerows(out)
c = collections.Counter(r[2] for r in out); print(len(out), dict(c))
