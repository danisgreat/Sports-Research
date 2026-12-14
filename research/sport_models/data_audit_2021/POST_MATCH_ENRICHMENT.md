# 2021 match statistics and post-match reports

The [coverage table](post_match_coverage_2021.csv) counts match records in the calendar 2021 and 2020–21 backfill sources used by this build. It includes ten sports. Counts are by source lane. A fixture represented in two separately held archives can appear twice. The [competition register](top20_register.csv) remains the source for competitions with missing fixture archives.

The 13 December 2026 build covers 9,095 match records. It links 457 records to full written reports and 33 to match-specific sections. All 380 J1 League fixtures and 39 of the 68 AFLW fixtures have full reports. Source searches remain pending for 8,569 records. The checked routes left 29 without a verified report. Five fixture conflicts and two walkovers have their own coverage statuses.

## Match-level files

The private `~/sports_private_data/backfill_2021/match_enrichment_2021/tables` folder contains these files.

| File | What it contains |
| --- | --- |
| `FIXTURES.csv` | Source result, a direct report link where verified, and `match_key` for joining the other files. Round dates retained in `date_as_written` have a blank exact date. |
| `POST_MATCH_REPORT_LINKS.csv` | Publisher-hosted full reports and labelled sections in multi-match coverage. Fields include outlet, byline and publication date where available, verification route and original URL. |
| `REPORT_COVERAGE.csv` | Every in-scope match record with its report status. Five contradictory state rugby league fixtures and two Olympic tennis walkovers remain visible. |
| `STAT_SUMMARIES.csv` | Original short summaries derived from the recorded results, including the on-field score when a ruling changed the result. |
| `MATCH_METRICS.csv` | Combined scores, score margins, half splits where supported, and Australian rules scoring-shot figures. |
| Sport metric tables | Player-game, player-innings, team-game or team-innings figures. Each row carries its source or source key and is marked `DERIVED`. |

Full articles are read at the linked publishers, subject to their access terms. A verified match section contains written coverage of that specific match within a larger story. Scorecards, generic fixtures, previews and highlight-only pages are excluded from either verified report category. A pending search or an inaccessible article route leaves report coverage open.

The report builder links J.League and AFLW archive entries by date, teams and score, then checks each linked page for a written report. Other direct reports are matched to fixture results in the [publisher evidence register](post_match_report_sources_2021.csv). NHL archive sections are checked against the published NHL game identifier, date, teams and score. Carlton AFLW articles are identified in the held Blueseum match archive. [NHL playoff reports](https://www.nhl.com/news/lightning-game-by-game-recap-of-stanley-cup-repeat-325596546) · [Blueseum match report](https://www.blueseum.org/games/2021-aflw-round-1-carlton-vs-collingwood)

## Derived measures

| Sport | Measures and boundaries |
| --- | --- |
| Soccer | First-half and second-half goal totals where the goal and period evidence reconciles. J1 awarded and on-field scores remain distinct. Euro 2020 player pass completion, shots on target per shot, and provider xG per shot use the existing StatsBomb counts. |
| Basketball | Effective field-goal percentage weights made threes by 1.5. True shooting uses the conventional 0.44 free-throw coefficient and is an estimate. Olympic player metrics include scoring share, free-throw percentage and assists per turnover. |
| Cricket | Boundary runs are four times recorded fours plus six times recorded sixes. The tables add boundary shares, non-boundary runs, extras share, legal-ball run rate, and runs or balls per credited bowling wicket. |
| Baseball | NPB batting average and strikeouts per at-bat use recorded at-bats. Pitcher ERA and WHIP use outs recorded. Single-game rates can be volatile. |
| Ice hockey | NHL save percentage uses the all-situations on-goal and goals-allowed fields. Goals saved above expected uses the provider's expected goals against minus goals allowed. |
| Rugby league and rugby union | Run metres per carry and post-contact share use reconciled player boxes. Rugby union place-kick success and penalty-goal contribution use eligible reconciled team scores. |
| Tennis | Tokyo singles game totals use identifiable, completed conventional sets. Doubles match tiebreak points stay outside game totals. Walkovers stay separate. |
| Australian rules | Scoring shots are the recorded goals plus behinds. Carlton player ratios use contested plus uncontested possessions or reconciled disposals as the denominator. |
| American football | Final score totals and margins use the held fixture scores. Where quarter figures are published, half totals use quarter sums that reconcile to both final scores. |

A zero denominator or missing source component leaves the associated ratio blank. A score conflict stays in the coverage table with derived results withheld. Treat these statistics and report links as post-match evidence when evaluating forecasts.

Run `python -m ml.bulk.enrich_2021` to rebuild from held inputs. `python -m ml.bulk.reports_2021` checks J.League publisher pages and `python -m ml.bulk.reports_2021 --aflw` checks AFLW publisher pages. Both reuse completed checks and record publisher access failures. Run enrichment again after a report batch to refresh coverage.
