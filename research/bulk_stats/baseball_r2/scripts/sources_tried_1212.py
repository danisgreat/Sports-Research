"""Append the 12 Dec 2026 gap-fill audit results to SOURCES_TRIED.csv (idempotent: skips rows whose key is already there)."""
import csv, sys
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
P = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2/SOURCES_TRIED.csv"
have = {(r[0], r[1], r[7][:30]) for r in csv.reader(open(P, newline="", encoding="utf-8"))}
D = "2026-12-12 gap fill: "
rows = [
 ("MiLB AA/High-A/A/Rookie/Complex/DSL/Independent, MLB Draft League, Appalachian, Cape Cod, Futures Game, 18U, Showcase", "statsapi.mlb.com", "https://statsapi.mlb.com/api/v1.1/game/844146/feed/live", "ALLOWED", "200", "game feed (boxscore players, plays, pitches), schedules by sportId 12,13,14,16,21,22,23,51,586,509,510,6005", "yes", D + "original source; seasonStats/topPerformers/leaders dropped by name"),
 ("Retrosheet 2021-2026 box + events", "www.retrosheet.org", "https://www.retrosheet.org/downloads/2026/2026csvs.zip", "ALLOWED", "200", "per-season CSV set: gameinfo, teamstats, batting, pitching, fielding, plays, allplayers", "yes", D + "original; attribution statement required (see README)"),
 ("Retrosheet box scores html / gamelogs", "www.retrosheet.org", "https://www.retrosheet.org/boxesetc/ and /gamelogs/gl2025.zip", "BLOCKED", "no request", "", "no", D + "robots disallow for AI agents on these paths; CSV set under /downloads/ used instead"),
 ("NPB farm league 2021-26 + NPB season stat pages", "npb.jp", "https://npb.jp/scores_farm/2026/0417/a-f-04/box.html", "NO_RULES_FILE", "200", "farm box scores (all batters/pitchers), /bis/YYYY/stats season pages first team + farm", "yes", D + "original"),
 ("KBO per-player 2026", "eng.koreabaseball.com", "https://eng.koreabaseball.com/Teams/PlayerInfoHitter/GameLogs.aspx?pcode=50007", "ALLOWED", "200", "team lists (top ~20 per team), per-player 2026 game logs, career by year; Salary field removed by name", "yes", D + "original; no season selector so no past-season game logs; lists are capped at ~20 per team"),
 ("KBO", "www.koreabaseball.com", "https://www.koreabaseball.com/Record/Player/HitterDetail/Daily.aspx", "BLOCKED", "no request", "", "no", D + "robots BLOCKED"),
 ("KBO", "www.statiz.co.kr / statiz.sporki.com", "https://www.statiz.co.kr/", "BLOCKED / RULES_UNKNOWN", "no request", "", "no", D + "refused by audit"),
 ("KBO", "www.kbo.or.kr / bdb.baseball.or.kr", "https://www.kbo.or.kr/", "RULES_UNKNOWN", "no request", "", "no", D + "refused by audit"),
 ("KBO past seasons per game", "globalsportsarchive.com", "https://globalsportsarchive.com/competition/baseball/shinhan-bank-sol-kbo-league-2023/regular-season/76913/", "ALLOWED", "200 (108 bytes)", "'Page Not Found' for the KBO competition ids linked from the site menu (2021, 2023)", "no", D + "GSA has no usable KBO pages"),
 ("CPBL 2021-26 per game boxes", "globalsportsarchive.com", "https://globalsportsarchive.com/match/baseball/2023-06-27/uni-president-lions-vs-rakuten-monkeys/2974228/", "ALLOWED (robots Allow: /)", "200", "per-match batting AB R H RBI BB SO LOB and pitching IP H R ER BB SO HR; venue, attendance, umpires (aggregator, Data Sports Group; no terms page found)", "yes", D + "workaround; only source with per-player CPBL boxes"),
 ("CPBL", "en.cpbl.com.tw / www.cpbl.com.tw", "https://en.cpbl.com.tw/", "RULES_UNKNOWN / NO_RULES_FILE", "no request / 404", "", "no", D + "refused / inner pages 404 to scripts (not retried)"),
 ("Premier12 2024 per game boxes", "globalsportsarchive.com", "https://globalsportsarchive.com/match/baseball/2024-11-16/chinese-taipei-vs-japan/3524248/", "ALLOWED", "200", "per-match boxes for all stages", "yes", D + "workaround"),
 ("Premier12 / WBSC", "stats.wbsc.org, premier12.wbsc.org, www.baseballsoftball.org, static.wbsc.org", "https://premier12.wbsc.org/", "RULES_UNKNOWN", "no request", "", "no", D + "refused by audit; www.wbsc.org/en/events/... 404"),
 ("NCAA D1 2021-26", "data.ncaa.com", "https://data.ncaa.com/casablanca/scoreboard/baseball/d1/2025/03/18/scoreboard.json", "ALLOWED", "200 (2023-25) / 404 (2026, box paths)", "daily scoreboard JSON (scores, records, conferences); no player data", "yes", D + "original; 2026 scoreboards and box/pbp paths do not exist"),
 ("NCAA D1", "www.ncaa.com / stats.ncaa.org / ncaa-api.henrygd.me", "https://stats.ncaa.org/", "BLOCKED / RULES_UNKNOWN", "no request", "", "no", D + "refused; henrygd proxy of ncaa.com not used (502 and parent robots blocked)"),
 ("Japanese university (Tokyo Big6)", "www.big6.gr.jp", "https://www.big6.gr.jp/system/prog/game.php?m=pc&e=league&s=2024a&gd=2024-09-14&gnd=1&vs=WT1", "ALLOWED", "200 (some 500)", "per-game boxes: batter AB H RBI SO BB, pitcher IP pitches BF H SO BB ER", "yes", D + "original; a few game pages answer HTTP 500 (not retried in the run)"),
 ("Japanese university / independent others", "tohto-bb.com, jabba.or.jp, npb.or.jp, baseball.or.jp", "https://www.jabba.or.jp/", "RULES_UNKNOWN", "no request", "", "no", D + "refused by audit"),
 ("Cuba Serie Nacional", "www.beisbolencuba.com", "https://www.beisbolencuba.com/series/serie-nacional-beisbol-2025-2026/estadisticas/hits/artemisa.html", "ALLOWED", "200", "per-team player season totals, standings; no per-game player data", "yes", D + "workaround (fan site); forecast pages not requested"),
 ("Cuba Serie Nacional", "www.ecured.cu", "https://www.ecured.cu/", "RULES_UNKNOWN", "no request", "", "no", D + "refused by audit"),
 ("MLB / MiLB season and game stats", "www.baseball-reference.com", "https://www.baseball-reference.com/leagues/majors/2026.shtml", "BLOCKED (script) / BLOCKED_FOR_AI", "no request", "", "no", D + "refused; FanGraphs ALLOWED and already held"),
 ("Savant spring training / all-star 2021-26", "baseballsavant.mlb.com", "https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfGT=S%7C&hfSea=2024%7C&player_type=pitcher&game_date_gt=2024-03-10&game_date_lt=2024-03-10", "ALLOWED", "200", "pitch-level csv for hfGT=S (spring training) and A (All-Star); win-probability columns dropped by name", "yes", D + "original"),
]
n = 0
for r in rows:
    if (r[0], r[1], r[7][:30]) in have: continue
    gapx.tried("baseball_r2", *r); n += 1
print("appended", n)
