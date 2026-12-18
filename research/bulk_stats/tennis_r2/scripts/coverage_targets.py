"""Coverage audit only (counts of what is saved), writes COVERAGE_TARGETS.csv and data/FRESHNESS.csv. No derived data tables are produced.
Rerun (no network): python3 -I scripts/coverage_targets.py   (10 Dec 2026 version: lower tiers from TennisExplorer, Wikipedia crawl stopped)"""
import csv, gzip, io, os, re, collections, subprocess, sys
R2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.dirname(R2)
def rd(p): return list(csv.DictReader(open(p, encoding="utf-8", newline="")))
m1 = rd(os.path.join(B, "tennis/data/matches.csv"))
ms = rd(os.path.join(R2, "data/match_stats.csv"))
with_stats = collections.defaultdict(set)
for r in ms: with_stats[r["te_match_id"]].add(r["source"])
def comp(r):
    t = r["tier"]; tour = r["tour"]
    if t == "Grand Slam": return {"Australian Open": "Australian Open", "French Open": "Roland-Garros", "Wimbledon": "Wimbledon", "US Open": "US Open"}[r["tournament"]] + f" ({tour})"
    if t == "Tour Finals": return f"{tour} Finals"
    if t.startswith("Masters"): return "ATP Masters 1000"
    if t.startswith("WTA 1000"): return "WTA 1000"
    if t.startswith("500"): return "ATP 500"
    if t.startswith("WTA 500"): return "WTA 500"
    if t.startswith("250"): return "ATP 250"
    if t.startswith("WTA 250"): return "WTA 250"
agg = collections.defaultdict(lambda: [0, 0, 0])   # played, w/ any stats, walkover
for r in m1:
    k = (comp(r), r["season"]); a = agg[k]
    if r["status"] == "walkover_or_unplayed": a[2] += 1
    else:
        a[0] += 1
        if r["match_id"] in with_stats: a[1] += 1
# TML raw (ATP only): Davis Cup level D, United Cup level A
tml = collections.defaultdict(int)
for y in range(2021, 2027):
    p = os.path.join(R2, f"raw/raw.githubusercontent.com_Tennismylife_TML-Database_master_{y}.csv.gz")
    for r in csv.DictReader(io.StringIO(gzip.open(p, "rt", encoding="utf-8", errors="replace").read())):
        pass
        if r["tourney_level"] == "D": tml[("Davis Cup (ATP ties, TML)", str(y))] += 1
        if r["tourney_name"] == "United Cup": tml[("United Cup", str(y))] += 1
# MCP charted
mcp = collections.defaultdict(int)
for g in "mw":
    p = os.path.join(R2, f"raw/raw.githubusercontent.com_JeffSackmann_tennis_MatchChartingProject_master_charting-{g}-matches.csv.gz")
    for r in csv.DictReader(io.StringIO(gzip.open(p, "rt", encoding="utf-8", errors="replace").read())):
        y = r["Date"][:4]; t = r["Tournament"]
        if re.search(r"Davis", t): mcp[("Davis Cup", y)] += 1
        elif re.search(r"BJK", t): mcp[("Billie Jean King Cup", y)] += 1
        elif t.startswith("United Cup"): mcp[("United Cup", y)] += 1
        elif t.startswith("ITF"): mcp[("ITF (men+women)", y)] += 1
        elif re.search(r"Challenger", t): mcp[("ATP Challenger", y)] += 1

# ---- 10 Dec 2026: rebuild TennisExplorer lower-tier tables from cached raw pages (no network), then count
subprocess.run([sys.executable, "-I", os.path.join(R2, "scripts/fetch_te_lower.py"), "2026", "2025", "2024", "2023", "2022", "2021"],
               env=dict(os.environ, TE_PARSE_ONLY="1"), stdout=subprocess.DEVNULL, check=False)
def cgroup(c):
    if c.startswith("WTA 125"): return "WTA 125"
    if c in ("ATP Challenger", "Davis Cup", "United Cup", "Billie Jean King Cup", "ITF"): return c
    return "Other events not in round one (exhibitions, team leagues, Asian Games)"
tel = collections.defaultdict(lambda: dict(ev=0, fetched=0, matches=0, last="", first="", scored=0))
for y in range(2021, 2027):
    pe = os.path.join(R2, f"data/te_lower_events_{y}.csv")
    if not os.path.exists(pe): continue
    for r in rd(pe):
        a = tel[(cgroup(r["competition_class"]), str(y))]; a["ev"] += 1
        if r["http_status"] == "200":
            a["fetched"] += 1; a["matches"] += int(r["matches"] or 0)
            if r["last_date"]: a["last"] = max(a["last"], r["last_date"])
            if r["first_date"]: a["first"] = min(a["first"] or r["first_date"], r["first_date"])
    pm = os.path.join(R2, f"data/te_lower_matches_{y}.csv")
    for r in rd(pm):
        if r["status"] == "scored" and r["date"] <= "2026-12-09": tel[(cgroup(r["competition_class"]), str(y))]["scored"] += 1
last_r1 = collections.defaultdict(str)
for r in m1:
    if r["status"] != "walkover_or_unplayed": last_r1[(comp(r), r["season"])] = max(last_r1[(comp(r), r["season"])], r["date"])
last_tml = collections.defaultdict(str); last_mcp = collections.defaultdict(str)
for y in range(2021, 2027):
    p = os.path.join(R2, f"raw/raw.githubusercontent.com_Tennismylife_TML-Database_master_{y}.csv.gz")
    for r in csv.DictReader(io.StringIO(gzip.open(p, "rt", encoding="utf-8", errors="replace").read())):
        k = ("Davis Cup" if r["tourney_level"] == "D" else "United Cup" if r["tourney_name"] == "United Cup" else "ATP tour-level (TML)", str(y))
        last_tml[k] = max(last_tml[k], r["tourney_date"])
# freshest Match Charting file (refresh of 10 Dec 2026 if present, else the 6 Dec copy)
def mcp_path(g):
    rp = os.path.join(R2, f"raw/refresh_20261210/Tennismylife_TML-Database_master_x")
    cand = os.path.join(R2, f"raw/refresh_20261210/JeffSackmann_tennis_MatchChartingProject_master_charting-{g}-matches.csv.gz")
    return cand if os.path.exists(cand) else os.path.join(R2, f"raw/raw.githubusercontent.com_JeffSackmann_tennis_MatchChartingProject_master_charting-{g}-matches.csv.gz")
mcp2 = collections.defaultdict(int)
for g in "mw":
    for r in csv.DictReader(io.StringIO(gzip.open(mcp_path(g), "rt", encoding="utf-8", errors="replace").read())):
        y = r["Date"][:4]; t = r["Tournament"]
        if not y.isdigit(): continue
        tour = "ATP" if g == "m" else "WTA"
        if re.search(r"Davis", t): k = "Davis Cup"
        elif re.search(r"BJK", t): k = "Billie Jean King Cup"
        elif t.startswith("United Cup"): k = "United Cup"
        elif t.startswith("ITF"): k = "ITF"
        elif re.search(r"Challenger", t): k = "ATP Challenger"
        else: k = {"Australian Open": "Slams", "Roland Garros": "Slams", "Wimbledon": "Slams", "US Open": "Slams"}.get(t, "other charted")
        mcp2[(k, y)] += 1
        last_mcp[(k, y)] = max(last_mcp[(k, y)], r["Date"])
mcp = mcp2
LAST_MCP_ALL = max(max(v for v in last_mcp.values()), "")
wk = collections.defaultdict(int)

out = []
SEAS = ["2026", "2025", "2024", "2023", "2022", "2021"]
STATSRC = "results: round one TennisExplorer (tennis/data/matches.csv, tier inferred); stats: TML-Database (ATP) + Match Charting Project sample"
fresh = []
for c in sorted({k[0] for k in agg}, key=lambda x: (not x.endswith(("(ATP)", "(WTA)")), x)):
    for y in SEAS:
        p, s, w = agg.get((c, y), [0, 0, 0])
        tour = "WTA" if "WTA" in c else "ATP"
        if p == 0:
            out.append([c, y, "none", 0, "", "no matches in round one for this competition-season", "none"]); continue
        ld = last_r1.get((c, y), "")
        fresh.append([c, y, "results (TennisExplorer, round one)", p, ld])
        gap = f"match stats for {s} of {p} played matches ({s*100//p}%); {w} walkovers/unplayed excluded; last result date saved {ld}"
        if s < p:
            gap += ("; ATP: TML on GitHub stopped 17 Jan 2026 (re-checked 10 Dec, unchanged), no other permitted source" if tour == "ATP" and y == "2026" else
                    "; WTA: no full permitted stats source (only Match Charting sample)" if tour == "WTA" else "")
        out.append([c, y, "complete" if s * 100 >= p * 95 else "partial", p, STATSRC, gap,
                    "none (no further stats source permitted)" if s < p else "none"])
def tml_n(k, y): return tml[(k, y)]
for y in SEAS:
    for g, tmlk, mk in (("Davis Cup", "Davis Cup (ATP ties, TML)", "Davis Cup"), ("United Cup", "United Cup", "United Cup"), ("Billie Jean King Cup", None, "Billie Jean King Cup")):
        a = tel[(g, y)]; n_tml = tml[(tmlk, y)] if tmlk else 0; mc = mcp[(mk, y)]
        exists = not (g == "United Cup" and y in ("2021", "2022"))
        if not exists:
            out.append([g if g != "Davis Cup" else "Davis Cup (men, rubbers)", y, "none", 0, "", "event did not exist (ATP Cup in 2021-22)", "none"]); continue
        status = "partial" if (a["fetched"] or n_tml) else "none"
        lastd = max([a["last"], ""]) 
        gap = (f"TennisExplorer results (scores only, no serve/return stats) {a['scored']} matches, last date {a['last'] or 'n/a'}, {a['fetched']} of {a['ev']} event pages fetched; "
               f"stats rows: TML {n_tml} (ATP side, TML ends 17 Jan 2026), Match Charting {mc} (last charted {last_mcp.get((mk, y), 'n/a')}); doubles/mixed rubbers and women's/mixed ties only where TennisExplorer lists them")
        out.append([g if g != "Davis Cup" else "Davis Cup (men, rubbers)", y, status, a["scored"] if a["scored"] else n_tml,
                    "TennisExplorer results pages (ALLOWED); TML-Database level D/United Cup rows with stats; Match Charting Project", gap,
                    "crawl running: scripts/run_te_lower.sh" if a["fetched"] < a["ev"] or not a["ev"] else "none (no stats source for 2026 permitted)"])
        fresh.append([g, y, "results (TennisExplorer)", a["scored"], a["last"]])
        if n_tml: fresh.append([g, y, "match stats (TML)", n_tml, last_tml.get((("Davis Cup" if g == "Davis Cup" else g), y), "")])
    for g, lbl in (("ATP Challenger", "ATP Challenger"), ("WTA 125", "WTA 125 (inferred from prize 100-130k draw 32; TE does not label it)"), ("ITF", "ITF women (TE lists women only; no ITF men calendar on TE)")):
        a = tel[(g, y)]; mc = mcp[(g, y)]
        status = "none" if not a["fetched"] else ("partial" if (a["fetched"] < a["ev"] or True) else "complete")
        gap = (f"results/scores only (no serve/return stats): {a['scored']} scored matches from {a['fetched']} of {a['ev']} events fetched, last date {a['last'] or 'n/a'}; "
               f"Match Charting {mc}; official feeds atptour/itftennis/wtatennis API/flashscore/sofascore refused or RULES_UNKNOWN")
        if g == "ITF": gap += "; ITF men: none (TennisExplorer has no ITF men calendar, official ITF site RULES_UNKNOWN/unreachable)"
        out.append([lbl, y, status, a["scored"], "TennisExplorer tournament pages (ALLOWED, odds removed before storage)", gap,
                    "crawl running: scripts/run_te_lower.sh" if a["fetched"] < a["ev"] or not a["ev"] else "none beyond TennisExplorer"])
        fresh.append([g, y, "results (TennisExplorer)", a["scored"], a["last"]])
for y in SEAS:
    for k in ["Grand Slams", "ATP/WTA Finals", "ATP Tour events (Masters/500/250)", "WTA Tour events (1000/500/250)"]:
        out.append([f"Wikipedia raw pages: {k}", y, "partial" if wk[(k, y)] else "none", wk[(k, y)], "en.wikipedia.org/wiki/ raw HTML (script ALLOWED), saved 9 Dec 2026 before the stop",
                    "page count, not matches; crawl stopped by HTTP 429 on 9 Dec 2026 (STOPPED_HOSTS.txt); remaining pages not fetched", "none until the owner lifts the en.wikipedia.org stop"])
# ---- 10 Dec 2026 gap-fill: WTA official public JSON (api.wtatennis.com), counts of what is saved in official_1210/raw
import json, glob
OFFR = os.path.join(R2, "official_1210", "raw")
def wta_year(y):
    ms_files = glob.glob(os.path.join(OFFR, f"api.wtatennis.com_tennis_tournaments_*_{y}_matches.gz"))
    want = {"S_M": 0, "S_Q": 0, "D": 0, "X": 0}; have = {"S_M": 0, "S_Q": 0, "D": 0, "X": 0}; lastd = ""
    for fp in ms_files:
        m = re.search(r"tournaments_(\d+)_%s_matches" % y, os.path.basename(fp))
        try: d = json.load(gzip.open(fp))
        except Exception: continue
        for x in d.get("matches", []):
            if x.get("MatchState") != "F": continue
            k = "D" if x["DrawMatchType"] == "D" else ("X" if x["DrawMatchType"] == "X" else ("S_M" if x["DrawLevelType"] == "M" else "S_Q"))
            want[k] += 1
            sp = os.path.join(OFFR, f"api.wtatennis.com_tennis_tournaments_{m.group(1)}_{y}_matches_{x['MatchID']}_stats.gz")
            if os.path.exists(sp): have[k] += 1
            if k.startswith("S") or k == "X": lastd = max(lastd, (x.get("MatchTimeStamp") or "")[:10])
    return len(ms_files), want, have, lastd
for y in SEAS:
    nt, want, have, lastd = wta_year(y)
    if not nt:
        out.append(["WTA official API (api.wtatennis.com): tour-level, WTA 125, United Cup", y, "none", 0, "api.wtatennis.com (NO_RULES_FILE)", "not fetched yet", "scripts/run_wta_api.sh"]); continue
    tot_w = want["S_M"] + want["S_Q"] + want["D"] + want["X"]; tot_h = have["S_M"] + have["S_Q"] + have["D"] + have["X"]
    sm = f"main-draw singles stats {have['S_M']}/{want['S_M']}, qualifying singles {have['S_Q']}/{want['S_Q']}, doubles {have['D']}/{want['D']}, mixed {have['X']}/{want['X']}"
    status = "complete" if have["S_M"] >= want["S_M"] and want["S_M"] else "partial"
    out.append(["WTA official API (api.wtatennis.com): tour-level, WTA 125, United Cup", y, status, want["S_M"] + want["S_Q"] + want["D"] + want["X"],
                "api.wtatennis.com public JSON (original source_type): results with set scores/duration + per-match serve/return stats (aces, DFs, 1st serve in/won, points won, break points, service games, per set)",
                f"{nt} tournament match files saved; finished matches {tot_w}; {sm}; last singles date {lastd or 'n/a'}; ITF-level events: lists only, queued last",
                "none" if status == "complete" and have["S_Q"] >= want["S_Q"] and have["D"] >= want["D"] else "running/resume: scripts/run_wta_api.sh"])
# freshness of stats sources
fresh.append(["ATP tour-level + United Cup + Davis Cup stats", "2026", "TML-Database (GitHub) 2026.csv/ongoing_tourneys", 137 + 80, max(last_tml.get(("ATP tour-level (TML)", "2026"), ""), "")])
fresh.append(["Match Charting Project (ATP+WTA charted matches)", "2026", "Sackmann MCP GitHub (refreshed 10 Dec 2026)", sum(v for (k, y), v in mcp.items() if y == "2026"), max(v for (k, y), v in last_mcp.items() if y == "2026")])
with open(os.path.join(R2, "COVERAGE_TARGETS.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["competition", "season", "status", "games_saved", "source", "gap_reason", "next_action"]); w.writerows(out)
with open(os.path.join(R2, "data/FRESHNESS.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["competition_or_class", "season", "what_is_dated", "matches_saved", "last_match_date_saved"]); w.writerows(fresh)
print(len(out), "rows;", len(fresh), "freshness rows")
