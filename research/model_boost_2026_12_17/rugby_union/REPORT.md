# Rugby union model boost, 17-18 December 2026

Families: HANDICAP, WINNER and TOTAL points, all on the 80-minute score. Sevens are a separate lane.
No bookmaker price or line is read, stored or used to fit or choose anything. The owner's own logged lines are used
only in the final book-line test.

## Data

The training table has 23,226 games (23,100 usable for fitting). It is private:
`~/sports_private_data/model_boost_2026_12_17/rugby_union/games.csv`. Of these, 17,029 fall in the window
2011-12-16..2026-12-15: 16,498 fifteens and 531 sevens. Rows by competition and year are in
`results/data_rows_by_competition_year.csv`.

| Source | Competitions | Rows |
|---|---|---|
| ESPN site API scoreboards (owner override; receipts in raw/receipts.csv) | Premiership, URC/Pro14, Top 14, Super Rugby (incl. Aotearoa/AU/Trans-Tasman), Champions Cup, Challenge Cup, Six Nations, Rugby Championship, tests (incl. Lions, Nations Championship 2026), Rugby World Cup, Currie Cup to 2022, NPC, Anglo-Welsh Cup, Major League Rugby, Olympic sevens | 18,034 |
| league-one.jp (the league's own schedule pages, new in this run) | Japan Rugby League One D1, 2022 to 2026-27 | 507 |
| Wikipedia season articles (CC BY-SA) | Japan Top League 2011-2021, Currie Cup 2023-2026, Pro D2 | 2,113 |
| Gap-fill rows (fit_allowed=1) | NPC 2020, SuperSevens 2020-2026, Bledisloe | 539 |
| GitHub international results (pinned) | Tests/Six Nations/RWC/Tri Nations before ESPN coverage (warm-up history only) | 2,033 |

Each competition-year comes from one source only. Two checks were run where sources overlap:
- ESPN agreed with independent sources on 1,341 of 1,346 matched games (99.6%). For the 5 disagreements the
  independent score was used; ESPN had stale in-play scores.
- league-one.jp agreed with Wikipedia on all 16 overlapping play-off games.

38 games went to extra time. Their 80-minute score is unknown, so they are kept out of fitting.

**Known gaps:**
- Pro D2 has no rows for 2020-21 onward (the Wikipedia articles use a format the parser does not read).
- Japan League One has 73 games for 2022 (COVID cancellations).
- Sevens has only two competitions.
- No lineups or injuries are used.

## Models tried (walk-forward, refit each 1 January; each game predicted from games dated before it)

The selection rule was fixed in advance:
- Engine hyperparameters are chosen on predictions for 2009-2015 only.
- Second-stage feature sets and model class are chosen on 2016-2020.
- 2021-2026 is confirmation only.

Same 11,633 fifteens games, 2016-2026 (`results/experiments_models.csv`):

| Model | 2016-20 margin RMSE | 2016-20 total RMSE | 2021-26 margin RMSE | 2021-26 total RMSE |
|---|---|---|---|---|
| Current approach (repo ridge on rolling ratings, reproduced in baseline.py) | 15.61 | 14.73 | 16.64 | 15.48 |
| Kalman attack/defence engines only | 15.27 | 14.81 | 16.36 | 15.55 |
| **Engines + ridge stage (winner)** | **15.16** | **14.54** | 16.26 | 15.24 |
| HistGradientBoosting, same features | 15.31 | 14.69 | 16.25 | 15.29 |
| Ridge + GBM on earlier ridge residuals | 15.24 | 14.59 | 16.26 | 15.23 |
| 0.5 ridge + 0.5 GBM | 15.18 | 14.56 | 16.21 | 15.23 |

**Winner: engines + ridge stage.** It is chosen by the pre-set rule. The blend is marginally better on the
confirmation years (by 0.03-0.05 RMSE), which is within noise, so it was not switched in afterwards.

How the winner works:
- Two Kalman-filter engines track each team's attack and defence: one on margins, one on totals. They also carry
  competition scoring levels, competition and team home edges, and season-break shrinkage. Fifteens and sevens are
  kept separate. Currie Cup provincial sides are kept apart from their Super Rugby namesakes.
- A ridge stage then combines several inputs: the engine outputs, rest days, neutral venue, competition dummies and
  interactions, season timing, and the current approach's rolling-rating design rows.
- Outcome distributions are discrete pmfs on integer margins and totals. The spread depends on the expected total, the
  expected margin squared and the competition (shrunk toward the pooled value). Key-number weights (7, 3, 10 and so on)
  come from out-of-time residuals. Distributions are refitted each year on earlier years' out-of-time predictions only.

## Walk-forward results versus the current approach (same games, 2016-2026)

- Margin MAE: 12.09 vs 12.36. Margin RMSE: 15.74 vs 16.15.
- Total MAE: 11.82 vs 12.01. Total RMSE: 14.91 vs 15.12.
- The boost model is better in 15 of 16 competitions on margin, and in all 16 on total
  (`results/walkforward_by_competition.csv`). The exception on margin is the small Anglo-Welsh Cup sample (70 games).
- Probabilities were scored at a grid of thresholds near each game's typical line. Each threshold is a symmetric
  pseudo line, built from the two models' own predictions with no market data, at offsets of -10, -5, 0, +5 and +10
  points (`results/walkforward_probabilities.csv`). At offset 0:
  - HANDICAP log loss 0.689 vs 0.734; Brier 0.248 vs 0.266.
  - TOTAL log loss 0.691 vs 0.724; Brier 0.249 vs 0.264.
  - WINNER log loss 0.527 vs 0.561; Brier 0.176 vs 0.190.
- Paired game-level bootstrap of the log-loss difference (boost minus current): -0.0386, 95% CI [-0.0430, -0.0344].
- Calibration by decile is in `results/calibration.csv`. HANDICAP and TOTAL are close to the diagonal at every
  offset. The pseudo line sits at the model's own median, so log loss near 0.69 there is expected. A real sportsbook
  line is about as sharp as that, which is why the edge against books is small.
- **Known weakness:** WINNER probabilities are slightly underconfident for favourites. The 0.75 decile wins 78.5% of
  the time and the 0.85 decile wins 88.0%. Read big-favourite WINNER prices as a little conservative.

## Monte Carlo (`results/simulation.json`)

- Total draws: 106,564,800.
  - 106,444,800 are complete outcomes: 4,200 margin draws and 4,200 total draws for each of 12,672 held-out games.
  - 120,000 are book-line bootstrap resamples.
- Central 80% intervals covered the actual result 81.7% of the time for margin and 82.1% for total.
- The simulated and exact probabilities differed by at most 0.03 at the pseudo line.

## Book-line test (the final exam: owner-supplied lines, never tuned on)

BOOK_LINES.csv has only **14 rugby union rows from 3 games**:
- NPC Auckland v Bay of Plenty, 28 Aug 2026.
- SuperSevens Vannes v Lyon. Its date is an upper bound, so this test used only results dated 4 or more days earlier.
- Bledisloe Australia v New Zealand, 17 Oct 2026.

| Rows scored | Brier | Hit rate of the model's preferred side | Wilson 95% | Game-bootstrap 95% |
|---|---|---|---|---|
| All 14 rows | 0.245 (coin flip 0.25) | 3/7 = 42.9% | 15.8%-75.0% | 0%-67% |
| Logged sides only | 0.245 | 3/7 = 42.9% | 15.8%-75.0% | 0%-67% |

At edge thresholds of 3, 5 and 8 points (`results/summary.json`) there are 3 or fewer picks.

**Plainly: this does not show the model beating the 52.38% break-even of a -110 line.** Three games cannot show it
either way. The walk-forward gain over the current approach is real and measured on about 11,600 games. Whether that
is enough to beat book lines cannot be measured with the owner's rugby union record so far.

## Files

- `data.py` (download/build, receipts), `league_one.py` (new League One source) and `wiki_extra.py` assemble the data.
- `baseline.py` reproduces the current approach.
- `model.py` holds the engines, ridge stage and distributions. `experiments.py` runs the model search.
- `validate.py` writes the metrics, calibration, Monte Carlo and book-line test.
- `predict.py`: `predict(game, contracts, as_of=None)` runs from committed files only.
  - Push handling: integer HANDICAP/TOTAL lines get `p_push`. WINNER `p` is P(win | not drawn at 80 minutes), with the
    draw given in `p_push`.
  - Unknown teams get a competition-level new-team prior, and the basis says so.
  - `as_of` replays the committed history and uses only games dated before it.
- `params/`:
  - `config.json` (hyperparameters), `params.json` (ridge and distribution parameters), `state.json.gz` (team states
    as of 15 Dec 2026).
  - `history.csv.gz` (results only, for `as_of` replays) and `team_ratings_2026_12_15.csv`. 660 KB in all.
- `tests/test_predict.py`: owner-format example, 0<p<1, complements, an unknown team, and leakage via `as_of`.
  Five tests pass.

Changes in this run:
- League One 2022-2026 was added (507 games).
- Fuzzy team matching was tightened: a single shared word such as "Lions" no longer matches a longer unknown name.
- Aliases were added for Newcastle Red Bulls and Bristol Bears.
- The book-line test now applies the 4-day rule to rows whose date is an upper bound, reports logged-only sides
  separately, and uses a game-level bootstrap.

## Limits

- 80-minute scores only.
- Knockout games that went to extra time are excluded from fitting. League One play-offs are assumed not to have gone
  to extra time, because the source does not mark it.
- Team names from the owner's messages are fuzzy-matched. The basis text reports each match so it can be checked.
- The sevens lane runs on rating engines only, with a thin history (531 games in the window).
- Sources rate-limit: Wikipedia returned a 429 once during this run. The run waited for the stated retry time and did
  not work around it.

## Closing-line test (18 December 2026)

The owner allowed historical closing lines and prices for evaluation only (18 Dec 2026). Nothing in this section
changed the model, its parameters or the results above. The model was fixed before the test was run.
Code: `closing.py` (`python3 closing.py download`, then `python3 closing.py test`). Tables:
`results/closing_line_test.csv` (hit rates, Brier and returns by family, period and competition) and
`results/closing_line_summary.csv` (match report, line-versus-model MAE, calibration, source check). Raw price files
and the per-game joined tables are private in `~/sports_private_data/model_boost_2026_12_17/rugby_union/closing/`.

**Sources**
- aussportsbetting.com, the suggested first source, answered with a Cloudflare bot challenge (HTTP 403). The run
  did not try to get round it. oddsportal's archive pages are disallowed by its robots file. betexplorer has no
  rugby. ESPN's rugby summaries have empty odds/pickcenter fields. Betfair's free CSVs cover rugby league only.
- **Main source:** Kaggle dataset `archangel0x01/rugby-results-closing-odds-and-match-stats` (MIT licence, updated
  22 Oct 2026, public download). It gives each bookmaker's closing price on every handicap and total line, up to 15
  books per game. This is a public aggregation, not the bookmakers' own archive, so it is labelled as a workaround.
  - Closing line = the line most books had as their main line. A book's main line is the one with no-vig probability
    closest to 50%.
  - Closing price = the average of the books' prices at that line (about 1.87). The best book price is also shown.
- **Cross-check:** a labelled public mirror of the aussportsbetting Super Rugby workbook (GitHub
  `kieranbd/superrugby-predictor` at 0a24c8f). It has single-book closing lines and prices: Pinnacle until April
  2018, then bet365. It covers 417 Super Rugby games from 2016 to February 2019.
  - On the same games, the two sources gave the same handicap 44% of the time and were within 1 point 92% of the
    time (mean gap 0.54). For totals: 45% the same, 89% within 1 point.
- A Kaggle sample of 20 rows from a paid dataset was also downloaded. It has head-to-head prices only and was not
  used.

**Matching and leakage.** Games were matched on date (±1 day) and both teams, using an explicit alias table in
`closing.py`. Home and away are flipped where the source lists the teams the other way round.
- 10,656 source games from 2016 to 2026 have a closing handicap or total. 9,171 were matched: 86.1%.
- Excluding seasons games.csv does not have, the match rate is 98.4%. Those seasons are Pro D2 2015-16 and 2020-21
  onward (1,319 games, the known data gap) and women's WXV (20 games).
- Every unmatched competition-season is listed in `closing_line_summary.csv`. The other misses are:
  - SA "Super Rugby Unlocked" 2020 (18 games).
  - League One 2022 (COVID gap).
  - Barbarians and A-team friendlies.
  - A handful of games that ESPN does not list.
- The source's score equals our 80-minute score in 99.8% of matched games.
- Only walk-forward predictions are used, from `fold_predictions.npz`. Team state comes from earlier games, and the
  ridge stage is refitted each 1 January. The outcome distributions are fitted on earlier years only.
- No fold prediction was missing, so no walk-forward re-run was needed.

Matched games with a handicap or total, by competition:

| Competition | Games |
|---|---|
| Top 14 | 1,735 |
| URC | 1,397 |
| Premiership | 1,274 |
| Super Rugby | 1,023 |
| Pro D2 | 801 |
| NPC | 623 |
| Champions Cup | 622 |
| Challenge Cup | 530 |
| Japan League One | 451 |
| Tests | 393 |
| Six Nations | 155 |
| Rugby Championship | 94 |
| Rugby World Cup | 73 |

**Hit rate of the model's side at the consensus closing line** (pushes excluded; Wilson 95%; break-even 52.38%):

| Family | Edge ≥ 0 | ≥ 0.03 | ≥ 0.05 | ≥ 0.08 |
|---|---|---|---|---|
| Handicap (8,674 games) | 50.6% [49.5, 51.6] | 51.2% [50.0, 52.4] n=6,870 | 51.1% [49.8, 52.4] n=5,762 | 52.1% [50.6, 53.6] n=4,292 |
| Total (8,509 games) | 51.6% [50.5, 52.6] | 51.2% [49.9, 52.4] n=6,636 | 51.3% [50.0, 52.6] n=5,469 | 51.3% [49.7, 52.9] n=3,894 |
| Both | 51.1% [50.3, 51.8] | 51.2% [50.3, 52.0] | 51.2% [50.3, 52.1] | 51.7% [50.6, 52.8] |

- No row has its lower bound above 52.38%.
- 2021-2026 is the cleanest period, since nothing in it was used to choose the model. There the handicap at edge
  ≥ 0.08 is 52.5% [50.5, 54.5].
- By competition:
  - Japan League One and Tests come out near 55-57%, on 380-390 games each.
  - Premiership, Top 14 and Super Rugby handicaps come out near 48%.
  - With 13 competitions tested, a spread like this is expected by chance.

**Return, flat stake, at the closing price** (game bootstrap 95%):

| Family | Average closing price | Best closing price |
|---|---|---|
| Handicap | -5.7% [-7.7, -3.8] | -3.3% [-5.3, -1.2] |
| Total | -4.0% [-5.9, -2.0] | -2.1% [-4.1, -0.0] |
| Both | -4.9% [-6.3, -3.4] | -2.7% [-4.1, -1.2] |

At edge ≥ 0.08 the return is still negative: -3.0% [-5.8, -0.3] on handicaps.

The Super Rugby cross-check source shows the same picture:
- Handicap 53.1% [48.3, 57.9], return +2.2% [-6.9, +11.5].
- Totals 50.8% [46.1, 55.6], return -2.0%.
- That is 417 games, so it is inconclusive either way.

**Brier, and the closing line as a forecast (the honest yardstick):**
- Brier of P(home covers) at the closing line: model 0.263 (handicap) and 0.260 (total). A coin flip scores 0.250 and
  the market's own no-vig probability 0.2495. The market is well calibrated (`market_calibration_*` rows).
- The model is overconfident against the closing line. When it says 74% home cover, the home side covers 46% of the
  time.
- Margin MAE on the same 8,674 games: closing handicap 11.17, model 11.86. The model is worse by 0.69 points
  [0.59, 0.80].
- Total MAE on 8,509 games: closing line 11.27, model 11.70. The model is worse by 0.43 [0.34, 0.52].
- The line is the better forecast in every competition except Japan League One, where the model is better by 0.25
  (margin) and 0.17 (total).
- Head-to-head Brier: market 0.168, model 0.179 (10,238 games).

**Verdict.** On 9,171 out-of-time games the model's side wins 51% of the time at the closing line, below 52.38%. Its
return at closing prices is about -5% at the average book price and -3% at the best one. Both intervals are below
zero. The closing line beats the model as a forecast by about 0.7 points of margin MAE and 0.4 points of total MAE.
The market knows more than this model; it does not beat closing lines. This is strictly harder than betting
earlier lines, which this test does not cover.

The bootstrap behind these intervals used 9,980,086,000 resample draws. `results/simulation.json` was left unchanged,
as this task asked; the draw count is in `closing_line_summary.csv` (section `simulation`).
