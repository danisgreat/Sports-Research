# Sports model expansion for 13 December 2026

Start with the [latest research and model checks](followup/README.md), [calendar register](followup/current.csv) and [coverage by sport](followup/coverage.csv). Of the six previously undated groups, two now have derived dates and results, two have dated match evidence without scores and two still need dates. The [remaining exceptions](followup/unresolved.csv) track these gaps separately from the 188 alternative slots. Earlier work includes the [multi-sport analysis](depth/README.md), [portfolio](portfolio/README.md), [prior review](resolution/README.md), [14 December follow-up](completion/README.md) and [earlier audit](recovery/README.md).

The study covers 2015–2021 for historical enrichment and uses separate 2026 checks for current model groups and the six requests. All new estimates are research outputs. The release and the original prediction and outcome ledgers are unchanged. The existing trial currently has **zero** frozen or settled events.

## Corrections after the first run

- The original injury parser skipped date and matchup headers on lines without player statuses. Reprocessing all 454 PDFs recovered 2,160 NBA observations and changed the assigned game date on 1,774 retained observations. All original status identities were recovered. The workload fit now accepts verified team minute totals in 25-minute overtime increments, restoring nine triple or quadruple overtime games.
- The schedule separates seven All-Star and three Rising Stars games from ordinary NBA possession samples. Nineteen unverified 0-0 women's college basketball results were isolated in the private schedule_exceptions table. The [MEAC ruling](https://meacsports.com/news/2018/2/25/meac-announces-suspension-forfeit-following-mens-basketball-altercation.aspx) confirms the Hampton 2-0 forfeit. It remains a result and is excluded from scoring samples. Both games of the [Kansas City doubleheader](https://kcroos.com/news/2020/12/19/mens-basketball-roos-sweep-falcons-in-rare-doubleheader) remain.
- The college football feed sometimes first shows a score on the next drive. The repair uses adjacent drive outcomes and same-team score changes within a single game. It changed 625 drive rows among retained games. The stricter checks exclude 470 formerly accepted games with unresolved attribution. Every retained game's home and away scores were independently recomputed from the units and compared against its schedule. The 2021 comparison sample changed. The updated 2026 FBS total-score CRPS was 9.519 versus 9.379 for the historical baseline, so the drive simulation stays experimental.
- Prior versions of changed files are preserved under before_review in the research and private output directories. The [updated manifest](manifest.csv) describes the current outputs.

## 1. Competition coverage

The [annual register](scope.csv) keeps all 20 inherited rank groups per sport and year. A group can contain several competitions. The ranking itself has not been independently re-established for each year. [Source counts](supplements.csv) include 179,534 supplemental fixtures from [OpenFootball](https://github.com/openfootball/football.json), [MLB](https://statsapi.mlb.com/api/v1/schedule?sportId=11&startDate=2021-01-01&endDate=2021-12-31), [hoopR](https://github.com/sportsdataverse/hoopR-data), [wehoop](https://github.com/sportsdataverse/wehoop-data) and [cfbfastR](https://github.com/sportsdataverse/cfbfastR-data). Existing coverage overlaps these feeds. Additional links use earlier local archives. Direct means at least one recorded fixture from a group member. An unlinked slot can reflect missing data, unresolved identity or a competition that did not run.

| Sport | Rank groups with a dated fixture at least once | Direct years across the 20 ranks | Draw only | Alternate only | Unlinked |
|---|---:|---:|---:|---:|---:|
| American football | 7 | 20 | 0 | 0 | 120 |
| Australian rules | 9 | 15 | 0 | 0 | 125 |
| Baseball | 16 | 83 | 0 | 6 | 51 |
| Basketball | 11 | 37 | 0 | 0 | 103 |
| Cricket | 19 | 99 | 0 | 0 | 41 |
| Ice hockey | 13 | 30 | 0 | 0 | 110 |
| Rugby league | 14 | 20 | 0 | 0 | 120 |
| Rugby union | 9 | 10 | 0 | 0 | 130 |
| Soccer | 17 | 75 | 0 | 6 | 59 |
| Tennis | 4 | 4 | 76 | 0 | 60 |
| Total | 119 | 393 | 76 | 12 | 919 |

Liga ACB no longer inherits NCAA men's fixtures. The [NBA cross-check](nba_crosscheck.csv) matches both teams, date and both final scores for 8,913 games. The seven box-only rows are play-ins. The ten schedule-only rows cover seven All-Star and three Rising Stars games. The [soccer check](round_robin.csv) found each ordered team pair once in 38 of 40 season files tested. France and the Netherlands in 2019–20 fell short of a standard double round robin. This check does not assign missing games to those seasons. Official fixture lists with changes, cancellations and every phase remain necessary for a complete census.

## 2. Availability

The [download register](availability_sources.csv) covers 454 NBA PDFs and 148 NFL weekly pages. [Extraction counts](report_extraction.csv) identify three showcase bulletins with no submitted player statuses. The private tables contain 36,344 NBA observations and 37,143 distinct NFL entries after deduplication. NBA coverage begins in October 2019. The [printed report time](https://ak-static.cms.nba.com/referee/injury/Injury-Report_2021-01-01_05PM.pdf) is interpreted as Eastern time. A 5 pm filename can contain a later report. Reasons are excerpts. [NFL reports](https://www.nfl.com/injuries/league/2021/reg1) use week labels, including boundary weeks outside calendar 2015–21, with unknown publication times. They are excluded from timed pregame features. Absence from a bulletin does not establish fitness.

## 3. Player workload

The models use up to five earlier same-season team sheets within 45 days, then multiply an appearance probability by estimated minutes conditional on playing. Both models fit through 2020 and evaluate on 2021. Candidate errors omit newcomers missing from the previous sheets. The selected high-minute player's absence is a scenario, with redistributed workload and a prior scoring-rate sensitivity. Effects on team scores remain unvalidated.

| Candidates | Model MAE in minutes | Prior workload MAE | Rows |
|---|---:|---:|---:|
| [NBA](nba_workload.csv) | 4.83 | 5.19 | 48,020 |
| [NHL forwards](nhl_workload.csv) | 2.75 | 3.32 | 36,894 |
| [NHL defenders](nhl_workload.csv) | 3.52 | 4.23 | 19,107 |

NBA candidates cover 3,219 of 3,250 team games. Listed reports must match the fixture, team and normalized player name at least 15 minutes before scheduled tipoff. The bulletin timestamp is a proxy for publication. Sixteen candidates listed out still played. Both estimates and realized minutes use a 240-minute team budget. [One Miami removal](infeasible_replacements.csv) leaves four candidates. NHL skaters cover 2,659 of 2,722 team games, with prior workload budgets by position. Goalies, verified injury histories for NHL and player models in the other sports remain open.

## 4. Forecast checks

[Weather results](forecast_checks.csv) compare 5,144 GFS and NAM MOS temperatures across 2,572 matched MLB games at five parks with [Retrosheet](https://www.retrosheet.org/) observations. Both models average about 3.65°F absolute error. The [Iowa State archive](https://mesonet.agron.iastate.edu/mos/) supplies both forecast series. Runs precede scheduled first pitch by at least eight hours and valid times are within 90 minutes. The additional NOAA check uses daily station ranges, excluding the mismatched Central Park and LaGuardia sites. Airport forecasts can differ from field conditions. Era-specific release times, actual roof state and a second independent archive confirming the forecasts remain open.

## 5. Staff and officials

[Annual counts](staff_years.csv) cover 160,632 evidence rows, including 48 news entries, 142 reported changes and 3,140 stint boundaries. Crew fields can name several people. Labels, overlapping feeds and repeated assignments are retained. These counts cannot establish unique people, continuous employment or when an appointment became public.

## 6. Game simulation

[Score reconciliation](plays_sources.csv) retained 1,570,174 inferred NBA possession units in 8,144 games and 120,556 recorded FBS drives in 4,705 games. The NBA reconstruction groups offensive actions and defensive rebounds by inferred side and period. It can combine technical free throws or successive possessions. FBS units include return scoring. Sampling preserves paired opportunity counts and resamples unit outcomes within sides. The [2021 holdout](unit_checks.csv) shows average NBA totals about 7.3 points too low and FBS totals about 2.6 points too high.

The separate [2026 checks](simulation_checks.csv) cover 90 eligible league, surface and format groups. Of 88 with a mechanism beyond empirical totals, 31 had lower total-score continuous ranked probability score than the historical distribution. Lower is better. CFL and NPB retain only historical totals. Other rows range from quarter and period counts to cricket overs and baseball plate appearances. Tennis pools serve points by parent tour, format and surface. These are league-level diagnostics. Many competitions still lack possession or event feeds. The test does not establish selection skill.

## 7. Special phases

[Phase checks](phase_checks.csv) evaluate prior-year empirical score pairs separately for 55 competition and phase combinations. The private grids include preseason, exhibition, cup, All-Star, Rising Stars, play-in and postseason where available. Cup examples are UEFA Champions League and FA Cup qualifying. NBA Cup is outside this historical period. Fewer than 20 previous games receive a sparse flag. The special-game sample cannot support detailed roster-specific projections.

## 8. Six historical requests

[Replays](replayed.csv) link to the source schedules. [All 32 sides](replayed_sides.csv) and [56 cross-line pairs](replayed_pairs.csv) retain the supplied labels. All 26 archived grades agree. The remaining six are supplemental grades checked against the [Latvian federation final](https://www.lhf.lv/en/game/pun-pri/20261205/35893). Duplicate or opposite simulated win sets are flagged. The current-season estimates use earlier local dates only, eight games of shrinkage toward the league scoring average, a joint normal score approximation for basketball and a Poisson approximation for hockey, conditional on decisive finals. These 50,000-draw simulations assume full-game settlement. Results were visible during development. No original forecast has been recreated or altered.

## 9. Future evidence

[Trial snapshot](initial_trial.csv) records the empty starting ledger. The new monitor checks the existing adaptive and release forecasts only. Fresh experimental modules require separate pregame integration and a new version before their skill can be assessed. The proposed review screen requires at least 400 paired events across 20 weeks per competition and artifact version, no pending eligible events, and 5,000 weekly bootstrap draws. Nominal 95% intervals must favor adaptive Brier score, exclude a loss in both-win rate and bound the calibration gap within five percentage points. This is a research screen chosen for this study. Repeated looks, multiple groups, manual evidence and external timestamp verification require independent review. No automatic promotion is possible.

## Reproduction and source handling

Code lives in [ml/pair_lab/extension](../../../ml/pair_lab/extension). Run each module from the repository root with the private research environment using `python -m ml.pair_lab.extension.NAME`. The sequence is `collect`, `college`, `scope`, `census`, `reports`, `availability`, `minutes`, `ice_time`, `weather`, `people`, `plays`, `processes`, `phases`, `fixtures`, `replay`, `qualification`, `verify`. Existing inputs in the private history and backfill directories are required. Use `python -m ml.pair_lab.trial monitor` to read the live trial separately.

The initial downloader missed the repository source check. A [retrospective audit](source_readback.csv) flagged 85 Football-Data files and three GitHub release downloads. Those files and dependent preliminary results were quarantined outside the active cache. Further downloads use the repository admission function. Source logs preserve failed requests. [Manifest](manifest.csv) covers outputs in this folder and the private expansion_20261213 directory. The verifier rechecks each active receipt, excludes the flagged URLs and checks model and data invariants. Hashes establish file integrity only. Existing files with different contents require a fresh output version.
