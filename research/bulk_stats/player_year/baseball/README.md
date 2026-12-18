# Baseball: player x competition x calendar-year x team tables

Window: calendar years 2021 to 2026-12-09 (nothing dated later is used). Built offline from `bulk_stats/baseball_r2/data` and `bulk_stats/fox_r2/data/baseball`. Nothing existing was modified.
One output table per source. Players are matched ONLY inside one source (ids of that source); no cross-source merging, no name matching across sources.

## Row key
`competition x stage x season_label x calendar_year x team x source_player_id` (statsapi and Savant also carry `game_type`; statsapi has `team_id`). A mid-year trade gives two rows.
`stage` is an addition to the brief's key: a calendar year spans spring / regular / postseason / winter-league seasons and the source labels them, so they are kept apart. Sum the stages to get a player-team-year total.
`season_label` is the source's own label. Batters / pitchers are separate tables. Columns that the source never records stay blank (sum with min_count=1), they are not zero.
Every row carries `source_name`, `source_type` (`original` or `workaround`), `source_tables`, `source_url_base`, first/last game date, and number of game rows.
Only per-game counting stats are summed. Ratios, percentages, ratings, model values are never summed or copied (Savant velocity / spin / launch / xStats / run-expectancy dropped). IP is carried only as `outs_pitched` (3 x whole + thirds); nothing is derived from it. No odds / price / salary / fantasy columns.

## Tables (data/, `.csv`; `.csv.gz` when over 3 MB uncompressed; all files far below 36 MB)
| table | rows | what is summed |
|---|---|---|
| statsapi_batters_by_year | 52,512 | all 28 per-game feed counting columns (AB, H, R, RBI, HR, BB, SO, SB, PA, TB ...) |
| statsapi_pitchers_by_year | 49,344 | 46 per-game counting columns + outs_pitched |
| npb_batters_by_year | 7,330 | AB, R, H, RBI, SB (the only batter columns npb.jp prints) |
| npb_pitchers_by_year | 4,250 | pitches, BF, H, HR, BB, HBP, SO, WP, BK, R, ER, outs, W/L/S/H |
| kbo_pitcher_decisions_by_year | 1,340 | W / L / S counts only (see KBO) |
| fox_mlb_batters_by_year / pitchers | 952 / 1,097 | AB R H RBI BB SO LOB / H R ER BB SO HR outs, W L S H BS |
| retrosheet_batters_by_year / pitchers | 5,938 / 5,800 | counts of classified play records / earned runs, appearances, decisions (see Retrosheet) |
| savant_batters_by_year / pitchers | 6,397 / 7,307 | pitch rows, PA-ending events by type (counts), pitch result type counts |
| fangraphs_{mlb,kbo,npb}_{batters,pitchers}_season | 8,856 / 5,239 / 3,488 / 1,738 / 4,240 / 2,136 | season totals AS PUBLISHED (`basis=season_total_as_published_not_summed`), counting columns only |

Competitions / years: statsapi AAA_IL, AAA_PCL, ABL, AFL, CARIBBEAN_SERIES, LBPRC, LIDOM, LMB, LMP, LVBP, MLB, NCAA_D1 (2021-2026), WBC (2023), WBC26 (2025-26). NPB 2021-26. KBO 2021-26. Fox MLB 2026. Retrosheet MLB 2021-25. Savant MLB 2021-26.
Other files: `data/build_log_<source>.json` (rows in / out, duplicates removed, undated and after-cutoff counts), `data/coverage_by_competition_year.csv`, `data/check_players_vs_team_totals_baseball.csv`, `data/check_random_rows_baseball.csv`, `verify_log_baseball.txt`.

## Provenance
`original`: statsapi.mlb.com, npb.jp, eng.koreabaseball.com, FanGraphs API, Baseball Savant, foxsports.com.
`workaround`: Retrosheet, taken from the chadwickbureau/retrosheet GitHub copy (not the retrosheet.org originals).

## Source notes and flags
* statsapi: games.csv.gz holds 1,399 duplicated (competition, season, game_pk) keys (suspended / resumed or re-listed games; scores and datetimes differ between the copies, 1 group has differing local dates). They are collapsed to one game key, earliest date kept, BEFORE summing; player rows of such games are exact duplicates and removed (4,054 batter, 1,896 pitcher rows). The "186 duplicated keys" of the brief are game_details.csv.gz exact duplicates (reported, not used). 7 listed games are dated after the cutoff (ABL 2027, LMP / LVBP / LBPRC Dec 2026) and have no player rows; 2 LBPRC games are Preview / Live without player rows. No undated games. Calendar year = local game date.
* statsapi `outs` column equals the inningsPitched-derived outs in every row.
* NPB: batters have only AB / R / H / RBI / SB (hits types, BB, SO are free text and not parsed). IP: '+' (971 rows) means batters faced beyond the whole innings with no further out and counts as 0 extra outs. Team-total rows (チーム計) are excluded. Names are surnames in Japanese; team = npb.jp team code.
* KBO: the source has ONLY the W / L / S pitcher names printed under each scoreboard game. There is no batter table, no innings, no strikeouts. The page gives no team: team is DERIVED from the final score (W and S = winning team, L = losing team). 159 tied FINAL games have no decision, 21 games not FINAL are excluded. Players keyed by printed name (no id); same-name pitchers on one team would merge. No stage label.
* Fox MLB: 2026 only (2,500 games). Pitcher decisions are read from the position prefix.
* Retrosheet: 2021-2025 only. Batter counts (PA, AB, H, 2B, 3B, HR, BB, IBB, HBP, SO, SH, SF, GIDP, CI) are counts of classified play-event codes, not source-printed totals. No runs / RBI / SB / CS (need runner tracking), no pitcher outs / K / BB (play records carry the batter only). Stage from the game-info gametype line, else regular_season if the game is in the game log, else `unlabelled_by_source`.
* Savant: counts of pitch rows and of the PA-ending `events` value; MLB only; the batter table has no names (the player_name column holds the pitcher).
* FanGraphs: published season rows copied (not summed); team `- - -` = multi-team total (`team_is_multi_team_total`); MLB table is regular season only.

## Leagues with NO per-player data in any extracted table
CPBL (Wikipedia game list only), Premier12 (pages listed, no game or player table). For KBO only pitcher decisions exist. Wikipedia series / line-score tables for MLB, NPB, KBO, LMB, WBC, NCAA, winter leagues are game lists only (rows in the coverage table marked `see_other_source_rows` or `none`). Retrosheet and Savant cover MLB only; minor-league / foreign leagues in statsapi are from statsapi only.

## Checks (verify_log_baseball.txt)
1. Summed players vs team totals (`check_players_vs_team_totals_baseball.csv`, long format per competition / stage / year):
   * statsapi: per-game player sums equal team_game_stats for runs, hits, AB, HR, RBI, BB, SO, 2B, 3B, SB, PA, BF, outs in 87,266 / 87,266 team-games (100%); pitcher earned runs 86,737 / 87,266 (99.39%; 529 team-games differ, recorded as is).
     Versus the final score in games.csv: runs and hits match in 85,063 / 87,266 (97.48%). 2,202 of the 2,203 differences are in the duplicated-key games (suspended / resumed, games.csv keeps one listing; team_game_stats equals the player sums there), 1 other (MLB 2025 game 778566, 7 vs 6).
     Versus the published season tables (season_player_hitting / pitching): per-game sums are lower (e.g. hits 4,802 / 5,195 player-team-seasons equal) because per-game feeds do not cover every game of the season; 550 batter and 721 pitcher player-team-seasons exist only in per-game sums (spring training / postseason / other stages in the per-game table), 0 only in the published table.
   * NPB: R and H sums equal the line score in 10,556 / 10,556 team-games (100%) for batters and for pitchers (runs / hits allowed vs opponent).
   * KBO: exactly one W row for 4,550 / 4,551 non-tied final games, one L row for 4,548 / 4,551; names equal the printed winning / losing / saving pitcher in 100% of printed names; team-year wins equal games won in 69 / 70 team-years.
   * Fox MLB: batter R = own final score 4,939 / 4,973 team-games (99.32%), pitcher R = opponent score 4,938 / 4,955.
   * Retrosheet: output sums equal the Retrosheet game-log team totals for AB, H, 2B, 3B, HR, BB, IBB, SO, HBP, SH, SF, GIDP, CI in 150 / 150 regular-season team-years (100%, 817,175 AB); pitcher earned runs equal the game-log individual earned runs 150 / 150, and the game-log TEAM earned runs 79 / 150 (99,374 vs 99,213; team ER includes unearned-charged-to-nobody cases, as recorded).
   * Savant (cross-check only, no merge): pitch rows per game equal statsapi numberOfPitches in 10,456 / 14,825 games (70.5%; 4,357,601 vs 4,343,158); PA-ending events equal battersFaced in 13,131 / 14,825 (88.6%).
2. Hand check: 20 random rows per table (17 tables, 340 rows) recomputed from the game-level rows with plain csv code: 340 / 340 match (`check_random_rows_baseball.csv`). Retrosheet rows are compared as player-team-year sums over stages, with an independently written regex classifier. FanGraphs rows are compared verbatim with the raw row.
3. Coverage: `coverage_by_competition_year.csv` (501 rows): per source / competition / stage / season / calendar year, games in the game list, games with player rows, batter and pitcher row counts, undated and after-cutoff games excluded (statsapi 7 after cutoff, 0 undated; Wikipedia lists: 207 games whose date text could not be read, counted as undated).

## Rebuild
```
cd player_year/baseball
python3 -I scripts/build_baseball.py            # statsapi npb kbo fox fangraphs retrosheet savant (or name sources: statsapi retrosheet npb kbo fox fangraphs savant)
python3 -I scripts/verify_baseball.py 1 2 3     # checks 1, 2, 3; writes verify_log_baseball.txt when all three run
```
Needs python3, pandas, numpy. Row key, cutoff, split rule (gz over 3 MB, parts if a gz would pass 30 MB) are in `scripts/common.py`.
