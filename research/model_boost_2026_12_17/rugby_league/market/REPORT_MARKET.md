# Rugby league: market-anchored models (Betfair NRL and NRLW), 18 December 2026

## Verdict

**Nothing beats the book.** No model or bet rule picked on the development years has a test-years return
interval above zero after 5% exchange commission.

* **The market cannot be improved on with this information.** Handicap, total and head-to-head were each tried. On
  the development years, nothing beat the market's own de-margined probability on log loss for the handicap or
  the head to head, so for those two the frozen choice was "market only, no bets".
* **Totals.** On the development years one totals model did beat the market: market + score model + pre-game
  features scored log loss 0.6857 against the market's 0.6919, with +14.7% return at the chosen threshold. On the
  test years it lost: log loss 0.7086 against the market's 0.6926, and a return of **-9.9% (95% -21.6% to
  +2.0%)** on 254 bets. That development edge was a lean towards the under in 2021-2023, and it did not last.
* **Timing.** The model gap does predict the market's move, but only weakly. When the score model disagrees with the
  price 60 minutes before the start, the price moves its way by kick-off 61-66% of the time on handicap bets.
  That move is a few tenths of a point, which is far too small to pay for the commission. The rules that bet the
  60-minute price lost (handicap) or were not distinguishable from zero (totals: +5.4%, -10.7% to +20.9%).
* **Bias rules.** Ten bias rules were registered before the test years were looked at. Two of them have test
  intervals above zero: unders in State of Origin weeks, and following a late price move of 1.5 points or more.
  * Both had **lost** on the development years (-5.4% and -7.8%), and the mirror rule "fade the late move" was
    the one the development years favoured.
  * Neither stays above zero once ten rules are allowed for (Bonferroni intervals -4.8% to +79% and -4.8% to
    +52%).
  * They are hypotheses for forward testing, not findings.

**Use in requests.** `predict_market.py` mostly returns the market's own probability. At the owner's line with no
prices given:
* handicap p stays within about 1 point of 50%;
* totals keep about 29% of the score model's lean.

## 1. Data

* **Source.** Betfair's free "Sports and Racing CSV files": NRL 2021-2026 and NRLW 2021-2025. They were already
  downloaded privately by `../closing.py`, with receipts in `~/sports_private_data/.../rugby_league/closing/raw/`.
  Nothing new was fetched.
* **Events.** 1,448 Betfair events: 1,446 matched to the results table and 2 were Betfair test events.
* **Ladders.** For each event and each of the three snapshots (60, 30 and 1 minute before the scheduled start):
  * the Handicap ladder and the Total Points ladder give the market median ("fair line"), the half-point line
    nearest it, the de-margined probability at that line and both back prices (the closing-line test's
    `_ladder`, reused);
  * the Head To Head market gives the de-margined home probability.
* **Prices.**
  * At 1 minute: tight quotes, or else the last traded price with volume, as in the closing-line test.
  * At 60 and 30 minutes: tight two-sided quotes only.
* **Line check.** The 1-minute lines agree 100% with the closing-line test's.

| rows (event x family x snapshot) | all | development |
|---|---:|---:|
| handicap @ 1 min (close) | 1,342 | 809 |
| handicap @ 60 min (opener) | 1,179 | 730 |
| total @ 1 min | 1,357 | 815 |
| total @ 60 min | 863 | 493 |
| head to head @ 1 min | 1,360 | 821 |

**Pre-game information.** Every field is known before kick-off because fixtures are published weeks ahead.
* **Rest days.** Days since each team's previous game in any competition in the table. The table holds the
  difference and a short-turnaround flag (5 days or fewer).
* **State of Origin week.** An Origin game of the same sex within 3 days.
* **Early season.** Either team's 1st to 3rd game of the season.
* **Other flags.** Finals, and NRLW.
* **Market move.** The 60-minute to 1-minute move of the fair line. For the closing-price models this is known at the
  moment of the bet, 1 minute before the start.
* **Score model.** The score model's walk-forward forecast (`../validate.py` folds: settings from earlier years, team
  state from earlier days). It gives P(cover) and P(over) at the market's line, and the gap between its expected
  margin or total and the market's fair line.

## 2. Split (MARKET_SPEC protocol)

* **Why not the default split.** Priced data start in 2021, so the "up to 31 Dec 2022" split would leave only two
  seasons for development.
* **Split used.** The development set is the **first 60% of priced events by date**: events before 11 August
  2024. That covers NRL 2021-2023, NRL 2024 up to round 23, and NRLW 2021-2024 except its last few weeks.
* **Test set.** 11 August 2024 to the end of NRL 2026: 579 events, including the 2024 finals and NRLW 2024-2025.
* **Choices on development only.** Every model choice, coefficient and threshold was made on development events
  alone. Models were compared with leave-one-season-out predictions inside development (folds 2021, 2022, 2023 and
  2024-part).
* **Test runs.** The test set was evaluated in one run of `python market.py run`. That run was repeated once, only
  to add Bonferroni columns and fix two labels. It is deterministic, and the bets and model tables came out
  identical.
* **What was tried: 62 things** (all listed in `results/market_run.json`):
  * 8 models x 3 families;
  * 4 thresholds x 3 families;
  * 2 timing models x 2 families;
  * 3 timing thresholds x 2 families;
  * 2 opener models with 2 thresholds each;
  * 10 bias rules.

## 3. Market-residual models at the close (1 minute before start)

* **Target.** The first side (home covers / over / home wins) at the market's line.
* **Models tried.**
  * market only;
  * score model only;
  * **blend**: logit p = c + a logit(p_market) + b logit(p_model);
  * blend + the gap;
  * blend + all features (L2, C = 1 and C = 0.1);
  * residual: the market logit as a fixed offset, plus features;
  * a shallow gradient-boosting model.

Log loss (lower is better; coin 0.6931). Development figures are leave-one-season-out; the test figures are for
the frozen model.

| family | dev: market | dev: best other model | frozen choice | TEST: frozen | TEST: market | TEST: score model alone |
|---|---:|---|---|---:|---:|---:|
| handicap | **0.6939** | 0.7025 (blend) | market | 0.6940 | 0.6940 | 0.7170 |
| total | 0.6919 | **0.6857** (blend + features, C=1) | blend + features | 0.7086 | **0.6926** | 0.7092 |
| head to head | **0.5748** | 0.5767 (blend) | market | 0.6400 | 0.6400 | 0.6508 |

* **Handicap and head to head.** The score model adds nothing once the market is known. The fitted blend puts a
  weight of 0.10 on the model's logit for the handicap and -0.12 for the head to head.
* **The handicap blend on the test years** scored 0.6933 against the market's 0.6940. That is a difference of
  0.0007, inside noise, and it was not the development choice.
* **Totals.** The development winner is mostly an intercept plus a line-level term (higher total line, lean under)
  and an NRLW term. It is the 2021-2023 under lean in another form, and it failed on the test years.

**Bets at the closing price** (back the side whose expected value after 5% commission exceeds the
development-chosen threshold; game-bootstrap 95% interval, 20,000 resamples):

| family | rule | part | bets | hit | return after commission (95%) |
|---|---|---|---:|---:|---|
| total | blend + features, EV > 0.06 | dev (LOSO) | 323 | 59.4% | +14.7% (+4.4% to +24.9%) |
| total | same, frozen | **TEST** | 254 | 46.9% | **-9.9% (-21.6% to +2.0%)** |
| handicap | market (no disagreement possible) | TEST | 3 | - | - |
| head to head | market | TEST | 0 | - | - |
| handicap | score model alone, EV > 0 (reference) | TEST | 371 | 51.5% | -1.3% (-11.2% to +8.3%) |
| total | score model alone, EV > 0 (reference) | TEST | 352 | 51.4% | -1.2% (-11.2% to +8.8%) |
| head to head | score model alone, EV > 0 (reference) | TEST | 458 | 41.1% | +7.0% (-7.6% to +22.6%) |

**Deployable form** (what `predict_market.py` does with a line and no prices: market_p = 0.5). This is the
development blend applied to the test years:
* **Handicap.** Log loss 0.6933 against the market's 0.6940. The side with p > 0.5 hits 50.7% (46.4% to 54.9%).
* **Total.** Log loss 0.6936 against 0.6926. The side hits 53.3% (49.1% to 57.5%). When p is at least 0.03 from 0.5
  it hits 48.8% on 172 picks.
* Neither clears the 52.38% break-even with an interval above it.

## 4. Timing: the 60-minute price as the opener

| family | part | bets | hit | return after commission (95%) | close moved toward the bet |
|---|---|---:|---:|---|---:|
| handicap, blend + gap @ 60 min, EV > 0.02 | dev | 83 | 47.0% | -10.3% (-30.9% to +10.4%) | 66% |
| handicap, same | **TEST** | 28 | 32.1% | **-37.9% (-71.6% to -3.5%)** | 61% |
| total, blend @ 60 min, EV > 0.02 | dev | 139 | 58.3% | +3.9% (-10.9% to +18.5%) | 42% |
| total, same | **TEST** | 115 | 59.1% | **+5.4% (-10.7% to +20.9%)** | 48% |

* **Forecast accuracy, test years.** For margins: 60-minute fair line MAE 14.23, 1-minute fair line 14.13, score
  model 14.52. For totals: 11.10, 10.98 and 11.15. The late market is slightly better informed. The score model's
  gap at 60 minutes correlates with the next hour's move at r = 0.08 (handicap) and r = 0.20 (totals).
* **Opening-line model.** This predicts the 60-to-1-minute move from the model's gap. The predicted moves never
  reached the pre-set 0.5-point trigger (largest 0.43 points), so the rule placed no bets. Beating the opener is
  real in direction but tiny in size: a few tenths of a point, while the commission alone costs over a point of
  line value (52.9% break-even at an average price of 1.94).

## 5. Pre-registered bias rules (closing prices, after commission)

A rule is "chosen" when its development return is above 0 with at least 30 bets. Bonferroni intervals are for 10
simultaneous rules (`results/market_rules.csv`).

| rule | dev bets / return | chosen | TEST bets / hit | TEST return (95%) | Bonferroni |
|---|---|---|---|---|---|
| R1 back big handicap underdog (abs(line) >= 10.5) | 269 / +1.8% | yes | 135 / 57.0% | +8.4% (-7.6 to +24.1) | -14.2 to +30.8 |
| R2 back home handicap underdog | 265 / -3.0% | no | 177 / 57.1% | +9.0% (-4.9 to +22.7) | -10.8 to +28.3 |
| R3 always under | 635 / -1.2% | no | 476 / 55.5% | +5.7% (-2.9 to +14.2) | -6.4 to +18.0 |
| R4 head-to-head underdog when favourite p >= 0.75 | 286 / +3.8% | yes | 134 / 26.9% | +40.4% (-0.9 to +85.6) | -16.5 to +105 |
| R5 handicap underdog, first 3 games of a season | 86 / +6.7% | yes | 57 / 59.6% | +15.0% (-9.2 to +39.2) | -19.6 to +49.5 |
| R6 under in State of Origin weeks | 41 / -5.4% | no | 30 / 73.3% | **+40.2% (+8.3 to +68.4)** | -4.8 to +79.4 |
| R7 follow the 60-to-1-minute move (1.5 pts or more) | 122 / -7.8% | no | 81 / 64.2% | **+24.4% (+4.0 to +44.2)** | -4.8 to +52.3 |
| R8 fade the same move | 113 / +6.3% | yes | 89 / 42.7% | -19.4% (-38.8 to +0.5) | -46.8 to +8.9 |
| R9 back the team on 3 or more extra days' rest | 150 / -8.4% | no | 122 / 47.5% | -9.2% (-26.0 to +7.8) | -33.3 to +15.6 |
| R10 head-to-head favourite at p 0.55-0.75 | 452 / -2.2% | no | 333 / 63.7% | -5.1% (-12.9 to +2.6) | -16.3 to +5.9 |

* **Chosen rules.** None of the four development-chosen rules (R1, R4, R5, R8) has a test interval above zero.
  R8 lost 19%.
* **Rules above zero.** R6 and R7 do have test intervals above zero, but:
  * both lost on the development years;
  * R7 is the exact mirror of R8, so the two "late move" rules flip sign between periods;
  * R6 rests on 30 bets;
  * neither survives the Bonferroni correction.
* **Favourite-longshot pattern.** The head-to-head market overrates heavy favourites (the closing-line test found
  0.84 predicted against 0.78 observed). R4 follows that pattern and won on both periods, but at average odds of
  5.6 to 7.2 its interval is very wide. It is the most plausible candidate for forward testing: it is documented
  in the literature and was chosen on development.

## 6. Files

**Repository** (`research/model_boost_2026_12_17/rugby_league/market/`):
* `market.py`: re-runnable; `build` makes the private tables, `run` does the fits and the test.
* `predict_market.py`: `predict(game, contracts, as_of=None, market=None)`. It returns p, p_push, basis, market_p and
  p_model.
* `params_market.json`: 1.5 KB, development-fitted coefficients only.
* `results/market_models.csv`, `market_bets.csv`, `market_rules.csv`, `market_timing.csv` and `market_run.json`:
  aggregates only.
* `tests/test_market.py`: owner example, whole-number lines with prices, sides summing to 1 - p_push, shrinkage
  toward the market, params fitted before the split date, and an `as_of` leakage check.

**Private** (`~/sports_private_data/model_boost_2026_12_17/rugby_league/market/`):
* `events_private.csv`: the per-event ladders, prices, outcomes and features;
* `pmfs_private.npz`: the walk-forward margin and total distributions;
* `stage1_private.pkl`;
* `run.log`.

## 7. Limits

* **Coverage.** NRL and NRLW only (no Super League, State Cups or internationals: no public price archive). The
  coefficients are applied to other competitions in requests, and the basis says so.
* **Market type.** These are exchange prices, not a bookmaker's, and the 60-minute snapshot is a stand-in for a true
  opener. Real bookmaker openers days before kick-off may be softer, and they are not in this data.
* **Test size.** About 540 priced test events per family. A true edge of 2-3% would not be detectable at this size.
* **Missing information.** No team lists or late outs. These are what move the market in the last hour, and the
  timing results suggest the late market is the best-informed price there is.
