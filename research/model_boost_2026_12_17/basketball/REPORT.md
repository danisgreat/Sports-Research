# Basketball model boost · 17 December 2026

**Research only.** This report covers handicap, winner and total for the full game including overtime. Every number below comes from tests on games the model had not seen (walk-forward, out of time). No bookmaker price, odds or closing line was read, stored or used. The owner's own logged lines were used only for the final book-line test, and only after the model was fixed.

**Bottom line.** The new model beats the repository's current approach on every summary measure, across about 105,000 held-out games from 2016 to 2026. Against the owner's logged lines it won 55.9% of decided picks (193 of 345). The 95% interval is 50.7% to 61.1%, and its lower end is below the 52.38% break-even. **This does not show that the model beats the sportsbooks.**

## Data used

The table has 216,598 games from 2002 to 15 December 2026. Of these, 150,761 fall in the 15-year window from 16 December 2011 to 15 December 2026. Earlier seasons only warm up the ratings. Built by `data.py`, with a receipt (URL, SHA-256, size, time) for each of the 380 downloads. Full table: [results/data_rows.csv](results/data_rows.csv).

| Source | Competitions | Games (window) |
| --- | --- | ---: |
| sportsdataverse-data GitHub releases (ESPN-derived schedules and team boxes) | NBA, NCAA Division I men, WNBA | 112,192 |
| ESPN site API month scoreboards (owner override) | NBL Australia from October 2022 | 788 |
| api-live.euroleague.net v2 | EuroLeague, EuroCup | 7,500 |
| Gap-fill rows (`combined.csv`, fit_allowed = 1, one source per competition-year) | 27 others: NBL to 2020, LKL, NKL, ABA, Israel, Korisliiga, China NBL, LNBP, WNBL, FIBA qualifiers, EuroLeague Women and more | 30,281 |

NBA Cup games stay in the NBA, flagged by stage. The gap-fill "NBA Cup" rows were dropped because they duplicate those games. Team box scores (possessions and 3-point attempt rate) cover only the NBA, NCAA and WNBA, and enter a game's inputs only after the day of that game.

**Gaps:**
- NBL Australia for 2020-21 and 2021-22: ESPN starts in October 2022 and the gap-fill rows stop in 2020.
- Liga ACB after 2019, and LBA and the Greek league after 2020.
- NBA preseason after 2024.
- No B.LEAGUE or KBL history at all. The B.LEAGUE site serves one day per page with Japanese short names, which was too slow to collect in this run.

## Models tried (walk-forward only)

1. **Baseline: the current approach, rebuilt on this data.** These are the engine.py features: rolling 18-game means of points for and against, margin, absolute margin and wins, a logistic Elo step of 0.20, rest counts and league means. A ridge regression (alpha 120) is refit each 1 January. Box fields are left out because they don't exist for most competitions, and the distribution is a normal with the earlier-year residual spread for each competition. Both changes are simplifications of the original, so this is a close reproduction, not an exact copy.
2. **Score ratings** (`model.py: ScoreRater`). Each team has an attack and a defence rating in points within its competition pool, and each competition has its own scoring level and home edge. The update step is large early in a season and shrinks as games are played. Part of each rating carries into the next season, and new teams start from a prior learned for each pool. NBA preseason updates the NBA ratings at a quarter weight. Hyper-parameters were chosen separately for the NBA, NCAA, WNBA and other leagues by coordinate search on games **before 2016 only** ([log](results/tuning_log.csv)).
3. **Context and gradient boosting.** All inputs are lagged:
   - the rating forecast, from three update speeds (×1, ×2.5, ×0.4)
   - rest days, back-to-backs, games in the last 7 days and consecutive road games
   - games played this season and in total
   - form (the residual trend)
   - average pace and 3-point rate from earlier box scores
   - the competition's scoring level, home edge and size, plus a playoff flag and the month

   HistGradientBoosting is fitted on the rating model's errors, for margin and for total, and refit each 1 January on the 12 previous years.
4. **Tested and rejected:**
   - Adding the fast and slow rating speeds changed little: −0.002 points of margin error, which is noise. They are kept because they cost nothing.
   - A blend with the baseline gained only 0.004 MAE.
   - Platt recalibration on earlier years gave a −0.0004 log loss gain near a line but worsened the threshold grid, so it was dropped.

**Winner:** the ratings plus gradient boosting (3). Margin and total come from a Monte Carlo of earlier-year standardised errors, kept as joint pairs (described below).

## Walk-forward results, 2016–2026, same 105,517 games ([point metrics](results/point_metrics.csv), [by year](results/point_metrics_by_year.csv))

| Group | Games | Margin MAE: current → new | Total MAE: current → new | Margin RMSE: current → new |
| --- | ---: | --- | --- | --- |
| All | 105,517 | 9.92 → **9.74** | 13.93 → **13.68** | 12.69 → **12.46** |
| NBA (incl. preseason) | 14,597 | 10.75 → **10.67** | 14.89 → **14.68** | 13.72 → **13.62** |
| NCAA D-I men | 63,052 | 9.40 → **9.20** | 13.73 → **13.42** | 11.98 → **11.70** |
| Other leagues | 25,223 | 10.71 → **10.55** | 13.94 → **13.77** | 13.74 → **13.52** |
| WNBA | 2,645 | 10.03 → **9.94** | 13.43 → 13.59 (worse) | 12.77 → **12.59** |

The new model's margin error and its total error were both lower in all 11 test years. Of the 20 competitions with at least 300 test games, margin error was lower in 18 and total error in 18. Margin error was higher in Korisliiga and the women's international friendlies. Total error was higher in the WNBA and the Czech women's league.

Probability scores were measured on the same games, with lower being better ([prob_metrics.csv](results/prob_metrics.csv)):

| Event set | Log loss: current → new | Brier: current → new |
| --- | --- | --- |
| Margin, fixed grid (−9.5 … +9.5 and winner) | 0.5181 → **0.5107** | 0.1742 → **0.1715** |
| Total, grid (competition mean ±0.5, ±5.5, ±10.5) | 0.5866 → **0.5763** | 0.2010 → **0.1968** |
| Margin, at a line set from the current model's own forecast | 0.6928 → **0.6818** | 0.2498 → **0.2444** |
| Total, at a line set from the current model's own forecast | 0.6931 → **0.6819** | 0.2500 → **0.2444** |

**Calibration** ([calibration.csv](results/calibration.csv)):
- On the grid, each decile's observed rate is within 1 percentage point of its stated probability, except the top total deciles (0.937 stated, 0.910 observed).
- At a line set from the current model's own forecast, the new model is **over-confident**: 0.636 stated, 0.609 observed; 0.831 stated, 0.780 observed. When the line already holds information, the model's departures from 0.5 should be shrunk by about 0.82. Real book lines hold more information than the current model, so the over-confidence against them is larger. The book-line Brier of 0.265, above the coin's 0.25, shows this.

## Monte Carlo

For every held-out game, 1,024 draws were taken of standardised (margin, total) errors from earlier years of the same class of competition, kept as joint pairs. Each draw was scaled by that game's spread and rounded to whole points. The spread is set by competition, shrunk toward the class, and widened early in a season. That is **108,049,408 simulated games** ([simulation.json](results/simulation.json)). The simulated probabilities agree with the exact empirical-CDF probabilities to within 0.0007 log loss. The book-line result adds a game-cluster bootstrap of 100,000 resamples and a 20,000-shuffle permutation test.

## Book-line test (final exam, never tuned on) ([book_line_test.csv](results/book_line_test.csv), [rows](results/book_line_predictions.csv))

There are 710 basketball rows in BOOK_LINES.csv. Of these, 686 are full-game handicap, winner or total rows with a WIN or LOSS result, from 155 games between 31 July and 16 December 2026. Each probability uses only games dated before that game, with the GBM and spread tables fitted before 1 January 2026.

| Subset | Picks with p > 0.5 | Hit rate | Wilson 95% | Picks with p − 0.5 ≥ 0.05 | Hit rate | Wilson 95% |
| --- | ---: | ---: | --- | ---: | ---: | --- |
| All rows | 345 | 55.9% | 50.7–61.1% | 269 | 56.9% | 50.9–62.7% |
| Both teams and competition known | 261 | 57.5% | 51.4–63.3% | 198 | 59.1% | 52.1–65.7% |
| Handicap | 156 | 57.1% | 49.2–64.6% | 120 | 57.5% | 48.6–66.0% |
| Total | 173 | 54.9% | 47.5–62.1% | 133 | 56.4% | 47.9–64.5% |
| NBA | 66 | 53.0% | 41.2–64.6% | | | |

- **Brier against the result:** 0.2646, worse than a coin's 0.25. The probabilities are too far from 0.5 against real lines.
- **Uncertainty:** the game-cluster bootstrap interval for the all-rows hit rate is 49.9% to 61.9%. 87% of resamples sit above 52.38%.
- **Permutation test** (shuffled probabilities): p = 0.002. The model's side choices carry some information, but that is a test against 50%, not against the 52.38% break-even.
- **Where the hits come from:**
  - 37 of 47 NBL picks won (78.7%). This is a small, clustered sample with several lines per game.
  - NBA 53.0%, WNBA 51.5% and NCAA 44% are at or below break-even.
  - 63 rows from competitions with no history (B.LEAGUE, KBL) used a generic prior and won 50.8%.
- **Verdict:** no subset has a Wilson lower bound above 52.38%. The closest is known teams with p − 0.5 ≥ 0.05, at 52.1%. The edge rests on one small league. **Not shown to beat the books.**

## Using it

`predict.py` reads only the committed files in `params/`:
- `models.json.gz`: the GBM trees as plain arrays, the spread tables and the error quantile tables
- `state_final.json.gz`: ratings as of 15 December 2026
- `state_snapshot.json.gz` plus `recent_games.csv.gz`: these replay the ratings from 1 July 2025, and `as_of` dates from 1 January 2026 use the GBM fitted before 2026
- `team_ratings_2026-12-15.csv`: the ratings in readable form

```python
from predict import predict          # run from this folder, or add it to sys.path
from ml.one_chat_ops import parse_message, contracts_for
g = parse_message(text); rows = predict(g, contracts_for(g))      # p, p_push, basis per contract row
```

`python predict.py request.txt [as_of]` prints the rows for the first basketball block. On the owner's example (Spurs @ Raptors, 17 Dec) it gives Spurs by 5.1 (sd 14.3) and a total of 223.7 (sd 18.5). That makes Spurs −2.5 0.577 and Over 217.5 0.634.

Integer lines report `p_push` separately. Winner rows are conditional on a decision, since overtime leaves no ties. An unknown team or competition falls back to the competition or generic prior with a wider spread, and the basis says so.

Run the tests with `python -m pytest research/model_boost_2026_12_17/basketball/tests -q` (5 pass). They check the owner example, the integer and winner lines, the fallback, a leakage check and a replay check. The leakage check changes every game on or after `as_of` and confirms the prediction does not move. The replay check confirms that the snapshot plus replay reproduces the committed state.

Rebuild with `python data.py` (private raw/tables), then `python validate.py tune | fit ext | eval ext | export ext | book ext`.

## Limits and honesty notes

- **No lineup, injury or rest-decision information.** This is the main reason the NBA error (10.67) is still well above what market lines achieve. None was invented.
- **One choice used test-period information.** The WNBA scoring-level step (`a_mu`) was reset to the NBA value after the first fit showed WNBA totals were poor. That uses 2016+ information for one parameter in a small league. WNBA totals are still worse than the current approach.
- **Gap-fill data quality varies.** Gap-fill competitions come from many sources (Wikipedia, news, national federations). Neutral-site flags are often missing, so the default home edge applies.
- **Team names and leakage in the book test.** Team-name matching for the book test used the final team list. This affects only which entity is picked, never any result.
- **Reproduction is approximate.** The baseline here is a reproduction on this data, not the repository's exact fit, which used box fields and a nearest-neighbour outcome archive.
