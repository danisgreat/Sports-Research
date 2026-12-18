# Australian rules model boost (17 December 2026)

Research only. These numbers come from walk-forward validation. Nothing here changes live picks, ranking rules or logs.

**Bottom line.** The new model is clearly better than the repository's current approach on held-out games, especially for AFL
margins and for everything in AFLW. On the 60 Australian rules contracts the owner actually supplied (the book-line
"final exam"), it did **not** beat the bookmakers. Its preferred side won 27 of 60 (45.0%, Wilson 95% interval 33.1% to 57.5%),
below the 52.38% break-even. There is no evidence of an edge against the books.

## Data used

| Competition | Source (original) | Rows | Years | Cross-check |
|---|---|---:|---|---|
| AFL (men) | afltables.com `stats/biglists/bg3.txt` (every VFL/AFL game, goals.behinds.points) | 17,056 (1897-2026) | fitted from 1985, warm-up to 1995, tested 2016-2026 | 3,097/3,097 games 2012-2026 equal the official AFL API (aflapi.afl.com.au); 5,328/5,329 games 2000-2026 equal Squiggle's games API |
| AFLW | official AFL API `aflapi.afl.com.au/afl/v2/matches` competition 3 | 825 (2017 to 27 Nov 2026) | all | 142/142 games 2017-2020 equal the gap-fill rows |

- All results are through 15 December 2026. The 2026 AFL season ended with the Grand Final on 26 September and the 2026 AFLW season on 27 November.
- The receipts are in the private folder: `raw/receipts.tsv` (URL, bytes and time for each download) and `tables/receipts_by_year.csv`.
- Squiggle was used for results only. Its tips and model predictions were never read. The one disagreement (Essendon v Port Adelaide, 23 Aug 2026: Squiggle 95-104) is settled by afltables and the AFL API, which both give 95-105.
- No odds, prices or lines were read or stored.
- Venue states are taken from the AFL API for AFLW and from a fixed venue-to-state map for afltables grounds.
- Each club's home state is fixed. Six SA/WA/QLD/NSW pairs are hard-coded, and every other club counts as VIC.
- Quarter length enters as a factor: AFL 0.8 in 2020 (16-minute quarters). AFLW quarters were 15 minutes until April 2022, so earlier games get 15/17.
- Other Australian rules competitions (VFL, SANFL, WAFL and others) do not appear in the logged cards, so they were left out.
- AFL team match statistics (inside 50s, clearances, contested possessions, tackles) were crawled from afltables: 2,715 match pages, 2014 to 2026, at 1.2 s per request. The crawl was stopped once the experiment showed no gain. They can only enter as lagged features. See "Models tried".

## Models tried (walk-forward only)

Every prediction uses only results known before the game: a result is known the day after it was played. Ratings
update game by game. The stage-2 regressions, the gradient boosting and the residual distributions are refitted every
1 January on earlier games. Rating hyper-parameters were tuned by coordinate descent on AFL 2000-2015 only
([tune.py](tune.py), [results/tuning_log.csv](results/tuning_log.csv)). The single AFLW-only parameter (the speed of
league scoring drift) was chosen on AFLW 2017-2021. The model choice used the selection years 2016-2019, and 2020-2026
were not used for any choice.

1. **baseline_current**: the repository's current approach, run on this same table. It uses
   `ml.sport_models.engine.design` (logistic rating K=0.20 with a home edge of 0.22, rolling sport statistics, rest, and the
   AFL fields scoring shots, accuracy, inside-50 share and clearance differential) and the `refresh/fit.py` recency-weighted
   ridge (alpha 120). Its probabilities come from the `engine.distribution` kernel over the earlier out-of-time archive.
2. **rating**: points-based attack and defence ratings per club and competition (model.py `rate`):
   - Each team is updated on a blend of actual points and scoring-shot-expected points (w = 0.2 on points, so accuracy is mostly treated as luck).
   - Margin and total errors have separate rates (0.09 and 0.05), with a larger rate early in the season.
   - Ratings regress 30% between seasons, and new clubs start low.
   - The league scoring level drifts.
   - The home edge is built from interstate travel (+5 points), distance and familiarity with the ground (games at that venue in the previous 3 years, +3 points per log-unit). Once those are in, a plain "nominal home" edge came out at 0.
3. **ridge_core**: a ridge correction on the rating projection plus its components (travel, familiarity, rest, finals, league level).
4. **ridge_full**: ridge_core plus lagged form (rating residuals) and lagged statistics.
5. **gbm**: HistGradientBoosting on the same features with absolute-error loss for the margin. AFL and AFLW are pooled, with features scaled by the league level.
6. **boost (chosen)**: the equal-weight mean of rating, ridge_core and gbm.
   - On the selection years the stage-2 variants were within 0.006 log loss of each other ([results/selection.csv](results/selection.csv)): ridge_core 0.5754, ridge_full 0.5754, boost 0.5761, rating 0.5767, gbm 0.5811.
   - I adopted the tie rule "within 0.001 of the best, take the most averaged model" after a first look at the selection years, not before it. If the single best is preferred instead, ridge_core is 0.0007 better on 2016-2019 and 0.008 worse on 2020-2026.
7. Tried with no gain:
   - a recent league-scoring feature for totals;
   - longer or shorter residual windows (4 to 12 years);
   - lagged afltables statistics ([results/stats_experiment.csv](results/stats_experiment.csv)): with them, selection-year log loss went from 0.5695 to 0.5699 for boost, from 0.5691 to 0.5712 for ridge_full and from 0.5751 to 0.5799 for gbm, all slightly worse. They are not used. Filling the current approach's inside-50 and clearance fields changed its log loss by less than 0.002.

**Outcome distributions** (model.py `ResidualModel`):
- margin = μm + s_m·z_m and total = μt + s_t·z_t;
- the scales are linear in the expected total, fitted on the competition's own earlier out-of-time residuals;
- (z_m, z_t) are resampled as pairs from the last 8 years of standardized out-of-time residuals, with small Gaussian jitter. This keeps the link between a blowout and a high total, and keeps the tails;
- the simulation gives integer home and away scores, so integer lines get an exact push mass and a home-and-away draw stands;
- finals that are level at the siren go to simulated extra time until there is a winner (AFL-ET-1).

## Walk-forward results (same games for both models)

From [results/same_games_vs_current.csv](results/same_games_vs_current.csv). Log loss and Brier are averaged over
P(margin > k) and P(total > k):
- AFL grids: k = −24.5, −12.5, −6.5, 0.5, 6.5, 12.5, 24.5 and 155.5 to 195.5;
- AFLW grids: k = −18.5 to 18.5 and 65.5 to 95.5.

The interval is a game-level bootstrap of the log-loss difference.

| Competition, years | Games | Margin MAE current → boost | Total MAE current → boost | Log loss current → boost | Difference (95% interval) |
|---|---:|---|---|---|---|
| AFL 2016-2026 | 2,270 | 27.12 → 26.63 | 23.98 → 22.42 | 0.5848 → 0.5503 | −0.0345 (−0.0407, −0.0283) |
| AFL 2016-2019 (selection) | 828 | 28.89 → 28.13 | 22.55 → 22.55 | 0.5860 → 0.5695 | −0.0165 (−0.0240, −0.0092) |
| AFL 2020-2026 (untouched) | 1,442 | 26.10 → 25.77 | 24.80 → 22.35 | 0.5841 → 0.5392 | −0.0449 (−0.0535, −0.0364) |
| AFLW 2023-2026* | 441 | 20.85 → 19.64 | 19.40 → 18.00 | 0.6393 → 0.5461 | −0.0932 (−0.1150, −0.0710) |

\* The current approach needs 100 earlier fitted AFLW games and an 80-game archive, so it only covers AFLW from 2023.
The boost covers every AFLW season: 2017-2026, 825 games, log loss 0.536 and margin MAE 18.75.

By family ([results/by_family.csv](results/by_family.csv)):

| | AFL margin | AFL total | AFLW margin | AFLW total |
|---|---|---|---|---|
| Log loss, all test years | 0.569 → 0.547 | 0.607 → 0.555 | 0.603 → 0.505 | 0.703 → 0.619 |
| Excluding 2020-2021 | 0.559 → 0.540 | 0.599 → 0.597 | same | same |

**Honest reading.**
- The AFL margin gain (about 0.5 points of MAE, about 0.02 log loss) is steady from year to year. It comes from points-based attack and defence ratings, the scoring-shot blend, and the travel and familiarity home edge.
- The AFL **totals** gain comes almost entirely from 2020-2021. The current approach did not know that 2020 quarters were 16 minutes, and it then over-projected 2021. Outside those two years the AFL totals are a tie.
- AFLW gains are large because the current approach's kernel archive is thin and AFLW scoring has trended up. The boost tracks the league level and the change in quarter length.

**Calibration** ([results/calibration_deciles.csv](results/calibration_deciles.csv)):
- AFL boost deciles are within about 1.5 points of the observed rates (for example, predicted 0.152 → observed 0.161 and 0.846 → 0.847). The current approach was miscalibrated at the extremes: predicted 0.053 → observed 0.196 and 0.929 → 0.977.
- AFLW boost is well calibrated from 0.2 to 0.9. Its lowest decile is over-confident (0.051 → 0.098), mostly from the very early seasons.
- Thresholds ([results/thresholds_boost.csv](results/thresholds_boost.csv)): AFL mean predicted rates match the observed rates within 1.5 points at every k. AFLW totals are still slightly under-projected (95.5: 0.155 predicted against 0.195 observed), as AFLW scoring keeps rising.

## Monte Carlo

[results/simulation.json](results/simulation.json) records 137,900,000 draws in all:
- 40,000 simulated scores for each of the 3,095 test games (123.8 million);
- 200,000 for each of the 27 book-line games (5.4 million);
- 8.7 million for the bootstrap and calibrated-expectation draws of the book-line result.

Checks ([results/simulation_checks.csv](results/simulation_checks.csv)):
- **Draws.** The simulated draw rate is 0.92% for AFL against 0.84% observed, and 1.31% for AFLW against 1.45% observed.
- **PIT.** The probability-integral-transform deciles of margin and total are flat, between 0.087 and 0.119 per decile against 0.100.
- **Simulation against the analytic CDF.** They agree within 0.011 at every AFL threshold. In 5.8% of AFLW games, all very lopsided (projected margins above 49 points), they differ by up to 0.16. The simulation enforces total ≥ |margin|, which the analytic CDF ignores. predict.py uses the simulation.

## Book-line test (final exam, never used for fitting or selection)

[results/book_lines_test.json](results/book_lines_test.json) and [results/book_lines_afl_rows.csv](results/book_lines_afl_rows.csv):
- **Coverage.** All 121 Australian rules rows (85 AFL, 36 AFLW; 63 HANDICAP and 58 TOTAL) matched a game in the table. 120 were graded (1 VOID).
- **Matching check.** The model's grade of every row equals the logged grade (agreement 1.000).
- **Model state used.** Each p comes from the 2026 walk-forward fold: ratings up to the day before the game, with stage-2 and residual models fitted on games before 1 January 2026.

| Set | Rows / picks | Brier (0.25 = coin) | Picks hit | Rate | Wilson 95% |
|---|---|---|---|---|---|
| All, the side with p > 0.5 | 120 / 60 contracts | 0.281 | 27 | 45.0% | 33.1%-57.5% |
| \|p − 0.5\| ≥ 0.03 | 51 | | 22 | 43.1% | 30.5%-56.7% |
| \|p − 0.5\| ≥ 0.05 | 44 | | 21 | 47.7% | 33.8%-62.1% |
| \|p − 0.5\| ≥ 0.08 | 35 | | 18 | 51.4% | 35.6%-67.0% |
| HANDICAP | 31 contracts | 0.268 | 14 | 45.2% | 29.2%-62.2% |
| TOTAL | 29 contracts | 0.295 | 13 | 44.8% | 28.4%-62.5% |
| AFL / AFLW | 42 / 18 | 0.287 / 0.269 | 20 / 7 | 47.6% / 38.9% | |
| Current approach, same rows | 60 contracts | 0.320 | 25 | 41.7% | |

- **Bootstrap by game.** The hit rate's 95% interval is 32.7% to 57.1% (100,000 resamples). The chance that the true rate is at or below 52.38% is about 0.88.
- **What it shows.** If the model's probabilities were right, its picks would have hit about 62.7%. They hit 45.0%. The model's disagreements with the bookmakers' lines are mostly its own error: on these games the lines contain information the model does not have, such as team selection, injuries, weather and market knowledge.
- **The Brier score is worse than a coin** (0.281 against 0.25), which means the model is over-confident relative to the lines.
- This sample is small (60 contracts, 27 games, all from August to November 2026). It cannot show a small edge, and it shows none.

## Files

- [data.py](data.py): downloads with receipts, cross-checks and the private games table.
- [fetch_stats.py](fetch_stats.py): afltables match statistics, used lagged only.
- [model.py](model.py): features, the rating engine, residual distributions and the baseline frame.
- [tune.py](tune.py): rating hyper-parameters, chosen on 2000-2015.
- [validate.py](validate.py): `walk`, `mc`, `book` and `export`. [experiments.py](experiments.py) runs the variant selection, and [report_tables.py](report_tables.py) makes the extra tables.
- [fitting.py](fitting.py): the final fit serialised to JSON (ridge coefficients and the gradient-boosted trees as node arrays, with no pickles).
- [predict.py](predict.py): `predict(game, contracts, as_of=None)`. Committed state:
  - [params/model_2026_12_15.json](params/model_2026_12_15.json), about 0.3 MB, fitted on games through 15 Dec 2026;
  - [params/rating.json](params/rating.json);
  - [state/team_state_2026_12_15.csv](state/team_state_2026_12_15.csv), readable ratings.
  - An `as_of` before the state needs the history table (`history=` or the private games.csv). Then everything is refitted on games known before `as_of`.
- [tests/test_predict.py](tests/test_predict.py): the owner's example, integer lines and push, AFLW WINNER with draw push, finals with no draw, unknown team, and a leakage check on a synthetic history.

Example (`python research/model_boost_2026_12_17/australian_rules/predict.py`), Collingwood vs Carlton, AFL, 20 March 2027:
- projected Collingwood margin +0.8 and total 170.3;
- P(Collingwood −12.5) = 0.357, P(Carlton +12.5) = 0.643;
- P(Over 165.5) = 0.561.

## Limits

- No team selections, injuries, weather or ground conditions are used. None are reliably available historically, and they were not invented.
- Venues in requests are not given. predict.py assumes the home club's most-used home ground over the last 2 years unless `game["venue"]` / `game["venue_state"]` is supplied. Neutral games get no travel or familiarity edge.
- Gather Round and other relocated games are only handled through the venue's state.
- AFLW history is short: 825 games, with expansion clubs from 2023.
- Finals extra time is simulated from a simple scoring-rate assumption. It affects about 1% of finals.
- The book-line exam is 60 contracts and cannot detect small edges.

## Closing-line test (18 December 2026)

Evaluation only. The owner allowed historical closing lines and prices for testing on 18 December 2026. They were read
after the model was chosen and frozen, and they changed nothing in it: no fit, prior, feature or choice. Re-run with
`python3 closing.py all` ([closing.py](closing.py)). The raw price files and the per-game join are kept private in
`~/sports_private_data/model_boost_2026_12_17/australian_rules/closing/`. Only summary tables are in this folder:
[results/closing_line_test.csv](results/closing_line_test.csv) and [results/closing_line_summary.csv](results/closing_line_summary.csv).

**Sources.**
- **First choice, not used.** The aussportsbetting.com AFL workbook answers with a Cloudflare challenge (HTTP 403). footywire's betting pages answer with a Turnstile CAPTCHA. Neither block was got round, and no mirror or archive copy of either was used.
- **Used: Betfair Exchange closing ladders**, AFL and AFLW, 2021-2026. These are the Betfair Data Scientists "Sports and Racing CSV Files" (public, no login). They give the best back and lay prices 60, 30 and 1 minute before the start for every half-point line of the Handicap and Total Points markets, plus Match Odds.
  - **Reading the closing line.** Each two-sided quote (lay/back ≤ 1.30, at 1 minute before the start, else 30) gives a mid-price point. A weighted logistic fit through those points gives the market median. The test line is the half-point line nearest that median, so pushes cannot happen. At that line the market's own probability averages 0.500.
  - **Closing price.** This is the side's best back price at 1 minute (else 30). If the side itself has no two-sided quote, the price comes from laying the opposite runner, L/(L−1). Stale one-sided quotes are ignored. The median closing price is 1.95.
  - **Check against Match Odds.** The ladder median agrees with the margin implied by Betfair's Match Odds: correlation 0.995 for AFL and 0.978 for AFLW.
- **Second yardstick (AFL only, no prices): Squiggle's "Punters" source.** This is an aggregate of bookmaker head-to-head odds that gives a home margin and a home win probability. It has margins only from 2019 (2017-2018 have win probabilities only, not used). It is used only to extend the comparison back before 2021.

**Matching.** Games were matched on competition, the same club pair in either order and the date within ±1 day, using an explicit alias table in closing.py.
- **Listing dates.** Betfair's EVENT_DATE is sometimes the day the market was listed, 3 to 12 days early. For those 28 events (9 AFL, 19 AFLW), a second stage accepts the game up to 14 days after the listed date when the final score is identical.
- **Coverage.**
  - Every AFL game in the table for 2021-2026 has a Betfair event (1,280/1,280).
  - AFLW has 682 of 683; Adelaide v Port Adelaide, AFLW 2025, has no settled Betfair event.
  - Of the 1,983 Betfair events, 1,962 matched. The 21 that did not match are 9 AAMI Community Series 2021 games, 9 AFL Pre Season 2026 games, 1 AFL Origin game and 3 events without results (Fremantle v Essendon listed 1 Jul 2026, Fremantle v Hawthorn listed 23 Sep 2026, and the AFLW game above).
- **Usable ladders.** A closing line could be read for AFL 1,278 handicaps and 1,276 totals, and for AFLW 383 handicaps and 278 totals. AFLW ladders are often too thin.
- **Checks.**
  - Betfair's own settlement equals the table's grade at the same line for 99.97% of runners. RUNNER_STATUS is used because IS_WINNER is set to 1 on every runner in much of the 2022 file.
  - Betfair's score fields equal the table's for 99.2% of games. The 14 that differ have matching pairs, dates and settlements.

**Model probabilities.** Every probability is out of time.
- The margin and total projections come from the existing 2021-2026 walk-forward folds (`folds/walk_predictions.csv.gz`, the chosen "boost"). Each game was rated only on earlier games, and the stage-2 models were fitted before 1 January.
- P(cover) comes from the model's own residual distribution for that year (`validate.boost_probs`), simulated with 100,000 draws per game (196.2 million draws in all). Finals use simulated extra time.
- No fold was missing, so nothing needed re-running.
- The intervals are Wilson 95% intervals and game-level bootstraps (20,000 resamples).

**Hit rate of the model's side at the closing line, 2021-2026** (break-even 52.38% at 1.91; about 51.3% at Betfair's ~1.95 after 5% commission):

| Competition, market | min \|p−0.5\| | n | Hit rate | Wilson 95% | Model expected | Brier model / market / coin | Return per unit at closing price (95% game bootstrap) | Net of 5% commission |
|---|---|---:|---:|---|---:|---|---|---|
| AFL handicap | 0 | 1,278 | 51.0% | 48.3-53.8 | 57.0% | 0.2547 / 0.2500 / 0.25 | −0.3% (−5.8 to +5.1) | −2.8% (−8.0 to +2.5) |
| AFL handicap | 0.08 | 450 | 53.6% | 48.9-58.1 | 63.1% | 0.2590 / 0.2501 | +4.9% (−4.1 to +14.0) | +2.3% (−6.6 to +11.1) |
| AFL total | 0 | 1,276 | 48.6% | 45.9-51.3 | 58.1% | 0.2641 / 0.2501 | −5.5% (−10.9 to +0.1) | −7.8% (−13.2 to −2.4) |
| AFL total | 0.08 | 565 | 47.4% | 43.4-51.6 | 63.3% | 0.2783 / 0.2502 | −7.0% (−15.3 to +1.3) | −9.3% (−17.6 to −1.2) |
| AFLW handicap | 0 | 383 | 49.6% | 44.6-54.6 | 58.0% | 0.2583 / 0.2496 | −2.8% (−14.9 to +9.5), 233 priced | −5.1% |
| AFLW total | 0 | 278 | 51.8% | 45.9-57.6 | 60.2% | 0.2621 / 0.2499 | +1.3% (−14.4 to +17.0), 143 priced | −1.1% |
| All, both markets | 0 | 3,215 | 50.0% | 48.2-51.7 | 57.9% | 0.2595 / 0.2500 | −2.6% (−6.2 to +1.0) | −5.0% (−8.5 to −1.5) |
| All, both markets | 0.03 | 2,479 | 50.1% | 48.1-52.0 | 59.7% | 0.2622 / 0.2501 | −2.5% (−6.6 to +1.7) | −4.8% |
| All, both markets | 0.05 | 1,958 | 49.9% | 47.7-52.1 | 61.3% | 0.2652 / 0.2501 | −2.4% (−7.1 to +2.2) | −4.8% |
| All, both markets | 0.08 | 1,322 | 50.5% | 47.8-53.1 | 63.6% | 0.2696 / 0.2499 | −0.8% (−6.5 to +4.9) | −3.2% |

- No row has a lower Wilson bound above 52.38%.
- By season, the AFL handicap hit rate ranges from 47.1% to 54.1%, and the AFL total from 43.6% to 55.1% (see the CSV).
- The one row that looks positive is AFL handicaps with |p−0.5| ≥ 0.08: 53.6% and +4.9% gross. Its interval includes zero, and it is one cell among 24 tried.

**The closing line as a forecast (same games):**

| | Model MAE | Closing-line MAE | Model − close (95% interval) | Slope of (result − close) on (model − close) |
|---|---:|---:|---|---:|
| AFL margin (1,278) | 26.03 | 25.65 | +0.38 (−0.02 to +0.79) | 0.21 |
| AFL total (1,276) | 22.77 | 21.78 | +0.99 (+0.61 to +1.37) | −0.09 |
| AFLW margin (383) | 18.54 | 17.97 | +0.57 (0.00 to +1.14) | 0.14 |
| AFLW total (278) | 17.66 | 17.01 | +0.65 (−0.13 to +1.43) | 0.12 |

- **Win probability against Betfair Match Odds** (games without a draw): log loss for AFL is model 0.578 against market 0.567 (n 1,102); for AFLW it is 0.497 against 0.482 (n 460).
- **Against Squiggle Punters (AFL):**
  - 2019-2020 (369 games; 2017-2018 have no Punters margin): MAE model 25.58, Punters 25.02.
  - Win-probability log loss on the same games without a draw (367): model 0.602, Punters 0.598.
  - 2021-2026: MAE 26.00 against 25.71.
- **Market calibration (reference).** Betfair Match Odds quintiles are within about 2 points of the observed home-win rates in AFL (for example, predicted 0.865 → observed 0.891). AFLW is noisier (0.762 → 0.848). At the test lines the market's own probability averages 0.500, against observed home-cover / over rates of 0.498 / 0.509 in AFL and 0.535 / 0.500 in AFLW.

**Verdict.** Against real closing lines (3,215 AFL and AFLW handicap and total sides, 2021-2026), the model does not beat the market:
- Its side wins 50.0% of the time (Wilson 48.2% to 51.7%), and it loses about 2.6% per unit staked at closing prices before commission (5.0% after).
- Bigger disagreements do not help. Picks with |p−0.5| ≥ 0.08 still hit only 50.5%, while the model expected 63.6%.
- The closing line is the better forecast on every measure: margin MAE 25.65 against 26.03, total MAE 21.78 against 22.77, and a lower Brier score and log loss. On totals the model adds nothing at all (slope −0.09).
- On margins it carries a little information the close lacks (slope about 0.2). That is far too little to pay the margin.
- The model is a good ratings model, clearly better than the repository's current approach. But the market already knows everything in it and more, such as team selection, weather and late news. Its disagreements with the closing line are mostly its own error.
- So it should not be used to bet against AFL or AFLW lines. This matches the 60-contract book-line exam above, now on a sample 50 times larger.
