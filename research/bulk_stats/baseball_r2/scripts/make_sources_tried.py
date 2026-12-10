import csv, glob, os, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
aud = {}
for f in sorted(glob.glob(os.path.join(ROOT, "audit", "AUDIT_*.csv"))):
    for r in csv.DictReader(open(f)):
        aud.setdefault(r["host"], r)
rc = collections.defaultdict(collections.Counter)
for r in csv.reader(open(os.path.join(ROOT, "RECEIPTS.csv"))):
    if r[0] == "url": continue
    rc[r[0].split("/")[2]][r[2]] += 1
USED = {
 "statsapi.mlb.com": ("MLB; WBC 2023; Triple-A (IL, PCL); NCAA D1 (partial); Liga Mexicana (LMB); ABL; Mexican Pacific, Venezuela, Dominican, Puerto Rico, Caribbean Series, Arizona Fall League",
   "https://statsapi.mlb.com/api/v1.1/game/{gamePk}/feed/live", "schedule (results, line scores, decisions), full game feed (box score, lineups, officials, weather, attendance, duration, play-by-play, pitch data with velocity/spin/exit velocity/launch angle), teams, standings, season stats, rosters, coaches, transactions, draft, venues",
   "yes", "robots.txt returns 404 (no rules); keyless JSON. NPB (sportId 31) and KBO (sportId 32) exist as sports but return 0 games for 2021-2026. NCAA coverage is partial (a subset of games). MLBAM copyright notice in every response: terms at gdx.mlb.com/components/copyright.txt not read; check before redistribution"),
 "baseballsavant.mlb.com": ("MLB", "https://baseballsavant.mlb.com/statcast_search/csv?...&type=details", "pitch-level Statcast (velocity, spin, release, movement, exit velocity, launch angle, xBA/xwOBA/xSLG), one request per day, 2021-2026", "yes",
   "ALLOWED. Model win-probability columns (home_win_exp, bat_win_exp, delta_home_win_exp) removed by name before storing (rule 4, predictions)"),
 "raw.githubusercontent.com": ("MLB", "https://raw.githubusercontent.com/chadwickbureau/retrosheet/master/seasons/2025/2025ANA.EVA", "Retrosheet (Chadwick Bureau mirror): game logs, event files (play-by-play), rosters, team lists, 2021-2025, plus Chadwick Register people ids", "yes",
   "NO_RULES_FILE. Retrosheet copyright notice applies (README of the repo). 2026 not published (TEAM2026 404). Unofficial fork cbwinslow/baseballdatabank (Lahman) fetched once: only to 2021 and not an official copy, NOT used; chadwickbureau/baseballdatabank paths gave 404"),
 "www.fangraphs.com": ("MLB; KBO; NPB", "https://www.fangraphs.com/api/leaders/major-league/data?...", "season player and team batting/pitching/fielding with WAR; KBO and NPB season player tables (standard and advanced); minor-league leaders page fetched once, not used", "yes",
   "ALLOWED. No CPBL table (404). Fields named like odds/fantasy/projection would be dropped by name (none kept)"),
 "en.wikipedia.org": ("MLB; NPB; KBO; CPBL; ABL; LMB; NCAA; Triple-A; WBC; Caribbean/winter", "https://en.wikipedia.org/wiki/2025_Japan_Series", "season and playoff pages; series game tables (score, venue, attendance) and line scores", "yes",
   "ALLOWED for /wiki/ pages; api.php and Special: paths are BLOCKED for scripts and were not used. Regular-season game lists for NPB, KBO, CPBL do not exist on Wikipedia"),
 "www.mlb.com": ("MLB", "https://www.mlb.com/stats", "JavaScript pages that load the same data as statsapi", "no", "ALLOWED but redundant with statsapi.mlb.com; not requested"),
 "www.statmuse.com": ("MLB", "https://www.statmuse.com/mlb", "natural-language query site", "no", "ALLOWED but query-driven with no bulk path; not requested"),
}
COMP = {"www.retrosheet.org": "MLB", "www.baseball-reference.com": "MLB; Triple-A; NCAA", "www.baseball-almanac.com": "MLB", "sabr.org": "MLB", "npb.jp": "NPB", "www.npb.or.jp": "NPB", "baseball.yahoo.co.jp": "NPB", "sports.yahoo.co.jp": "NPB",
 "www.koreabaseball.com": "KBO", "mykbostats.com": "KBO", "statiz.sporki.com": "KBO", "www.statiz.co.kr": "KBO", "www.kbo.or.kr": "KBO", "www.kbo.co.kr": "KBO", "www.cpbl.com.tw": "CPBL", "www.cpbl-stats.com": "CPBL", "rebas.tw": "CPBL",
 "abl.com.au": "ABL", "www.abl.com.au": "ABL", "www.baseball.com.au": "ABL", "www.milb.com": "Triple-A", "www.ncaa.com": "NCAA", "stats.ncaa.org": "NCAA", "data.ncaa.com": "NCAA", "ncaa-api.henrygd.me": "NCAA", "d1baseball.com": "NCAA", "www.d1baseball.com": "NCAA",
 "www.lmb.mx": "LMB", "www.beisbolmexicano.com": "LMB", "www.wbcbaseball.com": "WBC", "www.wbsc.org": "WBC", "www.premier12.org": "WBC"}
out = csv.writer(open(os.path.join(ROOT, "SOURCES_TRIED.csv"), "w", newline=""))
out.writerow(["competition", "host", "sample_url", "script_answer", "http_status", "what_it_gives", "used_yes_no", "reason"])
for h, r in sorted(aud.items()):
    if h in USED:
        c, su, give, used, reason = USED[h]
        st = "; ".join(f"{k}x{v}" for k, v in sorted(rc[h].items())) or "no request"
        out.writerow([c, h, su, r["script"], st, give, used, reason]); continue
    ans = r["script"]
    if ans == "BLOCKED": reason = f"access check BLOCKED for scripts (agents blocked: {r.get('agents_blocked','')}); not requested, no workaround"
    elif r["robots_http"].startswith("ERROR"): reason = "NETWORK_UNREACHABLE (robots.txt fetch failed with URLError: this container cannot reach the host); RULES_UNKNOWN so refused"
    else: reason = f"RULES_UNKNOWN (robots.txt HTTP {r['robots_http']}) so refused; not requested"
    out.writerow([COMP.get(h, "general / several"), h, r["url"], ans, "no request", "", "no", reason])
for h in USED:
    if h not in aud: out.writerow([USED[h][0], h, USED[h][1], "ALLOWED/NO_RULES_FILE", "; ".join(f"{k}x{v}" for k, v in rc[h].items()), USED[h][2], USED[h][3], USED[h][4]])
# --- 2026-12-10 re-check of NPB / KBO / CPBL / Premier12 game-level sources (audit/AUDIT_8.csv) ---
_f = open(os.path.join(ROOT, "SOURCES_TRIED.csv"), "a", newline=""); out = csv.writer(_f)
_probe = "https://statsapi.mlb.com/api/v1/schedule?sportId=%s&leagueId=%s&startDate=%s&endDate=%s&hydrate=linescore,decisions,venue,team"
for comp, sp, lg, a, b, note in (("NPB (Central, Pacific League)", 31, "545,546", "2025-03-01", "2025-11-30", "sportId 31 listed in /leagues but 0 games"),
        ("KBO", 32, "161", "2025-03-01", "2025-11-30", "sportId 32 listed in /leagues but 0 games"),
        ("CPBL", 51, "552", "2025-03-01", "2025-11-30", "league 552 listed under sportId 51, 0 games"),
        ("WBSC Premier12 2024", 51, "580", "2024-11-01", "2024-11-30", "league 580 International Competition: 0 games in Nov 2024"),
        ("WBSC Premier12 2024", 51, "475", "2024-11-01", "2024-11-30", "league 475 International Exhibition: 0 games in Nov 2024"),
        ("Japan All-Star Series 2026", 51, "420", "2026-09-01", "2026-11-30", "league 420: 0 games"),
        ("International Competition 2021", 51, "580", "2021-07-01", "2021-08-31", "league 580: 0 games")):
    out.writerow([comp, "statsapi.mlb.com", _probe % (sp, lg, a, b), "NO_RULES_FILE", "200x1", "schedule probe (re-check 2026-12-10)", "no", note + "; no game-level data, nothing stored beyond the raw empty schedule"])
for h, comp, u in (("www.npb.or.jp", "NPB", "https://www.npb.or.jp/"), ("npb.jp", "NPB", "https://npb.jp/bis/eng/2025/games/"), ("www.koreabaseball.com", "KBO", "https://www.koreabaseball.com/Schedule/Schedule.aspx"),
        ("www.cpbl.com.tw", "CPBL", "https://www.cpbl.com.tw/schedule"), ("mykbostats.com", "KBO", "https://mykbostats.com/"), ("www.wbsc.org", "Premier12", "https://www.wbsc.org/"), ("premier12.wbsc.org", "Premier12", "https://premier12.wbsc.org/")):
    out.writerow([comp, h, u, "RULES_UNKNOWN", "no request", "", "no", "rechecked 2026-12-10 (audit/AUDIT_8.csv): robots.txt fetch failed with URLError (host unreachable from this container); RULES_UNKNOWN so refused, no workaround"])
out.writerow(["NPB/KBO/CPBL/Premier12 workaround search", "raw.githubusercontent.com", "https://raw.githubusercontent.com/", "NO_RULES_FILE", "no request", "only chadwickbureau/retrosheet and /register (MLB) are known and already saved", "no",
    "rechecked 2026-12-10: host reachable but no repository holding NPB/KBO/CPBL/Premier12 game data could be identified without github.com search/API pages (github.com, api.github.com, codeload.github.com refuse scripts, 2026-12-09); guessing repository paths is not done; no workaround file added"])
out.writerow(["baseball (all)", "en.wikipedia.org", "https://en.wikipedia.org/wiki/", "ALLOWED", "no request 2026-12-10", "", "no",
    "host stopped for the whole project on HTTP 429 by the tennis agent (bulk_stats/STOPPED_HOSTS.txt, 2026-12-09); no Wikipedia request in this round, only the already saved raw pages were rebuilt"])
out.writerow(["baseball MLB spring training / All-Star feeds", "statsapi.mlb.com", "https://statsapi.mlb.com/api/v1.1/game/{gamePk}/feed/live", "NO_RULES_FILE", "200", "feeds for spring-training (S/E) and All-Star (A) games added to the queue 2026-12-10", "yes", "schedule window capped at 2026-12-09 (owner cutoff); Dec 1-9 schedules re-fetched 2026-12-10 09:10Z"])
_f.close()
