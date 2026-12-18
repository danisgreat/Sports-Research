# Tennis: beat-the-book round (18 December 2026)

> Historical results predate the [quarterfinal and known-date repairs](../SCHEDULE_AUDIT.md). These metrics do not validate the repaired code.

## Verdict first

- **It is not shown that the tennis model beats the sportsbook.** No rule could be tested against prices we could
  really have taken. tennis-data.co.uk, the only free archive with opening/closing tennis odds, answers this machine
  with a Cloudflare block (HTTP 403, "Sorry, you have been blocked"). Under this round's rules it was not got round,
  and copies of it were not used. No archive of games-handicap or total-games lines exists. As a result:
  - closing-line value (CLV) could not be measured;
  - the return at opening or closing prices could not be measured;
  - the market's Brier score on these markets could not be measured.
- **What was found is a real model improvement, confirmed once on untouched years.** The new information is about
  each player's own matches before the game: schedule, fatigue, lay-offs, recent retirements, and form the ratings
  have not absorbed yet. Results on the 2023-01-01 to 2026-12-15 test years (175,509 matches), using thresholds near
  the line (frozen rule, fitted on 2016-2022 only):
  - Games-handicap log loss improves from 0.5790 to 0.5713 (−0.0077, game-bootstrap 95% interval −0.0082 to
    −0.0072). The improvement holds in every tier and every test year, and is largest in ITF.
  - Total-games log loss improves by only −0.0003 (interval −0.0004 to −0.0002). Slams get slightly worse, though
    that is not significant.
- **Final exam on the owner's logged lines** (48 decided games, July to December 2026; nothing was tuned on them).
  Taking the v2 model's side of every logged handicap/total row:
  - 107 of 166 bets won, a hit rate of **64.5%** (Wilson 56.9-71.3%). The old model hit 59.6%.
  - At an *assumed* price of 1.91 the return is **+23%**, with a game-bootstrap interval of **+4.0% to +41.2%**.
    At 1.87 it is +20.5% (+2.0% to +38.5%).
  - This meets the letter of the "interval above 0" rule, but only at an assumed price and on 48 games.
  - The gain over the old model comes from 12 near-coin-flip rows in 7 games. v2 flipped those picks and won 10 of
    the 12.
  - Treat this as encouraging, not as proof.
- **The match-winner market is the one place a real market comparison exists, and it is sobering.** This comes
  from the separate closing-line agent's test of the base model, not this agent's work (see the note on its
  source below). On 49,542 ATP/WTA tour matches from 2016 to 2026, the Pinnacle/average closing match odds beat the
  model:
  - Brier 0.2014 vs 0.2091. Log loss 0.586 vs 0.604.
  - In a joint fit the market's weight is about 1.07 and the model's about 0.
  - Betting the model's "value" side at the closing price loses about 4-6% a year.

  The v2 gain at tour level (−0.0042 log loss on handicap thresholds) is much smaller than that gap.

## What was tried, and why

The boosted model (`../REPORT.md`, `full_ixcal`) learns only from results "known" by the playing day. A row dated
only by its tournament start becomes known 21 days later. In reality a player's own earlier matches (earlier rounds
of this event, earlier weeks) are always over before his next match. So these facts were knowable before the match,
but were not in the ratings:

| feature (per player; margin uses A−B, totals use A+B) | how its pre-game timing is known |
|---|---|
| games, tiebreaks and deciding set of the previous match, if within 3 days | the player's own previous match; the order of matches is certain (earlier round, or earlier week) |
| games played and matches in the last 7 days; matches in the last 14 days | same |
| log days since the previous match; lay-off > 45 days | same |
| retired, walked over or defaulted in the last 60 days | same |
| wins and game share minus pre-match expectation, in own matches whose result the ratings have not absorbed yet | same; the expectation is the Elo/game-Elo of that earlier match's own pre-match state |
| surface-specific serve- and return-point residual minus the player's all-surface residual | online, with the same 21-day rule as the ratings |

The rows were checked for duplicates. A same-pairing row within 3 days is never used, because it might be a second
copy of the same match. This guard was added after the first development run and changed the results only in the
5th decimal.

**Correction model.** A logistic correction on top of the base probability:

- Each (match, threshold) is one row, with logit(p_base) as offset, a slope by level group, and the features.
- Margin thresholds are −6.5 to +6.5 games; total thresholds are the base model's grid.
- Only thresholds whose base p is between 0.1 and 0.9 are used. That is where books hang lines.

**Protocol.**

- **Development.** Walk-forward on 2018-2022. Each year is predicted by a correction fitted on the base model's
  held-out predictions from 2016 up to the year before.
- **What was tried.** 6 variants × 2 markets = 12 configurations. That is 10 candidates plus the base, under one
  selection rule fixed in the code before the run: the lowest pooled log loss, and better than base in at least 4
  of the 5 years.
- **Fixed before any run.** Feature definitions, scales and clips. No other thresholds or bet rules were tried.
- **Test.** The test years were run once, with the rule frozen in `results/edge_frozen.json`.

### Development (walk-forward 2018-2022, `results/edge_dev_summary.csv`)

| market | variant | log loss (base 0.5786 / 0.6193) | Δ | years better |
|---|---|---|---|---|
| handicap | calibration only | 0.57861 | −0.00002 | 3/5 |
| handicap | + schedule/fatigue | 0.57333 | −0.00530 | 5/5 |
| handicap | + unabsorbed form | 0.57055 | −0.00808 | 5/5 |
| handicap | + surface serve/return | 0.57848 | −0.00015 | 3/5 |
| handicap | **all (chosen)** | **0.56897** | **−0.00966** | 5/5 |
| total | calibration only | 0.61929 | −0.00001 | 2/5 |
| total | + schedule/fatigue | 0.61894 | −0.00035 | 5/5 |
| total | + unabsorbed form | 0.61919 | −0.00011 | 4/5 |
| total | + surface serve/return | 0.61926 | −0.00003 | 2/5 |
| total | **all (chosen)** | **0.61884** | **−0.00046** | 5/5 |

### What the frozen correction says (2016-2022 fit)

**Handicap (A−B):**

- A lay-off of more than 45 days costs about −0.29 logit.
- A retirement, walkover or default in the last 60 days costs −0.09.
- More recent matches help: +0.09 per 2 matches in 7 days, and +0.09 per 3 in 14 days. This is mostly unabsorbed
  winning: qualifiers and players on a run.
- More games in the last 7 days (−0.05 per 30) and a deciding set in the previous match (−0.05) hurt. This is
  fatigue, or narrow escapes.
- Unabsorbed game-share form adds +0.13 per 0.2.
- Surface-specific return strength adds +0.15 per 0.2 logit.
- Base probabilities are slightly under-confident near the line: the slopes are 1.04 for ITF up to 1.10 for Slams.

**Totals:**

- More games in the last 7 days means longer matches.
- More matches for the same games means shorter ones.
- Serve-dominant surface specialists mean more games.

### Test years, touched once (2023-01-01 to 2026-12-15, `results/edge_test.csv`)

| market | slice | matches | log loss base → v2 | Δ (95% game bootstrap) | Brier base → v2 |
|---|---|---|---|---|---|
| handicap | all | 175,509 | 0.57899 → 0.57130 | −0.0077 (−0.0082, −0.0072) | 0.19714 → 0.19401 |
| handicap | ITF/UTR | 96,710 | 0.57735 → 0.56736 | −0.0100 (−0.0107, −0.0092) | |
| handicap | Challenger / WTA 125 | 46,115 | 0.58252 → 0.57723 | −0.0053 (−0.0063, −0.0043) | |
| handicap | Tour | 28,779 | 0.57988 → 0.57566 | −0.0042 (−0.0051, −0.0032) | |
| handicap | Slam main | 3,905 | 0.56927 → 0.56174 | −0.0075 (−0.0098, −0.0051) | |
| handicap | one line per match (base p nearest 0.5) | 175,509 | 0.68794 → 0.68030 | −0.0076 (−0.0084, −0.0069) | 0.24749 → 0.24368 |
| total | all | 175,696 | 0.61741 → 0.61712 | −0.0003 (−0.0004, −0.0002) | 0.21414 → 0.21403 |
| total | Slam main | 3,910 | 0.62778 → 0.62900 | +0.0012 (−0.0002, +0.0026) | |

Every test year improves on handicap log loss: −0.0082 in 2023, −0.0082 in 2024, −0.0077 in 2025 and −0.0061 in
2026. Calibration deciles of the corrected p are within about 0.006 of observed (`results/edge_test_calibration_*.csv`).

**Lower tiers.** The improvement is largest in ITF and smallest at tour level. ITF players play almost every week,
so the 21-day lag hides the most information there. Whether ITF/Challenger lines are softer could not be tested,
because there are no prices for them.

### Book-line exam (owner's logged lines, `results/edge_booklines.csv`, `results/edge_booklines_return.csv`)

How the features were built:

- For each card they come from query rows at the card's evaluation day (the same day the base model used). Only
  matches on earlier days enter, never the card's own match.
- WINNER rows are not corrected.
- For 6 ITF cards the ITF results stop in May/June 2026, so their schedule features are stale.

| logged sides, handicap+total | bets | games | hit | Wilson 95% | return at assumed 1.91 (game bootstrap) | Brier (the line itself = 0.25) |
|---|---|---|---|---|---|---|
| boosted model | 166 | 48 | 59.6% | 52.0-66.8% | +13.9% (−6.8%, +33.3%) | 0.2371 |
| **v2** | 166 | 48 | **64.5%** | 56.9-71.3% | **+23.1% (+4.0%, +41.2%)** | 0.2332 |
| v2, handicap only | 78 | 41 | 61.5% | 50.4-71.6% | | 0.2268 |
| v2, totals only | 88 | 47 | 67.0% | 56.7-76.0% | | 0.2389 |

With the earlier report's definition (logged sides the model backs, p > 0.5, winner rows included), v2 hits 61 of 93
(65.6%) against 56 of 91 (61.5%) for the base model.

Caveats on this exam:

- The prices are assumed, because the cards do not record them.
- The rows within a game are correlated.
- 50 of the 216 rows are US Open men's matches.

## Prices and CLV: what could not be done, and why

- **tennis-data.co.uk** returned Cloudflare 403 to a single normal request for the index, a workbook and
  `notes.txt`.
  - Rule followed: no retry, no workaround, and no copy of its files. This round's spec forbids copies of a site that
    blocks us.
  - Its files carry only closing match-winner odds anyway: no openers, and no games lines.
  - So CLV (how often the line moved toward the model between open and close) cannot be computed for tennis from any
    permitted free source.
- **The separate closing-line agent** (`../closing.py`, `../results/closing_line_*.csv`) did use two third-party
  GitHub copies of the tennis-data workbooks, labelled as a workaround. This agent did not use those files.
  - Its summary numbers are quoted above only as context.
  - **The coordinator should decide whether that source is acceptable under the 18 Dec rule against copies of
    blocking sites.**
- **Proposal, not built (owner rule: prices are never model inputs).** A market-residual model for the match-winner
  market:
  - Fit P(win) = σ(a·logit(q_close) + b·(model − market) + c·schedule features) on 2016-2022 closing odds.
  - Then test whether the schedule features predict the residual after the close on 2023-2026.
  - If c ≠ 0 out of sample, the closing line misprices fatigue/form and the timing edge is real. If c = 0, the
    market already prices it.
  - It needs a permitted closing-odds source and the owner's approval to use prices as an input.

## v2 for predictions

v2 beats the boosted model on every development year and does not do worse on the test years (better on both
markets overall). So `predict_v2.py` is added here, next to the edge files. `../predict.py` is not overwritten; the
coordinator decides the switch.

**What it does:**

- Same signature and output as `../predict.py`.
- It applies the frozen correction to HANDICAP and TOTAL rows and leaves WINNER rows unchanged.
- It reads committed files only:
  - `recent_matches.csv.gz` (0.3 MB): per-player entries of matches played from 1 Aug 2026 to the data end, with a
    source column;
  - `surface_dev.csv.gz` (0.96 MB): the surface serve/return state at each rating snapshot;
  - `params_v2.json`.

**When the gain applies.** Only when the results data reaches the day before the match. The data ends on
14-17 Dec 2026, and on 6 May 2026 for women's ITF. When a request is more than 3 days past the data end for that
tour and level, the schedule/form features fall back to 2016-2022 averages for both players. The correction then
reduces to recalibration plus the surface term, and the basis says so. To use v2 live, refresh the results first.

**Checks:**

- 4 pytest tests pass (`tests/test_predict_v2.py`):
  - the owner example;
  - integer-line pushes;
  - an as-of leakage check;
  - the stale-data fallback.
- A cross-check against the edge features on 300 random Oct-Dec 2026 rows agrees on 296. The 4 differences are
  same-day earlier rounds, which v2 conservatively leaves out.

**Licence note for the coordinator.** `recent_matches.csv.gz` holds per-match rows partly from TennisMyLife
(research use; the owner accepted committing TML tables on 12 Dec per project notes), Sackmann (CC BY-NC-SA), ESPN
and Wikipedia. Please confirm before committing it.

## Draws

`results/edge_simulation.json`: 1.79 × 10⁹ bootstrap resample draws in total.

| use | draws |
|---|---|
| game-level bootstraps of the test-year log-loss differences | 1.76 × 10⁹ |
| book-line hit-rate bootstraps | 3.0 × 10⁷ |
| book-line return bootstraps | 7.7 × 10⁶ |

These are resampled match indices. There are no new match simulations; the base model's 145.5 M simulations are in
`../results/simulation.json`.

## Files

**Code:**

- `edge.py`, re-runnable: `build`, `dev`, `freeze`, `test`, `booklines`, `export`.
- `predict_v2.py`.
- `tests/test_predict_v2.py`.

**Committed parameters:**

- `params_v2.json`
- `recent_matches.csv.gz`
- `surface_dev.csv.gz`

**Results (aggregates only), in `results/`:**

- `edge_dev_by_year.csv`, `edge_dev_summary.csv` and `edge_dev_betas_2022fit.csv`
- `edge_frozen.json`
- `edge_test.csv` and `edge_test_calibration_{m,t}.csv`
- `edge_booklines.csv` and `edge_booklines_return.csv`
- `edge_feature_summary.csv`
- `edge_simulation.json`

**Private** (`~/sports_private_data/model_boost_2026_12_17/tennis/edge/`):

- `features_edge.parquet`, `frame.parquet`
- `booklines_query_features.parquet`, `booklines_v2_rows.csv`
- logs

## Limits

- **Selection risk.** The base model's own design choices (Elo tuning, format rules) were made in the earlier
  round with 2016-2026 held-out scores in view. Only this layer's choices are confined to 2016-2022.
- **Estimated days.** Playing days of tournament-dated rows are estimated from round offsets. The order of a
  player's own matches is reliable; exact rest days are approximate.
- **Not modelled.** Travel distance and time zones (sources give no venue country), minutes played (not in the
  table), and live injury news.
