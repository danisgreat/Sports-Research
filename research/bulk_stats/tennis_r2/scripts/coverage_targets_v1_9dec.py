"""Coverage audit only (counts of what is saved), writes COVERAGE_TARGETS.csv. No derived data tables are produced."""
import csv, gzip, io, os, re, collections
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
# Wikipedia pages saved (HTTP 200) from RECEIPTS + index
idx = {r["url"]: r for r in rd(os.path.join(R2, "data/wiki_index.csv"))} if os.path.exists(os.path.join(R2, "data/wiki_index.csv")) else {}
ok = {r["url"] for r in rd(os.path.join(R2, "RECEIPTS.csv")) if r["http_status"] == "200"}
wk = collections.defaultdict(int)
for u, r in idx.items():
    if u not in ok: continue
    y, t, f = r["year"], r["title"], r["found_on"]
    if re.search(r"Davis_Cup", t): k = "Davis Cup"
    elif re.search(r"Billie_Jean_King_Cup", t): k = "Billie Jean King Cup"
    elif "United_Cup" in t: k = "United Cup"
    elif f.endswith("ATP_Challenger_Tour"): k = "ATP Challenger"
    elif f.endswith(("125_tournaments", "125K_series")): k = "WTA 125"
    elif "ITF" in f or "ITF" in t: k = "ITF (men+women)"
    elif re.search(r"Australian_Open|French_Open|Wimbledon|US_Open", t): k = "Grand Slams"
    elif re.search(r"ATP_Finals|WTA_Finals", t): k = "ATP/WTA Finals"
    elif f.endswith("ATP_Tour"): k = "ATP Tour events (Masters/500/250)"
    elif f.endswith("WTA_Tour"): k = "WTA Tour events (1000/500/250)"
    else: k = "other"
    wk[(k, y)] += 1
out = []
SEAS = ["2026", "2025", "2024", "2023", "2022", "2021"]
STATSRC = "results: round one TennisExplorer (tennis/data/matches.csv, tier inferred); stats: TML-Database (ATP) + Match Charting Project sample"
for c in sorted({k[0] for k in agg}, key=lambda x: (not x.endswith(("(ATP)", "(WTA)")), x)):
    for y in SEAS:
        p, s, w = agg.get((c, y), [0, 0, 0])
        tour = "WTA" if "WTA" in c else "ATP"
        if p == 0: status = "none"; nxt = "no events found in round one"
        else: status = "complete" if y != "2026" or True else ""
        if p == 0:
            out.append([c, y, "none", 0, "", "no matches in round one for this competition-season", "check Wikipedia pages"]); continue
        gap = f"match stats for {s} of {p} played matches ({s*100//p}%); {w} walkovers/unplayed excluded"
        if s < p:
            gap += ("; ATP: TML on GitHub stopped mid-Jan 2026, no other permitted source" if tour == "ATP" and y == "2026" else
                    "; WTA: no full permitted stats source (only MCP charted sample)" if tour == "WTA" else "")
        out.append([c, y, "complete" if s * 100 >= p * 95 else "partial", p, STATSRC + "; Wikipedia draws saved raw (see wiki rows)", gap,
                    "Wikipedia draw pages downloading (tennis_r2/scripts/run_wiki.sh); no further stats source permitted" if s < p else "none"])
for y in SEAS:
    n = tml[("Davis Cup (ATP ties, TML)", y)]; mc = mcp[("Davis Cup", y)]; wp = wk[("Davis Cup", y)]
    out.append(["Davis Cup (men, rubbers)", y, "partial" if (n or wp) else "none", n, "TML-Database level D (rubbers with stats); MCP charted " + str(mc) + f"; Wikipedia pages {wp}",
                "TML stopped mid-Jan 2026 so no 2026 ties; no results table outside Wikipedia pages" if y == "2026" else "rubbers with serve stats from TML; results beyond ATP-men rubbers only as Wikipedia raw pages",
                "Wikipedia tie pages downloading"])
    n = tml[("United Cup", y)]; mc = mcp[("United Cup", y)]; wp = wk[("United Cup", y)]
    out.append(["United Cup", y, "partial" if (n or wp) else "none", n, f"TML-Database 'United Cup' rows (ATP-side matches, with stats); MCP charted {mc}; Wikipedia pages {wp}",
                "TML covers only Jan 2026 (partial); mixed/WTA side only as Wikipedia raw pages" if y == "2026" else "WTA/mixed rubbers only as Wikipedia raw pages" if y >= "2023" else "event did not exist (ATP Cup instead in 2021-22)",
                "Wikipedia United_Cup pages downloading"])
    mc = mcp[("Billie Jean King Cup", y)]; wp = wk[("Billie Jean King Cup", y)]
    out.append(["Billie Jean King Cup", y, "partial" if wp else "none", 0, f"MCP charted {mc} matches; Wikipedia pages {wp}",
                "no tabular source of ties/rubbers or stats other than Wikipedia raw pages", "Wikipedia BJK pages downloading"])
    for k in ["ATP Challenger", "WTA 125", "ITF (men+women)"]:
        wp = wk[(k, y)]; mc = mcp[(k, y)]
        out.append([k, y, "partial" if wp else "none", 0, f"Wikipedia pages saved {wp}; MCP charted {mc}" if k != "WTA 125" else f"Wikipedia pages saved {wp}",
                    "no permitted results/stats feed (atptour, itftennis, wtatennis API, flashscore, sofascore all refused/RULES_UNKNOWN); Wikipedia raw draw pages only where an event page exists",
                    "Wikipedia pages downloading"])
for y in SEAS:
    for k in ["Grand Slams", "ATP/WTA Finals", "ATP Tour events (Masters/500/250)", "WTA Tour events (1000/500/250)"]:
        out.append([f"Wikipedia raw pages: {k}", y, "partial" if wk[(k, y)] else "none", wk[(k, y)], "en.wikipedia.org/wiki/ raw HTML (script ALLOWED)", "page count, not matches", "continue relaunch loop"])
with open(os.path.join(R2, "COVERAGE_TARGETS.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["competition", "season", "status", "games_saved", "source", "gap_reason", "next_action"]); w.writerows(out)
print(len(out), "rows")
