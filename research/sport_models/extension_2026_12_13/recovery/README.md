# Historical coverage and model checks · 13 December 2026

The [current register](active_coverage.csv) covers 20 inherited rank groups for each of ten sports in each calendar year from 2015 through 2021. A group may contain several leagues. The archive now has at least one dated sample in **899 of 1,400** groups, up from 393. Of the 506 newly dated groups, 431 previously had no link and 75 had only draws. In 71 of those 506, even the largest new series has at most five records. A single final can account for a whole group. No complete schedule has been independently certified.

## Where to look

Use `updated_status` for the current classification. Original status, evidence, exceptions and sample sizes are preserved separately. `direct_sample_max` is the largest new single series. It does not include earlier archive counts. Compare [the source series](active_series.csv), [annual statistics](active_annual.csv) and [phases](active_phases.csv) before pooling any samples. Scores use their stated units. A and B retain source ordering and cannot generally be interpreted as home and away.

| Sport | Previously dated | Newly dated | Now dated out of 140 |
|---|---:|---:|---:|
| American football | 20 | 50 | 70 |
| Australian rules | 15 | 36 | 51 |
| Baseball | 83 | 15 | 98 |
| Basketball | 37 | 24 | 61 |
| Cricket | 99 | 12 | 111 |
| Ice hockey | 30 | 96 | 126 |
| Rugby league | 20 | 68 | 88 |
| Rugby union | 10 | 77 | 87 |
| Soccer | 75 | 53 | 128 |
| Tennis | 4 | 75 | 79 |

The [501 groups without direct dated fixtures](active_remaining.csv) include 388 unlinked, 48 annual results only, 31 with tournament weeks only, one draw only, 24 with substitutes only, eight cancellations and one postponement. Some unlinked groups have inherited edition exceptions. Check competition existence first. Grouped competitions can have different launch dates. The [sport summary](active_by_sport.csv) keeps each status separate.

## Source quality and corrections

The supplement contains **90,611 source observations** from 1,484 dated-result URLs. Multiple archives and prior tables overlap. These counts include labelled substitute competitions. Quarter, period and team-date checks depend on the feed. Repeated event IDs, ambiguous dates, conflicts and parser replacements are retained outside the active selection. Examples include duplicated World Baseball Classic dates, the cancelled [Namibia–Canada fixture](https://www.world.rugby/news/510965/1013-v-v?lang=en), a decade of Ferris State schedules behind year-specific links, and Brazil's 2020 season extending into 2021.

- [Cross-checks](score_checks.csv) compare exact calendar dates and normalized team pairs. Of 1,727 paired scores, 1,719 agreed immediately. The [eight decisions](resolutions.csv) preserve both values, source links and third-source evidence. All seven cricket decisions agree with the innings aggregates reconstructed from [Cricsheet](https://cricsheet.org/downloads/). The [official WAFL scoreboard](https://next.wafl.com.au/match/league-south-fremantle-v-peel-thunder-round-3-2021) confirms South Fremantle 95, Peel Thunder 77. The underlying providers of separate websites may overlap.
- The supplement includes 22,170 venue fields, 11,761 officials fields, 5,380 lineup fields, 3,702 rugby games whose scoring-event sums match both scores, and 359 NBL report links. These are observation counts. Coverage of individual crew members, lineup completeness, attribution and report text remains uneven. The [rugby archive](https://github.com/transientlunatic/Rugby-Data) and [Match Charting Project](https://github.com/JeffSackmann/tennis_MatchChartingProject) are historical research inputs.
- The [weekly records](weekly_counts.csv) hold 2,824 tournament results. Earlier ITF prize-money categories are grouped with corresponding levels. Tournament weeks, 53 doubles finals and 55 other edition results remain separate from exact-date games. The [ECB](https://www.ecb.co.uk/news/1738199/bob-willis-trophy-fixtures-announced) identifies the Bob Willis Trophy as a separate competition. Substitute status does not establish a historical popularity ranking.
- [Basketball club evidence](club_counts.csv) retains 834 season-table rows, including 91 appointment fields. The [NFL register](nfl_years.csv) has both head coaches and a referee for all 1,855 records. The [Patriots–Colts gamebook](https://static.clubs.nfl.com/image/upload/patriots/ekb4fu3jm9s1fwzukz6w.pdf#page=1) supplies the missing referee and crew. Its listed start time differs by five minutes from the schedule. Both fields are preserved. This closed-roof game is excluded from outdoor weather checks.

## Player availability and weather

[The NBA bulletin series](nba_years.csv) contains 74,895 status observations from January 2019 through December 2021. After joining schedule and player identities, deduplicating and requiring a 15-minute to 48-hour lead, 29,516 player-game rows remain, up from 23,342. The [updated workload fit](nba_workload_late.csv) has 48,020 player candidates across 3,219 of 3,250 team-games in 2021. Mean absolute normalized playing-time error dropped from 4.833 to 4.737 minutes. The appearance Brier score decreased from 0.09050 to 0.08716. Seven players with a qualifying out designation still played. Preserve these as information available at the cutoff. An absent report leaves status unknown. Newcomers outside the prior roster window remain a limitation.

The [NFL weather checks](weather_final.csv) use [Iowa State's MOS archive](https://mesonet.agron.iastate.edu/mos/) with GFS and NAM for 1,138 outdoor home games across 19 stations. Every runtime precedes the scheduled start by at least eight hours. Forecast valid times fall within 90 minutes of kickoff. Splitting oversized requests recovered the missing station groups. Four missing weather observations were supplied by [gamebook checks](gamebook_checks.csv). Mean absolute temperature errors were 2.80°F for GFS and 2.85°F for NAM. A reported 71 mph wind at Pittsburgh on 4 December 2016 is retained with a flag and excluded from both wind comparisons. Airport conditions can differ from the field. Both forecast models share a single archive, and a run time alone cannot establish its publication time.

## Experimental model runs

- [Team scores](simulation_checks_active.csv) use data through 2020 to weight historical paired scores by shrunk attack and defensive performance, then sample 2,000 paired outcomes per 2021 fixture. The score grid is evaluated directly. The test includes 11,689 source rows in 49 series. Total-score CRPS improved over the unweighted empirical distribution in 27 series and first-listed win Brier score improved in 39. Lower values are better. Source ordering and neutral sites can affect these comparisons. No adjustment has been made for overlapping teams or multiple comparisons.
- [Tennis](tennis_results.csv) uses 279 charted 2021 singles matches in the supported standard tie-break subset. Serve and return rates estimated through 2020 are shrunk toward surface and tour means. Match recursion averages the two first-server possibilities. The Brier score was 0.2434 against an even-probability reference of 0.25. Chart selection can bias the result.
- [Cricket](innings_results.csv) uses 17,107 reconciled overs to build and test first-innings T20 distributions. The 269 test innings are held out from training. Wicket-state resampling improved CRPS in two of four groups. Aggregate multi-innings runs are descriptive only and do not determine a match winner.

These runs cover all ten sports in selected samples. They do not establish a complete event simulator or special-format model for each competition. The release, six historical replays, original records and prospective ledger are unchanged. The trial monitor returned zero eligible and zero settled events. Prospective qualification requires genuinely pregame forecasts and later outcomes.

## Reproduction and outstanding work

The [code](../../../../ml/pair_lab/extension/recovery) reads the earlier extension and private archive. Use the research Python environment from the repository root. Run modules as `python -m ml.pair_lab.extension.recovery.NAME`. Reuse the existing cache for historical reproducibility. Changed inputs require a new output version.

1. Retrieval modules include `sources`, `roundtwo`, `roundthree`, `four`, `alternate`, `more`, `extra`, `cycle`, `again`, `nbl`, `tour`, `circuit`, `cups` and `reserve`. Some exploratory URLs were also checked interactively. All downloaded bytes go through the repository source check.
2. Run `build`, `second`, `third`, `fourth`, `fifth`, `sixth`, `seventh`, `eighth`, `register`, `simulation`, `review`, `points`, `boundaries`, `finals`, `playoffs`, `results` and `active`. Use the active files linked above. Intermediate versions preserve parser changes and conflicting records.
3. For workload, weather and staff run `availability`, `late`, `weather`, `stations`, `forecast_review`, `conditions` and `officials`. Run `verify` last. Private files live under `~/sports_private_data/expansion_20261213/recovery`. The current match extract is `active_samples.csv.gz`. Use `reports_late.csv.gz`, `nba_minutes_late.csv.gz`, `nfl_reviewed.csv.gz`, `weather_final.csv.gz` and `predictions_active.csv.gz` for the corresponding analyses.
4. The [verified manifest](verified_manifest.csv) covers 91 data products. The verifier checked 5,371 cache receipts and [3,300 source URLs](used_sources.csv) associated with the selected tables. Manual score and gamebook references are recorded separately. [Failed requests](failed_requests.csv) include unavailable pages, blocked sources and oversized queries later recovered through smaller batches. Counts of failed URLs cannot be read as counts of missing games.

Open work includes independent schedule denominators, correct pre-launch and replacement rankings, complete injuries and expected playing time outside the studied NBA and NHL samples, source-independent archived forecasts, pitch and roof conditions, full coaching and officiating timelines, verified match reports, awards, phase-specific models and prospective performance. The source cross-checks are sampled. Neither hashes nor automated tests establish the factual correctness of every record.
