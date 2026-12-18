# Soccer model boost (17-18 December 2026)

Families: PERIOD (first-half goals incl. stoppage time), TOTAL (90-minute goals), CORNERS (90-minute corners).
No bookmaker price, odds column or closing line is read, stored or used anywhere in fitting or model selection. The
owner's logged lines (BOOK_LINES.csv) are used only for the final book-line test.

## Bottom line

- The new model beats the repository's current approach (ridge on rolling ratings + archive distribution) on the
  same held-out games in every family, in 32 of 33 family-years 2016-2026. The gain is real but small: mean log loss
  over the usual lines falls by 0.0016 (first half), 0.0031 (90-minute goals) and 0.0027 (corners) per contract.
- Book-line test (762 owner lines, 157 games, July-December 2026): the model's side won 68.2% (Wilson 95% 63.4-72.7%;
  game-bootstrap 63.0-73.4%). **That number does not show that the model beats the book.** Most owner lines are far
  from even money (e.g. first-half over 0.5 goals lands about 70% of the time in any league), so a naive rule "back the
  side that landed more often in this competition over the last three years" already wins 67.5%. Against that naive
  rule the model is better on Brier score (0.2036 vs 0.2136, difference -0.010, game-bootstrap 95% interval -0.0165 to
  -0.0035) but its pick hit rate is not significantly better (+0.8 points, interval -1.9 to +3.4).
- On lines near even (naive rate between 40% and 60%; the only lines where a 1.91 price is plausible) the model's side
  won 62.4% (109 contracts, 98 games; Wilson 53.0-70.9%, game-bootstrap 52.7-71.7%). The lower ends sit at or just
  above the 52.38% break-even, the sample is small, the naive rule also wins 60.6% there, and the real prices of these
  lines are unknown. This is a hint, not proof, of an edge.

## Data used

Private table: ~/sports_private_data/model_boost_2026_12_17/soccer/tables/games.parquet, 895,167 dated games,
279 competitions, 14,853 teams, 1 July 2005 to 15 December 2026 (2005-2010 used only as warm-up history); 213,453
games carry half-time scores and 150,948 carry corners. In the 2011-2026 window: 696,999 games, 171,212 with half-time,
127,904 with corners. Rows by competition and year: results/data_rows.csv; receipts: results/data_sources.csv;
source agreement on shared games: results/crosscheck.csv (full-time agreement 99.5-100%, half-time 99.2-100%, ESPN vs
football-data.co.uk corners 95.3%).

Sources (one source per competition-year, preferring the one with half-time scores):

| Source | Rows read |
|---|---:|
| football-data.co.uk main + extra league CSVs (date, teams, FT, HT, corners, shots only; every odds column dropped at read) | 229,895 |
| schochastics/football-data games.parquet (ODC-By), 90-minute rows only | 704,481 |
| research/bulk_history/soccer/MATCHES.csv (openfootball) | 25,143 |
| openfootball champions-league Football.TXT (gap-fill raw cache) | 1,952 |
| gap-fill combined.csv FT_90 rows with fit_allowed=1 | 132,606 |
| ESPN site API scoreboards (scores, half-time, corners, shots; odds never read) | 100,174 |
| martj42/international_results (CC0), friendlies and qualifiers only | 15,904 |

Main competitions in scope (all 279 are in results/data_rows.csv):

| Competition | games 2011-2026 | with half-time | with corners |
|---|---:|---:|---:|
| Premier League | 6,040 | 6,040 | 6,040 |
| EFL Championship | 8,812 | 8,811 | 8,811 |
| La Liga | 6,082 | 6,082 | 6,082 |
| Segunda Division | 7,404 | 7,383 | 4,335 |
| Serie A | 6,063 | 6,061 | 6,062 |
| Serie B | 6,649 | 6,647 | 3,632 |
| Bundesliga | 4,860 | 4,859 | 4,859 |
| 2. Bundesliga | 4,879 | 4,879 | 2,889 |
| Ligue 1 | 5,695 | 5,694 | 5,694 |
| Ligue 2 | 5,778 | 5,775 | 3,302 |
| Eredivisie | 4,797 | 4,797 | 2,822 |
| Primeira Liga | 4,645 | 4,645 | 2,879 |
| Scottish Premiership | 3,600 | 3,600 | 3,600 |
| MLS | 6,633 | 3,785 | 3,655 |
| Liga MX | 5,297 | 2,622 | 2,378 |
| Brasileirao Serie A | 6,078 | 3,009 | 2,817 |
| Argentina Liga Profesional | 7,045 | 1,523 | 1,483 |
| J1 League | 5,157 | 2,695 | 856 |
| K League 1 | 3,761 | 0 | 0 |
| A-League Men | 2,336 | 1,259 | 1,247 |
| Saudi Pro League | 3,601 | 1,205 | 1,175 |
| Chinese Super League | 3,754 | 1,812 | 1,783 |
| UEFA Champions League (+ qualifying) | 3,056 (+542) | 580 (+539) | 510 (+185) |
| UEFA Europa League (+ qualifying) | 5,560 (+873) | 861 (+426) | 552 (+62) |
| UEFA Conference League (+ qualifying) | 1,320 (+1,449) | 133 (+1,400) | 129 (+69) |
| Copa Libertadores / Sudamericana | 2,306 / 1,790 | 1,188 / 1,087 | 1,146 / 1,046 |
| AFC Champions League Elite / Two | 1,984 / 1,710 | 937 / 535 | 905 / 311 |
| Internationals: qualifiers / friendlies / Nations League | 5,965 / 5,009 / 1,401 | 0 / 1,749 / 160 | 0 / 814 / 155 |

## Models tried (walk-forward only)

Every prediction uses only results dated at least one day before the game. Stage-1 rates were tuned on 2009-2015 only;
stage 2 and the calibrators refit each 1 January on earlier years; test years 2016-2026. Model choice per family used
2016-2025 only (2026 and the book lines were kept out of selection).

1. **Current approach (baseline)**, reproduced on this data (baseline.py): ml.sport_models.engine design + two-year
   half-life ridge (alpha 120) refit each 1 January + the engine's kernel archive distribution, in the three lanes of
   ml/sport_models/data.py (first-half lane, all-games 90-minute lane, corners lane).
2. **Stage 1, dynamic Poisson ratings** (model.py): per-team attack/defence, per-team first-half share, per-team corner
   attack/defence, per-competition level/home edge/first-half share/corner level, country-pool strength offsets learned
   from cross-border cup games, shrink after long breaks. Coordinate search over 11 learning rates, 48 configurations
   (results/tuning_log.csv). Variants: Poisson, and negative binomial + per-line Platt recalibration.
3. **Stage 2, gradient-boosted Poisson mean** (sklearn HistGradientBoosting, Poisson loss) on stage-1 outputs plus lagged
   form (exponentially weighted goals, half-time goals, corners, shots for and against), rest days, month, cup/neutral/
   women/international flags. Variants: NB, NB + Platt.
4. **Blend**: mean of the stage-1 and stage-2 means, NB + Platt.

Winners (lowest mean log loss 2016-2025): first half = blend; 90-minute goals = stage 2 NB + Platt; corners = blend.
NB size: first half Poisson-like (r huge), goals r=60, corners r=100 (fitted on 2022-2026 out-of-sample means for
the committed calibration; the book-line test used the 2021-2025 version).

## Walk-forward results (same games as the current approach)

Mean over lines (first half 0.5/1.5/2.5; goals 1.5/2.5/3.5/4.5; corners 7.5-12.5). Full table:
results/walkforward_metrics.csv; per competition: results/by_competition.csv.

| Family | Test | Games | Model log loss | Current log loss | Model Brier | Current Brier | Model MAE | Current MAE |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| First half | 2016-2025 | 103,306 | 0.5321 | 0.5337 | 0.1772 | 0.1778 | 0.841 | 0.843 |
| First half | 2026 | 13,468 | 0.5404 | 0.6244* | 0.1803 | 0.1841 | 0.870 | 0.876 |
| 90-min goals | 2016-2025 | 421,811 | 0.5444 | 0.5474 | 0.1828 | 0.1840 | 1.330 | 1.338 |
| 90-min goals | 2026 | 19,260 | 0.5630 | 0.5653 | 0.1900 | 0.1909 | 1.337 | 1.340 |
| Corners | 2016-2025 | 79,016 | 0.6096 | 0.6123 | 0.2105 | 0.2116 | 2.678 | 2.689 |
| Corners | 2026 | 12,358 | 0.6115 | 0.6125 | 0.2113 | 0.2118 | 2.662 | 2.667 |

\* The current approach's 2026 first-half figure is inflated by over-confident over-0.5 probabilities (log loss 0.76 at
that line); on 2016-2025 its gap to the new model is 0.0016.

Per year (log loss, model minus current): first half -0.0001 to -0.0024 every year; goals -0.0023 to -0.0040 every year;
corners better in 10 of 11 years (2022: +0.0002).

Calibration (results/calibration_deciles.csv, 2016-2026, chosen models): largest decile gap between predicted and
observed frequency 0.7-1.4 points (goals 2.5: 1.0; first half 0.5: 1.4; corners 9.5: 1.4).

Checked for a known weakness of rating models, teams that just changed division (first 120 days after promotion or
relegation, 2016-2025): mean residual of the chosen 90-minute goal mean +0.000 goals (13,903 games) vs +0.009 for all
other games; first half -0.005 vs +0.011; corners -0.02 vs -0.09. No promoted-team bias, so no correction was added.

## Monte Carlo (results/simulation.json, results/simulation_check.csv)

844,232,600 draws in total: 200 gamma-Poisson outcome draws for each of 692,163 held-out game-families (138.4 million
draws; the simulated over-rates match the analytic probabilities and the observed rates within about 1 point), plus
game-level bootstrap and sign-permutation resamples of the book-line result (200,000 each per subset) and a paired
game-level bootstrap of model vs naive base rate (82.4 million).

## Book-line test (final exam, never tuned on)

Files: results/booklines_rows.csv (every row with p, p_push, matched team keys and the naive base rate),
booklines_summary.csv, booklines_subsets.csv, booklines_bootstrap.csv, booklines_vs_base_rate.csv.

How each p was made: the game was added as a query row dated the day before its listed date (five days before for the
118 rows whose date is only an upper bound), the stage-1 ratings walked all earlier games, the 2026 stage-2 fold
models (fitted on games before 1 January 2026) and calibration fitted on 2021-2025 gave the probability. Rows within a
game are correlated, so intervals are also given by game-level bootstrap. Break-even at 1.91 is 52.38%.

| Set | Contracts (model side) | Games | Hit | Wilson 95% | Game bootstrap 95% |
|---|---:|---:|---:|---|---|
| All rows | 381 | 157 | 68.2% | 63.4-72.7% | 63.0-73.4% |
| All, edge >= 0.03 | 354 | 157 | 68.9% | 63.9-73.5% | 63.4-74.3% |
| All, edge >= 0.05 | 336 | 155 | 69.6% | 64.5-74.3% | 64.0-75.2% |
| All, edge >= 0.08 | 300 | 153 | 72.3% | 67.0-77.1% | 66.3-78.1% |
| Logged sides only (no synthetic complements) | 364 of 519 | 157 | 68.7% | 63.7-73.2% | |
| First half | 136 | 134 | 74.3% | 66.3-80.9% | 66.7-81.4% |
| 90-min goals | 165 | 148 | 60.6% | 53.0-67.7% | 53.0-68.1% |
| Corners | 80 | 80 | 73.8% | 63.2-82.1% | 63.8-83.1% |
| Lines near even (naive 0.4-0.6) | 109 | 98 | 62.4% | 53.0-70.9% | 52.7-71.7% |
| Model differs from naive pick | 25 | 24 | 56.0% | 37.1-73.3% | |
| Model >= 5 points more confident than naive, same side | 90 | 71 | 84.4% | 75.6-90.5% | |

Against the naive base rate on the same rows (game bootstrap, 200,000 resamples):

| Rows | Brier model | Brier naive | Difference (95%) | Hit model pick | Hit naive pick |
|---|---:|---:|---|---:|---:|
| All 762 | 0.2036 | 0.2136 | -0.0100 (-0.0165 to -0.0035) | 68.2% | 67.5% |
| Logged sides 519 | 0.2109 | 0.2199 | -0.0090 (-0.0163 to -0.0016) | 68.7% | 68.3% |
| Near-even 218 | 0.2310 | 0.2439 | -0.0130 (-0.0268 to +0.0009) | 62.4% | 60.6% |

Plain reading: the model's probabilities are better than the naive rates on the owner's games, and it knows when to be
more confident (84% when it is clearly surer than the naive rate). It does not show a proven edge over a sportsbook:
the high hit rates come mostly from lines that are not priced at 1.91, and on near-even lines the interval only just
clears break-even on a small sample. The owner's own prices were never recorded, so a profit figure cannot be given.

## Files

- data.py, fetch_fdcouk.py, fetch_espn.py: data assembly with receipts (private outputs).
- model.py: stage-1 ratings, features, NB/Platt helpers. experiments.py: tuning, annual folds, evaluation.
- baseline.py: the current approach reproduced. validate.py: comparison, choice, calibration, Monte Carlo.
- booklines.py: the book-line test. export.py: final fit on all games through 15 Dec 2026.
- predict.py: `predict(game, contracts, as_of=None)` from committed files only (pure Python + numpy + scipy).
- params/: stage1_params.json, state_teams.csv.gz (12,071 teams active since 2016: ratings and form as of 15 Dec 2026),
  state_comps.csv, state_pools.csv, stage2_{fh,ft,corners}.json (tree ensembles), calibration.json, meta.json.
- tests/test_predict.py: owner example, complementary sides, integer-line push, unknown team, leakage checks
  (5 passed; the as_of rebuild test needs the private games table and is skipped without it).
- Owner example (Man United v Coventry, state 15 Dec 2026): first-half over 0.5 p=0.809, goals over 2.5 p=0.685,
  corners over 10.5 p=0.419 (expected 1.62 first-half goals, 3.54 goals, 10.1 corners).

## Limits

- Half-time and corner data are thin outside Europe's main leagues: K League 1 and international qualifiers have none;
  J1 has 856 games with corners, UEFA qualifying rounds under 200. Those competitions fall back on competition-level
  and pooled corner/first-half parameters. The repository's research/bulk_stats tables (PR #27) are not on this branch,
  so their J1/Brazil corner rows were not added beyond what ESPN and football-data.co.uk give.
- ESPN corner counts agree with football-data.co.uk on 95.3% of shared games; near-zero ESPN corner rows are dropped.
- International finals with extra time cannot be told apart in the CC0 internationals file, so only friendlies and
  qualifiers/league phases enter as 90-minute rows.
- No lineups, injuries or weather (not reliably available historically). Gains over the current approach are small,
  as expected for goal totals, where most variance is irreducible.
- The current approach was reproduced from the repository code on this folder's data; its 2026 first-half lane looks
  mis-calibrated and that inflates the 2026 comparison for that family only.

## Closing-line test (18 December 2026)

Owner decision of 18 December 2026: historical closing lines and prices may be stored for evaluation only. This test
was run after the model was fixed. It changes nothing in the model, its parameters, its fold predictions or the
results above, and no price is used as a model input or to choose a model. Code: closing.py (download, join, test;
re-runnable). Raw price files and the per-game joined table are private, in
~/sports_private_data/model_boost_2026_12_17/soccer/closing/. Committed: results/closing_line_test.csv (hit rates and
returns by rule, threshold, competition and year) and results/closing_line_summary.csv (coverage by competition-season,
alias table, Brier/log loss/MAE, encompassing regression, calibration deciles, Monte Carlo draws). Neither file holds a
per-game price.

**What could be tested.** football-data.co.uk main-division CSVs (22 divisions, 280 files fetched 18 Dec 2026 with
receipts and sha256). From 2019-20 on they carry closing over/under 2.5 total-goals prices: Pinnacle (PC>2.5/PC<2.5),
market average (AvgC), best price (MaxC) and Bet365. Pinnacle closing prices stop in mid-January 2026 (the files
carry none after that). Where Pinnacle is missing, the market probability comes from the average closing price; that
applies to 14.3% of the games. Seasons 2015-16 to 2018-19 carry only pre-closing Betbrain averages. These are reported
separately as **pre-match, not closing**. The extra-league files (Brazil, MLS, J1 ...) carry closing 1X2 prices only,
with no over/under, so they cannot test this model. Asian handicap (AHCh) is a margin market, and the model forecasts
totals only, so it was skipped. **Corners and first-half goals:** no public historical source of closing prices for
these was found. football-data.co.uk has corner counts but no corner or half-time prices, and the datasets found by
search (Mendeley closing-odds sets, Apify scrapers of football-data) do not carry them. Only paid odds providers list
them, so they are not tested. The test therefore covers the TOTAL family (90-minute goals) at the 2.5 line only.

**Matching.** Matching used date within 1 day plus team keys. The alias table maps football-data names to the model's
team keys: 861 names have the same name in the games table's own football-data rows, and 1 explicit alias was found by
a date+score vote (B1 "Mouscron-Peruwelz" -> belgium|mouscron, 30/30 games). Of the 87,739 rows (2015-16 to 2026-27),
87,735 matched (99.995%). On every match the score agreed and the date was identical. The 4 unmatched rows are each
alone in their competition-season:
- Belgium 2016-17, Charleroi v Standard on 4 Dec 2016: not in the games table.
- Greece 2018-19, Panathinaikos v Olympiakos: no score (abandoned).
- Ligue 2 2025-26, Bastia v Red Star: no score.
- Greece 2026-27, Atromitos v AEK on 16 Dec 2026: after the data end of 15 Dec.

Matched games without a walk-forward prediction:
- 3,934 were played before 1 January 2016, outside the test years.
- 57 involve a team with fewer than 3 earlier games. experiments.py does not predict these by design (`ready` rule), so
  re-running the walk-forward code for those years gives the same gap. They are excluded; no prediction was made with
  later data.

**Predictions used.** These are the out-of-time fold predictions in folds/model_probs.parquet, chosen variant
stage2_nb_platt. Stage-1 ratings walk only earlier results. Stage 2 is refit each 1 January on earlier games, and the
dispersion and Platt calibrators are fitted on the 5 earlier years. Caveat: the variant was chosen on 2016-2025 log
loss (results only, no prices), which overlaps the test years. The market probability q is the closing price with the
margin removed proportionally. The model's side is over when p > q, otherwise under; the edge is |p - q|. Pushes are
impossible at 2.5. Break-even at 1.91 is 52.38%, but real closing prices vary, so the return at the actual closing
price is the measure that counts.

Games with closing prices and a fold prediction, by competition (2019-20 to 14 Dec 2026), 56,549 in total:

| Competition | Games | Competition | Games | Competition | Games |
|---|---:|---|---:|---|---:|
| EFL Championship | 4,116 | Premier League | 2,810 | Belgium First Division A | 2,208 |
| EFL League Two | 3,978 | Serie A | 2,810 | Greek Super League | 1,761 |
| EFL League One | 3,931 | Super Lig | 2,573 | Scottish Premiership | 1,652 |
| National League | 3,897 | Ligue 2 | 2,545 | Scottish Championship | 1,261 |
| Segunda Division | 3,428 | Ligue 1 | 2,463 | Scottish League One | 1,236 |
| Serie B | 2,827 | 2. Bundesliga | 2,277 | Scottish League Two | 1,222 |
| La Liga | 2,822 | Primeira Liga | 2,263 | Bundesliga | 2,259 |
| | | Eredivisie | 2,210 | | |

**Hit rate and return backing the model's side against the closing price** (over/under 2.5, all 22 divisions). Return
is the flat 1-unit stake return at the closing price, with a 95% bootstrap interval over games (10,000 resamples):

| Model differs from de-margined close by | Bets | Model side won | Wilson 95% | Market-implied win rate | Return at Pinnacle close (95%) | at average close (95%) | at best close |
|---|---:|---:|---|---:|---|---|---:|
| any | 56,549 | 45.5% | 45.1-46.0% | 46.1% | -4.6% (-5.6 to -3.7) | -7.6% (-8.4 to -6.7) | -2.8% |
| >= 0.03 | 29,477 | 43.1% | 42.6-43.7% | 43.9% | -5.5% (-6.9 to -4.1) | -8.5% (-9.7 to -7.3) | -3.6% |
| >= 0.05 | 16,289 | 41.6% | 40.9-42.4% | 42.3% | -5.3% (-7.2 to -3.3) | -8.5% (-10.2 to -6.8) | -3.3% |
| >= 0.08 | 5,361 | 39.1% | 37.8-40.5% | 39.8% | -5.8% (-9.3 to -2.3) | -9.1% (-12.2 to -5.9) | -3.6% |

When the model disagrees with the close it mostly backs the side the market makes the underdog, so hit rates sit below
50% by construction. The relevant comparison is the market-implied win rate, and the model's side wins about 0.5-0.7
points less often than the market already expected. Every return interval lies wholly below zero.

The BOOST_SPEC rule, which backs the model's side when |p - 0.5| >= threshold, hits 56.5% / 58.6% / 60.0% / 62.2% at
0 / 0.03 / 0.05 / 0.08 (Wilson lower bounds 56.1 / 58.1 / 59.4 / 61.4%, all above 52.38%). Those are short-priced
favourites, though: the market expected 56.1 / 58.0 / 59.5 / 62.0%. The return at the Pinnacle close is still
negative, at -2.5% (-3.3 to -1.7), -2.4%, -3.0% and -3.7%; at the best available close it is -0.7% to -1.7%. A hit rate
above 52.38% does not mean profit here.

**The close as a forecast, on the same 56,549 games:**

| Forecast of over 2.5 / total goals | Brier | Log loss | MAE total goals | RMSE |
|---|---:|---:|---:|---:|
| Closing market (de-margined; implied mean via NB r=60) | **0.2407** | **0.6742** | **1.282** | **1.602** |
| Model (stage2_nb_platt) | 0.2436 | 0.6802 | 1.292 | 1.616 |
| Average of model and market | | | 1.285 | 1.605 |
| Constant 0.5 | 0.2500 | 0.6931 | | |

- Brier, model minus market: +0.0029 (95% +0.0025 to +0.0032). MAE, model mean minus market-implied mean: +0.0099
  goals (95% +0.0081 to +0.0116). The market is better in 21 of 22 divisions on Brier; the exception is Scottish League
  Two, 0.2448 vs 0.2467.
- Encompassing test: a logistic regression of the over outcome on logit(market) and logit(model) gives a market
  coefficient of 1.11 (s.e. 0.04) and a model coefficient of -0.05 (s.e. 0.05). Once the closing price is known, the
  model adds no information.
- Market calibration (reference): all 10 deciles of the de-margined close lie within 1.6 points of the observed
  over-rate. The model's deciles are within 2.5 points.
- Per competition, no division shows a significant positive return. Scottish League Two at edge >= 0.05 (357 bets,
  53% won, +13% at the Pinnacle close) is the single best of 22 divisions and well within multiple-testing noise.
- Per year 2019-2025, the return at the Pinnacle close is negative every year. 2026 has only 157 Pinnacle-priced games
  (+18%, noise); at the average close, 2026 is -8.8%.

**Pre-match prices, not closing (January 2016 to May 2019, Betbrain average, 27,141 games):**

| Edge vs de-margined pre-match price | Model side won (Wilson 95%) | Return at average pre-match price (95%) | at best price |
|---|---|---|---:|
| any (27,141 bets) | 47.5% (46.9-48.1%) | -7.0% (-8.2 to -5.8) | -2.5% |
| >= 0.05 (5,682 bets) | 44.0% (42.7-45.2%) | -7.8% (-10.6 to -5.0) | -2.9% |

On Brier, the model is 0.2447 and the pre-match market is 0.2426 (difference +0.0021, 95% +0.0016 to +0.0026). The
model's encompassing coefficient is -0.004 (s.e. 0.08).

**Monte Carlo:** 13,155,440,000 draws, from bootstrap resamples of games and market-null simulations of the returns in
which outcomes are drawn from the de-margined close. This count is recorded in results/closing_line_summary.csv
(section simulation); results/simulation.json was left unchanged.

**Verdict.** On 56,549 out-of-time league games with real closing over/under 2.5 prices, the model is a decent
forecaster but clearly worse than the closing market. Its Brier score is 0.0029 worse and its goal MAE 0.010 worse,
both with intervals entirely on the wrong side. It adds nothing once the closing price is known (encompassing
coefficient about 0). Betting its disagreements with the close loses 4.6-5.8% at Pinnacle closing prices and 7.6-9.1%
at average prices, with every interval below zero, and the losses grow as the disagreement grows. That pattern means
the market is right when they differ. The high hit rates from backing p > 0.5 come from short-priced favourites, and
they also lose at the closing price. This test gives no evidence that the soccer totals model beats the sportsbook.
The first-half and corner families could not be tested, because no public closing prices exist for them.
