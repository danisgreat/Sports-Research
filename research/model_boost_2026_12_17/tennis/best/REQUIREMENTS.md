# Tennis best model: information requirements (18 December 2026)

## What to put in a request for this sport

1. **Surface** (`Surface: clay`). This is essential when the event name is generic ("ITF M25 ...", "ATP Challenger ..."). Leaving it out costs about 0.0027 of log loss on handicaps and 0.0023 on totals.
2. **Round** (`Round: Q2`, `Round: R16`, `Round: QF`). Qualifying and main draw are different levels. At men's Grand Slams the round decides best of 3 or 5, so without it the totals are useless (+1.44 log loss on men's Slam qualifying).
3. **Best of** (`Best of: 3`). Give it for Davis Cup, United Cup, Laver Cup, Next Gen Finals, exhibitions and any unusual format.
4. **Price** for each side (`Price: Tubello +3.5 @ 1.91; Teichmann -3.5 @ 1.91`). It never changes p. It gives market_p and the expected value at that price.
5. **Rest** (`Rest: Tubello 1; Teichmann 9`, days since each player's last match). It is used only when our results data are more than 3 days old. That is always the case for women's ITF until the results are refreshed. Refreshing the results is worth far more: 0.0077 against 0.0016.

## What the best model combines

`predict_best.py` combines four pieces:

- The boosted base model (`../predict.py`, `full_ixcal`), **refitted with the round-label fix**.
  - `data.py` had treated every round starting with "Q" as qualifying, so 26,583 quarter-finals were labelled qualifying (Slam QF → GQ, tour QF → TQ, Challenger QF → CHQ, WTA 125 QF → W125Q).
  - Only the 771 Slam quarter-finals changed level group.
  - The live fit is in `params_best.json`. The largest change in theta is 0.0066.
- The frozen v2 schedule/fatigue/form/surface layer (`../edge`) for games handicap and total rows.
- The request's information lines.
- Market prices, used only for `market_p` and EV.

The match-winner market blend (`../market`, blend_v2) **is not used for p**:

- Against the market it was −0.00019 log loss (−0.00053, +0.00014), which is not significant.
- Its only price data are third-party copies of tennis-data.co.uk, a site that blocks this machine.
- It can be switched on with `CONFIG["use_market_winner_blend"]` if the coordinator accepts that source.

**Which inputs change p, and why:** Surface, Round, Best of and Rest change p, because each one improves out-of-time accuracy (table below). Price, Close and Opening never change p. Every other line is recorded but not used.

**Bet field:** No tennis rule has passed a frozen test at real prices on untouched years (`passed_bet_rules: []`), so `bet` is never "BET". Two rules came close and are shown as WATCH:

- **`v2-side-at-line`.** This fires on the v2 side of a handicap or total line (p > 0.5 given no push).
  - Owner book-line exam: +23.1% at an *assumed* price of 1.91, interval +4.0% to +41.2%, 48 games.
  - It is not a pass, because the prices were assumed and the sample is small.
- **`value:blend_v2:0.02`.** This is for the match winner.
  - Result: +3.7%, interval −5.3% to +12.7%.
  - It only fires with the CONFIG switch on.

Both WATCH flags are suppressed when quality is MINIMAL.

## Validation (validate_best.py; results/best_*.csv)

**Setup:**

- Everything is out of time. Each test year uses parameters fitted on data known by 1 January of that year.
- Log loss is computed on every P(margin > k) and P(total > k) threshold whose base p is between 0.1 and 0.9. That is where books hang lines.
- Intervals are match-level bootstraps.
- The edge-layer rows use the untouched test years of the edge round: 2023-01-01 to 2026-12-15, 175,509 matches.
- **Consistency check.** `predict_best`'s own per-request code reproduces the validated pipeline. The base model agrees within 0.0006 (exact chain against the interpolated grid). The v2 layer agrees to 2e-16. 400 random test matches were checked.

**Components (test years 2023-2026):**

| model | handicap log loss | Δ vs base (95%) | total log loss | Δ vs base (95%) |
|---|---|---|---|---|
| base (committed full_ixcal) | 0.57899 | | 0.61741 | |
| base_qf (round-label fix) | 0.57898 | −0.00001 (−0.00002, 0.00000) | 0.61740 | −0.00001 (−0.00003, +0.00001) |
| v2 (base + frozen edge) | 0.57130 | −0.00769 (−0.00822, −0.00716) | 0.61712 | −0.00028 (−0.00040, −0.00017) |
| **best (base_qf + frozen edge)** | **0.57129** | **−0.00770 (−0.00823, −0.00717)** | **0.61711** | **−0.00030 (−0.00042, −0.00019)** |
| best vs v2 | | −0.00001 (−0.00002, 0.00000) | | −0.00002 (−0.00004, 0.00000) |

The best model is at least as good as each of its components in every comparison.

By tier (best vs base, handicap):

| tier | Δ log loss |
|---|---|
| ITF | −0.0100 |
| Challenger/125 | −0.0053 |
| Tour | −0.0042 |
| Slam main | −0.0075 |

By year (handicap): −0.0083 in 2023, −0.0082 in 2024, −0.0077 in 2025, −0.0062 in 2026.

**Totals on Slam main draws.** These come out at +0.0011 (−0.0004, +0.0026). That is slightly worse but not significant, the same as the edge round found. The layer was kept frozen rather than switched off on test-year evidence.

**Round-label fix, 2016-2026 walk-forward (431,793 matches):**

| slice | handicap Δ | total Δ |
|---|---|---|
| all rows | 0.00000 | 0.00000 |
| Slam quarter-finals (356 matches) | −0.0044 (−0.0107, +0.0015) | +0.0009 (−0.0085, +0.0098) |
| all 13,639 relabelled QFs | −0.00012 (−0.00028, +0.00005) | +0.00003 (−0.00025, +0.00032) |

The fix is correct, but its effect is too small to measure. The 2019 fold refit stopped at 300 iterations, with a likelihood slightly better than the committed fit.

## Information keys: measured value (Δ log loss when the key is missing; positive = worse)

| key | level | handicap Δ (95%) | total Δ (95%) | where measured |
|---|---|---|---|---|
| Surface | REQUIRED if the competition text does not resolve it, else RECOMMENDED | +0.00265 (0.00238, 0.00292) | +0.00229 (0.00204, 0.00253) | all test rows 2023-26 |
| Round | REQUIRED at men's Slams (unless Best of is given), else RECOMMENDED | +0.00189 (0.00163, 0.00217) | +0.112 (0.106, 0.117) | the 63k qualifying matches 2016-26 |
| Round, men's Slam qualifying | | +0.0243 | +1.44 (1.39, 1.50) | 4,795 matches |
| Round, all rows | | +0.00025 (0.00018, 0.00033) | +0.0150 (0.0139, 0.0163) | all test rows 2023-26 |
| Best of | REQUIRED for team/odd formats, else RECOMMENDED | +0.028 (0.018, 0.037) | +2.06 (1.82, 2.29) | the 651 matches whose tour/level default is wrong: 488 Davis Cup before 2019, 159 Wimbledon men's qualifying |
| Rest (results stale) | RECOMMENDED when results are stale, else unused | −0.00159 (−0.00178, −0.00140) gained | −0.00011 (−0.00018, −0.00003) gained | all test rows, schedule data neutralised |
| fresh results data (not a line) | REQUIRED for the v2 gain | +0.00768 (0.00717, 0.00820) | +0.00021 (0.00009, 0.00034) | all test rows 2023-26 |
| none of Surface/Round/fresh data | gives quality MINIMAL | +0.0110 (0.0104, 0.0116) | +0.0155 (0.0145, 0.0167) | all test rows 2023-26 |
| Price / Close / Opening | RECOMMENDED / OPTIONAL / OPTIONAL | never changes p | never changes p | see below |

**How the "no surface" scenario was run.** Stage-1 ratings are read exactly as a request without a surface sees them: the overall Elo, with no surface blend, and the tour-average serve context. The stage-2 surface is set to unknown, and the v2 surface term is off. `shadow()` re-ran the online ratings and reproduced the stored features exactly (difference 0.0) before reading the no-surface version.

**Prices:**

- **Games handicap and total lines.** No historical games-handicap or total-games price archive exists, so a price cannot be shown to improve p.
- **Match winner.** The closing price beats this model on 49,542 tour matches from 2016 to 2026: Brier 0.2014 against 0.2091. A blend is not significantly better than the price alone.
  - For winner rows with odds, read `market_p` as the better estimate. The gap p − market_p is not an edge.
- **Source caveat.** These numbers come from third-party copies of tennis-data.co.uk. The coordinator has to rule on that source.

## Every key

| key | format (REQUEST_INFO.md) | level | when available | if missing | best free source |
|---|---|---|---|---|---|
| Surface | `Surface: hard indoor` (hard, clay, grass, carpet) | REQUIRED if unresolved, else RECOMMENDED | weeks before | name lookup (`../surfaces.csv`); else tour-average serve level, quality MINIMAL | tournament page on the ATP/WTA/ITF calendar, Wikipedia event page |
| Round | `Round: R16` (Q1-Q3, R128-R16, QF, SF, F, RR) | REQUIRED at men's Slams, else RECOMMENDED | when the draw or order of play is out | main draw assumed unless the competition says "qualifying"; men's Slam: best of 5 assumed, MINIMAL | draw PDFs on the tour/ITF sites, Wikipedia draws |
| Best of | `Best of: 3` | REQUIRED for team/odd formats, else RECOMMENDED | before the event | 5 for men's Slam main draws, else 3; MINIMAL for team/odd formats | tournament regulations |
| Rest | `Rest: Tubello 1; Teichmann 3` (days since the previous match) | RECOMMENDED when results are stale | the day before | rest/lay-off at 2016-2022 means | players' recent results (tour/ITF player pages, Tennis Abstract) |
| Price | `Price: Tubello +3.5 @ 1.91; Over 20.5 @ 1.87; Tubello @ 2.40` | RECOMMENDED (market_p and EV only) | at bet time | market_p = 0.5 at the line, `market_p_assumed=True`, no EV | the bookmaker |
| Close | `Close: Over 21.5 @ 1.87` | OPTIONAL (market_p if there is no Price; record for CLV) | at the start of play | nothing | the bookmaker; no free games-line archive |
| Opening | `Opening: Over 20.5 @ 1.95 (posted ... AEDT)` | OPTIONAL (market_p if there is no Price or Close) | when posted | nothing | the bookmaker; no free tennis opener archive |
| Bet time, Book | `Bet time: ... AEDT`, `Book: Pinnacle` | OPTIONAL, recorded only | | nothing | |
| Out / Injuries | `Out: Teichmann: retired last match` | OPTIONAL, not used | | nothing. Recent retirements already enter from the results (v2 "retired in the last 60 days" term) | no free historical source |
| Venue, Weather, Umpire, Notes | as in REQUEST_INFO.md | OPTIONAL, not used | | nothing | |

## Helpful information with no free historical source (start recording it)

- **Games-handicap and total-games prices.** Put `Price`, `Opening` (with its posted time) and `Close` lines in every request, and keep them privately with the result. After about a season this would allow the first real price test of the games markets.
- **Withdrawals, medical time-outs and retirements in the days before.** Add `Out:` lines.
- **Indoor/outdoor, altitude and heat/wind.** Add `Venue:` (indoor/outdoor) and `Weather:` lines. Hourly weather could later be joined from a free reanalysis service.
- **Match duration of each player's recent matches.** Sackmann has minutes for tour matches only, and they are not in the joined table yet.

## Running it

- Prediction: `python research/model_boost_2026_12_17/tennis/best/predict_best.py < request.txt`, or call `predict(game, contracts, as_of=None)`.
- Tests: `python -m pytest research/model_boost_2026_12_17/tennis/best/tests` (7 tests).
- Validation: the run order is at the top of `validate_best.py`. Private outputs go to `~/sports_private_data/model_boost_2026_12_17/tennis/best/`.
