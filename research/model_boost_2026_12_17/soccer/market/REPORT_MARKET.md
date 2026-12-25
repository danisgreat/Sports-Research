# Soccer: market-anchored models (18 December 2026)

## Verdict

**At any single bookmaker's price, nothing beats the soccer book.** At the market-average, Pinnacle, Bet365 or Betfair
exchange price, no frozen rule has a test-year return interval above zero. Only the best price across all
bookmakers shows a profit, and that profit comes from shopping for the best price, not from the model. The deployable
form, a single line at a standard -110 price, has no edge.

The test years are 1 Jan 2023 to 15 Dec 2026. Eleven rules were frozen on development years (to 31 Dec 2022) and
scored once.

- **One rule shows a profit, but only on paper.** The rule bets over/under 2.5 at the best recorded closing price
  (MaxC) when that price beats the market-anchored probability by at least 4%.
  - Return: **+7.3% on 2,047 bets (95% +2.3 to +12.2)**. It stays positive after a Bonferroni correction for 11
    rules (+0.2 to +14.3).
  - The model adds nothing to it. Its fitted residual coefficients are about 0, so the rule is in effect: "the best
    quoted price beats Pinnacle's de-margined closing probability".
  - It is not takeable as it stands:
    - The recorded best prices are maxima across many bookmakers. In 2019-20 to 2024-25 they imply a sure-bet
      arbitrage in 17-31% of games.
    - When football-data.co.uk's maximum-price series changed in 2025-26, the arbitrage share fell to about 1%. The
      rule's bets then fell to 192 a season and its return to +0.8% (2025-26) and -9.9% (2026-27, 76 bets).
    - The same bets at the Pinnacle close returned -0.9%, at the average close -1.5%, and at the Betfair exchange
      close after 5% commission +3.3% (95% -4.4 to +10.8; 827 bets).
- **One rule at early prices also shows a profit.** The market-residual model at the best early price returned
  +15.6% on 256 bets (95% +1.1 to +30.5). It does not survive the Bonferroni correction (-5.4 to +37.1). The same bets
  at the average and Pinnacle early prices returned +6.9% and +5.5%, with intervals that include zero.
- **Every other frozen rule's interval includes zero:** opening-line move prediction, bias rules, Asian-handicap
  residual and move models, consensus and sharp-vs-soft rules.
- **Forecasts.** The market-residual model is better than the early price, but only just:
  - Brier 0.24128 vs 0.24139, difference -0.00011 (95% -0.00019 to -0.00002). It gets this from documented biases,
    mainly late-season overs and the favourite side.
  - It is still well short of the closing price (0.24028).
  - It adds nothing once the close is known. Encompassing coefficient: -0.14, s.e. 0.11.
- **Early-to-close move: predictable, but too small to pay the margin.** The model's disagreement with the early
  price predicts the move to the close (development t = 31; test-year correlation 0.20; direction right 56.5% of the
  time). It does not predict the result beyond the early price (residual coefficient -0.00004, s.e. 0.028). The
  market moves toward the model on information that has no value for the result.
- **The Scottish League Two hypothesis is not confirmed.** It was pre-registered before any pre-2016 data were
  fetched, and tested on Jul 2010 to Dec 2015, which no earlier test had used. Result: 402 bets, +1.9% at the average
  early price (95% -9.0 to +12.5). The model's side won 47.5% against 43.5% implied by the market, which is not
  enough to pay the margin.
- **Deployable form.** The owner's soccer requests give a line with no price. With the line at a standard -110
  price, the market-anchored p stays close to 0.5: the blend gives the model a weight of 0.05-0.09 once a price is
  known. So no owner request at standard prices carries a proven edge.
  - 70% of the owner's 762 logged soccer lines lie more than 0.12 from even money: 96% of first-half lines, 53% of
    total-goals lines and 64% of corner lines. A standard price on those lines is implausible, so they need the real
    price before any market-anchored statement can be made.

## 1. Protocol and data

- **Development and test.** Development is games up to 31 Dec 2022; test is 1 Jan 2023 to 15 Dec 2026. Priced data
  start in 2005-06, so the calendar cut leaves about 80% of priced seasons in development.
  - Fitted models were chosen on out-of-sample development years: refit each year on earlier development years.
    That means 2018-2022 for the early-price models, 2012-2022 for the bias models, and 2021-2022 for the
    close-based models.
  - Final parameters were fitted on all development rows: params/market_params.json, `fit_to` <= 2022-12-31.
  - Rules were frozen in results/market_frozen.json (written 04:16 UTC, before the test step).
  - Caveat: the test years were already used by the closing-line test and the edge round for model-vs-price rules.
    They are untouched only for the new market-anchored models and rules here.
- **Prices:** football-data.co.uk main-division CSVs, 22 divisions.
  - 2015-16 to 2026-27: reused from ../closing.py, private.
  - 2005-06 to 2014-15: fetched here. 220 files, all HTTP 200, spaced 1.3 s, receipts with sha256 in the private
    folder. Of 77,768 rows, 77,668 matched to the games table (99.87%); the score agreed on every match.
  - Pre-2015 files carry only Betbrain average and maximum early prices.
  - Early ("pre-match") prices are collected Friday afternoon for weekend games and Tuesday for midweek games, so
    they are not true openers. Closing prices exist from 2019-20.
  - Pinnacle closing prices stop in January 2026. Betfair exchange prices exist from 2024-25 and are scored after 5%
    commission.
- **Per-game frame:** 165,403 games (134,834 development, 30,569 test). The over/under market probability is the
  proportionally de-margined price: Pinnacle first, then the market average, then the Betbrain average.
- **Asian handicap.** Each (line, de-margined price) is turned into an implied goal supremacy: the supremacy at which
  the home side's fair price has zero expected return. The total for this conversion comes from the early
  over/under price, using an independent Poisson pair.
- **Model inputs:**
  - the walk-forward 90-minute model of ../ (P(over 2.5), from 2016) and the edge round's margin model (from 2016);
  - schedule fields;
  - season phase (games played in the competition-season);
  - division tier;
  - and, allowed since 18 Dec, the prices: early, close, Pinnacle minus average, best minus average, overround.
- **Prices a bettor could take.** Average, Pinnacle, Bet365 and Betfair exchange (after commission) are single-book
  prices. "Max" is the best recorded price across bookmakers. It is used only with a guard, fixed before the test:
  a maximum more than 15% above the average price for the same side is dropped as stale. That guard removes the
  2025-26 Asian-handicap fault the edge round found: backing every side at the maximum would return +4.6%, and
  -3.2% once guarded.

## 2. Models built

Each model starts from the market's own probability: an offset in logit, or the implied supremacy for the Asian
handicap. It then learns only the residual. Regularisation was ridge or L2-logistic; lambda in {1, 30, 1000} was
chosen on out-of-sample development years.

| Family | What it predicts | Dev out-of-sample: model vs market |
|---|---|---|
| ou_resid_open | over 2.5 vs the early price (model gap, favourite-longshot slope, tier, early/late season, midweek, congestion, Pinnacle-vs-average, best-vs-average, overround) | log loss 0.677654 vs 0.677690 (early) |
| ou_bias_open | same without the score model, 2010-2022 | 0.679114 vs 0.679136 |
| ou_move | early-to-close move in logit | MSE 0.01528 vs 0.01609 for "no move" |
| ou_resid_close | over 2.5 vs the closing price | 0.676694 vs 0.676506 (close): worse than the close |
| ah_resid_open | goal margin minus early implied supremacy | MSE 2.48188 vs 2.48117: no gain |
| ah_bias_open | same without the score model | 2.48783 vs 2.48735 |
| ah_move | early-to-close change in implied supremacy | 0.025081 vs 0.025067 |

Development coefficients with standard errors are in results/market_dev_coefficients.csv. The score model's gap
coefficient on the outcome is about 0: -0.00004 (s.e. 0.028) against the early price, and -0.014 (s.e. 0.029)
against the close.

**Deployable blend** (params/market_params.json, `blend_ou25`), fitted on development years 2016-2022:

> logit p = c + a logit(market) + b logit(model)

| Price used | a | b (s.e.) | Rows |
|---|---:|---:|---:|
| Early price | 1.05 | 0.05 (0.06) | 53,158 |
| Near-even early price (|q - 0.5| < 0.08) | 0.93 | 0.09 (0.07) | 36,367 |
| Close | 1.10 | -0.08 (0.08) | 26,017 |

The model's distance from the early price: median 0.027, 99th percentile 0.117.

## 3. Test years: forecasts (results/market_test_forecast.csv)

| Over/under 2.5, 30,502 games | Brier | Log loss |
|---|---:|---:|
| Score model alone | 0.24328 | 0.67949 |
| Early price (de-margined) | 0.24139 | 0.67558 |
| Blend market + model | 0.24129 | 0.67537 |
| Market-residual model (ou_resid_open) | **0.24128** | **0.67536** |
| Closing price | 0.24028 | 0.67327 |

- Market-residual model minus early price (Brier): -0.00011 (95% -0.00019 to -0.00002). In the lower divisions:
  -0.00005 (-0.00018 to +0.00009).
- Encompassing against the close: close coefficient 1.09 (s.e. 0.03); residual-model coefficient -0.14 (s.e. 0.11).
- Move prediction:
  - Over/under: correlation 0.20 with the actual move; direction right 56.5%; MSE 0.01225 vs 0.01260 for "no move".
  - Asian handicap: correlation 0.08; direction right 51.6%.
- Asian-handicap margin MSE on rows with a close:

  | Forecaster | MSE |
  |---|---:|
  | Early supremacy | 2.5419 |
  | Residual model | 2.5415 |
  | Score model alone | 2.6226 |
  | Closing supremacy | 2.5235 |

## 4. Test years: the 11 frozen rules (results/market_test_frozen.csv, market_test_sanity.csv)

Rule selection, fixed before the dev run: per family, the price basis and threshold with the highest development
return among those with at least 300 bets. Fitted families used out-of-sample development predictions. Every family
chose the best ("max") price.

"EV at close" is each bet valued at the de-margined closing probability. It is a low-variance check of whether the
price beat the closing line.

| Rule (price, threshold) | Dev bets | Dev return | Test bets | Hit (decided) | Test return (95%) | Bonferroni interval (11 rules) | EV at close (95%) | Same bets, avg price | Same bets, Pinnacle |
|---|---:|---:|---:|---:|---|---|---|---:|---:|
| ou_resid_open (max, 0.04) | 645 | +6.8% | 256 | 51.2% | +15.6% (+1.1 to +30.5) | -5.4 to +37.1 | +5.4% (+4.4 to +6.5) | +6.9% | +5.5% |
| ou_bias_open (max, 0.04) | 2,114 | +3.3% | 257 | 50.2% | +11.3% (-3.1 to +26.0) | -8.9 to +31.8 | +5.1% (+4.0 to +6.2) | +2.9% | +3.2% |
| ou_move (max, 0.04) | 420 | +8.9% | 271 | 48.0% | +7.4% (-6.2 to +21.7) | -12.6 to +28.3 | +5.7% (+4.7 to +6.7) | -0.7% | -0.3% |
| **ou_resid_close (max close, 0.04)** | 1,798 | +1.3% | **2,047** | 49.3% | **+7.3% (+2.3 to +12.2)** | **+0.2 to +14.3** | +5.9% (+5.7 to +6.1) | -1.5% (close) | -0.9% (close) |
| ah_resid_open (max, 0.04) | 468 | +7.8% | 263 | 48.5% | -2.0% (-12.6 to +8.9) | -17.4 to +13.0 | +2.4% (+1.3 to +3.6) | -7.3% | -9.1% |
| ah_bias_open (max, 0.04) | 1,086 | +5.1% | 269 | 49.0% | -1.4% (-12.0 to +9.2) | -16.4 to +14.2 | +2.3% (+1.1 to +3.4) | -6.8% | -9.5% |
| ah_move (max, 0.02) | 1,179 | +8.6% | 785 | 52.0% | +4.0% (-2.4 to +10.5) | -5.3 to +13.6 | +2.2% (+1.5 to +2.8) | -1.5% | -1.3% |
| ou_consensus (max vs average, 0.02) | 4,485 | +4.3% | 451 | 34.6% | -9.1% (-20.9 to +3.7) | -26.3 to +9.2 | +2.1% (+1.3 to +2.9) | -17.3% | -12.0% |
| ou_sharp (max vs Pinnacle, 0.02) | 1,813 | +4.2% | 808 | 43.2% | +1.1% (-7.4 to +9.4) | -11.0 to +13.4 | +2.8% (+2.2 to +3.3) | -6.2% | -6.8% |
| ah_consensus (max vs average, 0.04) | 418 | +8.2% | 182 | 51.5% | +0.2% (-12.7 to +12.8) | -18.3 to +18.8 | -0.6% (-1.7 to +0.5) | -4.1% | -2.4% |
| ah_sharp (max vs Pinnacle, 0.02) | 1,635 | +7.5% | 586 | 53.4% | +6.9% (-0.6 to +14.3) | -4.1 to +17.6 | +2.2% (+1.5 to +2.9) | +0.9% | +0.3% |

How to read this:

- **The best price beats the close; no single book does.** All rules except ah_consensus have a positive EV at close
  at the best price. At single-book prices, every rule's return interval includes or lies below zero:
  results/market_test_sanity.csv lists every frozen rule's bets at every price with 95% and Bonferroni intervals.
- **Exchange prices.** The Betfair exchange prices (2024-25 on) are the cleanest takeable single price. On them the
  best rules return +3.3% (ou_resid_close, 827 bets, -4.4 to +10.8) and +11.1% (ou_resid_open, 104 bets, -11.5 to
  +33.9). Both intervals include zero.
- **The recorded best prices may not be takeable:**
  - In 2019-20 to 2024-25, the maximum closing over/under prices imply an arbitrage in 17-31% of games. Backing
    every side at the maximum close loses only 0.7-1.4%.
  - The best price often comes from a book that limits winning accounts, or is a stale quote.
  - From 2025-26 the series is much less generous: overround 3.6%, arbitrage 1.3%. The best rule's yield fell with
    it (results/market_test_by_season.csv):

    | Season | Bets | Return |
    |---|---:|---:|
    | 2022-23 (from Jan) | 461 | +8.5% |
    | 2023-24 | 752 | +5.0% |
    | 2024-25 | 566 | +13.9% |
    | 2025-26 | 192 | +0.8% |
    | 2026-27 | 76 | -9.9% |

- **Lower divisions** (League One, League Two, National League, Scottish Championship/League One/League Two, Serie B,
  Segunda). On the frozen rules, no lower-division interval is above zero at a single-book price. The best-price
  results are in the subset rows of market_test_frozen.csv. The one interval above zero, ou_move at the maximum
  price (+22.5%, 98 bets, +0.8 to +44.3), is 1 of 22 subset cells and is not significant after correction.
- The full grid of all bases and thresholds on test years is descriptive only, not frozen:
  results/market_test_grid_descriptive.csv.

## 5. Documented biases, pre-registered as features (results/market_bias_bins.csv)

These are the outcome minus the de-margined early price, in probability points. Development is 2010-2022; test is
2023-2026.

| Bin | Dev | Test | Closing price already moves toward it? |
|---|---|---|---|
| Late season (April-May), overs | +1.3 (t 3.3) | +2.0 (t 3.2) | yes, +0.5 to +0.7 |
| Early price >= 0.60 (the favourite side is the over) | +0.7 (t 1.4) | +2.2 (t 3.2) | yes, +0.2 to +0.3 |
| Early price < 0.40 | -1.5 (t -2.8) | +0.1 | - |
| Early season (< 4 games), Asian handicap: home margin minus implied supremacy | -0.032 goals (t -2.1) | -0.020 goals (t -0.7) | - |
| Tier, midweek, home underdog, Scottish divisions | all \|t\| < 2.4 in dev | mixed | - |

- The late-season over bias is the one that replicated in both periods. It is not tradeable, though (post-hoc,
  results/market_posthoc_late_overs.csv). Backing every April-May over on test years returned:
  - -2.6% at the average early price;
  - +0.6% (-2.2 to +3.4) at Pinnacle early;
  - +0.7% at the best price;
  - -8.5% on the Betfair exchange.
- The early prices lag a seasonal goal rise that the close partly corrects. The early price's margin is larger than
  the gap.

## 6. Scottish League Two: pre-registered test on unused data (results/market_sc3_preregistered.csv)

The plan was written to results/market_preregistration_sc3.json before any pre-2015-16 file was downloaded. It fixed
the data (SC3 games from Jul 2010 to Dec 2015), the rule (threshold 0.04, back the model's side), the model, and the
endpoint (return at the Betbrain average early price, bootstrap interval above zero).

- **The model** is the stage-1 walk-forward rating mean with a negative binomial (r = 60). A Platt calibration was
  refit each 1 January on the previous 3 years, using results only.
- **Why stage 1:** the chosen stage-2 model has no folds before 2016. On the 2016-2026 games, the stage-1 probability
  correlates 0.89 with the chosen model's.
- **Caveat:** the stage-1 learning rates were tuned on 2009-2015 results (no prices).

| Test | Bets | Model side won (Wilson 95%) | Market-implied | Return (95%) |
|---|---:|---|---:|---|
| **Primary: SC3, Jul 2010 - Dec 2015, average price, 0.04** | 402 | 47.5% (42.7-52.4) | 43.5% | **+1.9% (-9.0 to +12.5): not confirmed** |
| Same bets, best price | 402 | | | +7.5% (-3.6 to +18.7) |
| Threshold 0.02 / 0.06, average price | 666 / 206 | | | -0.4% / +4.7% (intervals include 0) |
| SC3 2008-2010 (warm-up ratings) | 159 | 45.9% | 46.4% | -1.5% (-18.9 to +16.5) |
| Placebo: other 21 divisions, same years | 13,338 | 44.7% | 44.3% | -5.7% (-7.5 to -3.9) |

- The model's side won about 4 points more often than the market implied in SC3. The other three Scottish divisions
  also returned slightly positive (descriptive, not corrected: SC0 +1.9%, SC1 +6.1%, SC2 +2.4%). Every non-Scottish
  top division lost.
- So Scottish totals may be a little soft, but the gap does not pay the average margin in any test so far.
- Proposal, unchanged from the edge round: a forward test from 1 Jan 2027, recording the price actually taken.

## 7. The deployable form (predict_market.py)

The owner's soccer requests give over/under lines for first-half goals, total goals and corners, with no price.

`predict(game, contracts, as_of=None, market=None)` returns each contract with these fields:

- p, and p_push for integer lines;
- market_p and p_model;
- anchor: prices / standard_line / none;
- ev_at_price, when a price is given;
- basis.

How it handles the market input:

1. **Prices supplied** (`market[label or family] = {"OVER": 1.95, "UNDER": 1.87}`; "open" and "close" sub-dicts are
   allowed; close is preferred). market_p is the de-margined price, and p comes from the development blend (b about
   0.05). p stays within a few points of market_p.
2. **No prices, line within 0.12 of the model's even point.** The line is taken at -110, so market_p = 0.5, and p is
   about 0.5 plus a small model tilt (b = 0.09). This is the honest market-anchored answer: at a standard price on
   a main line, the market already knows what the model knows.
3. **No prices, model more than 0.12 from 0.5.** That is beyond the 99th percentile of model-vs-price gaps. A
   standard price is then implausible, so p is the score model's own probability. The basis asks for the real
   prices.

The owner's 762 logged soccer lines (results of ../ book-line test; descriptive, nothing tuned):

| Family | Rows in case 2 (near even) | Rows in case 3 (needs prices) |
|---|---:|---:|
| First half | 12 | 260 |
| Total goals | 156 | 174 |
| Corners | 58 | 102 |

- First-half and corner prices have no public history, so the blend weights fitted on total-goals 2.5 are
  transferred to them, and the basis says so.
- To make these markets testable, record the offered over and under prices on every card, as allowed since 18 Dec
  2026.

Tests: tests/test_market.py (5 passed):

- the owner example without prices and with prices;
- sides sum to 1 (minus the push);
- integer-line push;
- leakage: every fitted parameter has `fit_to` <= 2022-12-31, and an as_of rebuild uses only earlier rows.

## 8. Rules and models tried, Monte Carlo

- **Development: 108 choices.** That is 87 rule cells (11 families x price bases x thresholds) plus 21 regularisation
  fits (7 families x 3 lambdas).
- **Frozen and tested once: 11 rules.** Bonferroni intervals are given for all of them.
- **Pre-registered SC3 test:** 1 primary endpoint and 5 secondary analyses.
- **Post-hoc after the test:**
  - the price sanity checks (not used to change any rule);
  - the bias bins (descriptive);
  - the late-season overs check.
- **Game-level bootstrap draws:** 1,223,870,000 (results/market_simulation.json: test 671.4 M, sanity 400.7 M,
  SC3 151.7 M).

## Files

- market.py, re-runnable. Steps: `older`, `frame`, `sc3` (run before `dev` so that no other analysis touched the
  pre-2016 SC3 rows first), `dev`, `test` (run once), `sanity`, `biases`, `posthoc`.
- predict_market.py and params/market_params.json (8 KB).
- tests/test_market.py.
- results/market_*.csv and json: aggregates only, no per-game prices.
- Private (~/sports_private_data/model_boost_2026_12_17/soccer/market/):
  - raw/: 220 football-data.co.uk CSVs, 2005-06 to 2014-15;
  - receipts_older.csv, alias_table_older.csv;
  - frame.parquet and frame_mk.parquet (the per-game price tables);
  - market_frozen_before_test.json: a copy of the frozen rules taken before the test ran; sha256 8f9524ac...;
  - logs.
