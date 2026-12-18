# Baseball model boost · 17 December 2026

**Bottom line.** The new baseball model beats the current approach on held-out games in almost every competition and on every measure checked. The gains are small but consistent. It is well calibrated. It has **not** been shown to beat the sportsbooks. The book-line hit rates look high, but that comes mainly from the shape of the run-line and moneyline markets, not from model skill (see the book-line section). Totals are the only family priced near even money. There, model picks went 111 of 186 (59.7%, Wilson 95% interval 52.5% to 66.5%) when the actual starters were used. They went 100 of 186 (53.8%, 46.6% to 60.8%) with rotation averages. That is not robust evidence of an edge.

## Data used

150,633 completed games from 2006 to 2026. Of these, 119,072 fall in the 2012 to 2026 window and the rest are warm-up history. The list below gives one source per competition-season. Receipts (URL, HTTP status, bytes, SHA-256, time) sit next to the raw files in the private folder. `results/data_rows_by_comp_season.csv` has the row counts.

| Competition | Games | Seasons | Source | Starters known |
|---|---:|---|---|---:|
| MLB | 50,261 | 2006-2026 | Retrosheet season CSVs (game info, team stats, pitcher lines) | 100% (actual starters, with lines) |
| Triple-A International League | 20,848 | 2008-2026 | MLB statsapi schedule with probablePitcher and line scores | 89% |
| Triple-A Pacific Coast League | 18,220 | 2008-2026 | MLB statsapi | 90% |
| Mexican League (LMB) | 16,290 | 2008-2026 (no 2020) | MLB statsapi | 31% |
| NPB | 13,021 | 2012-2026 | npb.jp official calendars (gap-fill 2012-2020, fresh 2021-2026) | none |
| KBO | 8,884 | 2012-2020, 2023-2026 | gap-fill (dentearl) 2012-2020; Naver-derived play-by-play, HF dataset slothman3878/kbo_playbyplay (CC-BY-4.0), 2023-2026 | 32% (2023-2026, with lines) |
| Winter leagues (LMP, LVBP, LIDOM, Puerto Rico, ABL, AFL, Caribbean Series) | 21,203 | 2007-2026 | MLB statsapi | sparse except AFL and ABL |
| CPBL | 1,624 | 2015-2019, 2026 (few others) | gap-fill rows (flashscore, lokcyi) | none |
| World Baseball Classic | 292 | 2009-2026 | MLB statsapi | 62% |

The MLB Retrosheet scores agree 100% with MLB statsapi scores on the 42,435 games matched by date and teams.

"The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at www.retrosheet.org." The `/gamelogs/` and `/boxesetc/` paths, which Retrosheet's robots.txt disallows, were not used. The per-season CSV downloads were.

These gaps could not be filled from an allowed source:

- **KBO 2021-2022.** koreabaseball.com's robots.txt disallows all crawlers. mykbostats returned a Cloudflare challenge. The Naver API was unreachable.
- **CPBL 2020-2025.** The cpbl.com.tw schedule service needs a page token. zxc22 requires citation and notice to the webmaster.
- **NPB starters.** These would need about 860 game pages a season.

## Models tried (chosen by walk-forward validation only)

Hyper-parameters were chosen on the validation seasons 2011-2015 (`tune.py`). The test seasons are 2016-2026. Every prediction uses only results known before the game day.

1. **Current approach (baseline).** A replica of `ml/sport_models/engine.py` and `refresh/fit.py` for baseball:
   - window-35 team histories of runs, margin, win, shutouts, six-plus-run games and one-run games, plus an Elo-style rating;
   - ridge regression (alpha 120) for margin and total, refitted each 1 January with two-year half-life weights;
   - an archive-weighted empirical distribution.
2. **PRS online ratings.** Each competition has its own run-scoring model:
   - log E[runs] = league level + home edge + batting team offence + fielding team defence + 1.3 × opposing starter + park + log(scheduled innings/9);
   - updated after each game day with Poisson scores;
   - ratings regress between seasons (teams 0.5, starters 0.65).
3. **PRS with starter ratings** from the team's runs allowed in his starts, then from his own line: runs allowed against expectation, plus a FIP-style (13·HR + 3·BB − 2·K) term. The search picked the line-based rating (`results/model_search.csv`).
4. **Stage-2 gradient boosting** (sklearn HistGradientBoosting, Poisson loss) on the rating components plus:
   - starter experience and rest;
   - a bullpen residual;
   - team rest and recent form;
   - month and competition.

   It was refitted each 1 January. On its own it was worse than PRS (validation deviance 1.1221 against 1.1176). The best blend (0.8 PRS + 0.2 GBM) gained only 0.04% and would not run portably. **It was rejected.**
5. **Score distribution (refined in this order).**
   - Independent negative binomials.
   - Plus a shared gamma factor for correlation.
   - Plus empirical extra-innings outcomes per competition, from the previous three seasons. Leagues with ties keep a fitted share of regulation ties as ties.
   - Plus the home team's last half-inning: it is not batted when the home side leads, and walk-off margins are capped using the Retrosheet walk-off margin distribution. This fixed a 1.6-point miscalibration of the −1.5 run line.
   - Plus exposure-correct fitting: runs per half-inning batted.
   - Plus calibration weights on final margin and total frequencies, fitted by iterative proportional fitting on the previous three seasons.

**Winner: PRS ratings with line-based starter ratings and the full score distribution.**

## Value of the starting pitcher

The table gives held-out 2016-2026 Poisson deviance per team-game; lower is better (`results/starter_value_test_2016_2026.csv`).

| | Actual starters | Rotation average (owner gives no starter) | Team only |
|---|---:|---:|---:|
| MLB | 1.1847 | 1.1903 | 1.1915 |
| KBO | 1.2842 | 1.2885 | 1.2889 |
| All | 1.2132 | 1.2154 | 1.2158 |

The starters matter in MLB and KBO, where their pitching lines are available. Elsewhere they add almost nothing.

`predict.py` uses a named starter only if `game["home_starter"]` and `game["away_starter"]` are supplied; the owner's request format does not name starters. Otherwise it uses the average of the team's last five regular-season starters.

## Walk-forward results, 2016-2026 (same 85,397 games for both models)

The full tables are in `results/metrics_test_2016_2026.csv` and, by competition and season, in `results/metrics_by_comp_season.csv`. In the table below, k is the run line from the home side's view, and the total line is set near each competition's median.

| | New | Current | 
|---|---:|---:|
| Margin MAE (runs) | 3.542 | 3.560 |
| Total MAE (runs) | 3.703 | 3.776 |
| Margin RMSE / total RMSE | 4.560 / 4.705 | 4.575 / 4.808 |
| Log loss, home win (decided games) | 0.6822 | 0.6848 |
| Log loss, home −1.5 / home +1.5 | 0.6458 / 0.6447 | 0.6482 / 0.6472 |
| Log loss, total low / middle / high line | 0.6637 / 0.6682 / 0.6463 | 0.6766 / 0.6815 / 0.6591 |
| Brier, home win / total at the middle line | 0.2446 / 0.2379 | 0.2459 / 0.2443 |

These are the home-win and middle-total results by competition:

| | Games | New LL (win) | Current | New LL (total) | Current |
|---|---:|---:|---:|---:|---:|
| MLB | 25,635 | 0.6765 | 0.6815 | 0.6788 | 0.6846 |
| NPB | 9,493 | 0.6841 | 0.6861 | 0.6697 | 0.6774 |
| KBO | 6,480 | 0.6819 | 0.6848 | 0.6785 | 0.6849 |
| Triple-A IL | 12,664 | 0.6890 | 0.6902 | 0.6735 | 0.6880 |
| Triple-A PCL | 8,892 | 0.6893 | 0.6903 | 0.6520 | 0.6757 |
| Mexican League | 9,093 | 0.6748 | 0.6758 | 0.6296 | 0.6582 |
| CPBL | 1,349 | 0.6887 | 0.6916 | 0.6799 | 0.7336 |

Both of these log losses are better in every competition except the World Baseball Classic (94 test games, slightly worse) and the Dominican winter league (level on home win). A few run-line or margin cells are slightly worse:

- Arizona Fall League, −1.5;
- Caribbean Series (22 games);
- Australian Baseball League, margin MAE.

For the deciles of all binary events in the test years, the new model's mean probability falls within 1.2 points of the observed rate in every decile with more than 3,000 events (`results/calibration.csv`).

## Book-line test (the final exam; never used for fitting or selection)

The test used `BOOK_LINES.csv` and covered 928 baseball rows from logged cards dated 29 July to 20 October 2026:

- MLB 522, KBO 239, NPB 129, CPBL 30, PCL 4, LMB 4;
- 843 rows were matched to a game and decided.

Each probability used ratings from games before the card date and distribution parameters from earlier seasons. Probabilities exclude pushes. In the table, "Picks" counts the side with p > 0.5.

| Starters used | Brier | Picks | Hit rate | Wilson 95% | edge ≥ 0.05 | edge ≥ 0.08 |
|---|---:|---:|---:|---:|---:|---:|
| Actual (announced) starters | 0.2356 (0.25 for coin) | 443 | 59.8% | 55.2-64.3% | 62.7% of 300 (57.1-68.0%) | 64.4% of 222 (57.9-70.4%) |
| Rotation average | 0.2371 | 444 | 58.1% | 53.5-62.6% | 61.6% of 305 | 62.7% of 228 |

**This does not mean the model beats the book.** The 52.38% break-even holds only for contracts priced at about −110. Most of these rows are not priced that way.

- **Run lines (HANDICAP ±1.5).** The model's p > 0.5 side is nearly always +1.5. It hit 62.6%, while always taking +1.5 hits 61.5%. Those sides are usually priced well above −110.
- **Moneylines (WINNER).** Model picks hit 53.3%, while always taking the home side hits 56.9%.
- **Totals (near even money).**
  - Actual starters: 111 of 186, 59.7%, Wilson 52.5% to 66.5%.
  - Rotation average: 53.8%, Wilson 46.6% to 60.8%.
  - Always taking the under: 52.7%.

The totals lower bound only just clears 52.38% in one of two variants. With several families and variants looked at, it would not survive a multiple-comparison correction. **An edge over sportsbooks is not demonstrated.** Rows and grouped results are in `results/book_lines_*`.

## Monte Carlo

The run drew 155,067,000 samples (`results/simulation.json`):

- 135,553,000 final-score draws: 1,100 for each of 123,230 validation and test games, from each game's joint score distribution. The Monte Carlo and exact probabilities agree to within sampling error. The largest single-game gap was 0.067, about 4.5 standard deviations of a 1,100-draw estimate, as expected for the worst of 123,000 games.
- 19,514,000 game-level bootstrap and coin-flip permutation draws for the book-line results.

## Files

| File | Contents |
|---|---|
| `fetch.py` | raw downloads with receipts (private `raw/`) |
| `data.py` | training table assembly |
| `model.py` | ratings engine, score distribution and calibration; also the baseline replica and the stage-2 helpers |
| `tune.py` | validation-season parameter search |
| `validate.py` | walk-forward metrics, book-line test, Monte Carlo and state export |
| `predict.py` | `predict(game, contracts, as_of=None)`: WINNER, HANDICAP and TOTAL (and TEAM_TOTAL if such a contract is passed). Pushes go in `p_push`, unknown teams fall back to the competition prior, and an unmodelled competition uses a pooled prior. |
| `params/params.json`, `state/state_<date>.json.gz` | ratings as of 2023-12-31, 2024-12-31, 2025-12-31 and 2026-12-15, each built only from games dated before that date (about 50 KB each) |
| `tests/test_predict.py` | 5 tests; they pass |

`as_of` picks the latest committed snapshot dated before it.

## Limits

- **Starters as "probable" pitchers.** MLB uses actual starters from Retrosheet as a stand-in for announced probable pitchers; they differ in a few percent of games. For statsapi leagues, the historical probablePitcher field may have been back-filled.
- **Leagues without line scores (NPB, CPBL, KBO before 2023).** They train on final scores. The share of innings the home side batted is approximated.
- **New-season predictions.** These apply the engine's between-season regression to ratings dated 15 December 2026. No roster or transfer information is used, and lineups and injuries are not modelled.
- **Small competitions borrow pooled distribution parameters.** These are WBC, the Caribbean Series and CPBL, and their numbers are noisy.
- **Parameter search ran on an earlier engine version.** The search on 2011-2015 was done before the last two distribution fixes, the exposure and calibration changes. The test seasons were never used to choose anything.
