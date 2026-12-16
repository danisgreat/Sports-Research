# Coverage, retraining and validation through 15 December 2026 AEDT

[68 competition records](coverage.csv) · [Validation by model](validation.csv) · [Joint test by competition and year](joint_validation.csv) · [Model checks](checks.csv) · [File hashes](manifest.csv)

## What changed

The sweep found 47,468 dated match records across 57 of the 68 requested categories. These are source records. In the 15-year interval starting 16 December 2011, Lithuania LKL alone has observations in every one of the 16 intersecting calendar years. This does not establish fixture completeness. The remaining 11 have different evidence limits.

- WTA 125 has 7,434 existing tournament-dated observations. A 21-day availability delay applies. The [Limoges review](limoges.csv) identifies 97 of these and four separately charted matches in 2022 and 2025. Do not add them together. The disputed November fixture stays ungraded. The [Match Charting Project](https://github.com/JeffSackmann/tennis_MatchChartingProject) extracts credit contributors per match under CC BY-NC-SA 4.0.
- Five [soccer categories](football3/events.csv), ITF M15 and UTR Clemson retain only archived event evidence. No issued card or log grade was used to fit a model.
- Algeria Super Division and El Salvador LMB lack admitted series. Both retain local outcome evidence. See [the two original results](basketball_archive.csv). OPEN means the history search remains open.

Of 57 match-dated categories, 46 contributed fit rows and 42 had held-out predictions. WTA 125 brings these to 47 and 43 respectively. The 47,507 training rows within these categories include 5,817 earlier WTA 125 records. The 16,045 held-out predictions are rolling historical predictions, not additional fixtures. The 11 match-dated categories with no fit rows have either insufficient histories or incompatible data. The 110 M25 matches lack a verified model surface and an established historical player pool. The 361 club friendlies and four Coupang games lack verified standard duration. These three sets remain outside fitting. Additional ambiguous repeated same-day records are excluded. Distinct identified baseball doubleheaders are retained.

## Source notes

- [RSSSF soccer](soccer/README.md), [additional cup and league results](extra/README.md) and [Sikkim and friendlies](football3/README.md) contribute 23,975 results. Explicit extra time and ambiguous scores are filtered. Unmarked extra time or neutral sites can remain. Cup, playoff and international labels are heterogeneous. The scoring model treats identified cup categories as neutral where specified in merge.py.
- [Basketball boxes](basketball/README.md) and [follow-up results](hoops2/README.md) contribute 8,956 games. The [Finnish second-tier source](https://www.flashscore.com/basketball/finland/i-divisioona-a/results/) added 682. Published leaders supplied 9,791 observations for 7,949 player-game labels. Scoring share enters lagged history when matched to one team, date and score. Unreported players remain missing. The provider archives favor late-season games. Club names and abbreviations can vary.
- [Other sports](other/README.md) contribute 14,427 results including 12,871 PCL regular-season fixtures. [MLB source receipts](pcl_sources.csv) support 14,279 player-season discipline rows in 13 seasons. The K-minus-walk rate uses plate appearances or batters faced. Only single-team player totals with positive opportunities enter club aggregates. Only the previous season is joined, then lagged by the feature engine. No active lineup is inferred.
- [M25 checks](tennis2/README.md) produced 220 player rows from 110 matches confirmed against men's draws. Thirty concurrent women's matches were removed. The two M15 dates and Clemson game totals remain unverified.
- The [detail collector](../detail/coverage.csv) can advance after fitting. This fit used the checked 12,430-receipt snapshot with KBL team and player detail on 3,374 games and J1 half-time, corners and both XIs on 4,692 games. Results for later fetches do not silently enter saved models. Player records are postgame sources. Same-game lineup membership is never supplied as a pregame input.

## Historical evaluation

The 13 private candidates use the repository's sport-specific rolling design and two-year half-life ridge fitting procedure. Soccer with both half-time and regulation goals, full-time soccer margin and total, and soccer corners and goals use distinct models. Sevens is isolated from 80-minute rugby. T20 uses the six-over and completed first-innings targets. This pass refits score regressions. It does not replace production routing, recalibrate every model variant or fit the full probability stacking system.

The cutoff is 2026-12-15T13:00:00Z exclusive. Eligible records use the recorded local calendar date plus at least one day, or 21 days for tournament-dated tennis. This excludes 15 December match-date rows even when some could have finished before midnight AEDT. Reconciled base loaders retain their earlier snapshot boundaries. The latest input per category is in checks.csv. The cutoff constrains historical results. Source retrieval and correction can be later, so original publication timing cannot be certified.

Fits use only older outcomes available by each 1 January. The held year updates team states with earlier available games but keeps coefficients fixed. Predictions require the existing minimum history of 50 group observations and four per participant. Rows below that minimum can update history. The prior fallback workflow remains available. Coefficients for the final research candidates are refitted through the cutoff. Validation rows are out of time for their fold and can be included in later fits. Tests cover expanded historical data, some of which was already reviewed during development.

Across 13 overlapping model datasets, 443,104 rows entered final fitting. There were 186,910 held-out predictions, of which 185,413 had an available historical group-mean comparison. MAE was lower on 25 of 26 targets. Corner count MAE was 2.679 versus 2.676. Do not sum observations across models as unique games. See results/*_metrics.csv for per-calendar-year details.

The joint test uses the two target values exceeding their respective prior-year means rounded down plus 0.5. It compares paired prior-year out-of-sample residuals shifted by the current forecast against the prior-year empirical joint rate. Both use the same preceding-year replay sample with at least 50 available observations per group. Lower Brier is better. This test uses synthetic thresholds, no odds and no selected tips. It supplies a historical diagnostic only. It cannot establish calibration on issued markets, future profitability or an advantage over bookmakers.

Eleven of twelve assessed model categories improved joint Brier over the historical rate. Tennis trailed slightly. Sevens lacked a qualifying residual history. The expanded corners comparison includes J1 and a different date range from the first Brazil-only run. Within the 68 targeted categories, 16 of 20 assessed improved, with NHL preseason, AFC Champions League Two, K League 1 and WTA 125 trailing. Differences can be small and no significance threshold was applied. Do not interpret missing tests as passes.

## Reproduction

The private directory is ~/sports_private_data/audit_20261216/gaps. The models subdirectory contains JSON parameters and state, observations, feature arrays and fold predictions. Each original source folder has its own replay instructions. Model files are local research artifacts. No public release was changed.

From the repository root, use python -m research.audit_2026_12_16.gaps.MODULE with MODULE replaced in order by prepare, pcl, train, limoges, report and check. Retain the private files and the snapshot before refreshing. Source collectors are independent. Replay against later source tables can change the fit. check verifies saved hashes, held-row identity, cutoff and the feature prefix after changing the last day's outcomes. These checks cannot certify the completeness of the underlying sources.

