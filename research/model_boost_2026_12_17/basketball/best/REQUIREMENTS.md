# Basketball: information a request needs (best model, 18 December 2026)

## What to put in a request for this sport

1. **Price** for both sides of every line, for example `Price: Spurs -2.5 @ 1.91; Raptors +2.5 @ 1.91; Over 217.5 @ 1.95; Under 217.5 @ 1.87`. This is required. Without it the probability is the market's 0.5 at your line and no bet can be judged.
2. **Opening**, if you are betting the opening line, for example `Opening: Over 219.5 @ 1.91; Under 219.5 @ 1.91 (posted 16 December 2026 10:00 AEDT)`. NBA opening totals are the only place where the model beat the market's own probability on later, untouched years (2023–2026). This line also switches on the opening-total watch rule.
3. **NBA only: Out**, listing every player who is out or doubtful for both teams. Mark questionable players. For example `Out: Spurs: Victor Wembanyama, Dylan Harper (questionable); Raptors: none`. This line improves the model's own forecast. It changes the final probability only at NBA opening totals.
4. **Venue**, but only when the game is at a neutral site: `Venue: <arena> (neutral)`.
5. Rest, Referee, Lineups, Starters, Book and Bet time are read and recorded, but they do not change the probability. None of them improved out-of-time accuracy, or no history exists to test them.

**Plain verdict.** At a closing-type line, the best basketball probability is the market's own de-margined price. The score model does not beat the NBA close, so it is not blended there. The model adds information at **NBA opening totals**: log loss is 4.2 per 1,000 better than the opener's own probability on 3,207 games from 2023 to 2026 (interval 2.5 to 5.9). It also adds a little in NCAA on development years, which the 2025-26 games did not confirm. **No betting rule has passed its frozen test.** The only rule that came close is flagged `WATCH`, never `BET`.

## What `predict_best.py` combines

| Piece | From | Used for | Changes `p`? |
| --- | --- | --- | --- |
| Score model: ratings plus gradient boosting, margin and total distributions | `../predict.py` (boost, 17 Dec) | `p_model`; the `lp` input of the blend | Only through the blend |
| Player availability, NBA. With `Out:` the official-report rule (`rep_day`); without it, played the team's last game (`lag`) | `../edge` (players.py, injury.py, coefficients refit 1 Jan 2026) | Shifts the margin and total means | At NBA opening totals, through the blend |
| Market anchor: `logit p = logit(market_p) + a + b·x` with the market agent's deployable weights (fitted on games up to 2022) | `../market` (market_frozen.json) | `p`, only where development years showed a gain over the market alone: NBA opening totals and all four NCAA cells. Elsewhere `p = market_p` | Yes |
| Winner rows | none | `p = market_p` when priced, because the market beat the score model by 16 to 24 per 1,000 in log loss. Without a price, `p = p_model` | Yes |
| WATCH rule: NBA opening total, lag model, p ≥ 0.55 | `../edge` (frozen 18 Dec 04:24 UTC) | `bet` field | No |

The output fields are `p`, `p_push`, `p_model`, `market_p`, `market_p_assumed`, `blend_line` ("open" when the request's line equals its `Opening:` line, otherwise "close"), `info_used`, `info_missing`, `info_ignored`, `quality` and `bet`.

**Quality:**
- **FULL**: a price for this contract, plus every required and recommended key.
- **PARTIAL**: a price, or at least one of Out, Opening or Close.
- **MINIMAL**: the request's lines only.

**REQUIRED** means that without the key, the probability must not be used for a bet.

## Requirements table

The measured values below come from out-of-time tests in `validate_best.py` ([results/best_ablation.csv](results/best_ablation.csv), [results/best_components.csv](results/best_components.csv)). Δ is the change in log loss per 1,000 games, with the key minus without it, on the test years. Negative means the key helps. The 95% interval is a game bootstrap with 2,000 resamples. The test years are:
- **NBA:** 1 January 2023 to 15 December 2026, with real prices on 78% of rows.
- **NCAA:** 2025-26 (DraftKings prices from ESPN).
- **WNBA:** 2026.

| Key | Format (REQUEST_INFO.md) | Level | Available before the game | Measured value (test years) | If missing | Best free source |
| --- | --- | --- | --- | --- | --- | --- |
| `price` | `Price: Spurs -2.5 @ 1.91; Raptors +2.5 @ 1.91; Over 217.5 @ 1.95; Under 217.5 @ 1.87`. Decimal or American odds, both sides at the request's line. One side alone is accepted, and a standard −110 margin is then assumed. | **REQUIRED**, all competitions | At bet time, from the bookmaker | NBA closing spread **−0.41 (−0.80 to −0.04)**, 5,072 games. NBA closing total −0.15 (−0.44 to +0.13). NBA opening total −0.24 (−0.92 to +0.48). NCAA opening spread **−1.05 (−1.97 to −0.07)**. NCAA closing spread +0.40 (−0.57 to +1.43). Winner rows: the de-margined price beats the score model by 23.7 (18.0 to 29.4) in the NBA, 16.4 (9.0 to 23.9) in NCAA and 22.1 (2.1 to 42.7) in the WNBA. A price is also needed to judge any return. | `market_p` = 0.5 at the line and `market_p_assumed` = True. Winner rows fall back to the score model. The probability must not be used for a bet. | The bookmaker's screen at bet time. History: ESPN pickcenter / core odds (DraftKings and others, open and close, from late 2023) |
| `opening` (alias `open`) | `Opening: Over 219.5 @ 1.91; Under 219.5 @ 1.91 (posted 16 December 2026 10:00 AEDT)` | **RECOMMENDED**, NBA. Optional in NCAA. | When the book first posts, usually the evening before or the morning of game day | NBA opening totals, when the bet is at the opener: **−4.22 (−5.91 to −2.53)**, 3,207 games. Development 2016–22 gave −1.08. NBA opening spreads: 0 (no blend). NCAA opening spread **+1.09 (+0.19 to +1.98)**, worse, while development gave −0.24. NCAA opening total +0.84 (−1.27 to +2.75), while development gave −1.02. | The line is treated as a closing-type line, so `p = market_p` in the NBA. The opening-total watch rule cannot fire. | The bookmaker's first posted line, recorded when you see it. History: SBR archive to 2022 and ESPN core odds from 2023-24 |
| `out` (alias `injuries`) | `Out: Spurs: Victor Wembanyama, Dylan Harper (questionable); Raptors: none`. List every player Out or Doubtful for both teams; `(questionable)` counts as half. A team written as `none` has nobody out. | **RECOMMENDED**, NBA only (other leagues ignore it) | Official NBA injury report: teams file by 5 PM local the day before; reports are reissued through game day (every 15 minutes from Dec 2025) | **Score model (`p_model`)**: closing spread −2.86 (−6.01 to +0.40); closing total −0.91 (−3.02 to +1.28); opening total −1.91 (−4.41 to +0.50). Margin MAE 10.995 → 10.93 (edge round, 5,120 games). Development since Oct 2021: spreads −2.6 / −4.6, but totals +1.8 / +1.6 (worse). **Final `p`**: NBA opening total −0.55 (−1.15 to +0.04); everywhere else 0, because `p` = market there. | The played-last-game rule from the committed player state. Against no availability correction, that rule alone gives `p_model` −3.07 (−5.77 to −0.53) at the closing spread, −2.39 (−4.36 to −0.58) at the closing total and −3.85 (−6.13 to −1.51) at the opening total. | Official NBA injury report PDF (ak-static.cms.nba.com/referee/injury/Injury-Report_YYYY-MM-DD_HH_MMPM.pdf). History: 2,231 reports from Oct 2021, parsed in the edge round |
| `close` | `Close: Over 218.5 @ 1.91; Under 218.5 @ 1.91` | OPTIONAL | At tip-off | Used as the market price only when `Price` is absent. Useful afterwards for closing-line value. | Nothing changes. | ESPN pickcenter / core odds |
| `venue` | `Venue: Scotiabank Arena`, or `Venue: <arena> (neutral)` | OPTIONAL | Schedule | Only "neutral" is read. It turns off the home edge, which is part of the base model's validated inputs and was not separately ablated. | The home edge is applied. | League schedule |
| `rest` | `Rest: Spurs 0 (back-to-back); Raptors 2` | OPTIONAL, **not used** | Schedule | The GBM fitted before 2026 was run on 2026 games with the true schedule inputs and with neutral defaults ([best_rest_ablation.csv](results/best_rest_ablation.csv)). NBA margin MAE 11.606 vs 11.628, total 14.624 vs 14.609. NCAA 9.314 vs 9.307 and 13.723 vs 13.707. WNBA 10.116 vs 10.145. No consistent gain. The model already computes rest from the schedule. | Rest comes from the committed schedule (stale for games long after 15 Dec 2026). | League schedule |
| `starters` / `lineups` | `Lineups: Spurs: Fox, Castle, ...` | OPTIONAL, **not used** | About 30 min before tip | Not tested this round. | Nothing. | Team announcements. History: ESPN player boxes carry a starter flag, so it can be built next. |
| `referee` | `Referee: Scott Foster` | OPTIONAL, **not used** | NBA assignments 9 AM ET on game day | No history collected. | Nothing. | official.nba.com referee assignments (start recording) |
| `book` | `Book: Pinnacle` | OPTIONAL, **not used** | — | Not testable (no per-book history matched to bets). | Nothing. | — |
| `bet time` | `Bet time: 17 December 2026 09:30 AEDT` | OPTIONAL, **not used** | — | Not testable (no intraday price history). Used only to decide whether a line is the opener, through `Opening`. | Nothing. | — |
| `notes` | free text | ignored | — | — | — | — |

### Not a request key, but needed: a current player state

The availability correction (both rules) uses `params/players_nba.json.gz`. This holds each NBA roster player's expected minutes and per-minute value, who played each team's last game, the last injury-report listing, and each team's baseline, all as of **15 December 2026**.

- `predict_best` switches the correction off if either team's last game in the state is more than 4 days before the request's game, because the team may have played since. It also switches the correction off when `as_of` is not after the state date. The basis then says so, and `p_model` is the base model's.
- **To refresh:** re-download the current season's sportsdataverse NBA player-box file (`edge/fetch.py`, `player_boxes`), and optionally the latest injury reports. Then run `python best/build_best.py YYYY-MM-DD`. It replays the edge round's own rules; the check against the stored edge deltas matched to 1e-13 on 3,418 team-games.

## Information that would help but has no free historical source (start recording it)

| Information | Why | How to start |
| --- | --- | --- |
| The price actually available at bet time (intraday odds) | Every return here uses opening or closing prices. The edge is at the open, and most of it is gone by the close. | Put `Price:` and `Bet time:` in every request, then add `Close:` after the game. One line per bet in the logged cards is enough. |
| Late scratches after the last injury report, and minutes limits | The game-day report still misses late decisions, and the closing line already prices them. | Record the final injury report (about 30 minutes before tip) with the request. |
| NCAA availability | There is no official NCAA injury report, so the model has no NCAA availability input. | Add `Out:` to NCAA requests; it is stored with the request and can be validated once there are a few hundred games. |
| NBL, WNBA and European lines | No free history: aussportsbetting is behind a Cloudflare challenge, which was not used, and ESPN has WNBA lines only from 2026. So no market-residual model exists there, and `p` = market price. | Log `Price:` and `Close:` on every NBL and WNBA request. |
| Referee crews | NBA totals are said to vary by crew, but no crew history was collected. | Record `Referee:` from official.nba.com assignments for each NBA request. |

## Validation summary (test years; `validate_best.py`)

Log loss per 1,000 against the market's de-margined probability on the same games (lower is better):

| Comp / market / line | Games | Score model only | Market blend (base model) | **predict_best** |
| --- | ---: | --- | --- | --- |
| NBA spread, close | 5,072 | +23.9 (+17.5 to +30.1) | +0.04 (−0.28 to +0.34) | **0** (= market) |
| NBA spread, open | 3,190 | +13.7 (+6.8 to +20.6) | −0.29 (−1.22 to +0.62) | **0** (= market) |
| NBA total, close | 5,083 | +22.5 (+17.0 to +28.4) | −0.04 (−0.22 to +0.14) | **0** (= market) |
| NBA total, open | 3,207 | +3.9 (−2.9 to +10.5) | −2.75 (−4.44 to −1.12) | **−4.22 (−5.94 to −2.55)** |
| NCAA spread, close | 2,122 | +19.9 | +0.10 | +0.10 (−0.44 to +0.62) |
| NCAA spread, open | 2,116 | +9.6 | +0.55 | +0.55 (−0.74 to +1.82) |
| NCAA total, close | 2,126 | +14.3 | +1.16 | +1.16 (−1.02 to +3.53) |
| NCAA total, open | 2,126 | +5.9 | −0.02 | −0.02 (−4.00 to +3.86) |
| WNBA, all four cells | 351 | +9.7 to +107.5 | (no model) | **0** (= market) |

How to read the table:
- **The score model alone loses badly to the market at real lines.** This is the over-confidence documented in REPORT.md.
- **predict_best is never worse than the market by more than noise, and it beats the market at NBA opening totals.**
- **NCAA blends were chosen on development years**, on about 25,000 games each. They are not confirmed on the 2025-26 sample.
- **The edge round's frozen WATCH rule is reproduced exactly.** predict_best's `rule_p_over` gives the same 1,902 test bets ([best_watch_rule_check.json](results/best_watch_rule_check.json)). Its test return was +2.9% at opening prices (interval −1.3% to +7.1%), so it is a WATCH and not a BET.
- **The market agent's frozen opening-total rule has not been tested yet.** It uses the same blend as predict_best, and its test had not been run when this was built. `build_best.py --params-only` reads `market/results/market_test.csv` once it exists, and marks the rule as passed (`BET`) or watch (`WATCH`) only from that file.

**Monte Carlo:** 2,118,632,000 bootstrap draws (resamples × games), in [results/best_simulation.json](results/best_simulation.json).
