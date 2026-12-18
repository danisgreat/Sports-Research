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
def row(comp, season, status, games, source, gap, nxt):
    OUT.append(dict(competition=comp, season=season, status=status, games_saved=games, source=source, gap_reason=gap, next_action=nxt))
G1 = "openfootball Football.TXT results+HT (round 1/2); Wikipedia cross-check"
NOSTATS = "no permitted source for per-game team stats / line-ups (fbref, understat, whoscored, fotmob, sofascore, espn, football-data: refused or unreachable; foxsports.com reserved for Fox crawler)"
# Big five + CL (existing)
for comp, code, seas in [("English Premier League", "ENG-PL", [("2026-27", 136), ("2025-26", 380), ("2021-25", 1520)]),
                         ("La Liga", "ESP-LL", [("2026-27", 69), ("2025-26", 380), ("2021-25", 1520)]),
                         ("Serie A", "ITA-SA", [("2026-27", 50), ("2025-26", 380), ("2021-25", 1520)]),
                         ("Bundesliga", "GER-BL", [("2026-27", 36), ("2025-26", 306), ("2021-25", 1224)]),
                         ("Ligue 1", "FRA-L1", [("2026-27", 45), ("2025-26", 305), ("2021-25", 1372)])]:
    for s, n in seas:
        if code == "ENG-PL":
            row(comp, s, "complete" if s != "2026-27" else "partial", n, G1 + "; 11v11 line-ups, subs, goals, cards, referee, managers", "no xG/shots/possession/corners", "Fox crawler (separate) for team stats" if s != "2026-27" else "season running; rerun 11v11 crawl later")
        elif code == "FRA-L1":
            row(comp, s, "partial", n, G1 + ("; goal scorers 2025-26 (openfootball europe)" if s == "2025-26" else "") + ("; StatsBomb open data PSG matches 2021-22 (26) and 2022-23 (32): events, line-ups" if s == "2021-25" else ""), NOSTATS + "; only results (and scorers 2025-26)", "no source: ligue1.com/lfp.fr unreachable from this container; Fox does not cover Ligue 1")
        else:
            row(comp, s, "partial", n, G1 + ("; goal scorers 2025-26 (openfootball)" if s == "2025-26" else ""), NOSTATS, "Fox crawler (separate agent) for line-ups and stats")
for s, n, st in [("2026-27", 89, "partial"), ("2025-26", 189, "complete"), ("2021-25", 564, "complete")]:
    row("UEFA Champions League", s, st, n, G1 + "; 11v11 line-ups, subs, goals, cards, referee (some CL line-ups partial)", "no xG/shots/possession", "Fox crawler for stats")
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
for s, n in [("2026-27", 227), ("2025-26", 557), ("2021-25", 2228)]:
    row("EFL Championship", s, "partial", n, G1 + "; 11v11 pages (score, referee, venue, attendance, managers)", "Championship pages on 11v11 have no line-ups/subs/cards; no stats source", "none permitted found")
for comp, code, seas in [("Eredivisie", "NED-ED", [("2026-27", 63), ("2025-26", 305), ("2021-25", 1224)]), ("Primeira Liga", "POR-PL", [("2026-27", 62), ("2025-26", 306), ("2021-25", 1224)])]:
    for s, n in seas:
        row(comp, s, "partial", n, G1 + "; Wikipedia managers", NOSTATS + "; eredivisie.nl, ligaportugal.pt unreachable (robots fetch fails)", "no source")
for s, n, st in [("2026", 277, "partial"), ("2025", 380, "partial"), ("2021-24", 1520, "partial")]:
    row("Brasileirao Serie A", s, st, n, G1 + ("; adaoduque dataset: managers, formations, team stats (shots, possession, passes, fouls, cards, corners), goals, cards 2021-24" if s == "2021-24" else ""), "2025/2026 detail: no source (dataset ends 2024)" if s != "2021-24" else "complete detail through 2024", "find 2025+ source")
# WORKAROUND rows (source_type=workaround; see data/targets_index_workaround.csv and SOURCES_TRIED.csv)
XGW = "WORKAROUND xgabora/Club-Football-Match-Data (MIT; original football-data.co.uk): HT score, shots, shots on target, fouls, corners, yellow/red cards per game; odds and Elo/form columns dropped by name; data ends 2026-09-03"
for comp, dv, n26, n27 in [("English Premier League", "E0", 380, 20), ("La Liga", "SP1", 380, 31), ("Serie A", "I1", 380, 20), ("Bundesliga", "D1", 306, 9),
                           ("Ligue 1", "F1", 306, 19), ("Eredivisie", "N1", 306, 33), ("Primeira Liga", "P1", 306, 33), ("EFL Championship", "E1", 552, 48)]:
    row(comp + " [workaround team stats]", "2025-26", "partial" if dv not in ("D1",) else "partial", n26, XGW + f" (division {dv}; 2021-22 to 2024-25 also in the same file)", "no xG, no line-ups; team-level only", "none further")
    row(comp + " [workaround team stats]", "2026-27 to 2026-09-03", "partial", n27, XGW, "file stops 2026-09-03; Sept-Dec 2026 games not covered", "recheck repo later")
row("MLS [workaround team stats]", "2021-24", "partial", 0, "WORKAROUND xgabora (USA division) and JaseZiv/worldfootballR_data USA_match_results.rds (FBref, xG to 2022-10)", "both end 2024 / Oct 2022; nothing for 2025 or 2026", "no workaround source found for 2025-26 MLS")
row("Brasileirao [workaround team stats]", "2021-24", "partial", 0, "WORKAROUND xgabora (BRA division, to 2024-12-07) and FBref BRA_match_results.rds (to 2022-11)", "nothing for 2025 or 2026", "adaoduque dataset already has 2021-24")
row("Big-5, Ligue 1, Eredivisie, Primeira, MLS, Brasileirao [workaround xG]", "2021-22 to 2022-23 only", "partial", 0, "WORKAROUND JaseZiv/worldfootballR_data data/match_results/*_match_results.rds (FBref scores, xG, attendance, referee; .rds needs R/pyreadr); repo is archived and data stops 2022-11 to 2023-06", "NO 2025-26 or 2026 xG anywhere; understat_shots and match_results_cups file names not found (404)", "none available")
with open(os.path.join(D, "COVERAGE_TARGETS.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(OUT[0].keys())); w.writeheader(); w.writerows(OUT)
print(len(OUT), "rows")
