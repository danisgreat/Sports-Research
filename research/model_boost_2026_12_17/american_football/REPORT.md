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

## Closing-line test (18 December 2026)

**Research only. Evaluation only.** The owner allowed historical closing lines and prices for testing on 18 December 2026 ("Sure"). The model was chosen before this test, and nothing here changed it, its parameters or the results above. The script `closing.py` (`fetch`, `join`, `test`) downloads the lines, joins them to games and runs the test. The raw line and price files and the per-game joined table are private (`~/sports_private_data/model_boost_2026_12_17/american_football/closing/`). Only aggregate tables are in `results/`: `closing_line_test.csv` (hit rates and returns), `closing_line_summary.csv` (MAE, information test, market reference, by-season hit rates), `closing_line_coverage.csv`, `closing_line_sources.csv` and `closing_line_source_crosscheck.csv`.

**Predictions used.** The test uses the stored walk-forward predictions (`folds/new.npz`, 2016 to 2026). For these, the model was refitted each 1 January and its ratings were updated up to the day before each game. Every joined game had a fold prediction, so the model did not have to be rerun. The current approach (`folds/baseline.npz`) is shown for comparison. It has no prediction for 62 of the joined games, which are left out of its figures only.

### Sources and match rate

| Competition | Test games 2016-2026 | With a closing line | Source |
|---|---:|---:|---|
| NFL | 2,996 | 2,996 (100%) | nflverse `games.csv` closing consensus spread, total, moneylines and prices. Joined exactly on game_id. |
| NFL Preseason | 551 | 351 (64%) | sportsbookreviewsonline.com preseason pages for 2016-2019 and 2021, matched by date and an explicit alias table. ESPN summary pickcenter for 2022. |
| NCAA FBS | 9,549 | 5,500 (58%) | sportsbookreviewsonline.com NCAA pages for seasons 2015-16 to 2022-23, matched by date ±1 day and an explicit alias table (in `closing.py`). ESPN pickcenter for 52 games in 2023. |
| NCAA FCS | 7,406 | 1,963 (27%) | sportsbookreviewsonline.com, which lists FCS-only games from 2019 on. |
| CFL | 807 | 0 | None reachable. |

- **Join quality.** 98.7% or more of the sportsbookreviewsonline games in each season found their game in the table, and the scores agree on all but 9 of the matched games; those 9 were dropped.
- **Agreement between sources.** On the NFL, nflverse and sportsbookreviewsonline agree on 1,649 games from 2015-16 to 2021-22: the spread within 0.5 points on 88.7% (98.6% within 1.5) and the total within 0.5 on 94.5%. On 197 FBS games from 2021-22, sportsbookreviewsonline and ESPN agree within 0.5 points on 95% of spreads and 94% of totals.
- **No match** for these competition-seasons:
  - CFL 2016-2026. aussportsbetting.com answered with a Cloudflare challenge, which was not bypassed.
  - NCAA FBS 2024, 2025 and 2026. 2023 has only 5.7% (52 of 910).
  - NCAA FCS 2016-2018 (under 2%) and 2023-2026 (none).
  - NFL Preseason 2023-2026 (1 game of 196).
- **Partial seasons.** FBS 2022 is 80% matched because the source file stops on 15 November 2022. FCS 2019-2022 is 70% to 91% matched.
- **ESPN stopped answering.** The ESPN game-summary fetch got a 403 at 02:11 UTC after 596 summaries, while other agents were using the same host. It was not retried, and `closing.py fetch` now refuses to resume after a refusal. Even before the 403, most 2023 summaries had no line.

### Hit rate of the model's side against the closing line (new model)

Spreads and totals of each game are counted separately. Pushes are left out. The figures are percentages with Wilson 95% intervals. Break-even at -110 is 52.38%. "Edge" means |p − 0.5|, where p is the model's P(side covers | no push).

| Group | All bets | Edge ≥ 0.03 | Edge ≥ 0.05 | Edge ≥ 0.08 | Brier (coin = 0.25) |
|---|---|---|---|---|---:|
| All | 50.7 (50.0-51.4), n 21,278 | 50.8 (50.0-51.5), 16,124 | 50.6 (49.7-51.5), 12,988 | 50.8 (49.8-51.8), 8,900 | 0.2588 |
| NFL | 50.1 (48.8-51.4), 5,895 | 49.9 (48.5-51.4), 4,355 | 50.4 (48.7-52.0), 3,443 | 48.9 (46.9-50.9), 2,301 | 0.2599 |
| NCAA FBS | 49.9 (49.0-50.9), 10,831 | 49.7 (48.6-50.8), 8,318 | 49.0 (47.8-50.2), 6,796 | 50.1 (48.7-51.5), 4,780 | 0.2615 |
| NCAA FCS | 52.6 (51.0-54.2), 3,870 | 53.9 (52.1-55.7), 2,918 | **54.5 (52.5-56.5)**, 2,308 | 54.2 (51.7-56.7), 1,527 | 0.2519 |
| NFL Preseason | **56.7 (53.0-60.4)**, 682 | **56.7 (52.4-60.8)**, 533 | 56.5 (51.8-61.0), 441 | **59.6 (53.9-65.1)**, 292 | 0.2471 |

- **By bet type (all groups, no edge filter):** handicaps 50.1% (49.2-51.1); totals 51.2% (50.3-52.2).
- **Current approach:** 50.8% overall, with a Brier of 0.2642. By group: NFL 50.3%, FBS 50.4%, FCS 51.9%, preseason 53.2%.
- **By season:** see `closing_line_summary.csv`. NFL seasons 2016 to 2026 range from 47.0% to 52.7%, and no season's interval sits above 52.38%. The exception is 52 bets on the January 2016 playoffs (season 2015), which hit 67%.

### Return at closing prices (flat stake on the model's side; game-bootstrap 95% intervals)

| Bets | Return |
|---|---|
| Every bet that has a real closing price (6,196 bets, almost all NFL) | **−3.3% (−5.8% to −1.0%)** |
| NFL only | −3.2% (−5.6% to −0.8%) |
| Every bet at an assumed −110 (sportsbookreviewsonline gives no spread or total prices) | −3.2% (−4.5% to −1.9%) |
| FCS, edge ≥ 0.05, at −110 | +4.0% (+0.2% to +7.9%) |
| Preseason, all bets, at −110 | +8.1% (+1.0% to +14.9%) |
| Preseason at real prices (100 bets) | +5.2% (−12.2% to +23.3%) |
| Moneylines: model's side against the no-vig closing moneyline, all games | −4.5% (−8.0% to −0.8%) |
| Moneylines, NFL | −7.7% (−12.2% to −3.3%) |

### The closing line as a forecast

| Group | Margin MAE: line / model / current approach | Model − line (95%) | Total MAE: line / model / current approach | Model − line (95%) |
|---|---|---|---|---|
| All | 11.54 / 11.98 / 12.51 | +0.43 (+0.36 to +0.50) | 12.15 / 12.43 / 12.52 | +0.27 (+0.20 to +0.34) |
| NFL | 9.75 / 10.14 / 10.31 | +0.39 (+0.28 to +0.49) | 10.43 / 10.78 / 10.79 | +0.35 (+0.26 to +0.44) |
| NCAA FBS | 12.42 / 13.00 / 13.63 | +0.58 (+0.47 to +0.69) | 12.95 / 13.30 / 13.39 | +0.34 (+0.24 to +0.45) |
| NCAA FCS | 12.26 / 12.42 / 13.31 | +0.16 (−0.01 to +0.33) | 12.96 / 12.99 / 13.20 | +0.03 (−0.14 to +0.19) |
| NFL Preseason | 9.07 / 9.14 / 9.51 | +0.07 (−0.24 to +0.38) | 9.76 / 9.74 / 9.97 | −0.02 (−0.28 to +0.28) |

The current approach's MAE is over the games where it has a prediction; on those games the line's MAE barely changes.

- **Information test.** This is the slope of (result − line) on (model − line). Zero means the model adds nothing to the line.
  - NFL margins: −0.01 (−0.15 to 0.14).
  - NFL totals: −0.18 (−0.34 to −0.01). Where the model disagrees with the closing total, it is slightly more often wrong.
  - FBS: −0.04 for margins and 0.08 for totals, both with intervals that include 0.
  - FCS: 0.34 (0.17 to 0.51) for margins and 0.49 (0.31 to 0.67) for totals.
  - Preseason totals: 0.77 (0.30 to 1.23).
- **Market reference.** At the closing line the home side covered 49.5% (48.5-50.4) of the time, the favourite 48.7% (47.7-49.6) and the over 48.4% (47.4-49.3). The no-vig closing moneylines are well calibrated: a market 0.13 came true 0.12 of the time, 0.31 came true 0.32, 0.51 came true 0.49, 0.70 came true 0.70 and 0.89 came true 0.90. Their winner Brier is 0.1875 against the model's 0.1952 on 9,657 games, and 0.2107 against 0.2221 on the NFL.
- **Draws.** The game-level bootstraps used 1,183,700,000 draws (2,000 resamples per interval × games). `simulation.json` was left as it was.

### Verdict

The model does not beat the closing line where the line is good. On the NFL, with real closing consensus lines and prices, it picks the right side 50.1% of the time. It loses 3.2% at closing prices. Its margins are 0.39 points worse than the closing spread, and its disagreements with the line carry no information: for totals they point slightly the wrong way. On FBS it hits 49.9%, and the closing spread is 0.58 points more accurate. The only positive pockets are thin markets: NFL preseason, 2016-2022 (56.7% on 682 bets), and FCS-only games, 2019-2022 (54.5% at edge ≥ 0.05). Treat them as leads, not proof, for four reasons:
- About 48 cells were tested, and neither pocket survives a multiple-comparison correction (one-sided p about 0.01 to 0.02, against roughly 0.001 needed).
- Their lines come from one archive whose bookmaker and prices are not stated. Real FCS and preseason prices are often worse than −110, and limits are small.
- The FCS hit rate falls every season (54.1%, 53.1%, 52.4%, 51.5%), and the current approach also scores above 50% there. That points to soft lines rather than a special model.
- No lines were found for 2023-2026 to confirm either pocket out of sample.

Plainly: there is no evidence that this model beats the sportsbooks' closing lines in any major market.
