# Basketball beat-the-book round · 18 December 2026

**Research only.** Bookmaker lines and prices were used only to evaluate. They never entered a model input, prior, feature, fit target or calibration map (owner rule).

## Verdict

**No rule beats the book on the untouched test years.**

The best-supported finding is narrow: the model sides with NBA **opening totals** and the market then moves its way.

- **The frozen rule.** Bet the model's side of the opening NBA total when its probability is at least 0.55. In 2023–2026 that rule won 1,033 of 1,900 decided bets: 54.4%, Wilson 95% 52.1% to 56.6%.
- **Return.** It returned **+2.9% a bet at the actual opening prices**, with a game-bootstrap 95% interval of **−1.3% to +7.1%**. The interval includes 0, so by this round's rule it does **not** beat the book.
- **Closing-line value.** The closing total moved toward the model's side for 62% of these bets and away for 28%, by +1.46 points on average.

**Against the closing line nothing works**, with or without the official injury reports:
- every NBA closing-line rule returned −3% to −6%
- the market's closing moneyline has a Brier score of 0.202 against the model's 0.215

**The official NBA injury reports** were parsed from 2,231 PDFs (2021–2026). They make the model clearly better, but they do not close the gap to the market:
- test margin error 11.05 → 10.93, against 10.62 for the closing spread
- the report-based model loses at the closing line

**NBL and WNBA** (ESPN open and close lines, with the rule fixed in advance; nothing beats the book):
- **NBL opening totals** (2023-2025, 153 bets, untouched by the 37-of-47 hint) won 59.5% and returned +9.2%, interval −5.1% to +23.4%. The model's NBL total error (15.18) is at or below the closing line's (15.32). This is the strongest lead for a softer market, but it is not a finding.
- **The WNBA** behaves like the NBA. The market is clearly better, and betting the model against the closing WNBA total lost 10.0% (interval −18.5% to −1.5%).

## What was built (all files in this folder)

| File | What it does |
| --- | --- |
| `fetch.py` | Downloads player boxes, ESPN per-book open/close odds and NBA injury-report PDFs. It sends at most 1 request per second per host, and a receipt is kept for each file. |
| `injury.py` | Parses the official injury-report PDFs. It handles both the rotated 2021-22 layout and the 15-minute file names used from 22 December 2025. |
| `players.py` | Builds lagged player values and availability deltas for each team-game. |
| `lines.py` | Reads opening and closing lines from the SBR archive and from ESPN core odds (consensus across books). |
| `edge.py` | Assembles the model variants, runs the development grid, freezes the rule, then runs the test once. NBL and WNBA are handled by `cmd_minor`. |

Results (aggregates only) are in `results/edge_*.csv` and `results/edge_*.json`. Raw PDFs, odds and per-game tables are private, under `~/sports_private_data/model_boost_2026_12_17/basketball/edge/`.

### Information the score history does not contain, and when it was known

1. **Official NBA injury reports.** These are fetched from `ak-static.cms.nba.com/referee/injury/`: 2,231 PDFs, 19 Oct 2021 to 15 Dec 2026, from 2,236 report slots (99.8%).
   - Two snapshots were taken for each game day:
     - **eve**: the 8:30 PM ET report on the day before. Teams must file by 5 PM local the day before, so this is roughly when openers appear.
     - **day**: the 5:30 PM ET report on game day.
   - Each PDF prints its own issue time, and that is the receipt.
   - Day rows whose game tipped before the report was issued were dropped (5,374 rows).
   - There are 124,180 player-status rows. Names were matched to ESPN athlete IDs in 95% of rows: 51,910 of 54,666 in eve reports and 61,059 of 64,140 in day reports. The rest are mostly G-League two-way players who never appear in a box score.
   - Status weights: Out or Doubtful = 0, Questionable = 0.5, Probable or Available = 1.
   - A roster player not listed counts as available if he played the team's last game, or was listed on a report in the previous 10 days (back from injury). Otherwise he counts as unavailable (coach's decision, waived or gone).
   - If a team is missing from a snapshot, the lagged rule below is used instead.
2. **Player values, all lagged.** These come from sportsdataverse ESPN player boxes, 2008–2026 (659,299 player-games). For each player:
   - expected minutes: an EWMA with a half-life of 10 games
   - per-minute game score, plus-minus and points: EWMAs with a half-life of 25 games, shrunk with 300 prior minutes
   - all computed from games before the one being predicted

   A team-game's availability delta is the minutes-weighted value of the players expected to play, minus the EWMA (half-life 8 games) of what actually took the floor in its recent games. The recent games are what the team rating was learned from. Ridge coefficients are refit each 1 January on earlier years only, and they correct the walk-forward GBM forecast (`oot_ext`).
3. **Three availability sets.**
   - **lag**: available if he played the team's previous game. This is known before the opener.
   - **rep_eve / rep_day**: the injury reports. Before October 2021 the coefficients are learned from actual availability, but the forecast always uses only the report.
   - **oracle**: who actually played. This is known only afterwards and is kept as an upper bound.
4. **Rest, back-to-backs and travel.** Rest days, back-to-backs, games in the last 7 days and road-trip length were already in the GBM. Travel distance, time-zone shift and altitude were added as a candidate. They made development margin error worse (10.0004 against 9.9966), so they were **rejected**.

### Earlier prices

| Years | Source | Lines | Prices |
| --- | --- | --- | --- |
| Development, 2012–2022 | SBR archive NBA pages (`Open` and `Close` columns) | 14,394 games with lines | −110 assumed at both open and close |
| Test, 2023–2026 | ESPN core odds | Each book's own open and close. Per game: the median line across books (live feeds and the accuscore model feed excluded), and the median price of the books quoting it | Actual |

- ESPN carries openers only from the 2023-24 season, so 4,375 of 5,118 test games have an opening total.
- Data-quality rule, set on development years: an opener 10 or more points from the close on the total, or 8 or more on the spread, counts as a recording error. SBR holds a 1,763-point "move".

## Development years (to 31 Dec 2022): every choice was made here

Point errors on held-out games (`results/edge_dev_point_metrics.csv`):

| Variant | Margin MAE 2012–22 (14,404 games) | Total MAE 2012–22 | Margin MAE since reports (1,870) | Total MAE since reports |
| --- | --- | --- | --- | --- |
| base (current boost model) | 9.997 | 14.331 | 10.901 | 14.554 |
| lag (previous box) | 9.966 | 14.306 | 10.897 | 14.495 |
| rep_eve (8:30 PM report, day before) | 9.971¹ | 14.317¹ | 10.887 | 14.541 |
| rep_day (5:30 PM report) | 9.966¹ | 14.315¹ | 10.844 | 14.523 |
| oracle (who played; not knowable) | 9.930 | 14.276 | 10.833 | 14.482 |
| SBR opening line (same games, 2012–22) | 9.770 (spread) | 14.31 | | |
| SBR closing line | 9.688 (spread) | 13.95 | | |

¹ Before October 2021 these use the lagged rule.

Even perfect knowledge of who played (oracle) improves margin error by only 0.07 points, and it stays far behind the closing spread's 9.69. Closing lines already price availability.

**Betting grid on development prices** (`results/edge_dev_rules.csv`): 4 variants × open/close × handicap/total × 5 thresholds = 70 rules in the final grid. About 150 price-based rule evaluations were made in development in total, counting an earlier exploratory grid of 80 (with a travel variant) and the feature-set choices. That is the multiple-comparison count.

- **Handicaps lose everywhere.** Against the open, 49–52% (lag, threshold 0.05: 51.5%, −1.6%). Against the close, −3% to −6%.
- **Every variant loses at the close**, including the injury-report variants on 2021-22.
- **Totals against the opening line are the only family where the model gains.** The closing total moves toward the model's side 55–69% of the time.
- **The selected rule.** The only rule whose return interval had a lower bound above 0 was **lag, opening total, threshold 0.05**:
  - 3,093 bets, 54.2% won (Wilson 52.5–56.0%)
  - return +3.5% (bootstrap +0.3% to +6.7%)
  - CLV favourable 65%, unfavourable 28%, mean +1.32 points
  - it won at least 51.6% in each development year from 2013 to 2022 ([by year](results/edge_dev_frozen_rule_by_year.csv))
- The rule was **frozen** at 2026-12-18T04:24:54Z in `results/edge_frozen_rule.json`, before any test-year price or result was read.

## Test years 2023-01-01 .. 2026-12-15, touched once

### The frozen rule (`results/edge_test_frozen.csv`)

| Rule | Bets | Won | Hit (Wilson 95%) | Return at opening prices (game-bootstrap 95%, 20,000 resamples) | CLV: toward / away / mean points |
| --- | ---: | ---: | --- | --- | --- |
| lag model, opening total, p ≥ 0.55 | 1,902 (1,900 decided) | 1,033 | 54.4% (52.1–56.6%) | **+2.9% (−1.3% to +7.1%)** | 62% / 28% / +1.46 |

The hit rate's lower bound of 52.1% sits just under the 52.38% break-even, and the return interval includes 0. **It does not beat the book.**

The same direction as in development, with closing-line value, makes this the round's best lead in basketball. It is not a demonstrated edge.

**Practical caveats:**
- Openers carry low limits.
- The test opener is the median of each book's own first line. That differs from the SBR opener the rule was chosen on.

### Market against model, test years (`results/edge_test_market.json`, `results/edge_test_point_metrics.csv`)

| Measure | Market | Model |
| --- | --- | --- |
| Margin MAE (5,120 games) | closing spread **10.62**, opening spread 10.88 | base 11.05, lag 10.99, rep_eve 10.96, rep_day 10.93, oracle 10.88 |
| Total MAE | closing **14.27**, opening 14.48 | base 14.76, lag 14.72, rep_eve 14.70, rep_day 14.71, oracle 14.68 |
| Brier, P(home wins) | de-vigged closing moneyline **0.2020** | lag 0.2149 |

### Descriptive test grid (`results/edge_test_rules_descriptive.csv`; never used to choose anything)

Every closing-line rule lost, for every variant including the injury reports:
- lag: −2.5% to −7.2%
- rep_day: −3.2% to −13.4%

The only test cells with intervals above 0 are opening totals at the 0.10 threshold:
- lag: +9.7% (+2.0% to +18.1%), 551 bets
- rep_eve: +9.5% (+1.6% to +17.7%), 547 bets

These were chosen after seeing the test results, out of 70 cells. **They are hypotheses for a future untouched period, not findings.**

## NBL Australia and WNBA (`results/edge_minor_leagues.csv`)

**Neither league beats the book.** No NBL or WNBA cell has a return interval above 0.

**How the test was set up.**
- **Rule fixed in advance.** The NBA's frozen threshold (p − 0.5 ≥ 0.05) was applied to the current boost model (`base`), for both families, at both opening and closing prices. That makes 8 test cells and no new choices. No player data was built for the NBL. WNBA player boxes exist, but WNBA availability features were not built this round.
- **Lines: ESPN core odds, each book's own open and close, at actual prices.** The NBL carries a single book, ESPN BET.
  - **NBL:** 300 games from 29 Sep 2023 to 5 Dec 2025, all of them inside the test years. ESPN has no NBL lines for 2022 or for 2026, so the NBL has no development years.
  - **WNBA:** 1,184 test games from 2023 to 2026. Openers exist only from 2024.
  - **WNBA development:** 450 games in 2021–22, closing lines only.
- **The NBL hint is not reused.** The "37 of 47 NBL picks" hint came from owner-logged games in September to December 2026. Every NBL game with an ESPN line was played before July 2026, so this NBL test is untouched by the hint.

| League, test years | Price | Family | Bets | Hit (Wilson 95%) | Return (game bootstrap 95%, 20,000) | CLV toward / away / mean |
| --- | --- | --- | ---: | --- | --- | --- |
| NBL | open | Total | 153 | 59.5% (51.6–66.9%) | **+9.2% (−5.1% to +23.4%)** | 70% / 13% / +2.09 pts |
| NBL | close | Total | 138 | 55.8% (47.5–63.8%) | +4.0% (−11.6% to +19.5%) | |
| NBL | open | Handicap | 83 | 51.8% (41.2–62.2%) | −6.8% (−26.1% to +12.8%) | 61% / 14% / +1.45 pts |
| NBL | close | Handicap | 86 | 53.5% (43.0–63.7%) | −1.3% (−20.9% to +18.0%) | |
| WNBA | open | Handicap | 637 | 53.7% (49.8–57.5%) | +2.7% (−4.9% to +10.3%) | 37% / 28% / +0.36 pts |
| WNBA | open | Total | 370 | 52.7% (47.6–57.7%) | −0.8% (−10.2% to +8.9%) | 54% / 23% / +1.17 pts |
| WNBA | close | Handicap | 850 | 51.8% (48.4–55.1%) | −0.7% (−7.3% to +5.8%) | |
| WNBA | close | Total | 466 | 47.2% (42.7–51.8%) | **−10.0% (−18.5% to −1.5%)** | |

The WNBA development years (2021–22, closing lines only) told the same story:
- closing totals: 44.7%, −14.4%
- closing handicaps: 51.9%, −1.0%

**Market against model, test years** (`results/edge_minor_mae_diff.json`; paired game bootstrap, 20,000 resamples):

| League | Measure | Market | Model (base) | Model − market (95%) |
| --- | --- | --- | --- | --- |
| NBL (300) | Total MAE | close 15.32, open 15.54 | **15.18** | −0.14 vs close (−0.56 to +0.29); −0.35 vs open (−0.89 to +0.17) |
| NBL | Margin MAE | close spread **10.97**, open 11.27 (285 games) | 11.36 | +0.39 (+0.01 to +0.76) |
| NBL | Brier, P(home wins) | de-vigged close ML **0.232** (295) | 0.236 | |
| WNBA (1,184) | Total MAE | close **13.46**, open 13.64 | 14.45 | +0.99 (+0.65 to +1.34) |
| WNBA | Margin MAE | close spread **9.66**, open 9.73 | 10.04 | +0.38 (+0.16 to +0.60) |
| WNBA | Brier, P(home wins) | de-vigged close ML **0.199** | 0.211 | |

**What this means.**
- **The NBL total is the one market in basketball where the score-only model is not behind the closing line.** Its error is 15.18 against 15.32. The opening NBL total rule won 59.5%, and the closing total moved toward the model 70% of the time.
- **It is still only a hypothesis.** It rests on 153 bets with one book, and the return interval includes 0. The next untouched period is the 2026-27 NBL season, from a source with NBL lines (ESPN stopped carrying them in December 2025).
- **The WNBA is like the NBA: the market is clearly better.** The model's totals there are a full point worse than the close, and betting against the closing WNBA total loses about 10%.

## Should a new model replace the current one? (predict_v2)

The **lag** availability correction beats the current boost model on development years:
- margin 9.997 → 9.966
- total 14.331 → 14.306

It is also better on the test years:
- margin 11.055 → 10.995
- total 14.764 → 14.717

The report-based version is better again (test margin 10.93). However, both need live inputs at prediction time: the latest box scores and the day's injury report. The current `predict(game, contracts)` must run from committed files on the owner's machine and has no such input. So **no `predict_v2.py` was added**. A frozen copy of 15 December would be stale for every future game. This is the coordinator's decision. Building it needs either a small live fetch at prediction time (ESPN box plus the NBA injury PDF) or availability entered by hand.

## Proposal only, not built: a market-residual model

A model of (result − closing line), or of (close − open) line movement, from pre-game information is the standard route to a real edge here. Two candidates:
- the injury-report delta issued between the opener and the close
- the model's own disagreement with the opener

The owner's rule forbids lines as model inputs or targets, so this is written up only. The expected test would be:
1. Fit on 2012–2022 SBR open/close.
2. Freeze.
3. Test on 2023-24 to 2025-26 ESPN per-book opens, at the price available at the time of the injury report, which would need intraday price snapshots that these sources do not have.

## Limits

- **Opening-price timing is not exact.**
  - SBR's "Open" is the archive's opening line.
  - ESPN's is each book's first line, usually posted the evening before or the morning of game day.
  - The eve injury report (8:30 PM ET) is close to, not certainly before, every opener.
- **The game-day injury report is issued after the open**, so it was tested only against the closing line, where it loses.
- **Development prices are assumed −110** (the SBR archive has no prices). Test prices are real medians across books.
- **About 150 rule evaluations were made in development.** One rule with a lower bound above 0 is roughly what chance could produce. The test result (+2.9%, interval including 0) is consistent with a small real effect or with none.
- **The NBA rating and GBM inputs come from the earlier boost work.** Their fold predictions are walk-forward: GBM refit each 1 January, ratings updated with earlier games only. The availability coefficients are also refit each 1 January.
- **Monte Carlo:** every return interval is a game-level bootstrap. The tally of resamples is in `results/edge_simulation.json`.
