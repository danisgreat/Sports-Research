# Rugby union: what a request needs, and what the best model does with it (18 December 2026)

## What to put in a request for this sport

1. **Price for both sides of every line** (`Price: Leinster -8.5 @ 1.91; Munster +8.5 @ 1.91`). Without it the
   model only assumes the line is even money, and no bet can be judged. This is the one REQUIRED line.
2. **Prices from more than one book**, each tagged `(Book)`. The best of about five books returned 2.1 points more
   on handicaps than the average book in 2023-26.
3. **Both starting XVs** (`Lineups: Team: 15 starters, ...`), and a price taken *after* the teams are named. The
   lineups sharpen the score model and the winner price. They do not change handicap or total probabilities.
4. **Bet time**, plus the Opening price if you saw it. The Close is worth adding afterwards.
5. Rest, Venue, Out, Referee, Weather, Round and Notes are optional. Only Rest changes anything, and only the score
   model's own number.

No rugby union rule has beaten the book on untouched years. Every answer is **NO BET** or **WATCH: <rule>**.

## What the best model combines (`predict_best.py`)

| Piece | Where from | What it does | Held-out evidence |
|---|---|---|---|
| Score model | `../predict.py` (Kalman engines + ridge stage) | Gives `p_model` and `p_push`. All lines settle on the 80-minute score; knockout games that went to extra time are kept out of every fit | Walk-forward 2016-26 (REPORT.md) |
| Market, HANDICAP/TOTAL | `../market` (V0) | `p` = the de-margined price at the request's line, averaged over the books given. The latest quote sets `p` (Close > Price > Opening). `market_p` is the price you can take (Price > Close > Opening) | The fitted residual models were worse than the market on 2023-26 |
| Market, WINNER | `../market/params` (V1 blend) | logit p = 1.165·logit(market 2-way) + 0.046·logit(model P(home win)) + 0.039 | Test log loss 0.4911 vs market 0.4936 |
| Opening move term (new) | `best_params.json` | HANDICAP only, when an Opening price **and** a later price exist at the same line: logit p = logit p_latest + 0.654·(logit p_latest − logit p_open) | Test −0.0008 [−0.0030, +0.0014]: not worse, so kept. Total: not kept |
| Lineup term C4 (new) | `best_params.json` + `recent_starters.csv.gz` | Adds −0.70 + 18.96·dsel points to the margin projection (`p_model`, and WINNER without prices). dsel is the home minus away share of starting places held by each team's regular starters (last 10 lineups) | Margin MAE −0.139 [−0.236, −0.043] |
| Lineup term C3 (new) | same | WINNER with prices: adds −0.016 + 1.079·dsel to the blend's logit | −0.0014 [−0.0036, +0.0007]: not worse |
| Rest line | the request | Replaces the rest days computed from the committed results | Mixed evidence (see the requirements table below) |
| Bet field | `../market` pre-registered rules | Nothing passed, so the answer is NO BET. Rules with a test return above 0 but an interval including 0 show as WATCH: P1 (NPC home underdog), P5 (Japan League One, model side), P6 (Tests, model side) | `results/best_watch.csv` reproduces the market round's numbers |

## Requirements (`requirements.json` has the same content; numbers from `results/best_info_values.csv`)

Values are test years 2023-01-01..2026-12-15 unless stated. Brackets are 95% bootstrap intervals. A log-loss
change is "with the key missing" minus "with it present", so positive means the key helps.

| Key | Level | Format | Available | Measured value | If missing | Best free source |
|---|---|---|---|---|---|---|
| Price | **REQUIRED** | `Price: Leinster -8.5 @ 1.91; Munster +8.5 @ 1.91` (decimal, American or fractional; `(Book)` after a price) | When the market opens (about a week out); best taken after team naming | Handicap at the consensus line +0.00066 [+0.00006, +0.00125] (3,755 games). Total at the consensus line +0.00003 [−0.0003, +0.0004]. At lines away from even money: handicap **+0.147** [+0.143, +0.152] (36,953 quoted lines), total **+0.128** [+0.123, +0.133]. Winner, with the score model used instead: +0.033 [+0.024, +0.042] | `market_p` = 0.5 at the request's line is ASSUMED and flagged. Quality MINIMAL. This is right only if the line is the book's main line. Never a bet | The owner's bookmaker screen. Public archives are out: aussportsbetting is behind a Cloudflare challenge and oddsportal's archive is robots-disallowed |
| Book | RECOMMENDED | `Book: bet365`, or `(Book)` tags in the Price line | Same as Price | Best-of-books vs average price, every side, flat stakes: handicap **+2.06** [+2.00, +2.12] points of return (7,510 bets); total +1.54 [+1.49, +1.59]. One book instead of the consensus for `p`: −0.00004 [−0.0007, +0.0006] (no loss) | The prices are treated as one book. Quality PARTIAL | The owner's accounts |
| Bet time | RECOMMENDED | `Bet time: 26 December 2026 20:00 AEDT` | At the request | The WATCH rules were measured at closing prices. Model-side bets at opening prices (median 23 h before kick-off) lost −8.1% [−16.0, 0.0] on handicaps (../market O1) | The price is assumed to be near kick-off. Quality PARTIAL | The owner |
| Lineups | RECOMMENDED | `Lineups: Leinster: 15 starters, ...` (one line per team, or both teams separated by `;`) | Team naming: 24-48 h before club games, 48-72 h before Tests | Score-model margin MAE **−0.139** [−0.236, −0.043] points (2,535 games). Score-model winner log loss −0.0064 [−0.0107, −0.0021]. Winner blend with prices −0.0014 [−0.0036, +0.0007]. On handicap prices it was worse (+0.0002 [−0.0022, +0.0025]), so it is not used there. Total: not selected on dev | No lineup term. Quality PARTIAL. The price may predate team news | Official team announcements (URC, Premiership Rugby, EPCR, Super Rugby, LNR, unions) or RugbyPass (ALLOWED in the source audit). History: Kaggle archangel0x01 lineups (MIT) |
| Close | OPTIONAL | `Close: Leinster -8.5 @ 1.87; Munster +8.5 @ 1.95` | Kick-off (afterwards, for closing-line value) | Last vs first quote, same book and line (median 3 h vs 23 h before kick-off): using the first instead costs handicap +0.0047 [+0.0013, +0.0079] (1,277). Total +0.0007 [−0.0049, +0.0058] (181) | `p` comes from Price | The owner's book |
| Opening | OPTIONAL | `Opening: Leinster -8.5 @ 2.00; Munster +8.5 @ 1.80 (posted 22 December 2026 10:00 AEDT)` | Market open | The move term on handicaps is −0.0008 [−0.0030, +0.0014]. Opening alone instead of a later price costs +0.0047 (above) | No move term | The owner's book |
| Rest | OPTIONAL | `Rest: Leinster 7; Munster 6` | Fixture list | Mixed. Rest unknown is worse on walk-forward 2016-26 margin MAE (+0.014 [+0.003, +0.026], 12,146 games) and on confirmation 2021-26 total MAE (+0.010 [+0.002, +0.018]). It is better on 2010-15 totals (−0.014 [−0.023, −0.005]). Only the score model uses it | Computed from the committed results. This is stale for games after 15 Dec 2026 until results are refreshed | Competition fixture pages |
| Venue | OPTIONAL | `Venue: Aviva Stadium` (add `neutral` if neither side is at home) | Fixture list | Not measurable out of time: no neutral-flagged games in 2016-26. On 2010-15 (91 neutral games), margin MAE without it is +0.09 [−0.25, +0.44]. Not used | The home side is taken as written. A `Home side: neutral` header line still sets the score model's flag | Competition fixture pages |
| Out | OPTIONAL | `Out: Leinster: Caelan Doris; Munster: none` | Through the week | Not measured. Lineups carry most of it | Nothing | Team announcements |
| Referee | OPTIONAL | `Referee: Andrew Brace` | About a week before | Not measured | Nothing | World Rugby / competition officials announcements |
| Weather | OPTIONAL | `Weather: 8C, wind 20 km/h, light rain` | 1-3 days before | Not measured. There is no allowed free history: Open-Meteo is BLOCKED_FOR_AI in the source audit | Nothing | None validated |
| Round | OPTIONAL | `Round: Final` | Fixture list | Not measured | Nothing. Lines settle on 80 minutes | Competition pages |
| Notes | OPTIONAL | `Notes: ...` | Any time | Ignored | Nothing | — |

What `quality` means:
- **FULL**: a Price at the contract's line, plus Book, Bet time and Lineups.
- **PARTIAL**: a Price, but some RECOMMENDED key missing.
- **MINIMAL**: no Price.

`info_missing` lists the REQUIRED and RECOMMENDED keys that are absent. `info_ignored` gives the reason for each
line that was read but not used.

## Ablation and components on the held-out years (`results/best_components.csv`, `best_altlines.csv`, `best_quotes.csv`, `best_lineups.csv`)

| Family | Configuration (test 2023-26) | n | Log loss | vs best |
|---|---|---|---|---|
| HANDICAP | **best = predict_best with Price** (consensus line) | 2,984 | 0.69226 | — |
| HANDICAP | market component (predict_market V0) | 2,984 | 0.69226 | 0 (same function) |
| HANDICAP | score-model component | 2,984 | 0.72675 | +0.0345 [+0.0234, +0.0461] |
| HANDICAP | no Price | 2,984 | 0.69315 | +0.0009 [+0.0002, +0.0016] |
| HANDICAP | Price from one book | 2,984 | 0.69254 | +0.0003 [−0.0004, +0.0010] |
| HANDICAP | no Price, lines away from even money | 36,953 | 0.6931 vs 0.5458 | +0.147 |
| HANDICAP | lineup term C1 added | 2,362 | 0.69211 vs 0.69195 | +0.0002 [−0.0022, +0.0025] (not used) |
| HANDICAP | Opening move term added (latest quote = best without it) | 1,277 | 0.65787 vs 0.65869 | −0.0008 [−0.0030, +0.0014] (used) |
| TOTAL | **best = predict_best with Price** | 3,016 | 0.69295 | — |
| TOTAL | market component | 3,016 | 0.69295 | 0 |
| TOTAL | score-model component | 3,016 | 0.70768 | +0.0147 [+0.0067, +0.0227] |
| TOTAL | no Price | 3,016 | 0.69315 | +0.0002 [−0.0002, +0.0006] |
| WINNER | **best = blend with Price** | 3,312 | 0.49114 | — |
| WINNER | market only (1x2 → 2-way) | 3,312 | 0.49359 | +0.0025 [−0.0007, +0.0057] |
| WINNER | score model only (= no Price) | 3,312 | 0.52425 | +0.033 [+0.024, +0.042] |
| WINNER | blend + lineup term C3 | 2,502 | 0.48819 vs 0.48964 | −0.0014 [−0.0036, +0.0007] (used) |
| Score model | margin with lineup term C4 | 2,535 | MAE 12.52 vs 12.66 | −0.139 [−0.236, −0.043] (used) |

On every family, predict_best is at least as good as each component it uses on the years that component was tested.

`results/best_check.csv` runs `predict_best.predict()` itself on 16 test-year games:
- It replays each game with `as_of`.
- It covers NPC, Japan League One, Tests, URC, Top 14, Premiership, Super Rugby and the Champions Cup.
- Its `p` equals the vectorised validation to within 5e-8.
- `p_model` is within 0.023 of the walk-forward value. The replay refits through the game date, not 1 January.
- Every row is NO BET or WATCH.

## Information that would help but has no free historical source

| Information | How to start recording it |
|---|---|
| Out / injuries | Save each team-naming article (URL, publication time) with the missing players, in a private CSV per requested game, before the bet |
| Referee | Save the officials announcement (URL, time) for every requested game |
| Weather | Save the forecast text and its issue time at bet time, from the owner or an allowed source, and the observed conditions afterwards |
| Price timeline on the owner's books | Keep every request's Opening / Price / Bet time / Close lines in the private book-lines log. This is the only way to test early-price rules on the books actually used |
| Announced vs match-day XV | Save the announced XV with its time. The Kaggle table holds the match-day XV, so late changes cannot be separated today |

## Protocol and counts

- **Development and test periods.**
  - Development is up to 31 Dec 2022 and test is 2023-01-01..2026-12-15, as in the market round.
  - This round fixed six new cells before the test pass:
    - lineup cells C1-C4, written to `results/best_lineups_preregistered.csv` by a dev-only run (`BEST_DEV_ONLY=1`)
      before any test number was computed;
    - the opening move term for handicap and for total.
  - Deployment rule, stated in advance: a cell is used only if it gains on development and is not worse on test.
  - Result: C3, C4 and the handicap move term are used. C1, C2 and the total move term are not.
  - The ablations are measurements, not selections.
- **Lineups.**
  - The index uses each team's last 10 lineups (shirts 1-15) dated before the game, within 400 days, and needs at
    least 5 of them.
  - Source: Kaggle `archangel0x01/rugby-results-closing-odds-and-match-stats` `lineups.parquet` (MIT), sha256
    82a9b453…; same publisher as the closing prices already used.
  - Caveat: the table holds the match-day XV. Late changes after team naming are therefore included, a small
    look-ahead that cannot be removed.
  - Coverage: 8,909 of 13,686 dev games and 2,537 of 4,366 test games.
  - The committed history `params/recent_starters.csv.gz` (620 KB, games since 2022) **ends 18 Oct 2026**.
    Re-download the table before relying on the lineup term for December games. Until then each team's "regulars"
    come from its last ten lineups before that date.
  - Live players are matched by name: full name, else surname plus initial. Training used player ids. The basis
    reports how many listed names were recent starters.
- **WATCH reproduction.** P5 and P6 match the market round exactly. P1 has 77 of the market round's 78 bets: one NPC
  game has no model prediction, and the WATCH check needs one.
- **Bootstrap.** 5,046,580,000 resample draws in a full `validate_best.py` run.

## Files

- `predict_best.py`: `predict(game, contracts, as_of=None)`.
- `validate_best.py`, stages:
  - `base`: Venue/Rest ablation.
  - `market`: components, Price and Book.
  - `altlines`: Price at non-main lines.
  - `quotes`: Opening/Close.
  - `lineups`: C1-C4.
  - `params`: writes `params/`.
  - `watch`, `check`, `summary`.
  - Run: `OMP_NUM_THREADS=1 python3 validate_best.py [stage ...]`.
- `params/best_params.json` and `params/recent_starters.csv.gz`.
- `results/best_*.csv` (aggregates only; no per-game prices).
- `tests/test_best.py`: 7 tests.
- Private: `~/sports_private_data/model_boost_2026_12_17/rugby_union/best/`, which holds the raw Kaggle lineups and
  player stats and the per-game frames.
