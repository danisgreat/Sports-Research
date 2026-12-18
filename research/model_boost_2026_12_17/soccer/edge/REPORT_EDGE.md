# Soccer: beat-the-book round (18 December 2026)

## Verdict

**No soccer rule beats the book on the untouched test years (1 Jan 2023 to 15 Dec 2026).** Both frozen rules lose
at every price a bettor could realistically have taken:

- **Over/under 2.5 in the lower divisions** (frozen rule: League One, League Two, National League, Scottish
  Championship/League One/League Two, Serie B and Segunda; bet when the model differs from the de-margined opening
  price by at least 0.08). 748 bets. Return at the opening average price was -10.2% (95% -17.7 to -2.5). At the best
  opening price it was -6.6% (-14.6 to +1.5).
- **Asian handicap with a new margin model** (frozen rule: all 22 divisions, bet when the model's expected return at
  the de-margined opening price is at least 0.02). 26,504 bets. Return was -4.8% at the average price and -3.0% at
  Pinnacle's pre-match price. The best-price figure is +0.5% (-1.3 to +2.6), but it comes from a data fault: in
  2025-26 the "maximum" away handicap prices return +12.5% on every away bet. Without that season the best-price
  return is -2.4% (-3.6 to -1.1).

**What is real: the model gets closing-line value against football-data.co.uk's early prices, but too little to pay
the margin.** This was frozen as a hypothesis on development years and confirmed on the test years. When the model
disagrees with the early over/under price, the closing price moves toward the model's side 52.2% of the time and
away from it 45.4% (19,429 bets). The mean move is +0.29 probability points (95% +0.25 to +0.32). The bookmaker
margin is about 5-8% at average prices and about 1.5-4% at the best price. So the model has some of the
information the market adds between early prices and kick-off, but far too little to pay for it.

**Softer markets (corners, first-half goals).** No public historical prices exist, so only accuracy could be
checked. On the untouched years the existing model beats the competition base rate at every line, in both all
divisions and the lower divisions (Brier 0.0009 to 0.0033 better; every interval below zero). It stays calibrated:
the largest gap between any decile and its observed rate is 1.0 to 1.6 points. That is a calibrated forecast, not a
proven edge. The 90-minute goals model also hits 54.9% on near-even games at a fixed 2.5 line, yet it loses money
against real over/under 2.5 prices. A hit rate at a fixed line therefore says nothing about profit.

**Schedule and rotation signals:** European midweek games, rest days and fixture congestion add nothing. They did not
improve the totals or margin models on development years, and none of 18 pre-registered checks of the closing
market showed a gap that survived multiple testing on development years.

**One post-hoc hypothesis, not a finding.** Scottish League Two over/under 2.5 (model differs from the opening
price by at least 0.04) returned +12.7% at average prices on the test years (278 bets, 95% +1.0 to +24.4). It is 1
of 22 divisions, it was spotted after the test step, and it overlaps the closing-line test that first flagged it.
In development years the same rule returned -2.0% (-10.6 to +6.7). Treat it as a candidate for a forward test only.
Section 7 has the details.

No predict_v2.py: no new totals variant beat the current one on development years (section 3).

## 1. What was tested, and the protocol

- Every choice was made on games up to 31 Dec 2022: model variant, schedule fields, calibration, bet rule,
  threshold and subset. The rules were frozen in results/edge_frozen.json. The test years (2023-01-01 to
  2026-12-15) were scored once with `python edge.py test`.
- **Choices tried on development years (multiple-comparison count): 64.**
  - 12 margin models (4 variants x 3 Dixon-Coles rho values).
  - 18 totals variants (base, schedule fields added, and isotonic on top; 3 families x 2 subsets).
  - 16 bet rules (2 markets x 2 subsets x 4 thresholds).
  - 18 schedule checks of the closing market.
- **Selection rule, written down before the dev run:** per market, the highest development-year return at the best
  opening price among the 8 rules with at least 300 bets.
- **Owner rule:** prices are used for evaluation only. No price, line or price-derived number enters any model,
  feature, prior or calibrator. Prices are read only in `market_cols()` and the evaluation functions, after the
  model variants were fixed.
- **Model predictions** are the walk-forward folds of ../experiments.py: stage-1 ratings walk only earlier results,
  stage 2 is refit each 1 January, and the NB size and Platt scaling are fitted on the 5 earlier years.
  - Caveat (inherited): the 90-minute variant was chosen in the main round on 2016-2025 results, with no prices
    involved. That choice overlaps the test years.
- **Prices** come from the football-data.co.uk main-division CSVs (22 divisions, 2015-16 to 2026-27), fetched by
  ../closing.py with receipts. Raw files and the joined per-game table are private.
  - Early ("opening-ish") prices: football-data's pre-match columns. Its notes say these are collected on Friday
    afternoons for weekend games and Tuesday afternoons for midweek games. They are not true openers.
  - Closing prices: the last price before kick-off, from 2019-20 on.
  - Before 2019 only Betbrain average and maximum early prices exist (no closing prices), so CLV is measured from
    2019-20 on.
  - Pinnacle prices stop in January 2026. Betfair exchange prices (BFE) exist from 2024-25 and are scored after 5%
    commission.

## 2. Margin model for Asian handicaps (new)

A home-goals model and an away-goals model: HistGradientBoosting with Poisson loss on the stage-1 rating features,
refit each 1 January (walk-forward). The score grid is independent Poisson with a Dixon-Coles low-score factor.

| Variant (dev holdout 2020-2022, 123,536 games) | 1X2 log loss | Brier, margin > -1.5/-0.5/0.5/1.5 | Margin MAE |
|---|---:|---:|---:|
| Stage-1 ratings | 0.98937 | 0.16502 | 1.2702 |
| Stage-2 total split by the stage-1 ratio | 0.98884 | 0.16487 | 1.2691 |
| Stage-2 per side | 0.98715 | 0.16443 | 1.2676 |
| **Stage-2 per side + schedule fields (chosen)** | **0.98699** | **0.16440** | 1.2674 |

Rho was fitted on 2016-2019 (-0.05, best of 0 / -0.05 / -0.1). Table: results/edge_dev_margin_models.csv.

Against the closing market on half-ball lines (no pushes), the model is clearly worse. Test years, 7,641 games:
Brier 0.2550 for the model vs 0.2497 for the market. The model's score is worse than a constant 0.5 would get.
Encompassing regression: model coefficient +0.03 (s.e. 0.07), market coefficient 0.74 (s.e. 0.26). The model adds
nothing once the closing line is known. Its claimed edge on the bets it picks averages 11.8%, which shows its
disagreements with the market are mostly noise.

## 3. Totals: schedule fields and calibration (development years)

Mean log loss over the lines, on the 2020-2022 holdout (schedule-field stage 2 refit walk-forward; isotonic fitted on
2016-2019):

| Family | Games | Current model | + schedule fields | + isotonic |
|---|---:|---:|---:|---:|
| First-half goals | 37,736 | 0.53185 | 0.53185 | 0.53197 |
| 90-minute goals | 123,536 | 0.54487 | 0.54478 | 0.54490 |
| Corners | 28,778 | 0.64718 | 0.64715 | 0.65363 |

The differences are below 0.0001 and are not consistent across subsets: in the lower divisions, schedule fields are
worse for goals and corners. Isotonic is worse everywhere, because Platt scaling is already in place. **Decision: the
current totals model stays. There is no predict_v2.py.**

## 4. Over/under 2.5 against early prices: CLV and return (frozen rule and all 16 rules)

Frozen rule on test years: **lower divisions, model differs from the de-margined early price by >= 0.08**.

| | Dev (2016-2022) | Test (2023-2026) |
|---|---:|---:|
| Bets | 857 | 748 |
| Model side won (Wilson 95%) | 46.2% (42.9-49.6) | 42.0% (38.5-45.6) |
| Market-implied win rate of that side | 45.3% | 43.5% |
| Return at early average price (95%) | -4.5% (-11.5 to +2.4) | **-10.2% (-17.7 to -2.5)** |
| Return at early best price | +0.4% (-7.1 to +7.6) | -6.6% (-14.6 to +1.5) |
| Return at Pinnacle early price | -7.0% (394 bets) | -6.2% (-16.4 to +3.9; 456 bets) |
| Betfair exchange early price, after 5% commission | - | -14.6% (509 bets) |
| Close moved toward / away from the bet | 69.5% / 28.5% | 61.2% / 36.0% |
| Mean move toward the bet (de-margined probability) | +1.8 pts | +0.9 pts (0.7 to 1.1) |
| Early average bet valued at the de-margined close | -3.7% | -5.5% |

CLV hypothesis (frozen in dev: all divisions, threshold 0.02):

| Period | Bets | Close moved toward / away | Mean move | Return: early avg / best / Pinnacle |
|---|---:|---|---:|---|
| Dev | 32,469 | 54.8% / 43.2% | +0.47 pts | -6.4% / -2.0% / -3.6% |
| Test | 19,429 | **52.2% / 45.4%** | **+0.29 pts (0.25-0.32)** | -6.8% / -3.2% / -4.1% |

All 16 rules with intervals are in results/edge_{dev,test}_rules.csv. Every test-year return interval at the average
or Pinnacle price lies below zero or includes zero. The CLV share is above 50% for every rule in both periods.

Forecast quality on the same games (test years, 30,502 games):

| Forecaster | Brier | Log loss |
|---|---:|---:|
| Model | 0.2433 | 0.6795 |
| Early market (de-margined) | 0.2414 | 0.6756 |
| Closing market | 0.2403 | 0.6733 |

In the lower divisions the figures are 0.2457, 0.2440 and 0.2434. Encompassing against the close: model coefficient
-0.04 (s.e. 0.07). Even the early prices know more than the model.

By division (results/edge_test_ou_by_div_season.csv, threshold 0.04, descriptive only): in test years 15 of 22
divisions lose at the best price. The closing price moves toward the model in 19 of 22 divisions.

## 5. Asian handicap against early lines: frozen rule

Frozen rule: all divisions, the model's expected return at the de-margined early price >= 0.02.

| | Dev | Test | Test without 2025-26 |
|---|---:|---:|---:|
| Bets | 46,306 | 26,504 | 19,840 |
| Stake ahead, of decided bets (Wilson 95%) | 49.6% (49.2-50.1) | 49.8% (49.2-50.4) | 49.5% (48.8-50.2) |
| Return at early average price | -4.1% | **-4.8% (-5.9 to -3.7)** | -5.1% (-6.4 to -3.9) |
| Return at Pinnacle early price | -3.2% | -3.0% (-4.3 to -1.8) | -3.1% (-4.4 to -1.7) |
| Return at early best price | -1.3% | +0.5% (-1.3 to +2.6)* | **-2.4% (-3.6 to -1.1)** |
| Betfair exchange (5% commission) | - | -4.9% | -5.2% |
| Line or price moved toward / away | 50.8% / 47.8% | 50.4% / 48.2% | 50.9% / 48.1% |

\* results/edge_price_sanity_by_season.csv: in 2025-26, backing every away side at the "maximum" handicap price
returns +12.5%, against -1% at Pinnacle and -3.7% at the average. Those maximum prices are not takeable. They are
stale or erroneous quotes in the source column.

## 6. Schedule and rotation signals (European midweek games, rest, congestion)

- **Fields** (sched(), private sched.parquet), computed per team from the games table:
  - days since the previous game;
  - games in the last 7, 14 and 28 days;
  - days since the last continental club game and since the last domestic cup game;
  - days to the next continental game.
- **Pre-game timing:**
  - Past games are results already played.
  - The next continental fixture comes from the fixture list, which is published at the draw. It was kept out of
    the models and is reported on its own.
- **Coverage gaps:** continental competitions are well covered. Domestic cups are partial (the EFL Trophy is
  missing, and the FA Cup only appears from 2019), so lower-division congestion is undercounted.
- **In the models** (sections 2-3): the schedule fields made no difference that matters.
- **Against the closing market** (results/edge_{dev,test}_schedule_checks.csv): 18 pre-registered checks. Each
  tested whether, inside one schedule bin, the outcome minus the de-margined close averaged zero.
  - On development years the largest was |t| = 2.48 (over/under, home side with 2+ more games in 14 days, -4.0
    points). None passed a Bonferroni bar of |t| > 2.99. On test years that bin was +0.4 points.
  - On test years one bin reached t = 3.8 (over/under, home side with 3+ more rest days, +3.5 points), but it was
    -1.1 points (t = -1.1) on development years. The sign flips, so it is noise.
  - No schedule rule was frozen.

## 7. Post-hoc: Scottish League Two (not a frozen rule)

Over/under 2.5, Scottish League Two only (results/edge_posthoc_sc3.csv):

| Threshold | Period | Bets | Won (Wilson 95%) | Market-implied | Return at early average price (95%) | Best price | Pinnacle |
|---|---|---:|---|---:|---|---:|---:|
| 0.04 | Dev | 550 | 47.3% (43.1-51.4) | 44.7% | -2.0% (-10.6 to +6.7) | +3.1% | +0.2% |
| 0.04 | Test | 278 | 57.2% (51.3-62.9) | 46.9% | +12.7% (+1.0 to +24.4) | +17.4% | +21.0% (196 bets) |
| 0.02 | Test | 491 | 54.8% (50.4-59.1) | 47.7% | +6.4% (-2.0 to +15.0) | +10.8% | +16.8% |

This was found by looking: 1 of 22 divisions, after the test step. It is the division the closing-line test also
flagged, but that test covered 2019-2026, so the two are not independent. In development years it was flat. A
Bonferroni correction over 22 divisions leaves the result at average prices insignificant. Stake limits in this
league are small.

**Proposal:** a forward test from 1 January 2027 with the rule exactly as above. The owner would record the price
actually taken; storing prices for evaluation was allowed on 18 Dec 2026. At about 70 bets a season, it needs about
3 seasons to say anything.

## 8. Corners and first-half goals: accuracy on untouched years, and what a price test would need

The existing walk-forward probabilities were compared with a naive rate: the same competition's over-rate in the
previous 3 calendar years. Test years 2023-2026 (results/edge_precision_softmarkets.csv; deciles in
edge_precision_calibration.csv):

| Market | Games (all / lower) | Brier model vs naive (all) | Difference (95%) | Lower divisions difference (95%) | Largest decile gap | Side p > 0.5 wins, near-even games (p 0.4-0.6) |
|---|---|---|---|---|---:|---|
| First half over 0.5 | 55,037 / 11,954 | 0.2038 vs 0.2067 | -0.0030 (-0.0034 to -0.0025) | -0.0014 (-0.0021 to -0.0006) | 1.6 pts | 56.5% of 1,203 |
| First half over 1.5 | 55,037 / 11,954 | 0.2242 vs 0.2267 | -0.0025 (-0.0029 to -0.0020) | -0.0023 (-0.0032 to -0.0016) | 1.3 pts | 56.5% of 9,816 |
| Corners over 9.5 | 46,331 / 9,744 | 0.2456 vs 0.2486 | -0.0031 (-0.0036 to -0.0025) | -0.0028 (-0.0038 to -0.0018) | 1.3 pts | 54.7% of 41,668 |
| Corners over 10.5 | 46,331 / 9,744 | 0.2347 vs 0.2381 | -0.0033 (-0.0038 to -0.0029) | -0.0031 (-0.0040 to -0.0021) | 1.4 pts | 55.4% of 20,597 |
| 90-min goals over 2.5 (reference) | 153,967 / 11,954 | 0.2359 vs 0.2414 | -0.0055 | -0.0039 | 1.5 pts | 54.9% of 100,357 |

Reading the table:

- The model is calibrated and beats base rates by similar margins on development and test years, so it does not
  decay. In the lower divisions the gain over the naive rate is smaller for first-half goals.
- The last column cannot be read as an edge. The 90-minute row shows why: 54.9% at a fixed 2.5 line, yet -4% to -7%
  against the real over/under 2.5 prices (section 4). Bookmakers move the price, or the line, to where the game
  really is.

What a real price test of corners and first-half goals would need:

1. Timestamped historical prices for these markets, early and closing, matched to games. football-data.co.uk has
   corner counts but no corner or half-time prices. The free datasets found in the closing-line round do not carry
   them either.
2. Betfair's historical exchange data covers first-half goals and corner markets with timestamps, as far as we
   know. Its free tier needs a Betfair account login, so it was not used here. Paid odds archives also list them.
3. The cheapest route: from now on, record the price actually offered and taken on every logged card (allowed since
   18 Dec 2026). The 762 corner, first-half and total lines already logged by the owner have no prices. That is why
   the earlier book-line test could not compute a return.

## 9. Not built (proposal only, owner rule)

**A market-residual model.** It would predict the outcome minus the de-margined close from schedule and form fields,
using the close only as an offset.

- **Expected test:** whether it improves on the close's Brier on test years, and what it returns at closing prices.
- **Prior expectation: null.** The encompassing coefficients here (model about 0 once the close is known) and the
  schedule checks (nothing beyond noise) both point that way.
- Not built, because a price would become a model input.

## Monte Carlo

5,996,840,000 game-level bootstrap draws in the test step (results/edge_simulation.json). The draws in the
development, precision and post-hoc steps are not counted.

## Files

- **edge.py** (re-runnable). Steps, in order:
  - `prices` and `sched`
  - `margin` and `totals_sched` (walk-forward refits)
  - `totals_probs`
  - `dev`: writes edge_frozen.json
  - `precision`
  - `test`: run once
  - `sanity` and `posthoc`
- **Private** (~/sports_private_data/model_boost_2026_12_17/soccer/edge/): prices.parquet, sched.parquet,
  margin_both.parquet, totals_sched.parquet, totals_probs.parquet, frame.parquet, logs.
- **results/edge_\*.csv**: aggregates only. No per-game price table is in git.
