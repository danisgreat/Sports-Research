"""README.md + table_counts.csv from the built tables."""
import csv, glob, gzip, json, os, re, collections, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); D = os.path.join(ROOT, "data")
csv.field_size_limit(1 << 28)
def rows_in(paths, is_csv=True):
    n = 0
    for p in paths:
        op = gzip.open if p.endswith(".gz") else open
        with op(p, "rt", encoding="utf-8", newline="") as f:
            if p.endswith(".jsonl.gz"): n += sum(1 for _ in f); continue
            n += sum(1 for _ in csv.reader(f)) - 1
    return n
groups = collections.OrderedDict()
for p in sorted(glob.glob(os.path.join(D, "*"))):
    b = os.path.basename(p)
    if b.startswith("_") or b.endswith(".tmp"): continue
    key = re.sub(r"_part\d+", "", b)
    groups.setdefault(key, []).append(p)
tc = []
for k, ps in groups.items():
    tc.append({"table": k, "files": len(ps), "rows": rows_in(ps), "bytes": sum(os.path.getsize(x) for x in ps)})
with open(os.path.join(ROOT, "table_counts.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(tc[0])); w.writeheader(); w.writerows(tc)
cov = list(csv.DictReader(open(os.path.join(D, "coverage.csv"))))
sv = json.load(open(os.path.join(D, "_savant_counts.json"))) if os.path.exists(os.path.join(D, "_savant_counts.json")) else {}
cc = list(csv.DictReader(open(os.path.join(D, "crosscheck_statsapi_vs_retrosheet.csv"))))
tgt = list(csv.DictReader(open(os.path.join(ROOT, "COVERAGE_TARGETS.csv"), encoding="utf-8")))
def md(rows, cols): return "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n" + "\n".join("| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows)
rec = collections.Counter(); 
for r in csv.reader(open(os.path.join(ROOT, "RECEIPTS.csv"))):
    if r[0] != "url": rec[r[0].split("/")[2]] += 1
size = lambda d: int(os.popen(f"du -sm {d}").read().split()[0])
txt = f"""# Baseball bulk stats, round 2 (MLB, Triple-A, WBC, NCAA, ABL, Liga Mexicana, winter leagues; NPB/KBO/CPBL season-level only)
Built {datetime.datetime.utcnow():%Y-%m-%d %H:%M}Z from raw/ (offline; `scripts/rebuild_all.sh` rebuilds every table). Seasons 2021 to 2026 and winter 2025-26 / 2026-27, data cutoff 9 Dec 2026 (owner instruction 10 Dec 2026; schedule re-fetched 2026-12-10 09:10Z for Dec 1-9).
Rules: RULES_v2.md. Every host passed `ml.source_audit` with `script` = ALLOWED or NO_RULES_FILE before use (audit/AUDIT_*.csv). No odds, lines, tips, fan votes or fantasy fields.
Nothing under /home/user/Sports-Research was written. Requests per host: {dict(rec)}. Size: raw {size(os.path.join(ROOT,'raw'))} MB, data {size(D)} MB.

## Working sources
| host | path | what it gives |
|---|---|---|
| statsapi.mlb.com (NO_RULES_FILE) | /api/v1/schedule, /api/v1.1/game/{{pk}}/feed/live, /teams, /standings, /stats, /teams/stats, /teams/{{id}}/roster, /coaches, /transactions, /draft, /venues | results and line scores for MLB, Triple-A (IL, PCL), WBC 2023, NCAA D1 (partial), Liga Mexicana (LMB), ABL, Mexican Pacific, Venezuela, Dominican, Puerto Rico, Caribbean Series, Arizona Fall League; full game feed (box score, lineups, officials, weather, attendance, duration, play-by-play, pitch data) |
| baseballsavant.mlb.com (ALLOWED) | /statcast_search/csv (type=details, one day per request) | pitch-level Statcast for MLB 2021-2026: velocity, spin, movement, release point, exit velocity, launch angle, xBA/xwOBA/xSLG, bat speed |
| raw.githubusercontent.com (NO_RULES_FILE) | chadwickbureau/retrosheet/master/seasons/YYYY/ (GLYYYY.TXT, YYYYTEAM.EVA/EVN, TEAMYYYY.ROS, postseason .EVE, TEAMYYYY), chadwickbureau/register/master/data/people-*.csv | Retrosheet game logs, event files (play-by-play), rosters 2021-2025; Chadwick people ids |
| www.fangraphs.com (ALLOWED) | /api/leaders/major-league/data, /api/leaders/international/{{kbo,npb}}/data | season player/team batting, pitching, fielding with WAR (MLB); KBO and NPB season player tables (the type=1 request returns the same table as type=0, which already includes wRC+, wOBA etc.; duplicate files dropped) |
| en.wikipedia.org (ALLOWED for /wiki/) | /wiki/<season or series page> | season and playoff pages; Japan, Korean, Taiwan Series, Climax Series, LMB season pages (series and playoff tables) |

## Statcast status
{md([dict(season=k, days_fetched=v['days_fetched'], days_with_pitches=v['days_fetched']-v['days_empty'], pitches=v['pitches']) for k,v in sv.items()], ['season','days_fetched','days_with_pitches','pitches'])}
Every season file passed `gzip -t` and a full read-back at write time; each is split into three part files under 60 MB (statcast_pitches_YYYY_partNN.csv.gz, header in each). Columns `home_win_exp`, `bat_win_exp`, `delta_home_win_exp` (model win probabilities) were dropped by name before storing. One day (2021-05-14) returned HTTP 502 once and was fetched on retry.

## Table counts
{md(tc, ['table','files','rows','bytes'])}

## Coverage (competition x season x game type: games listed as played, game feeds saved with box score + lineups + plays + pitches)
`games_played_listed` counts schedule entries with status Final and not postponed or cancelled. MLB counts can exceed the scheduled number because a suspended game is listed on both days. Season label is the year the season starts (ABL 2022 = 2022-23).
{md(cov, ['competition','season','game_type_group','games_played_listed','game_feeds_saved','first_date','last_date'])}

## Cross-check, MLB regular season: statsapi schedule vs Retrosheet game logs (same date and same score)
{md(cc, list(cc[0].keys()))}
A second check: for 2025 MLB games present in both, statsapi pitch rows per game equal the Statcast row count in 1,695 of 2,477 games (the rest differ by a few pitches; statsapi carries every pitch event, Statcast omits some).

## Coverage targets (COVERAGE_TARGETS.csv, regenerated from the tables by scripts/make_coverage_targets.py)
Status per competition and season: complete = every Final game with a schedule row has a feed in the tables; partial = some; none = no game feed. Full text of gap_reason and next_action is in COVERAGE_TARGETS.csv.
{md(tgt, ['competition','season','status','games_saved'])}

## Competition summary and gaps
- **Feed download state (2026-12-10)**: scripts/dl_statsapi.py re-run with schedules to 2026-12-09; every Final game with a schedule row in every competition had its feed downloaded (no feed returned 404; audit/feed_gaps_summary.csv, audit/feed_gaps_missing_games.csv list the remainder). The remainder is MLB spring-training (S) and All-Star (A) games, which were added to the queue on 2026-12-10 (newest season first); feeds fetched after the last table build are in raw/ but not in data/ until `scripts/rebuild_all.sh` is re-run.
- **MLB 2021-2026**: schedule, box score, lineups, officials, weather, attendance, duration, plays, pitches for every regular-season and postseason game, Statcast pitch table, Retrosheet 2021-2025 (game logs with umpires and managers, event files), FanGraphs season tables, rosters, coaches, transactions, draft. Spring training and All-Star games: schedule for all, feeds as per COVERAGE_TARGETS.csv.
- **WBC**: 2023 (47 games plus exhibitions), 2026 qualifiers (leagueId 159, 2025) and the 2026 tournament (leagueId 160), all Final games with full feeds.
- **Triple-A (International League, Pacific Coast League) 2021-2026, Liga Mexicana (LMB) 2021-2026, ABL, Caribbean Series, Arizona Fall League, LBPRC, LIDOM, LMP, LVBP (2020-21 from 1 Jan 2021 to 2026-27 up to 9 Dec 2026)**: schedules, line scores and full game feeds, see COVERAGE_TARGETS.csv for the count per season. ABL 2021-22 was not played. 2026-27 winter seasons are still in progress.
- **NCAA D1**: statsapi lists only a subset of games (40 in 2021 up to about 200 a season); feeds saved for all listed. ncaa.com, stats.ncaa.org, d1baseball and others are unreachable from this container or RULES_UNKNOWN (SOURCES_TRIED.csv). The Wikipedia College World Series and tournament pages are stored (raw tables in wiki_tables.jsonl.gz) but the series-game parser found no score tables in them, so there is no CWS game table.
- **NPB, KBO, CPBL, WBSC Premier12: no game-level data from any permitted source (re-checked 2026-12-10).** statsapi.mlb.com schedule queries returned 0 games for sportId 31 (Central/Pacific League), 32 (KBO), CPBL (league 552), leagues 580/475 (international competition/exhibition, Nov 2024 and mid-2021) and Japan All-Star Series (420). npb.jp, koreabaseball.com, cpbl.com.tw, mykbostats.com, wbsc.org and premier12.wbsc.org fail the access check (RULES_UNKNOWN, host unreachable). raw.githubusercontent.com is ALLOWED/NO_RULES_FILE but no NPB/KBO/CPBL/Premier12 game dataset could be identified there (the repo search pages on github.com refuse scripts), so no workaround files were added. What exists: Wikipedia season pages and series game tables (wiki_series_games.csv, wiki_linescores.csv) and FanGraphs KBO/NPB season player tables. Premier12 2019 and 2024 Wikipedia pages are saved raw.
- **Hosts stopped**: en.wikipedia.org was stopped by the tennis agent on HTTP 429 (bulk_stats/STOPPED_HOSTS.txt); this baseball job made no Wikipedia request in this round (offline rebuild of the already saved pages only). foxsports.com not requested.
- **Refused**: baseball-reference.com, cbssports.com, thesportsdb.com (script BLOCKED, GPTBot disallowed). Retrosheet.org, github.com, api.github.com, espn.com, milb.com, ncaa.com and many more were RULES_UNKNOWN or unreachable. No mirrors, proxies or archives were used.
- Other gaps: Retrosheet is not published for 2026 (TEAM2026 404). statsapi `/stats` player pools are capped (about 750 hitters per MLB season) so use FanGraphs for complete season tables. Umpire/manager per game: officials from feeds; managers only in Retrosheet game logs (2021-2025). Weather and wind come only from feeds (spring, Triple-A and some games lack them). No odds, price, line or fan fields exist in the stored tables (checked column names; feed fields such as leftLine are park dimensions).
- statsapi responses carry the MLBAM copyright notice (terms at gdx.mlb.com/components/copyright.txt, not read); Retrosheet data carries its own notice (see Chadwick README, raw/). Check both before any redistribution. One short period of two simultaneous connections to statsapi.mlb.com happened during early probing (a handful of requests).
- The unofficial GitHub fork cbwinslow/baseballdatabank (Lahman) was fetched once (Batting.csv only to 2021): not used.
- Backup of the previous tables (built 2026-12-07): data_backup_20261207/. Superseded raw schedule snapshots (Dec 1-9 fetched 2026-12-09 07:47Z, before all games ended): raw_superseded/.

## Files
data/ tables (gzip above 3 MB, split into _partNN files above 85 MB), raw/ (gzip bodies, hashes in RECEIPTS.csv), SOURCES_TRIED.csv, audit/ (access checks), scripts/ (dl_*.py downloaders, resumable; build_*.py; rebuild_all.sh), table_counts.csv, coverage in data/coverage.csv.
"""
open(os.path.join(ROOT, "README.md"), "w").write(txt)
print(len(txt))
