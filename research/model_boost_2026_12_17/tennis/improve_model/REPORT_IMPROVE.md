# Tennis improvement round, MODEL agent (18 December 2026)

## Verdict: SWITCH

`predict_improved.py` meets the acceptance rule against `best/predict_best.py`. The comparison uses the same held-out
entries that `best/validate_best.py` scores: walk-forward test matches from 1 Jan 2023 to 15 Dec 2026, and every
P(margin > k) or P(total > k) threshold whose committed base p is in (0.1, 0.9). The intervals are match-level bootstraps
of the paired difference.

| family | matches | entries | log loss best | log loss improved | difference (95% interval) | Brier difference (95% interval) |
|---|---|---|---|---|---|---|
| games HANDICAP | 175,509 | 2,069,506 | 0.57129 | 0.56912 | **-0.00217 (-0.00243, -0.00192)** | -0.00084 (-0.00095, -0.00074) |
| games TOTAL | 175,696 | 1,737,409 | 0.61711 | 0.61690 | **-0.00021 (-0.00032, -0.00010)** | -0.00008 (-0.00013, -0.00003) |
| match WINNER | (unchanged) | | | | identical p (no layer on the winner, market blend stays off) | |

- Both games families improve, and both intervals lie below 0.
- The match-winner p is the best model's own p, so it is not worse.
- On the test years, the handicap improvement holds in every tier and every year.
- Totals improve overall and in ITF/UTR and Challenger/125. In four slices the interval includes 0: Tour (+0.00016,
  interval -0.00006 to +0.00038), Slam main (-0.00062), best of 5 (+0.00008) and 2024 (-0.00015). The interval is never
  above 0.
- The best model's numbers reproduce `best/results/best_ablation.csv` exactly: handicap 0.571292, totals 0.617106.
- Betting: no rule passed a frozen test at prices on untouched years. `bet` is therefore only ever "NO BET" or "WATCH",
  never "BET".

The full table, with every tier, year and line-proxy slice, is in `results/improve_compare.csv`. Its source rows are
in `results/improve_test.csv`.

## What changed (and what did not)

The base is unchanged: the same distribution as predict_best (full_ixcal refitted with the round-label fix, the exact
point/game/set chain and stage 3). The handicap and total rows get a new correction layer, **v3**, in place of the frozen
2016-2022 v2 layer:

1. **Walk-forward refit.** Each test year is fitted on every earlier held-out base prediction from 2016 to y-1 whose
   result was known by 1 January. The live layer is fitted on all rows known by 15 Dec 2026: 5.10M handicap entries and
   4.27M total entries (`params_improved.json`).
2. **Calibration by tier near the line.** Slopes and a curvature term on logit(p_base) for each tour x tier, giving 8
   groups.
3. **Rating uncertainty.** The base logit is shrunk or stretched by how much each player's ratings rest on. The inputs
   are:
   - the number of matches the less-known player has, overall, on this surface and with serve statistics;
   - the days since the staler player's last known result;
   - whether the surface is unknown.
4. **Match-length distribution for totals.** There is an intercept for every tier x best-of x threshold (112 cells),
   plus the threshold's distance from the base mean total. For margins, the layer uses only odd functions of
   (threshold - mean margin), so the correction stays antisymmetric in the two players.
5. **Residual checks.**
   - The stage-1 rating features (Elo, surface Elo, serve/return, tiebreak rates) are lagged.
   - The official ranking at the tournament start (log-rank gap and missing flags) is handicap only.
   - The DATA agent's per-match facts from `../improve_data/features.py` are handicap only: retirement and walkover
     signals, surface and indoor switches, consecutive weeks played, and minutes in the last 7 days. For live requests
     they come from the committed `recent_log.csv.gz`. The ranks come from `ranks_2026.csv.gz`. Neither file holds
     prices.
6. **The WATCH flag is gated on EV.** The old "v2-side-at-line" WATCH fired on one side of almost every line and rested
   on a 48-game exam at an assumed price. It now fires only when three conditions hold:
   - a price is given for that side;
   - ev_at_price > 0;
   - quality is not MINIMAL.

   Without a price it is "NO BET" and the basis says why. In the owner's example with prices, the best model flagged
   both the handicap side and the Over 20.5. The improved model flags only the handicap side, at EV +0.029. The Over
   has EV -0.044 at 1.90, so it is not flagged.
7. **The match-winner market blend stays off** (`CONFIG["use_market_winner_blend"] = False`). Its prices are
   third-party copies of a site that blocks us.

**Not done in this round:**
- I did not re-estimate the base's own ratings. That means a new surface-specific serve/return Elo inside stage 1, and
  tiebreak and set parameters by tier inside the Markov chain. Both would need the whole walk-forward base refit.
  Instead, the layer addresses those priorities through the uncertainty, tier-curvature and tier x best-of x threshold
  shape terms.
- The variant with tier terms alone ("tier") did **not** beat the v2 refit in 4 of 5 development years. The gain comes
  from uncertainty, shape and the residual features together.

## Protocol (frozen before the test)

- **Development years:** 2018-2022, each fitted on 2016..y-1.
- **Test years:** 2023 to 15 Dec 2026, touched once by `improve.py test`.
- **Selection rule.** I wrote it in `improve.choose()` before development ran (`results/improve_frozen.json`). Per
  market, it takes the lowest pooled development log loss among the variants that beat the walk-forward v2 refit (v2wf)
  in at least 4 of the 5 development years.
- **Variants tried: 8, all counted.** I added two after the first pass had started; their development runs are in
  `_r2` and `_r3`.

| market | variant | development log loss | vs v2wf | years better than v2wf |
|---|---|---|---|---|
| handicap | v2wf (v2 refitted walk-forward) | 0.568961 | 0 | - |
| handicap | unc | 0.568629 | -0.000332 | 5 |
| handicap | shape | 0.568945 | -0.000016 | 3 |
| handicap | tier | 0.568969 | +0.000008 | 2 |
| handicap | all (tier + shape + unc) | 0.568637 | -0.000324 | 4 |
| handicap | all_s1 | 0.567376 | -0.001585 | 5 |
| handicap | all_s1_rank | 0.567139 | -0.001822 | 5 |
| handicap | **all_s1_rank_data (picked)** | **0.566934** | **-0.002027** | 5 |
| totals | v2wf | 0.618852 | 0 | - |
| totals | unc | 0.618755 | -0.000097 | 4 |
| totals | shape | 0.618780 | -0.000072 | 4 |
| totals | tier | 0.618906 | +0.000054 | 2 |
| totals | all | 0.618677 | -0.000175 | 4 |
| totals | **all_s1 (picked)** | **0.618515** | **-0.000338** | 4 |
| totals | all_s1_rank | 0.618523 | -0.000329 | 4 |
| totals | all_s1_rank_data | 0.618541 | -0.000311 | 5 |

- **Betting rules:** no new frozen betting rule was tried in this round, so the count is 0. The WATCH change is a
  gate. It is not a selected rule, and it never produces "BET".

## Checks

- **Consistency.** I compared the per-request layer (`predict_improved.v3`) with the vectorised pipeline on 400 random
  test entries per market. The maximum absolute difference is 1.8e-8 for handicap and 1.7e-8 for totals
  (`results/improve_consistency.json`).
- **Calibration by tier on the test years** (`results/improve_test_calibration.csv`). This is the weighted mean
  |observed - predicted| over deciles.

  | slice | best | improved |
  |---|---|---|
  | handicap overall | 0.0035 | 0.0029 |
  | handicap Challenger | 0.0044 | 0.0029 |
  | totals Slam main | 0.0143 | 0.0089 |
  | totals ITF | 0.0069 | 0.0073 |
  | handicap Slam main | 0.0063 | 0.0073 |

- **Final exam on the owner's logged lines, July-December 2026** (`results/improve_booklines.csv`). This used 165
  logged-side rows in about 45 games. Prices are not on the cards, so the returns assume 1.91. I did not use it to
  choose anything.

  | model | side p > 0.5 return | interval | Brier |
  |---|---|---|---|
  | best | +22.8% | +3.8% to +41.6% | 0.2320 |
  | improved | +17.7% | -2.3% to +37.6% | 0.2341 |
  | base | +12.8% | | 0.2359 |

  The sample is too small to weigh against the 175,000-match test. It is one more reason the side-at-line flag stays a
  WATCH, gated on a real price.
- **Tests.** `tests/test_improved.py` passes (8 tests). The tests cover:
  - the same output keys as predict_best;
  - pairs summing to 1 with the push;
  - info_used, info_missing and quality;
  - the WATCH needing a price and EV > 0;
  - no leakage through as_of;
  - prices never moving p;
  - the winner blend being off.

## Files

- **Committed** (this folder; about 1.1 MB in total, every file under 5 MB):
  - `improve.py`
  - `predict_improved.py`
  - `validate_improved.py`
  - `params_improved.json`
  - `ranks_2026.csv.gz`, a rank log with no prices
  - `recent_log.csv.gz`, a match log of results since 1 Dec 2025 with no prices
  - `tests/`
  - `results/`
- **Private** (`~/sports_private_data/model_boost_2026_12_17/tennis/improve_model/`):
  - the frame
  - the development and test predictions
  - the test-year fits
  - the per-row book-line results
  - the logs
- **Bootstrap draws:** 4.93e9 resampled matches in total (`results/simulation.json`).
