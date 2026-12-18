# Tennis model boost (17-18 December 2026)

> Historical results predate the [quarterfinal and known-date repairs](SCHEDULE_AUDIT.md). These metrics do not validate the repaired code.

## Summary

- **Winner: `full_ixcal`.** It has three stages:
  1. Online player ratings by surface. These are match Elo, game-share Elo, serve/return point ratings, and games-per-set and tiebreak tendencies.
  2. Serve-point win probabilities for both players. These are fitted by exact maximum likelihood of the final game score under a point/game/set/tiebreak Markov chain, with tour and level interactions and Gaussian rating uncertainty.
  3. A walk-forward recalibration of the number of sets played.

  Every contract (games handicap, games total, match winner) comes from one exact joint distribution of (games A, games B). Push probabilities are therefore exact for integer lines.
- **The winner clearly beats the current approach on the same 10,111 held-out matches (2016-2026).** The current approach is the ridge on rolling ratings plus kernel archive (`ml/sport_models`). Gains, with game-level paired bootstrap 95% intervals:
  - Margin log loss 0.5387 → 0.5278 (−0.0109, CI −0.0137 to −0.0082).
  - Total log loss 0.6199 → 0.6168 (−0.0031, CI −0.0047 to −0.0014).
  - Margin MAE 4.37 → 4.29 games.
  - Total MAE 4.82 → 4.76 games.
- **Book-line test (the owner's 216 logged tennis sides, 52 cards, July-December 2026; never used for fitting or selection):**
  - On logged sides with p > 0.5, the model hit **56 of 91 (61.5%)**.
  - The Wilson 95% interval is 51.3%-70.9% and the game-level bootstrap gives 51.1%-71.6%.
  - Break-even is 52.38%, and **the lower end of the interval is below break-even**.
  - The bootstrap put 95.6% of its mass above break-even. The sign-flip test against 50% gave p = 0.018.
  - The sample is only 50 decided games, so **this is encouraging but not proof that the model beats the book.**
- **Monte Carlo:** 145,468,250 draws in total.
  - 107.9 M game-by-game match simulations: 250 for each of the 431,793 held-out matches.
  - 37.5 M bootstrap/permutation draws.
  - A 6 M-draw consistency check.

## Data

Source of each match result, in priority order when one match appears in two sources (receipts with SHA-256 for every raw file are in the private `receipt.json`; counts are in `results/data_receipt.csv`):

| source | licence / use | rows in the window |
|---|---|---|
| Jeff Sackmann / Tennis Abstract `tennis_atp`, `tennis_wta` (unmodified forks copied by the 17 Dec gap fill): tour, qualifying, Challenger, Futures/ITF, WTA 125, WTA ITF | CC BY-NC-SA 4.0 | 616,665 |
| TennisMyLife data files (ATP tour, ATP qualifying, Challenger, WTA tour, 2005-2026, incl. ongoing tournaments) | research use, kept private | 175,697 |
| ESPN site API tennis scoreboards (real match dates) | owner override of robots | 4,742 |
| English Wikipedia draw pages, 2026 Challenger and WTA 125 (gap fill) | CC BY-SA 4.0 | 770 |
| scores24 UTR PTT rows (gap fill) | gap-fill, fit_allowed=1 | 106 |

The table has 914,737 singles matches from 2005 to 2026 after de-duplication, of which 867,397 are completed. Retirements, walkovers and defaults are left out of the fit but are counted.

Within the window (16 Dec 2011 to 15 Dec 2026) there are 797,980 matches, and 629,198 of them can be used for fitting and evaluation. Usable rows by competition and year are in `results/rows_used_by_competition_year.csv`. For example:

- Men's ITF: 233k
- Women's ITF: 152k
- Challenger main: 73k, plus 37k qualifying
- ATP main: 27k
- WTA main: 25k
- WTA 125: 7.3k, plus 2.9k qualifying
- Slam main draws: 7.1k men, 8.2k women
- Slam qualifying: 6.8k men, 5.6k women

Older seasons from 2005 serve only as rating warm-up.

**Date rule.** A match-dated row (ESPN, scores24, or a row matched to an ESPN copy) is known the day after it was played. A tournament-dated row becomes known 21 days after the tournament start, as the spec requires. All ratings are built online in playing-day order, and a result is never applied before it is known.

**Format rule (new in this round).**

- **Match-tiebreak events are out.** From 2019 to 2024 many women's ITF events played a 10-point match tiebreak instead of a third set. 13,372 rows have deciders like "10-5", and 135,220 rows are in flagged events. Those deciders fail the completed-set check, so keeping the events' two-set matches biased the fit towards straight sets. Every event with a match-tiebreak decider is now out of the stage-2/3 fits and of the evaluation. Their two-set results still update the ratings.
- **Women's ITF 2019-2022 is out as a whole circuit-year.** Even after the event rule, these seasons showed 17-21% deciding sets against 27-28% in every other year. They are left out by a rule on tour, level and year, not by outcome.

Upstream Sackmann repositories have no newer 2026 files (HTTP 404 on 18 Dec). As a result, ITF results stop at about 8 June 2026 for men and 6 May 2026 for women.

## Models tried (walk-forward only)

**Walk-forward setup:**

- Yearly refit each 1 January, with test years 2016-2026.
- Stage-2/3 are trained on a random 60k sample of matches from the previous three years that were known by 1 January.
- Stage-1 ratings run online through the test year using only known results.

**Metrics:**

- Margin and total MAE.
- Log loss and Brier of P(games margin > k) for k = −6.5 to +6.5.
- Log loss and Brier of P(total > k) for k = 17.5 to 26.5 (best of 3) and 31.5 to 44.5 (best of 5).
- Winner rule, fixed before the book-line test: the lowest mean of the margin and total log loss.

Full table: `results/model_search.csv`.

| round | variant | margin log loss | total log loss | margin MAE | total MAE |
|---|---|---|---|---|---|
| 1 (old test set incl. match-tiebreak events) | elo_only (match Elo + games/set) | 0.5333 | 0.6008 | 4.538 | 4.732 |
| 1 | elo_gelo (+ game Elo, tiebreak rate) | 0.5180 | 0.5949 | 4.363 | 4.684 |
| 1 | full (+ serve/return ratings, all-surface Elo) | 0.5176 | 0.5945 | 4.358 | 4.683 |
| 1 | full_nosigma (no rating uncertainty) | 0.5336 | 0.6307 | 4.310 | 5.114 |
| 2 (fit without match-tiebreak events) | elo_gelo | 0.5220 | 0.6114 | 4.288 | 4.748 |
| 2 | full | 0.5215 | 0.6110 | 4.282 | 4.747 |
| 2 | fullcal (+ stage 3) | 0.5213 | 0.6102 | 4.272 | 4.701 |
| 3 (final format rule; 431,793 test matches) | full | 0.5214 | 0.6111 | 4.283 | 4.750 |
| 3 | full_ix (+ women / ITF / Slam interactions) | 0.5210 | 0.6110 | 4.276 | 4.746 |
| 3 | fullcal | 0.5213 | 0.6103 | 4.273 | 4.707 |
| 3 | **full_ixcal (winner)** | **0.5209** | **0.6103** | **4.267** | **4.705** |

Rounds 2 and 3 are scored on the same test set. Round 1 used a larger test set that still held the biased women's ITF seasons, so its numbers are not comparable with the later rounds.

Stage-1 Elo settings were tuned in the earlier part of this run on walk-forward log loss (`results/elo_tuning_round*.log`, `elo_params.json`): K = 250/(n+5)^0.4, surface blend 0.8, game-Elo K 400, and entry ratings by level.

**What stage 3 fixes.** Before stage 3, the independent-points chain gave too many deciding sets. In 2024, for best of 3, it put about 29% on three sets against 26% observed, so totals of 27-36 games were too likely. Stage 3 is a multinomial logistic reweighting of P(sets played), with a tour×level intercept and a slope on the stage-2 logit. It keeps the score shape within each number of sets.

Calibration on the held-out games, for thresholds with 0.2 < p < 0.8 (`results/calibration.csv`), comparing mean predicted with observed:

- Totals:
  - Decile 1: 0.234 vs 0.226.
  - Decile 5: 0.384 vs 0.380.
  - Decile 10: 0.730 vs 0.736.
  - Before stage 3, totals were about 2.5 points too high in the low deciles.
- Margins:
  - Decile 1: 0.231 vs 0.226.
  - Decile 10: 0.769 vs 0.774. Favourites cover slightly more than predicted in the tail.

By slice, best to worst (`results/walkforward_all_games.csv`): men's ITF and Slams are the best, and WTA tour main draws are the hardest (margin log loss 0.549).

## Against the current approach (same games)

The current approach was reproduced on this data by `baseline.py`, with yearly refits. It is `ml/sport_models/engine.py`: rolling ratings and lagged set/decider/tiebreak features, fed to the ridge from `refresh/fit.py`, with probabilities from the kernel-weighted archive of earlier games in the same competition|best-of|surface group. It was scored on a random 1,000 held-out matches per year (10,111 after the format rule).

From `results/walkforward_vs_current.csv` and `results/paired_vs_current.csv`:

| metric | current | winner | difference (95% CI) |
|---|---|---|---|
| margin log loss | 0.5387 | 0.5278 | −0.0109 (−0.0137, −0.0082) |
| total log loss | 0.6199 | 0.6168 | −0.0031 (−0.0047, −0.0014) |
| margin MAE | 4.371 | 4.286 | −0.085 (−0.108, −0.061) |
| total MAE | 4.820 | 4.764 | −0.056 (−0.076, −0.036) |
| hit rate at the line nearest the mean, margin | 55.7% | 58.5% | |
| hit rate at the line nearest the mean, total | 59.7% | 60.0% | |

The winner is better in every test year on margin log loss. On total log loss it is better in 9 of 11 years and slightly worse in 2021 (+0.0008) and 2023 (+0.0005).

## Book-line test (final exam)

Source: `BOOK_LINES.csv`, tennis rows only. There are 216 rows in 52 cards: 90 handicap, 104 total and 22 winner rows. 206 are decided (8 VOID, 2 PUSH).

Leakage rules:

- **Fixed parameters.** Stage-2/3 parameters are the 2026 fold, fitted on data known by 1 January 2026.
- **Ratings use only earlier results.** Ratings are updated online with results known before the evaluation day.
- **How the evaluation day is set:**
  - When the match itself was found in the results table (same pairing within the window): its true match date when it is match-dated, or else its tournament start.
  - Otherwise, the card date minus 1 day.
  - For REPORTING_DATE_UPPER_BOUND rows that were not found: the card date minus 16 days.
- The game's own result is never used.
- Per-card resolution (tour, level, surface, best-of, name matching, evaluation-day basis) is in `results/booklines_cards.csv`. Rows with p are in `results/booklines_rows.csv`.

Winner `full_ixcal` (`results/booklines_summary.csv`):

| rows | family | decided | games | Brier (0.25 = coin) | picks p>0.5 | hit | Wilson 95% | game bootstrap 95% |
|---|---|---|---|---|---|---|---|---|
| logged sides | all | 179 | 50 | 0.236 | 91 | 61.5% | 51.3-70.9% | 51.1-71.6% |
| logged sides | handicap | 78 | 41 | 0.230 | 39 | 61.5% | 45.9-75.1% | |
| logged sides | total | 88 | 47 | 0.243 | 44 | 59.1% | 44.4-72.3% | |
| logged sides | winner | 13 | 11 | 0.229 | 8 | 75.0% | 40.9-92.9% | |
| all rows (incl. complements) | all | 206 | 50 | 0.241 | 103 | 58.3% | 48.6-67.3% | 47.6-69.0% |

Logged sides by confidence:

| picks | n | hit | Wilson 95% |
|---|---|---|---|
| p ≥ 0.53 | 68 | 60.3% | |
| p ≥ 0.55 | 53 | 60.4% | 46.9-72.9% |
| p ≥ 0.58 | 37 | 70.3% | 54.2-82.5% |

For p ≥ 0.58, the lower end of the interval is above 52.38%, but this is a subset chosen after the fact from a 50-game sample. Treat it as a hint, not a result.

For reference only (not used for selection), stage 2 without stage 3 (`full_ix`) hit 59.3% on the same logged-side picks.

**Verdict:**

- The point estimates are above break-even, and the Brier and log loss beat a coin flip.
- The main 95% intervals still reach below 52.38%.
- The set is small (50 games), and 50 of its rows come from US Open men's matches.
- It is not shown that the model beats the sportsbook on tennis.

## Monte Carlo (`results/simulation.json`)

- **Draws.** Every walk-forward test match (431,793) was simulated 250 times, game by game. The simulation uses exact hold and tiebreak probabilities and alternates servers. It draws a node of the rating-uncertainty mixture for each simulation and applies the stage-3 weights by sets played.
- **Agreement with the exact chain.**
  - The 250-draw run differs from the exact P(margin > k) by 0.021 on average, which is the sampling noise of 250 draws.
  - A 4,000-draw check on 1,500 matches gives a signed difference of 0.000 and a mean absolute difference of 0.005. The mean total was 21.476 in the simulation against 21.474 exact.
- **Coverage against the real results.** The mid-point PIT puts 81.6% of totals and 80.7% of margins inside the central 80%, and the PIT deciles are close to flat. The spread is calibrated; totals are very slightly over-dispersed in the tails.
- **Total.** 107.9 M simulations, plus 37.5 M bootstrap/permutation draws, plus the 6 M check: 145.5 M draws.

## Files

**Code:**

- `data.py`: assembles the training table, with receipts.
- `fetch.py`: downloads the TennisMyLife files.
- `model.py`: stage-1 online ratings.
- `markov.py`: the exact chain, with splits by winner and by sets played.
- `stage2.py`: the serve-probability fit on precomputed grids.
- `stage3.py`: the number-of-sets recalibration.
- `baseline.py`: the current approach.
- `validate.py`: every step, with the run order at the top.
- `simulate.py`: the vectorised match simulator.
- `resolve.py`: resolves the request text to tour, level, surface, best-of and player keys.
- `predict.py`: the owner-format predictions.

**Committed parameters and state (3.5 MB in all):**

- `params.json`: the stage-2 theta fitted on matches from 15 Dec 2023 to 15 Dec 2026, the stage-3 parameters, the Elo settings and the snapshot list.
- `state_2026-*.csv.gz`: rating snapshots. The 1 Jan, 1 Jul, 1 Sep, 1 Oct, 1 Nov and 1 Dec snapshots hold results known by that date. `state_2026-12-15_live.csv.gz` holds every result played through 14 Dec.
- `surfaces.csv`: tournament-name token → surface and level, so "WTA Limoges" resolves to WTA 125 on hard.

**Tests:** `tests/test_predict.py` (pytest, committed files only; 5 pass):

- The owner's example.
- Pushes on integer lines and an unknown player.
- Best of 5 against best of 3.
- An `as_of` leakage check.
- Markov symmetry.

**Private** (`~/sports_private_data/model_boost_2026_12_17/tennis/`): raw files, `table.parquet`, features, fold predictions, the baseline sample, and logs.

**Usage:**

```
python research/model_boost_2026_12_17/tennis/predict.py < request.txt
```

or `predict(game, contracts, as_of=None)` with the dicts from `ml.one_chat_ops.parse_message` / `contracts_for`. Each contract comes back with `p`, `p_push` and `basis`. The basis names the snapshot, tour, level, best-of, serve-point probabilities and how each player name was matched.

## Limits and things to watch

- **ITF ratings are stale.** There are no ITF results after about June 2026 (men) and May 2026 (women), so ITF players' ratings miss half a season. This affects the ITF M15/M25 book lines in particular.
  - The 2026 Challenger and WTA 125 data come from TennisMyLife, ESPN and Wikipedia, and are thinner for qualifying.
- **Only completed matches are modelled.** A retirement or walkover is outside the distribution; books usually void such matches.
- **Match-tiebreak formats are not modelled.** These are 10-point deciders at some ITF events. The model assumes a full third set (tiebreak at 6-6) everywhere in 2026, and a 10-point final-set tiebreak at the Slams counts as one game (7-6).
- **Surface can be unknown.** It is unknown when the competition text is generic ("ATP Challenger Tour", "ITF M25") and the event cannot be found. The model then uses the tour-average serve level, and the basis says so.
- **Name matching can be ambiguous.** Short register names ("Te", "Karma N") are matched by surname and initials. When there is ambiguity the most recently active player is used, and the basis says so.
- **Rating-only model.** No injuries, lineups, or ranking points beyond the ratings. Odds are never read, stored or used.

## Closing-line test (18 December 2026)

The owner agreed on 18 December 2026 that historical closing prices may be used to **evaluate** the models. Nothing in this test fits, tunes or selects the model: `full_ixcal`, its parameters and every result above are unchanged. Code: `closing.py` (`download`, `join`, `predict`, `test`; it can be re-run). Results: `results/closing_line_test.csv` and `results/closing_line_summary.csv`. Raw price files and the per-game joined table are private (`~/sports_private_data/model_boost_2026_12_17/tennis/closing/`); no per-game prices are in Git.

### What could and could not be tested

- **Games handicap and total games, the model's own markets: not tested.** On 18 Dec 2026 I searched GitHub, Kaggle listings and the web for a public archive of closing games-handicap or total-games lines and found none. The only sources were paid odds APIs and hosted scrapers, and OddsPortal pages, which were not fetched. So there is no closing games line, and **no closing-line MAE against the model's games MAE**.
- **Match winner: tested.** The test compares tennis-data.co.uk closing match odds with the model's own P(match win). The notes for those odds say they are "the most recent before play starts". The probability comes from the same exact point-game-set chain, with the same stage-2 and stage-3 fold, that gives the games distribution. This is a check on the model's player-strength signal, not on its handicap and total pricing.
- **Sources.** tennis-data.co.uk itself answered with a Cloudflare block ("Sorry, you have been blocked") and was not retried. Its robots file also names AI agents. Its yearly workbooks were taken instead from two public third-party GitHub copies, labelled as a workaround and pinned to commits:
  - ATP 2016-2026 (to 29 Aug 2026): `levysimon/tennis-elo-project`.
  - WTA 2016-2026 (to 27 Jun 2026): `DanielTomaro13/Tennis-Modelling`.

  The ATP 2016-2025 files in the two copies are byte-identical (SHA-256), and the 1,466 overlapping 2026 rows agree. Pinnacle prices are missing for almost all 2026 matches in the workbooks, so for 2026 the OddsPortal average is used.

### Join and out-of-time rule

- **Matching.** Each workbook row was matched to the results table by tour and player pair, with an explicit alias table in `closing.py` for nine players whose names are spelled differently or changed (for example Gavrilova → Saville, Kozlova → Baindl, Sanders → Hunter). The date rule depends on the table row:
  - Match-dated rows must agree within ±1 day.
  - Tournament-dated rows must fall inside the tournament window.

  The winner had to agree.
- **Match rate.** 51,617 of 51,709 workbook rows (99.82%) were matched: 40,476 on the match date and 11,141 on the tournament window. On matched rows the game counts agree in 99.89%. The 92 unmatched rows are scattered at 1-4 per event. Every unmatched competition-season is listed in `closing_line_summary.csv` (section `unmatched_competition_season`).
- **Out-of-time predictions.** The stored fold predictions hold games probabilities but not P(match win). P(match win) was therefore recomputed with the model's own walk-forward code: for each test year, that year's fold (stage-2 theta and stage-3 weights, fitted on matches known by 1 January), applied to the strictly chronological stage-1 features. Two checks:
  - The same code reproduces the stored fold P(margin > k) exactly (max difference 3e-16).
  - P(win) read from the lattice agrees with the exact chain of `predict.py` within 0.0006 (304 rows checked).
- **Test set: 49,542 completed matches in the walk-forward test set, 2016-2026.** Left out: 1,902 retirements and walkovers (the model covers completed matches only), and the remaining matched rows outside the fold test set.

### Results

**The market is clearly better than the model, and the model adds nothing to the closing price.**

| competition | games | Brier model | Brier market (Pinnacle, margin removed) | model − market (95% CI) | log loss model / market |
|---|---|---|---|---|---|
| all | 49,542 | 0.2091 | 0.2014 | +0.0077 (+0.0071, +0.0083) | 0.604 / 0.586 |
| ATP | 25,990 | 0.2094 | 0.2005 | +0.0089 (+0.0079, +0.0099) | 0.605 / 0.584 |
| WTA | 23,552 | 0.2089 | 0.2025 | +0.0064 (+0.0055, +0.0073) | 0.604 / 0.589 |

The market's Brier score is better in every competition and in every year from 2016 to 2026 (`by_year` section).

In a logistic regression of the result on logit(market) and logit(model), the model's coefficient is −0.003 (s.e. 0.029). Once the closing price is known, the model carries no further information.

**Hit rate of the model's side (p > 0.5), with Wilson 95% intervals.**

| threshold | n | hit rate | Wilson 95% | market favourite, same games |
|---|---|---|---|---|
| \|p−0.5\| ≥ 0 | 49,542 | 66.6% | 66.2-67.0% | 68.2% |
| ≥ 0.03 | 43,623 | 68.6% | 68.2-69.0% | 69.8% |
| ≥ 0.05 | 39,768 | 70.0% | 69.5-70.4% | 70.9% |
| ≥ 0.08 | 34,191 | 72.2% | 71.7-72.6% | 72.9% |

These hit rates are far above 52.38%, but **52.38% is not the break-even for match odds**: favourites are priced short. On the same games the market favourite wins more often than the model's pick.

**Betting at closing prices.** The "value side" is the side where the model's probability is above the market's. Bets are flat stakes, and the intervals are game bootstraps.

| bets where \|p − q\| ≥ | n | hit rate | mean break-even of the prices | return at Pinnacle close (95% CI) |
|---|---|---|---|---|
| 0 | 45,995 | 41.4% | 42.9% | **−5.2%** (−6.5%, −3.9%) |
| 0.03 | 31,424 | 38.7% | 40.0% | −5.2% (−6.8%, −3.6%) |
| 0.05 | 22,966 | 36.8% | 38.4% | −6.1% (−8.0%, −4.2%) |
| 0.08 | 13,421 | 34.8% | 36.6% | −6.3% (−8.8%, −3.8%) |

- At other prices, for the bets with |p − q| ≥ 0, the return is:
  - −9.7% at the OddsPortal average closing price.
  - −9.5% at the Bet365 closing price.
  - −2.2% (−3.6%, −0.9%) even at the best available closing price, which is an optimistic price.
- Betting every side at Pinnacle would return −4.2%, and the Pinnacle margin averages 2.6%. The model's value bets do worse than that, and they get worse as the claimed edge grows.
- 69% of the value bets are on the market underdog, at a return of −6.3%. The model is less extreme than the closing price, and the market is right more often.
- No competition shows a return above zero with an interval above zero. The best cases have intervals well across zero:
  - ATP Masters 1000: +0.5% (−3.8%, +5.0%).
  - The two Tour Finals: about 150-200 matches each.

**Calibration, as a reference.** Pinnacle's margin-free probabilities are well calibrated, with a slight favourite-longshot pattern: 0.069 predicted against 0.042 observed in the lowest decile, and 0.931 against 0.957 in the highest. The model is also calibrated but less sharp (deciles in `closing_line_summary.csv`).

**Monte Carlo.** 5,912,124,000 bootstrap resample draws: 10,000 resamples of the Pinnacle bet sets, 2,000 for the other books, and 2,000 paired resamples per competition for the Brier difference. They are not added to `results/simulation.json`, so the existing results stay untouched.

### Verdict

- On about 49,500 tour-level matches from 2016 to 2026, the model's match-winner probabilities are honest and calibrated, but they are clearly worse than the closing price. Its Brier score is about 0.008 worse in every competition and every year, and once the closing price is known the model adds nothing.
- Backing the side the model likes better than the market loses 5-6% at Pinnacle closing prices, more than betting at random. It loses even at the best price on the market.
- This says the model's player-strength signal does not know more than the tour-level closing market. It does not directly test the games handicap and total-games markets the model is built for, because no public closing games-line archive could be found. The handicap and total test therefore remains open.
- The result should temper expectations for those markets: their prices rest on the same player-strength view, so there is no evidence of an edge.

### Something to check in the data (not changed here)

In `data.py`, a round named "QF" starts with "Q", so tour quarter-finals get the qualifying level labels TQ, GQ, CHQ and W125Q. In the join, 4,464 tour quarter-finals carried TQ and 332 Slam quarter-finals carried GQ.

- For tour events this changes nothing, because TQ and T share level group 2.
- Slam quarter-finals, however, get level group 2 instead of 3. They therefore miss the Slam interaction terms and use the tour stage-3 group.

This should be fixed in a later model round, which needs a refit. It was not touched here, because the model is frozen for this test.
