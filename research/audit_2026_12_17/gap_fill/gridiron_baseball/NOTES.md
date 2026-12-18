# Gap fill, American football and baseball (agent key `gridiron_baseball`), 17 Dec 2026

Result: 51,195 dated rows in the private `matches.csv`; 87 of the 123 gap scope-years now have rows, 36 stay open
(`still_open.csv`). Nothing here was committed. Every source is a third-party GitHub repository, so every source is
labelled `workaround`; none is the league's own publication.

Re-run: `python3 -I capture.py` (downloads, writes `sources.csv`) then `python3 -I normalize.py`
(needs pandas, pyarrow, pyreadr). Only calendar years listed as gaps are written; other years in the raw files are dropped.

## Sources and what each one is

| source_id | scope(s) filled | what it is | licence |
|---|---|---|---|
| `espn_cfb_sched` | NCAA FBS 2011-2020, NCAA FCS 2012-2020, MEAC/SWAC Challenge (7 years) | sportsdataverse/cfbfastR-cfb-data schedule table, one row per game, with division of each side, season type and a notes field | CC-BY-4.0 |
| `cfbd_sched` | cross-check only | sportsdataverse/cfbfastR-data schedule CSVs (CollegeFootballData) | CC-BY-4.0 |
| `ngs_sched` | NFL Preseason 2012, 2014-2019, 2021-2024 | sportsdataverse/nfl-ngs-data, NFL Next Gen Stats schedule, `season_type=PRE` | CC-BY-4.0 |
| `daattali_cfl` | CFL 2013, 2014, 2015 (part) | daattali/shiny-server, a cfl.ca game table with quarter scores | MIT |
| `cq_cfl` | CFL 2016-2019 | CoderQuan2/betmodel-v5 cache file; date, teams, score only; upstream provider not stated | none stated |
| `dentearl_kbo` | KBO 2012-2020 | dentearl/kbo-data, scrape of the official KBO site | none stated |
| `dentearl_npb` | NPB 2012-2020 | dentearl/npb-data, scrape of npb.jp | none stated |
| `armstjc_npb` | cross-check only (2018-2020) | armstjc/Nippon-Baseball-Data-Repository schedules | MIT |
| `armstjc_milb` | Triple-A PCL 2012-2019 and 2021-2026, Mexico LMB 2012-2019 | armstjc/milb-data-repository release assets: MLB Stats API Triple-A schedule plus the per-season team list that gives each team's league | MIT |
| `pickgold_lmb` | Mexico LMB 2025, 2026 | emilioandrade0/PickGOLD history table keyed by MLB gamePk | none stated |
| `axelmora_lmb` | cross-check only | axelmora/lmb_statsapp game logs (.rds) | none stated |
| `lokcyi_cpbl` | CPBL 2026 | lokcyi/cpbl daily JSON from the official CPBL API | none stated |
| `derek_cpbl` | CPBL 2026 (2 Taiwan Series games) and cross-check | derek9501/get daily JSON from the official CPBL API | none stated |

No README among these forbids reuse. Six repositories state no licence at all (`NONE_STATED` in `sources.csv`).

Betting data: the raw `pickgold_lmb` file has odds, moneyline and closing-line columns. `normalize.py` loads only nine
named columns from it, so none of those reach `matches.csv`; the raw file stays in the private folder. `cq_cfl` comes
from a betting-model repository but the file itself holds only date, teams and score. No other raw file has such columns.

## Rules applied

- College scope: a game is `NCAA FBS` when either side is marked `fbs`; `NCAA FCS` when either side is `fcs` and neither
  is `fbs`. A game whose notes say "MEAC/SWAC Challenge" is written in both `NCAA FCS` (if a gap year) and
  `MEAC/SWAC Challenge`. All-star "offseason" rows are left out.
- College dates: the source gives a UTC kick-off time. The date written is that instant in US Eastern time; the raw
  UTC value is kept in `source_ref`. A late game in Hawaii can therefore carry the next Eastern day.
- College and NFL rows that are final 0-0 are left out as not played (31 college rows, and the 2016 Hall of Fame game,
  which was cancelled but is listed FINAL 0-0).
- Pre-season CFL rows in `daattali_cfl` are left out (26 rows): pre-season is not the CFL scope.
- Triple-A: league membership comes from the team list of the same season, not from team names. Both sides PCL -> PCL
  scope. In 2021 the league was called "Triple-A West"; those 649 rows are included and say so in `source_ref`
  (`leagues=Triple-A West/...`), so they can be removed if the 2021 name is judged a different scope. 2025-2026
  regular-season games between a PCL and an International League club are included with stage `REG_INTERLEAGUE` (96 rows).
  The Triple-A championship game, all-star and exhibition games are left out.
- LMB 2025-2026: only rows with a six-digit MLB gamePk on or after opening day are kept. 122 winter-calendar rows
  (January-March 2026, five-digit ids), an all-star game and exhibitions against other clubs are left out. The source
  does not mark regular season versus play-off, so `stage` is blank.
- Doubleheaders: the second game of a same-day pair has `_DH2` added to its stage (850 rows; `_DH3` twice). They are
  separate games with separate ids.
- Team names are written as the source gives them. `dentearl_kbo` and `cq_cfl` use present-day names for old seasons
  (Kiwoom Heroes for Nexen, SSG Landers for SK, Edmonton Elks for 2016-2019). `pickgold_lmb` uses abbreviations in
  2025 and full names in 2026.
- Endpoints: `FINAL_INCL_OT` for football; `FINAL_INCL_EXTRA` for baseball (final score including extra innings; ties
  exist in KBO and NPB). `cq_cfl` is `UNKNOWN_OT` because the file does not say.

## Checks

1. Duplicate key `(scope,date,home,away,source_id)`: 850 rows share that key with another row. All are doubleheader
   games with different ids. With `stage` added to the key there are no duplicates, and the merge script's key
   (which includes stage and score) has none.
2. All dates are inside 2011-12-16 to 2026-12-15 (4,862 raw rows outside the window were dropped).
3. All scores are non-negative integers; no blank or unnamed side.
4. Season size:
   - NCAA FBS 2012-2019: 840-884 rows a year, which matches the source's own count of games with an FBS side: looks
     complete. 2011 is the 23 bowl games from 17 Dec 2011. 2020 is the short season (569).
   - NCAA FCS 2013-2019: 666-733 rows, looks complete. 2012 is partial (539, nothing after 1 Dec 2012, so no
     play-offs). 2020 has 22 rows (autumn 2020 was mostly not played). 2011 stays open.
   - NFL Preseason: 65 expected through 2019, 49 from 2021. 2012 and 2015 complete. 2014, 2017, 2018, 2019 lack the
     Hall of Fame game (2014 has scores but no team names in the source, the others have no scores). 2016 is complete
     at 64 (Hall of Fame game cancelled). 2017 is 63 (one more game was cancelled). 2021 is 48 (one game cancelled).
     2022-2024 complete.
   - CFL: 2013 has 71 of 72 regular-season games and 4 of 5 play-off games. 2014 has 80 of 81 and all 5 play-off
     games. 2015 is partial: 17 games to 26 July only. 2016-2019 have the 81 regular-season games each and no
     play-offs or Grey Cup.
   - KBO: 532 (2012), 576 (2013-14), 720 (2015-2020): full regular seasons. No post-season games.
   - NPB: 864 (2012-14), 858 (2015-19), 720 (2020): full regular seasons. No Climax Series or Japan Series.
   - PCL: 1,152 regular-season games in 2012 as expected for 16 clubs, plus play-offs; later years lose a few games to
     cancellations. 2021-2026 are the 10-club league (about 750 a year).
   - LMB 2012-2019: 857-989 rows a year including play-offs; plausible, not checked against an official total.
     2025 has 987 rows and 2026 has 997; plausible, not checked against an official total.
   - CPBL 2026: 360 regular-season games (complete), 4 play-off games, 6 Taiwan Series games.
5. Spot checks from memory, all matched: BCS final 9 Jan 2012 (Alabama 21, LSU 0); Iron Bowl 30 Nov 2013 (Auburn 34-28);
   CFP finals of Jan 2018, 2019, 2020; Central Michigan 30-27 at Oklahoma State 2016; FCS finals of Jan 2016, 2017, 2019;
   Hall of Fame games 2012, 2015, 2022, 2024; Grey Cups 2013 and 2014; CFL opener 2016; KBO opening day 5 May 2020
   (all five games); NPB openers 2012 and 2020; Las Vegas 10-2 Sacramento on 9 Apr 2019; PCL final 2019; LMB final
   2019 (seven games); MEAC/SWAC Challenge 2019, 2021, 2022, 2024. CPBL 2026 and LMB 2025-2026 could not be
   spot-checked from memory; they rest on the cross-checks below.

## Cross-checks (`crosscheck_summary.csv`, `conflicts.csv`)

- College: every one of the 30,413 scored games in `cfbd_sched` is in `espn_cfb_sched` with the same id, time and
  score. The two tables come from the same publisher and are not independent, so this confirms the file, not the facts.
- NPB 2018-2020: 2,425 games agree with `armstjc_npb` on date, teams and score; 11 more agree on date and score where
  that source has the team as "undecided". 5 rows exist only in `armstjc_npb` (two are 0-0); `dentearl_npb` already has
  the full season count, so these look like abandoned games, but that is not confirmed. Listed in `conflicts.csv`.
- LMB: 843 of 845 games in `axelmora_lmb` (2025 to 6 July, 2026 to 10 May) agree. Two disagree: gamePk 809177 (same
  score, 14 vs 15 May 2025) and gamePk 846560 (5-10 vs 3-12 on 25 Apr 2026). No third source; no winner picked; the
  `pickgold_lmb` row is in `matches.csv` as given.
- CPBL 2026: 349 finished games agree between the two sources; none disagree. `derek_cpbl` has 15 regular-season games
  stuck at "START", so `lokcyi_cpbl` is the main source and `derek_cpbl` adds only the two Taiwan Series games played
  after the `lokcyi_cpbl` files stop.
- CFL, KBO, NFL preseason, PCL, LMB 2012-2019: one source each, no cross-check.

## Things to know before relying on this

- KBO, NPB, CFL 2016-2019 and LMB 2025-2026 rest on single small personal repositories with no licence. The spot
  checks and cross-checks passed, but the provenance is weaker than for the sportsdataverse and armstjc files.
- LMB 2026 after 10 May and LMB 2025 after 6 July have no second source.
- The 2020 "not held" reason for the MEAC/SWAC Challenge comes from memory, not from a file.

## Still open (36 scope-years, `still_open.csv`)

Out of window (9): the 2011 seasons of CFL, KBO, NPB, MLB, LMB, PCL, CPBL, NFL preseason and the 2011 MEAC/SWAC game all
ended before 16 Dec 2011. Not held (5): CFL 2020, NFL preseason 2020, LMB 2020, PCL 2020, MEAC/SWAC 2020.
No source found (13): CFL 2012, CPBL 2012-2020, LMB 2022-2024. Source lacks the data (9): NFL preseason 2013 (no
scores), FCS 2011 (no play-off rows), MEAC/SWAC 2012-2016, 2018, 2023 (game not labelled).

Looked at and not used: nflverse/nfldata `games.csv` (no preseason), projectunmuted/nfl-preseason-vs-regular-season
(team-season totals only), ldkrsi/cpbl-opendata (season totals only), armstjc/cfl-data-repository (2025-2026 only),
sportsdataverse/baseballr-data schedules (MLB only), andrewjdyck/cfl-football-stats (dates without a year).
