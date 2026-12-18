# American football: beat-the-book round, 18 December 2026

**Research only. Bookmaker lines and prices were used only to test rules that had already been frozen. They never entered a model fit, feature, prior or target.**

## Verdict

**No rule beats the book.** Eleven frozen rules plus one later, disclosed rule were run on the test years (1 January 2023 to 15 December 2026). None has a return interval above zero.

The closest is betting the model's side against **college opening lines** when the model differs from the opener by at least 0.08 in probability (H4):
- First test run: 54.4% hit rate over 2,051 bets (95% interval 52.3% to 56.6%), and +3.8% return at an assumed -110 (game-bootstrap interval -0.5% to +8.0%).
- Disclosed second run: 54.5% over 2,064 bets, +3.9% (-0.3% to +8.2%).
- The closing line moved towards the model's side on 47.6% of these bets and away from it on 28.8% (+0.8 points on average).

So the model does anticipate how college lines move. That is a real but unproven lead. Its lower bound sits just under break-even, and the -110 price at the open is an assumption.

Against **closing** lines, nothing works, even with the new pre-game information:
- **NFL, with starting quarterbacks, kick-off weather and travel added (H1):** 49.5% (46.8% to 52.4%) over 1,221 bets. Return at the real closing prices is -5.3% (-10.6% to +0.2%).
- **College, all games (H9):** 52.2% over 2,761 bets, return -0.3% (-3.6% to +3.3%).
- **FCS-only games, the closing-line agent's lead (H12, added later):** 52.2% over 1,881 bets, return -0.4% (-4.7% to +3.7%). The lead does not confirm.

The new information makes a **better model, not a winning one.** On the NFL, adding quarterbacks, weather and travel (v2) cut the test-year total MAE from 10.56 to 10.44 and the margin MAE from 10.20 to 10.16. The closing line is still better as a forecast: margin MAE 9.73, total MAE 10.21, winner Brier 0.208 against the model's 0.220.

## What was tried

The round covered the four approaches in the brief: information the score history lacks, opening lines and CLV, softer segments, and precision.

### 1. Information that is not in the score history (NFL)

The new features feed a stage-4 ridge model, which corrects v1's stage-2 mean margin and total. It is refitted each 1 January on earlier out-of-time residuals (2013 to Y-1, 4-year half-life). The v1 distributions (scale and key-number weights) are reused unchanged.

**When each input is known before the game:**

| Input | Source | When it is knowable | Used against |
|---|---|---|---|
| Starting QB of each team: whether he differs from the last game's starter, whether he has fewer than 3 career starts, and his value minus the average value of the team's last 6 starters. A QB's value is his shrunk, decayed mean of team-points residual over his own earlier starts. | nflverse `games.csv` `home_qb_id` / `away_qb_id` (1999-2026) | At the latest when the inactive lists are posted, 90 minutes before kick-off. **Not** known when the opener is posted. | Closing lines only ("close" model, v2close) |
| Kick-off wind (mph above 8, capped at 20), cold (degrees below 45 °F / 10), dome or open air | nflverse `temp` / `wind` (game-day observation as listed by Pro-Football-Reference). Open-Meteo ERA5 fills gaps (1,559 games fetched before it answered 429 at 04:03 UTC; not resumed). Roof from nflverse. | Taken as a stand-in for the kick-off forecast, so known at the close. Not known at the open. | Closing lines only |
| Travel: away team's km to the venue, time-zone shift, west-coast team in an early eastern kick-off, international game. College: distance, time zone and altitude gain from the cfbfastR team-info venue coordinates. | nflverse stadium ids with coordinates written in `fetch_weather.py`; cfbfastR-data team_info mirror | From the schedule, before the opener | Both (v2open and v2close) |

Feature checks are in `results/edge_feature_coverage.csv`, `edge_weather_coverage.csv` and `edge_weather_crosscheck.csv`. On 1,529 games covered by both sources, nflverse and Open-Meteo wind correlate at 0.66 and temperature at 0.98, with a mean temperature gap of 2.8 °F.

**What the new information does (walk-forward, `results/edge_model_metrics.csv`, same games for each model):**

| Period, NFL | Games | Margin MAE v1 → v2close | Total MAE v1 → v2close | Margin log loss | Total log loss | Winner Brier |
|---|---:|---|---|---|---|---|
| Development 2016-2022 | 1,890 | 10.114 → **10.084** | 10.910 → **10.812** | 0.6427 → **0.6409** | 0.6541 → **0.6487** | 0.2225 → **0.2212** |
| Test 2023-2026 | 1,106 | 10.197 → **10.160** | 10.563 → **10.436** | 0.6417 → **0.6393** | 0.6504 → **0.6439** | 0.2214 → **0.2197** |

- **Main effects (2027 coefficients):**
  - The home team changing quarterback costs about 0.6 points of margin. The away team changing quarterback adds about 0.8 to the home margin.
  - Each point of QB value above the team's recent starters is worth 0.33 points.
  - A new (fewer than 3 starts) QB lowers the total by about 2.9 points.
  - Domes add about 1.9 points to the total compared with v1.
  - Each mph of wind above 8 takes away 0.38 points.
- **Travel alone (v2open)** moves NFL margin MAE by less than 0.01. The college travel term changed development MAE by less than 0.001, so v1 is kept for college.
- **Weather cut little once quarterbacks and the dome/open-air level were in.** On development years, totals MAE was 10.815 with QB and dome/open-air terms only, and 10.812 with wind (capped) and cold added.

### 2. Opening lines and CLV

**Sources:**
- **College:** openers and closers from two sources:
  - The sportsdataverse **cfbfastR-data mirror** `betting/cfb_line_odds.parquet` (commit d037572, 17 Dec 2026). It is a labelled workaround mirror, with per-book closing lines and, for some books, openers, keyed on ESPN game ids. In the test years the openers come from DraftKings (2,152 games), Bovada (468) and ESPN Bet (58).
  - **sportsbookreviewsonline** "Open" and "Close" columns, seasons 2015-16 to 2022-23.
- **NFL openers:** sportsbookreviewsonline only, seasons 2015-16 to 2021-22. **There is no NFL or NFL preseason opener source for 2023-2026, so H10 and H11 could not be tested.**
- **Agreement between the mirror and sportsbookreviewsonline** (`results/edge_market_crosscheck.csv`):
  - Closing spreads agree within 0.5 points on 94% of 6,586 games, with the same sign on 99.0%.
  - Closing totals agree within 0.5 on 91% of 6,583 games.
  - Openers agree less well: within 0.5 on 62% and within 1.5 on 87%. Different books open at different numbers and times.
- **No college line source covers the 2026 season** (10 bowl/early games only).

**Does the model foresee the move from open to close?** `results/edge_open_move_test.csv` regresses the move from the open to the same source's close on (model minus opener). Zero would mean no foresight.

| Group | Development slope (95%) | Line moved towards the model | Test slope (95%) | Towards the model |
|---|---|---|---|---|
| College FBS spreads | 0.24 (0.22-0.25), 5,799 games | 54.6% | **0.22 (0.20-0.25)**, 2,649 games | **58.6%** |
| College FBS totals | 0.16 (0.14-0.18) | 54.3% | 0.09 (0.07-0.12) | 54.0% |
| FCS-only spreads | 0.55 (0.52-0.58), 1,451 games | 64.3% | no openers | |
| NFL spreads | 0.28 (0.25-0.32), 1,644 games | 57.6% | no openers | |
| NFL totals | 0.26 (0.22-0.30) | 61.6% | no openers | |
| NFL preseason totals | 0.38 (0.32-0.45), 299 games | 68.4% | no openers | |

The market closes roughly a quarter of the gap between the opener and the model. That is CLV. It does not, on its own, turn into a profit at -110 in the test years.

### 3. Softer segments (college)

- FBS v FCS games (H5, H6).
- Model margin of 20 points or more (H7, H8).
- FCS-only games (H12, added after the first test run).

None works in the test years.

### 4. Precision

- The v1 distributions were already calibrated against results (see `../REPORT.md`).
- Against lines, the model is overconfident:
  - On test-year college openers its chosen side averaged p = 0.636 and hit 54.4%.
  - Its Brier against the line is worse than the line's own 50% in every test group: 0.255 to 0.263, against 0.25 (`results/edge_side_brier.csv`).
- Calibrating p to the line outcome would make the line a training target, which the owner's rule forbids. It was not done. See the proposal below.

## Protocol and the test-year results

- **Development:** every choice was made on games dated up to 31 December 2022. That covers features, ridge strength and feature subsets, segments and thresholds.
- **Multiple-comparison count:**
  - 44 rule variants: 11 hypotheses × edge thresholds 0, 0.03, 0.05, 0.08 (`results/edge_dev_rules.csv`).
  - 30 stage-4 ridge-strength fits (`edge_stage4_alpha_dev.csv`).
  - 24 total-feature subset checks.
  - The threshold for each hypothesis was the one with the best development return, provided it had at least 30 bets. It was then frozen in `results/edge_frozen_rules.json`.
- **Returns:**
  - NFL closing bets use the real nflverse closing prices.
  - Every college bet and every opening bet assumes -110 (decimal 1.909), because neither source gives spread or total prices in those years.
  - Intervals come from 2,000 game-level bootstrap resamples.

**Test-run disclosure.** The test was first run once (`results/edge_test_run1.csv`). That run missed FCS-only spreads: the mirror has no team ids for those games. Mapping them through the mirror's "Away@Home" description fixed this. Same-sign agreement with sportsbookreviewsonline stayed at 99.0%. The **same frozen rules** were then run again, with H12 added (`results/edge_test_run2_fcsfix.csv`; it is the table below). Only H4, H7, H8, H9 and H12 changed, and none crosses zero in either run. Test-year model metrics were also printed during development runs. No choice was made from them.

| Rule | What | Threshold | Development: bets, hit %, return % (95%) | **Test: bets, hit % (95%), return % (95%)** | Test CLV: moved to / away from the side |
|---|---|---:|---|---|---|
| H1 | NFL close, v2close, spreads and totals | 0.05 | 2,099, 50.8, -1.2 (-5.4 to +2.7) | **1,221, 49.5 (46.8-52.4), -5.3 (-10.6 to +0.2)**, real prices | n/a |
| H2 | NFL close totals, wind ≥ 12 mph | 0.08 | 125, 54.4, +5.6 (-11.4 to +22.3) | **32, 34.4 (20.4-51.7), -33.3 (-62.2 to -1.5)** | n/a |
| H3 | NFL close spreads, either team changed QB | 0.03 | 310, 54.8, +5.9 (-5.1 to +16.1) | **207, 49.8 (43.0-56.5), -4.8 (-17.5 to +7.6)** | n/a |
| H4 | College openers, v2open, spreads and totals | 0.08 | 5,303, 53.0, +1.1 (-1.3 to +3.7) | **2,064, 54.5 (52.3-56.6), +3.9 (-0.3 to +8.2)** | 47.5% / 28.7% (+0.80 pts) |
| H5 | College opening spreads, FBS v FCS | 0.03 | 530, 55.1, +5.1 (-2.7 to +12.7) | **199, 51.3 (44.4-58.1), -2.1 (-15.6 to +11.3)** | 41.7% / 32.2% |
| H6 | College close, FBS v FCS | 0.08 | 709, 51.8, -1.2 (-8.5 to +6.2) | **297, 50.2 (44.5-55.8), -4.2 (-15.6 to +6.0)** | n/a |
| H7 | College closing spreads, model margin ≥ 20 | 0.03 | 1,304, 49.8, -4.8 (-9.9 to +0.3) | **656, 50.5 (46.6-54.3), -3.6 (-10.6 to +3.4)** | n/a |
| H8 | College opening spreads, model margin ≥ 20 | 0.03 | 1,213, 54.3, +3.7 (-1.6 to +8.9) | **405, 53.6 (48.7-58.4), +2.3 (-6.9 to +11.2)** | 44.6% / 25.5% |
| H9 | College close, all | 0.08 | 6,670, 50.8, -3.0 (-5.2 to -0.7) | **3,388, 51.9 (50.2-53.5), -1.0 (-4.2 to +2.3)** | n/a |
| H10 | NFL openers | 0.05 | 1,833, 52.7, +0.6 (-3.6 to +4.8); CLV 56.8% / 30.7% | **no test-year opener source** | |
| H11 | NFL preseason openers | 0.08 | 255, 66.7, +26.6 (+15.8 to +37.4); CLV 70.5% / 16.1% | **no test-year line source** | |
| H12 | FCS-only, close (closing-line agent's lead, its 0.05 threshold) | 0.05 | not selected here | **1,881, 52.2 (49.9-54.4), -0.4 (-4.7 to +3.7)** | n/a |

In run 1, H4 was 2,051 bets, 54.4% (52.3-56.6), +3.8% (-0.5 to +8.0). H9 was 2,761 bets, 52.2%, -0.3% (-3.6 to +3.3).

### Market against model as forecasts (`results/edge_market_reference.csv`)

| Test 2023-2026 | Winner Brier, no-vig closing moneyline | Model v2close | Margin MAE, close / model | Total MAE, close / model |
|---|---:|---:|---|---|
| NFL (1,104 to 1,106 games) | **0.2084** | 0.2197 | **9.73** / 10.16 | **10.21** / 10.44 |
| College FBS (2,348 / 2,750 games) | **0.1807** | 0.1860 | **12.01** / 12.51 | **12.57** / 12.80 |

## New model version

**predict_v2.py was added** (same signature as `../predict.py`; parameters in `params_v2/`, 44 KB). It meets the bar: better than v1 on development years and on test years, for both NFL margin and total, on MAE and log loss.
- **NFL:** applies the stage-4 adjustment.
- **College, preseason and CFL:** identical to v1.
- **Optional request keys:** `home_qb`, `away_qb`, `wind_mph`, `temp_f` and `roof`.
- **Missing keys:**
  - Without quarterbacks, it assumes each team's latest starter as of 15 Dec 2026.
  - Without weather, it uses the stadium's average for that month.
  - The owner's request format carries neither, so most of the gain depends on QB news being supplied.
- **`as_of` before the state date:** QB effects are switched off, because the QB table would leak.
- **Tests:** `tests/test_predict_v2.py` passes 3 tests: the owner's college example is unchanged, a backup QB plus wind moves the NFL prices the right way, and the as_of switch works.
- `../predict.py` was not touched.

## Proposal, not built: a market-residual model

The owner's rule forbids building this. The natural next test would model (result − closing line) or (close − open) from the pre-game information above, for example QB news after the opener. The aim would be to bet only where the model expects the line still to move.
- **Expected test:** fit on 2016-2022 college openers. Freeze. Test on 2023-2025 college openers for return at the opener and CLV.
- **Status:** it needs the owner to allow lines as a training target, so it was not built.

## Limits

- **No test-year openers for the NFL or the preseason**, and no college lines for the 2026 season. The NFL preseason opener result (H11: 66.7% on 255 development bets) is the largest effect seen, but it is untestable here. Treat it as a hypothesis.
- **Prices:** every college and opener return assumes -110. Real opener prices and limits, especially for FCS, are often worse.
- **Weather and QB timing:** QB and weather inputs are the realised kick-off values, standing in for what is known at the close. They were never used against openers.
- **Weather coverage:** Open-Meteo refused (429) after 1,559 games and was not retried. nflverse has no wind for 47% of outdoor games in 2022 and 60% in 2026.
- **Source mix:** development openers are mostly sportsbookreviewsonline, of unstated book. Test openers are mostly DraftKings (mirror).
- **Leakage:** the model's ratings use results up to the day before the game, and college openers are posted earlier in the week. The only results that can fall between are midweek games, which never involve the two teams on a normal weekly schedule. This was not measured game by game.
- **Bootstrap:** 190,658,000 draws over all runs (`results/edge_simulation.json`).

## Files

- **Code:** `edge.py` (steps: market, features, fit, metrics, dev, test, test2, reference, export), `fetch_weather.py`, `predict_v2.py`, `params_v2/`, `tests/test_predict_v2.py`.
- **Results (`results/edge_*.csv`, `.json`):** aggregates only, no per-game price table.
- **Private (`~/sports_private_data/model_boost_2026_12_17/american_football/edge/`):**
  - `market.csv` (per-game open/close; `market_run1.csv` is the first-run version) and `features_edge.parquet`.
  - `folds/v2open.npz` and `folds/v2close.npz`.
  - `raw/` (cfbfastR-data betting and team-info parquet; Open-Meteo JSON with receipts).
