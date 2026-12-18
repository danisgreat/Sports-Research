# American football model boost, 17 December 2026

**Research only.** This report covers the NFL (including preseason), NCAA FBS and FCS (with the MEAC/SWAC game), and the CFL. It covers three bet types: handicap, winner and total. Each is settled on the final score including overtime. Every number comes from walk-forward testing: a game is predicted only from results dated before it, and the model is refitted each 1 January. **The model does not beat the book lines the owner supplied.** Over 45 graded lines it hit 42.2%, with a 95% interval of 29.0% to 56.7%. The break-even rate is 52.38%.

## Data used (private table, 47,134 games, receipts in `results/`)

| Competition | Games | Years | Source (one per competition-year) |
|---|---:|---|---|
| NFL | 7,484 | 1999 to 14 Dec 2026 (2011 on: 4,331) | nflverse `games.csv` (raw.githubusercontent.com). All spread, total and moneyline columns are dropped at read time. Checked against ESPN for 2025-26: 493 of 493 agree. |
| NFL Preseason | 1,005 | 2009 to 2026 | ESPN site API scoreboards (allowed by the owner's override). Checked against the NFL Next Gen Stats schedule mirror: 708 of 708 agree. |
| NCAA FBS | 13,778 | 2011 to 15 Dec 2026 | 2011-2020: ESPN scoreboards for every FBS/FCS game day (1,800 requests). 2021-2026: the sportsdataverse cfbfastR-cfb-data mirror, which uses ESPN game ids. |
| NCAA FCS | 10,944 | 2011 to 12 Dec 2026 | Same as FBS. The mirror missed about 8% of the ESPN games before 2021, so ESPN is the primary source there. Where both had a game, 15,878 of 15,890 scores agree. The mirror also matches the CollegeFootballData mirror on 30,364 of 30,371 games. |
| NCAA D2/D3 | 12,793 | mostly 2021 to 2026 | Kept only to link teams in the rating chain. Never evaluated. |
| CFL | 1,130 | 2012 to 2026 | 2012-2019 from Wikipedia (gap-fill rows, fit_allowed=1). 2016-2026 regular seasons from the CoderQuan2 cache, whose upstream source is not stated (gap-fill raw). It agrees with Wikipedia on 201 of 201 games. **CFL playoffs for 2021-2026 are missing.** |

Counts by year are in `results/data_counts.csv`. The other receipts are `results/data_receipts.csv` (file hashes) and `results/crosscheck.csv`. No price, odds or line was stored anywhere.

## Models tried

1. **Current approach (baseline).** This reruns the repository's method on the same table. It builds ratings and form with `ml/sport_models/engine.py` `design`, with team pools kept per competition. It applies `refresh/fit.py` ridge (alpha 120, recency weights), refitted each 1 January. Probabilities come from `engine.distribution`, a kernel-weighted archive of earlier projection and outcome pairs (`baseline.py`).
2. **Stage 1: Kalman offence and defence ratings** (`model.py`). Each team has an attack rating and a defence rating in points, with an uncertainty. One pool covers all college divisions, so FCS and D2 games link to FBS. Each new season pulls a team towards its long-run programme level, and a new team starts at its division average. NFL preseason has its own ratings and also reads the regular-season NFL ratings. The 9 parameters per pool were tuned by coordinate descent on seasons before 2016 only (`tune.py`, `results/tuning_*.csv`).
3. **Stage 2 corrections**, refitted each 1 January on earlier games with a 4-year recency half-life:
   - ridge, with per-competition home edge, rating scale and total level, plus rest, bye and short-week flags, conference game, postseason, early season and rating uncertainty;
   - sklearn HistGradientBoosting on the same inputs plus a few more;
   - their average (the ensemble).
   - Adding a second, faster or slower rating changed MAE by 0.01 or less, so it was dropped.
4. **Stage 3 distributions.** The integer margin and the total each follow a Student-t (ν = 8 for margin, 12 for total). The scale grows with the size of the expected margin or total. Key-number weights are learned per group (NFL, preseason, NCAA, CFL), so 3, 7, 10 and 14 get their real extra mass and NCAA ties get none. For test year Y, the scale and weights are fitted only on out-of-time residuals from 2013 to Y-1.

**Winner: the ensemble of stages 1, 2 (ridge and boosting averaged) and 3.** It had the best log loss in every competition except CFL totals (see the limits).

## Walk-forward results, 2016 to 2026 (same 20,864 games for every model; D2/D3 excluded)

Log loss is averaged over P(margin > k) and P(total > k). Each k sits at the game's centre plus −7, −3, 0, +3 or +7, plus 0.5. The centre is the mean of the two models' predictions. "Winner" is P(home wins) on games that were not tied.

| Competition | Games | Margin MAE (base → new) | Total MAE | Margin log loss | Total log loss | Winner log loss | Winner Brier |
|---|---:|---|---|---|---|---|---|
| NFL | 2,996 | 10.31 → **10.14** | 10.79 → **10.78** | 0.6456 → **0.6419** | 0.6549 → **0.6535** | 0.6361 → **0.6346** | 0.2227 → **0.2221** |
| NFL Preseason | 551 | 10.38 → **9.89** | 9.49 → **9.35** | 0.6380 → **0.6296** | 0.6354 → **0.6320** | 0.6947 → **0.6837** | 0.2507 → **0.2454** |
| NCAA FBS | 9,421 | 13.50 → **12.77** | 13.17 → **13.10** | 0.6963 → **0.6562** | 0.6723 → **0.6667** | 0.5273 → **0.4954** | 0.1769 → **0.1660** |
| NCAA FCS | 7,089 | 13.49 → **12.59** | 13.47 → **13.31** | 0.7047 → **0.6533** | 0.6770 → **0.6674** | 0.5549 → **0.5179** | 0.1875 → **0.1739** |
| CFL | 807 | 11.23 → **10.95** | **11.22** → 11.27 | 0.6616 → **0.6541** | **0.6660** → 0.6690 | 0.6540 → **0.6407** | 0.2309 → **0.2252** |
| All | 20,864 | 12.87 → **12.18** | 12.76 → **12.67** | 0.6890 → **0.6524** | 0.6702 → **0.6642** | 0.5615 → **0.5335** | 0.1911 → **0.1811** |

More detail:

- Full tables: `results/prob_metrics.csv` (Brier, RMSE, and the ridge-only and rating-only variants), `results/point_metrics.csv` and `results/by_year.csv`.
- **The gain is mostly in college.** Margin MAE improves by 0.7 to 0.9 points there. The baseline's college margin log loss is worse than a coin flip (0.696 and 0.705 against 0.693). Most of that comes from splitting FBS and FCS into separate team pools, so the two divisions are not linked.
- **The NFL gain is small and not steady.** The baseline was slightly better on margins in 2020, 2022, 2023 and 2025.
- **Calibration** (`results/calibration.csv`, deciles): the new model is close to the diagonal. Its predicted 0.26, 0.35, 0.45, 0.55, 0.65 and 0.74 compare with observed rates of 0.26, 0.35, 0.45, 0.54, 0.64 and 0.73. The tails are slightly overconfident: for totals, a predicted 0.72 came true 0.69 of the time. The baseline is badly overconfident: its predicted 0.74 came true 0.64 of the time, and 0.83 came true 0.62.

## Book-line test (`results/book_lines.csv`, `results/book_summary.csv`; never used for fitting or choosing)

The book-lines agent's file has 88 American football rows, covering 20 games from 28 August to 14 November 2026. All 88 matched a game in the table. Both sides of a line count once, which leaves **45 lines**. For each, p is P(side wins | not a push), taken from the 2026 walk-forward model: fitted on games before 1 January 2026, with ratings updated up to the day before the game.

| Model | Lines | Hit rate, side with p > 0.5 | Wilson 95% | Brier (coin = 0.25) | Lines with \|p−0.5\| ≥ 0.05 | Hit rate on those |
|---|---:|---:|---|---:|---:|---:|
| New | 45 | 42.2% (19/45) | 29.0% to 56.7% | 0.2601 | 27 | 44.4% (27.6% to 62.7%) |
| Current approach | 45 | 33.3% (15/45) | 21.4% to 47.9% | 0.2789 | 30 | 36.7% |

- Results by bet type: handicaps 47.6% (10/21), totals 36.4% (8/22), winners 1/2.
- The bootstrap (20,000 resamples of lines) gives a 95% range of 28.9% to 57.8%. The model clears 52.38% in only 9% of resamples. A permutation test gives p = 0.96.
- **Plainly: there is no evidence that the model beats the books.** Its Brier score is worse than always saying 50%. With 45 lines the test can only detect a very large edge.

## Monte Carlo (`results/simulation.json`)

- **105,220,000 draws in total.** The main part is 104,320,000 outcome draws: 2,500 margin and 2,500 total draws for each of the 20,864 test games. Simulated threshold probabilities match the exact pmf values within a mean absolute error of 0.0076, which is the size expected from sampling.
- The rest are 900,000 draws from the line bootstrap and the 5,000-sample permutation test.

## Using it

- `predict.py` is called as `predict(game, contracts, as_of=None)`, with game and contracts taken from `ml.one_chat_ops.parse_message` and `contracts_for`. It needs only numpy and the committed files in `params/`:
  - `stage1.json`, `state.csv` (ratings as of 15 Dec 2026) and `pools.json`;
  - `stage2.json` and `stage2_hgb.json` (ridge and exported trees for each refit year);
  - `stage3.json`.
- Each contract comes back with p, plus `p_push` on whole-number lines, and a basis text. An unknown team gets its division's average rating, and the basis says so.
- With `as_of` before the state date, it replays the private table using only games dated before `as_of`, together with that year's fits. For a sample of 15 games in 2026, it reproduced the walk-forward predictions exactly.
- `tests/test_predict.py` (6 tests) passes. It covers the owner's example, NFL and CFL requests, push and winner, an unknown team, and the leakage check.

To rebuild: run `fetch.py`, then `data.py`, then `tune.py <pool>`, then `validate.py`, then `final.py`.

## Limits and things that look odd

- **Only scores are used.** There are no box-score statistics (yards per play, EPA), quarterbacks or injuries, and no recruiting or returning-production data. Market lines use all of these, which is the likely reason the model loses to them, especially early in the college season.
- **CFL.** 2021-2026 has regular seasons only. Its 2016-2026 source does not name its upstream. The stage-2 corrections made CFL totals worse: the rating alone scored a log loss of 0.6619, the ensemble 0.6690 and the baseline 0.6660. The committed model still uses the ensemble for CFL.
- **Preseason** scores are mostly noise. The model is only slightly better than a flat home edge plus the league average.
- **Tuning and settings.** The stage-1 parameters were tuned on the table before ESPN's pre-2021 college rows were merged in (still only seasons before 2016). The t degrees of freedom were set in advance, not tuned.
- **Neutral sites.** The request parser always sets neutral to false, so neutral-site bowls and the CFP are treated as home games unless the game dict says otherwise. Postseason is inferred from the date.
- **Odd lines in the book set, kept as logged:**
  - P-276 is logged as "Buffalo +18.5 / Albany -18.5" with Buffalo at home. That makes the FBS home side an 18.5-point underdog to an FCS team, so the sign was probably reversed when the card was written.
  - P-671 has Georgia Tech −15.5 at Clemson, while the model has Clemson by 12. P-672 has Alabama −14.5, while the model has Alabama by 22. Gaps that large usually mean the market knows something the scores do not.
- The MEAC/SWAC Challenge is treated as an NCAA FCS game.
