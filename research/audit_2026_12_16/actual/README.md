# Actual-line validation through 15 December 2026 AEDT

[Every source reference](index.csv) · [Replay comparison](comparison.csv) · [Top two by game](top_two_unique.csv) · [Results by sport](top_two_sports.csv) · [Market evidence](market/README.md)

## Main results

The historical register contains 610 rank-one and rank-two pairs with two binary grades among 709 ordinary records. Both won on 224 (36.7%), one on 279 and neither on 107. Of the 579 records solely labelled RANK_LOG_LITERAL, 519 had binary pairs and 198 both won (38.2%). The broad register includes analyst, research and abstention records. Some ranks even oppose each other on the same line, for example P-012, P-040, P-050 and P-482. The [original breakdown](history/cohorts.csv) preserves those decisions. It measures recorded ranks and cannot be read as an executed bet history.

The independent retrospective replay selected the two highest win probabilities on distinct outcome measures. After removing duplicate references it had 91 both-wins, 132 splits, 58 double losses and three pushes. That is 32.4% among 281 binary pairs, with an approximate Wilson 95% interval of 27.2–38.1%. Counting pushes as failures to achieve two wins gives 91/284 or 32.0%. The average modelled chance was 39.2%. This sample therefore shows overprediction of the both-win outcome. The interval treats games as independent and does not account for shared teams, selection or development on historical data.

Of these 284, 259 used fitted projections, with 83 both-wins in 256 binary pairs. The remaining 25 used only league or cross-league distributions and returned eight both-wins. On the 212 historical cards where both the original and replay gave two binary grades, the replay had 68 both-wins versus 66 originally. The sampled cards are selective and the two-count difference is weak evidence.

A separate [maximum joint probability replay](max_joint_unique.csv) had 102/281 both-wins (36.3%). It gained 22 both-wins and lost 11 compared with the primary rule. Its Brier score on the both-win indicator was worse, 0.2180 versus 0.2074, counting pushes as no both-win. This is an exploratory comparison on the same evidence. Neither rule has prospective qualification here.

## Coverage and overlap

- [Historical review](history/README.md) covers 716 numbered slots, including five provisional and two unused slots, plus 43 overlapping drafts. The 3,280 outcome rows and 842 views were kept. Only a matched view entered the numbered replay. [Coverage reasons](history_coverage.csv) show 224 pair replays, 49 with one supported outcome measure or sparse inputs, 11 without a supported parsed line and 432 without a unique accepted model join. Older records can contain ranked excerpts only. Re-ranking a surviving excerpt cannot reproduce an entire original offer set.
- The [original forecasts](original/README.md) include 44 OneChat cards. The 24 original ranked pairs had six both-wins (25%). The 20 pairs in the archived timing-eligible sequence had five (25%). All 24 also occur in the numbered register. Of those, 15 overlapped replayed numbered cards. [Crosswalk](overlap.csv) retains these links. The all-card replay forced pairs on 44 cards, including passes, and achieved 16 both-wins. On the 24 previously ranked cards it achieved eight. One Bundesliga corners market lacked a comparable corners series, so only its supplied half-time and full-time totals were replayed.
- The 33 ZIP games include the later replacement with the same name. The replay achieved 8/31 both-wins on 128 graded sides. Eight sides remain held because November and December conflict for Tubello–Teichmann and the India–Sri Lanka request names the Strikers. The 11 original ZIP diagnostics had five both-wins and all were PASS. The separate Sacramento issue was after start and is excluded. The ZIP and OneChat replays together achieved 24/75 before including older cards.
- The [consolidated ledger](index.csv) accounts for 849 references. Linked draft and intake aliases are never added as independent predictions. The one late pair and historical source disclosures are retained in the files. The combined rate uses the intake choice set when a numbered replay duplicates that intake. The distinct replay keys were also checked against team pair and date.

## How predictions were generated

Model inputs use the [saved training data and designs](../gaps/README.md), event identity and actual supplied choices. The replay excludes bookmaker prices, quoted market probabilities and later grades from projection and selection. It does use the actual spread or threshold to define what wins. No replacement lines were generated. Earlier cards may have consulted betting sources. Their original decisions are descriptive only.

The saved 15 December models are used for dates after the cutoff. For earlier fixtures the same regression procedure was refitted on outcomes available by 1 January 2026. Date-lagged team features then roll forward. Where the stored event design is missing, available states are rebuilt from earlier dates. Tennis uses the delayed tournament anchor. Source corrections and schedule joins were made retrospectively. Two MLB dates were corrected using the explicit local starts in the original cards. Original issued probabilities and their contemporary input availability cannot be reconstructed from this process.

The new actual-line probability layer weights earlier legal score pairs with a one-year half-life and tilts those weights toward the model's predicted means. A bounded exponential tilt preserves integer score combinations, dependence and push outcomes. J1 corners use the matched corners model on shared match identifiers. Sparse participants use league history. Where that is unavailable, basketball and hockey can use an equal-weight set of sport donors documented in projection.py. This layer is an experimental choice made for this audit. It differs from the previous constructed-threshold residual diagnostic. Match-specific lineup and weather information was not reconstructed. Cricket estimates are conditional on the requested first-innings scenario. Partial historical logs, alias and venue uncertainty and archive selection all restrict generalization.

TOP_TWO maximizes the sum of raw win probabilities subject to distinct labels and outcome measures. MAX_JOINT maximizes the probability of both on the same score path. Equal scores use input order. Leg columns follow source order. [Projection hashes](forecast_hashes.csv) identify the local outputs, without a prospective time seal. [Historical verification](review.csv) preserves the single difference remaining on the linked side audit, a void line on P-040. It did not enter a selected pair. Historical side and period parsing is conservative and may miss eligible contracts.

## Bookmaker comparison

[Matched markets](benchmark.csv) · [Per-side probabilities](benchmark_sides.csv) · [Same-book checks](same_book.csv) · [Quote provenance](market/sources.csv)

The quote audit found 2,080 observations across 16 US fixtures. Two-sided probabilities were normalized within the same market, source and timestamp where present. Repeated books and time points do not increase the number of independent games. A line match alone is insufficient for assessing profitability.

Four NHL moneylines had exact paired prices with pre-schedule timestamps. The latest available anonymous feed and the replay picked the same four sides and both got one correct. Brier scores were 0.2786 for the feed and 0.2753 for the replay. An illustrative one-unit stake per replay selection at those last prices lost 2.11 units on four stakes. This is not an executable return estimate. There were no verified bookmaker closes or games with timed comparisons on both picks.

Untimed named-book quotes covered 27 markets across 16 games. After averaging normalized probabilities by side, one market tied. In ten games with two comparable non-tied choices the replay had four both-wins and the consensus had five. Across 36 individual bookmaker-game comparisons with both non-tied markets from one book, the replay had eight both-wins and the market had 15. Those observations repeat nine games and are heavily dependent. Untimed prices could reflect subsequent information. Neither comparison establishes a pregame market edge. No joint price was manufactured by multiplying marginal probabilities.

## Reproduction

From the repository root use python -m research.audit_2026_12_16.actual.MODULE with the module names below. Keep the saved private model snapshot, raw archives and receipt hashes. The underlying ingestion and original evidence notes are in history, original and market.

1. Run history.build, history.join, original.audit and original.join to regenerate reviewed cards and identity links.
2. Run inputs and past to save projections. The past module writes its price-free choices before joining recorded grades. Run verify to check matched historical outcomes.
3. Run market.build and market.screen using the checked source cache. Run score to attach the saved grades and prices, then summary and check for overlap, probability bounds, pair optimization, hashes and benchmark readback.

All outputs are retrospective and local. No production parameters, historical grades or live routing were replaced.
