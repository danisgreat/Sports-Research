# Australian rules (AFL, AFLW): improvement round, MODEL agent (18 December 2026)

Research only. Nothing here changes live picks, ranking rules or logs. Nothing was committed.

## Verdict

**Keep best/predict_best.py. Do not switch to predict_improved.py.**

On the untouched test years (1 Sep 2024 to Dec 2026), the improved model's served probability `p` is no better than best's in any family, at any of the three kinds of line it serves. Every interval of the difference includes 0. The acceptance rule needs one family with an interval below 0, so it fails ([results/improve_acceptance.json](results/improve_acceptance.json)).

| Lines served (test years) | Family | Games | Log loss: best | Log loss: improved | Improved − best (95% game bootstrap) |
|---|---|---:|---:|---:|---|
| Betfair close line, price known | Handicap | 648 | 0.69324 | 0.69324 | 0 (unchanged: development kept best) |
| Betfair close line, price known | Total | 591 | 0.69305 | 0.69331 | +0.00027 (−0.00032 to +0.00090) |
| Same line, no price (read as the 50% point) | Handicap | 648 | 0.69317 | 0.69317 | 0 |
| Same line, no price | Total | 591 | 0.69315 | 0.69343 | +0.00028 (−0.00031 to +0.00093) |
| 60-minute line, its own price | Handicap | 530 | 0.69336 | 0.69336 | 0 |
| 60-minute line, its own price | Total | 471 | 0.69351 | 0.69364 | +0.00013 (−0.00054 to +0.00081) |

Brier scores move the same way: totals at the close 0.24995 (best) against 0.25008 (improved).

What did improve is the **score model** (`p_model` / `p_model_info`), not `p`. On the walk-forward threshold grid, AFLW-tuned rating dynamics, weather and player-value team strength together cut log loss:

| Group | Period | Change (95% interval) |
|---|---|---|
| AFL | development 2016-2022 | −0.0046 (−0.0084 to −0.0007) |
| AFL | test 2023-2026 | −0.0032 (−0.0066 to +0.0003) |
| AFLW | test 2023-2026 | −0.0001 (−0.0047 to +0.0047) |

- Total MAE fell by 0.42 points on development and 0.14 on test.
- This is an upper bound: it was measured with observed weather and the teams that actually played.
- Since the closing line already prices weather and selection, this gain does not reach `p`.

**Betting.** No bet rule was added or tried. The `bet` field is best's: "NO BET" on every row, and "WATCH: AFLW home handicap" on that one side only.

## Lines tried (all counted)

**Score model** ([score_improve.py](score_improve.py)). Every correction is refitted each 1 January on earlier years only. Groups were chosen by forward selection on development years 2016-2022, using the grid log loss with the residual distribution refitted. Results: [results/improve_score_selection.csv](results/improve_score_selection.csv), [results/improve_score_compare.csv](results/improve_score_compare.csv).

1. **AFLW rating dynamics.**
   - Grid of 72 settings over k, early-season step, off-season regression and early-games count. Chosen on AFLW 2018-2022 margin MAE: k 0.13, early step 1.8 for the first 3 games, regression 0.5. Raw rating MAE fell from 18.07 to 17.64.
   - A fitted stacking weight did not help.
   - A structural swap did help. The new rating replaces the boost's rating component (one third of its average), margin only. Development log loss improved by 0.0004 overall. On AFLW alone the swap gave −0.0017 on development and −0.0018 on test (−0.0040 to +0.0002).
   - **Kept.**
2. **Venue and travel refinements.** Residual on interstate travel, km, ground familiarity and rest, with AFLW-specific terms. Worse on development. **Dropped.**
3. **Player-value team strength (PV)**, AFL only.
   - Level: summed best-22 values, home minus away. Change: the same sum against the team's last 5 games.
   - Margin coefficients are about 2.2 per 100 value units for the level and 2.1 for the change.
   - **Kept.**
4. **Totals with weather (WX).** Inputs: log rain, rain before the bounce, wind, and cold below 12 C, all scaled by the expected total, plus an AFLW rain term. Cold is the largest term after rain. **Kept.**

**Market residual at the line** ([market_improve.py](market_improve.py)). There were 38 fits: 9 candidates × 4 ridge strengths, plus 2 calibration fits.
- The residual is P(up) = sig(a + b(x − s)) on the market's own Betfair ladder.
- Each candidate was chosen by leave-one-season-out log loss within development (2021 to 31 Aug 2024).
- The switch rule was frozen before the test ([results/improve_frozen.json](results/improve_frozen.json)): use the candidate only if its development log loss is below best's in-sample development log loss.

| Family | Candidate | Dev LOSO log loss (best λ) | Chosen? |
|---|---|---:|---|
| Handicap | best (R1p for AFL, market for AFLW), in-sample | 0.69279 | **kept** |
| Handicap | H1 improved gap, pooled across AFL and AFLW | 0.69341 | no |
| Handicap | H2 partial pooling (AFLW slope shrunk toward the pooled slope) | 0.69346 | no |
| Handicap | H3 gap + selection change | 0.69342 | no |
| Handicap | H4 gap + venue/travel | 0.69340 | no |
| Handicap | H5 old gap, pooled | 0.69330 | no |
| Handicap | H6 gap + home intercept per competition | 0.69253 | **not eligible** (contaminated; see below) |
| Total | market (best) | 0.69302 | – |
| Total | T1 improved gap: s = 0.0224 × (improved total − median) | 0.693015 | chosen, by 0.000005 |
| Total | T2 weather against the close | 0.69308 | no |
| Total | T3 gap + weather | 0.69308 | no |
| Both | K1 slope multiplier (calibration near the line) | 0.6940 / 0.6947 | no |

- **H6 is contaminated and was never eligible.** The best round had already seen the AFLW table-home cover rate on the test years, so H6 was not run on the test.
- **T1 won development by a negligible margin and lost slightly on test.** That is the only difference between `p` of improved and best.

**Round 2: the DATA agent's features** ([round2_data.py](round2_data.py), [results/improve_round2_dev.csv](results/improve_round2_dev.csv); `../improve_data/features.py` imported).
- These were the ground scoring effect, ground home-margin effect and field-umpire scoring effect. Named selections cover only 10 AFL games (2020) and 89 AFLW games (2026), too few to use.
- Score model, development: the totals group changed log loss by −0.00008, below the 0.0002 threshold; the margin group was worse.
- Market residual: there were 16 fits, and none beat round 1's development log loss.
- So the test years were not touched again.

## What predict_improved.py does

[predict_improved.py](predict_improved.py) has the same signature and fields as best/predict_best.py, plus `p_best`.

- `p` is best's `p` for handicaps and the winner market.
- For totals, `p` adds the frozen T1 shift: a fraction of a point.
- `p_model` uses the improved score model: AFLW-tuned rating, and player-value strength of the usual teams.
- `p_model_info` also uses the Weather line, and the selection change from Out, or from Lineups when 18 or more names are given.
- Information still never changes `p` except through T1.

Other files:
- Parameters: [params/](params/), 5 KB.
- Tests: [tests/test_improved.py](tests/test_improved.py), 5 passed. They cover:
  - the owner example, plain and with every information line;
  - sides summing to 1 − p_push;
  - integer lines;
  - missing-information flags;
  - parameter size;
  - leakage (`as_of`) for AFL and AFLW (AFLW ratings are re-run on earlier games; player values are not used before 15 Dec 2026).

Re-run:

```
cd research/model_boost_2026_12_17/australian_rules/improve_model
OMP_NUM_THREADS=1 python3 validate_improved.py all     # score, dev, test, compare, export
OMP_NUM_THREADS=1 python3 round2_data.py
pytest tests -q
```

Private outputs are in `~/sports_private_data/model_boost_2026_12_17/australian_rules/improve_model/`: `proj2.csv.gz` and `rows_improve.csv.gz`.

## Limits

- **Small test sets.** There are 648 handicap and 591 total test games at the close, so differences under about 0.0006 in log loss cannot be resolved.
- **Optimistic score-model gains.** They use observed weather and played teams. A request carries a forecast and the named team.
- **Formula check only.** As in best, validate re-computes the improved formula on the walk-forward projections and the Betfair ladders. It does not call predict_improved once per historical game.
- **Approximate player strength in deployment.** It uses the usual team (mean of the last 5) minus Out players (value above a replacement of 55), or a full Lineups line. The walk-forward used the played 22.
