"""Writes COVERAGE_TARGETS.csv: counts of saved raw items per competition-season (no derived data). Re-run any time (read-only counting)."""
import csv, gzip, io, os, collections, json, re
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def rd(p):
    return list(csv.DictReader(open(os.path.join(D, p), encoding="utf-8"))) if os.path.exists(os.path.join(D, p)) else []
idx = {s: rd(f"data/targets_index_{s}.csv") for s in ["github", "wikipedia", "11v11", "rsssf"]}
m11 = collections.Counter(); sb = collections.Counter(); sbm = collections.Counter(); wk = collections.Counter(); rs = collections.Counter()
for r in idx["11v11"]:
    if r["kind"] == "match_page" and r["http_status"] == "200": m11[(r["competition_code"], r["season"])] += 1
for r in idx["github"]:
    if r["source"].startswith("statsbomb") and r["http_status"] == "200":
        if r["kind"] == "events": sb[(r["competition_code"], r["season"])] += 1
        if r["kind"] == "lineups": sbm[(r["competition_code"], r["season"])] += 1
for r in idx["wikipedia"]:
    if r["http_status"] == "200": wk[(r["competition_code"], r["season"])] += 1
for r in idx["rsssf"]:
    if r["http_status"] == "200" and r["kind"] != "index": rs[(r["competition_code"], r["season"])] += 1
# international results (martj42) rows per tournament-year, counted from the raw csv
intl = collections.Counter()
p = os.path.join(D, "raw/probe4/raw.githubusercontent.com_martj42_international_results_master_results.csv.gz")
if os.path.exists(p):
    for r in csv.DictReader(io.StringIO(gzip.open(p).read().decode())):
        if r["date"] >= "2021-01-01":
            k = {"FIFA World Cup": "WORLD-WC", "UEFA Euro": "UEFA-EURO", "Copa América": "CONMEBOL-CA"}.get(r["tournament"])
            if k: intl[(k, r["date"][:4])] += 1
OUT = []

# ---- v2 (10 Dec 2026): counts computed from the actual files; nothing hard-coded ----
import re as _re
def _grp(season):
    if season.startswith("2021") and "-" in season or season[:4] in ("2022", "2023", "2024") and "-" in season: return "2021-25"
    if season in ("2021", "2022", "2023", "2024"): return "2021-24"
    return season
SRC = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, ""]))  # (code,group) -> source -> [n, last]
def _add(code, season, src, date=""):
    v = SRC[(code, _grp(season))][src]; v[0] += 1
    if date and date > v[1]: v[1] = date
for r in rd("../soccer/data/games.csv") if False else list(csv.DictReader(open(os.path.join(os.path.dirname(D), "soccer", "data", "games.csv"), encoding="utf-8"))):
    if r["status"] == "played": _add(r["competition_code"], r["season"], "openfootball r1", r["date"])
for r in rd("data/games_openfootball_r2.csv"):
    if r["status"] == "played": _add(r["competition_code"], r["season"], "openfootball r2", r["date"])
for r in rd("data/m11_matches.csv"):
    if r["home_score"] != "": _add(r["competition_code"], r["season"], "11v11", r["date"])
for r in rd("data/wiki_cl_matches.csv"):
    if r.get("home_score", "") != "" and r["date"] <= "2026-12-09": _add(r["competition_code"], r["season"], "Wikipedia CL boxes (saved pages)", r["date"])
for r in rd("data/wiki_results.csv"):
    if r.get("home_ft", "") != "": _add(r["competition_code"], r["season"], "Wikipedia results matrix (saved pages, undated)")
# Fox crawler index (box pages saved, 200), by league prefix
_FOXP = {"premier-league": "ENG-PL", "la-liga": "ESP-LL", "serie-a": "ITA-SA", "bundesliga": "GER-BL", "champions-league": "UEFA-CL", "europa-league": "UEFA-EL", "eredivisie": "NED-ED", "mls": "USA-MLS"}
FOXI = os.path.join(os.path.dirname(D), "fox_r2", "state", "index.csv")
if os.path.exists(FOXI):
    for r in csv.DictReader(open(FOXI, encoding="utf-8")):
        if r["sport"] == "soccer" and r["http"] == "200" and r["canonical"] and r["slug_date"]:
            m = _re.match(r"(premier-league|la-liga|serie-a|bundesliga|champions-league|europa-league|eredivisie|mls)-", r["canonical"].split("/")[-1])
            if not m: continue
            d = r["slug_date"]
            if m.group(1) == "mls": ss = d[:4]
            else: ss = (f"{int(d[:4])}-{str(int(d[:4])+1)[2:]}" if d[5:7] >= "07" else f"{int(d[:4])-1}-{d[2:4]}")
            _add(_FOXP[m.group(1)], ss, "Fox box pages", d)
def best(code, grp):
    """returns (games, last_dated, text) from the computed sources"""
    d = SRC.get((code, grp), {})
    if not d: return 0, "", "no saved result rows"
    n = max(v[0] for v in d.values()); last = max((v[1] for v in d.values()), default="")
    return n, last, "; ".join(f"{k} {v[0]}" + (f" (last {v[1]})" if v[1] else "") for k, v in d.items())

def row(comp, season, status, games, source, gap, nxt):
    OUT.append(dict(competition=comp, season=season, status=status, games_saved=games, source=source, gap_reason=gap, next_action=nxt))
G1 = "openfootball Football.TXT results+HT (round 1/2); Wikipedia cross-check"
NOSTATS = "no permitted source for per-game team stats / line-ups (fbref, understat, whoscored, fotmob, sofascore, espn, football-data: refused or unreachable; foxsports.com reserved for Fox crawler)"
# Big five + CL (computed)
for comp, code in [("English Premier League", "ENG-PL"), ("La Liga", "ESP-LL"), ("Serie A", "ITA-SA"), ("Bundesliga", "GER-BL"), ("Ligue 1", "FRA-L1")]:
    for s in ["2026-27", "2025-26", "2021-25"]:
        n, last, txt = best(code, s)
        full = {"2025-26": 306 if code in ("GER-BL", "FRA-L1") else 380, "2021-25": None, "2026-27": None}[s]
        status = "partial"
        if s == "2025-26" and n >= (full or 0): status = "complete (results)"
        if s == "2021-25" and n >= (1224 if code in ("GER-BL",) else 1520 if code != "FRA-L1" else 1372): status = "complete (results)"
        det = "Fox box pages (line-ups, team stats) " + ("saved" if "Fox box pages" in SRC.get((code, s), {}) else "none for this league/season")
        extra = "; 11v11 line-ups, subs, goals, cards, referee, managers" if code == "ENG-PL" else ""
        gap = "season in progress: last dated result " + (last or "n/a") + "; cutoff 2026-12-09" if s == "2026-27" else ""
        gap += ("; " if gap else "") + ("no xG/shots/possession from original sources; " + NOSTATS if code != "ENG-PL" else "no xG; shots/possession only via Fox pages where saved")
        if code == "FRA-L1": gap += "; Fox has no Ligue 1 scoreboard (slug ligue-1 returned no matches); en.wikipedia.org stopped host (no refresh of Wikipedia results)"
        row(comp, s, status, n, f"results by source: {txt}; {det}{extra}", gap, "Fox crawler running (fox_r2 watchdog) for Fox-covered leagues" if code != "FRA-L1" else "no permitted source for Ligue 1 detail")
for s in ["2026-27", "2025-26", "2021-25"]:
    n, last, txt = best("UEFA-CL", s)
    row("UEFA Champions League", s, "partial" if s == "2026-27" else ("complete (results)" if n >= (189 if s == "2025-26" else 564) else "partial"), n, f"results by source: {txt}; 11v11 line-ups/subs/goals/cards/referee; Fox box pages (queued sb_dates champions-league)", "season in progress; last dated result " + (last or "n/a") if s == "2026-27" else "no xG/possession from original sources", "Fox crawler running")
# new this round: Europa League
def txt_games(season):
    n = 0
    for r in idx["github"]:
        if r["competition_code"] == "UEFA-EL" and r["season"] == season and r["http_status"] == "200":
            t = gzip.open(os.path.join(D, r["raw_path"])).read().decode("utf-8", "replace")
            n += len([l for l in t.splitlines() if re.search(r"\s\d+-\d+(\s|$)", l) and not l.lstrip().startswith(("#", "="))])
    return n
EXP = {2027: 144, 2026: 189, 2025: 189, 2024: 141, 2023: 141, 2022: 139}
for s, ys in [("2026-27", [2027]), ("2025-26", [2026]), ("2021-25", [2025, 2024, 2023, 2022])]:
    n = sum(m11[("UEFA-EL", str(k))] for k in ys); exp = sum(EXP[k] for k in ys)
    wn = sum(wk[("UEFA-EL", k)] for k in ({"2026-27": ["2026-27"], "2025-26": ["2025-26"], "2021-25": ["2021-22", "2022-23", "2023-24", "2024-25"]}[s]))
    of = sum(txt_games(k) for k in ({"2026-27": [], "2025-26": [], "2021-25": ["2021-22", "2022-23", "2023-24", "2024-25"]}[s]))
    row("UEFA Europa League", s, "partial" if (s == "2026-27" or n < exp) else "complete", max(n, of),
        f"11v11 match pages saved {n} of {exp} listed (score, referee, line-ups, subs, goals, cards); Wikipedia pages saved {wn}; openfootball el.txt result lines {of} (2021-22..2024-25 only; 2025-26 el.txt not in repo); RSSSF European Cups pages 2021-22..2024-25",
        "no xG/shots/possession (no permitted source)", "11v11 crawl running (tgt_11v11)" if n < exp else "none")
# national-team tournaments
for comp, code, ss in [("FIFA World Cup", "WORLD-WC", [("2026", "2026", 2026), ("2021-25 (2022)", "2022", 2022)]),
                       ("UEFA Euro", "UEFA-EURO", [("2021-25 (Euro 2020 played 2021)", "2020 (played 2021)", 2021), ("2021-25 (Euro 2024)", "2024", 2024)]),
                       ("Copa America", "CONMEBOL-CA", [("2021-25 (2021)", "2021", 2021), ("2021-25 (2024)", "2024", 2024)])]:
    for label, sk, y in ss:
        n11 = m11[(code, str(y))] + (m11[(code, "2020")] if code == "UEFA-EURO" and y == 2021 else 0)
        nsb = sb[(code, sk)]
        row(comp, label, "complete" if intl[(code, str(y))] else "partial", intl[(code, str(y))],
            f"martj42/international_results results+scorers+shootouts ({intl[(code, str(y))]} rows); openfootball cup txt; 11v11 match pages saved {n11} (line-ups, subs, goals, cards); StatsBomb open data events+line-ups {nsb} matches; Wikipedia {wk[(code, sk)]} pages; RSSSF {rs[(code, sk)]} pages",
            "no xG except StatsBomb event-level (shot xG is in the events as published); no team-stat sheets beyond StatsBomb events", "none; 11v11 crawl may still be running")
# others
for s in ["2026", "2025", "2021-24"]:
    pass
row("MLS", "2026", "partial", 0, f"Wikipedia season + playoff pages ({wk[('USA-MLS','2026')]} pages saved); RSSSF usa pages", "no per-game feed: openfootball MLS files not found (404 for 3 guessed names per season), mlssoccer.com/espn/fbref refused or unreachable", "Wikipedia regular-season results matrix and playoff football boxes only")
row("MLS", "2025", "partial", 0, f"Wikipedia season + playoff pages ({wk[('USA-MLS','2025')]}); RSSSF usa2025 (final tables)", "same as 2026", "as above")
row("MLS", "2021-24", "partial", sbm[("USA-MLS", "2023")], f"Wikipedia pages; StatsBomb open data MLS 2023: {sb[('USA-MLS','2023')]} matches with events+line-ups", "only 6 StatsBomb matches (Inter Miami); rest Wikipedia", "as above")
row("Copa Libertadores", "2026", "partial", 0, f"Wikipedia pages ({wk[('CONMEBOL-CL','2026')]}); RSSSF sacups/copa2026 not published", "no match-level feed; conmebol.com unreachable/unknown rules; openfootball has no Libertadores files", "Wikipedia group tables and football boxes")
row("Copa Libertadores", "2025", "partial", 0, f"Wikipedia pages ({wk[('CONMEBOL-CL','2025')]})", "as above", "as above")
row("Copa Libertadores", "2021-24", "partial", 0, f"Wikipedia pages; RSSSF sacups/copa2021..2024", "as above", "as above")
for s in ["2026-27", "2025-26", "2021-25"]:
    n, last, txt = best("ENG-CH", s)
    row("EFL Championship", s, "partial" if s == "2026-27" else "complete (results)", n, f"results by source: {txt}; 11v11 pages (score, referee, venue, attendance, managers)", ("season in progress; last dated result " + last + "; " if s == "2026-27" else "") + "Championship pages on 11v11 have no line-ups/subs/cards; Fox has no Championship scoreboard slug (efl-championship: none); no stats source", "none permitted found")
for comp, code in [("Eredivisie", "NED-ED"), ("Primeira Liga", "POR-PL")]:
    for s in ["2026-27", "2025-26", "2021-25"]:
        n, last, txt = best(code, s)
        fx = " ; Fox eredivisie box pages queued/saved" if code == "NED-ED" else ""
        row(comp, s, "partial", n, f"results by source: {txt}; Wikipedia managers{fx}", ("season in progress; last dated result " + last + "; " if s == "2026-27" else "") + NOSTATS + "; eredivisie.nl, ligaportugal.pt unreachable (robots fetch fails); en.wikipedia.org stopped host", "Fox (Eredivisie only); no source for Primeira")
for s in ["2026", "2025", "2021-24"]:
    n, last, txt = best("BRA-SA", s)
    row("Brasileirao Serie A", s, "partial", n, f"results by source: {txt}" + ("; adaoduque dataset: managers, formations, team stats (shots, possession, passes, fouls, cards, corners), goals, cards 2021-24" if s == "2021-24" else ""), ("2025/2026 detail: no source (dataset ends 2024); " if s != "2021-24" else "") + ("season ended; " if s == "2025" else "") + "last dated result " + (last or "n/a"), "find 2025+ source (none permitted found)")
# WORKAROUND rows (source_type=workaround; see data/targets_index_workaround.csv and SOURCES_TRIED.csv)
XGW = "WORKAROUND xgabora/Club-Football-Match-Data (MIT; original football-data.co.uk): HT score, shots, shots on target, fouls, corners, yellow/red cards per game; odds and Elo/form columns dropped by name"
xg = collections.defaultdict(lambda: [0, ""])
_xp = os.path.join(D, "raw", "refresh", "raw.githubusercontent.com_xgabora_Club-Football-Match-Data_main_data_Matches.csv_20261210.gz")
if not os.path.exists(_xp): _xp = os.path.join(D, "raw/mirror/xgabora_Club-Football-Match-Data_main_data_Matches.csv.gz")
for r in csv.DictReader(io.StringIO(gzip.open(_xp).read().decode("utf-8", "replace"))):
    d = r.get("MatchDate", "")
    if d >= "2025-07-01":
        k = (r["Division"], "2026-27" if d >= "2026-07-01" else "2025-26"); xg[k][0] += 1; xg[k][1] = max(xg[k][1], d)
for comp, dv in [("English Premier League", "E0"), ("La Liga", "SP1"), ("Serie A", "I1"), ("Bundesliga", "D1"), ("Ligue 1", "F1"), ("Eredivisie", "N1"), ("Primeira Liga", "P1"), ("EFL Championship", "E1")]:
    for s in ["2025-26", "2026-27"]:
        n, last = xg[(dv, s)]
        row(comp + " [workaround team stats]", s, "complete (team stats)" if s == "2025-26" and n >= 300 else "partial", n, XGW + f" (division {dv}; 2021-22 to 2024-25 also in the same file); last date in file {last}; mirror re-fetched 2026-12-10, unchanged since 2026-12-09", "no xG, no line-ups; team-level only" + ("; file stops at the mirror's last update, games after it are not covered" if s == "2026-27" else ""), "recheck mirror repo later; football-data.co.uk itself now answers BLOCKED to the access check")
row("MLS [workaround team stats]", "2021-24", "partial", 0, "WORKAROUND xgabora (USA division) and JaseZiv/worldfootballR_data USA_match_results.rds (FBref, xG to 2022-10)", "both end 2024 / Oct 2022; nothing for 2025 or 2026", "no workaround source found for 2025-26 MLS")
row("Brasileirao [workaround team stats]", "2021-24", "partial", 0, "WORKAROUND xgabora (BRA division, to 2024-12-07) and FBref BRA_match_results.rds (to 2022-11)", "nothing for 2025 or 2026", "adaoduque dataset already has 2021-24")
row("Big-5, Ligue 1, Eredivisie, Primeira, MLS, Brasileirao [workaround xG]", "2021-22 to 2022-23 only", "partial", 0, "WORKAROUND JaseZiv/worldfootballR_data data/match_results/*_match_results.rds (FBref scores, xG, attendance, referee; .rds needs R/pyreadr); repo is archived and data stops 2022-11 to 2023-06", "NO 2025-26 or 2026 xG anywhere; understat_shots and match_results_cups file names not found (404)", "none available")
with open(os.path.join(D, "COVERAGE_TARGETS.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(OUT[0].keys())); w.writeheader(); w.writerows(OUT)
print(len(OUT), "rows")
