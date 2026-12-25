# Ice hockey: information requirements for the best model (18 December 2026)

## What to put in a request for this sport

1. **A Price line for every side you might bet** (decimal or American, both sides if you can), for example
   `Price: Rangers +1.5 @ 1.65; Flyers -0.5 @ 1.80; Over 5.5 @ 1.95; Under 5.5 @ 1.87`. Without a price the model's
   probability must not be used for a bet. On NHL moneylines and puck lines the price is more accurate than the model,
   so it becomes p.
2. **The opening total (and moneyline) with when it was posted**, for example
   `Opening: Over 5.5 @ 2.00; Under 5.5 @ 1.83 (posted 16 December 2026 10:00 AEDT)`. It feeds the only rule that came
   close (WATCH, never BET). Without a current price, an opening moneyline also improves p.
3. **Rest for both teams** in days (0 = back-to-back), for example `Rest: Rangers 0 (back-to-back); Flyers 2`. The
   committed results stop on 15 December 2026. Without this line, rest is treated as unknown.
4. Goalies, injuries and line-ups are read and reported, but they do not change p. Confirmed starters were worth
   about 0.0001 log loss, and the interval includes 0.

## How the best model uses the information

`predict_best.py` starts from the v4 boost model for every competition (`../predict.py`). That model was refitted
walk-forward and beat the repository's earlier approach on 52,786 untouched 2020-2026 games. On top of it:

- **NHL with no price:**
  - totals use the recalibration fitted on 2016-2022 at the request's line;
  - moneylines and puck lines stay v4.
- **NHL with Price (or Close):**
  - moneyline and ±1.5 puck line: p is the de-margined price;
  - totals: the price sets market_p only.
- **NHL with an Opening moneyline and no price:** p is OPENBL, a blend of the opening price and v4 fitted on 2016-2022.
- **Rest** sets the rest days used by v4's rest GLM.
- **Other competitions:** v4 plus Rest. A price fills market_p but does not change p, because there is no price
  history to validate against.

**The decision rule.** A piece changes p only if its out-of-time log loss is lower than the p it replaces, with the
95% game-bootstrap interval of the pooled difference entirely below 0. The two periods are:

- development: SBR 2016-2022 (2018-2022 inner walk for fitted pieces);
- test: the Hugging Face consensus seasons 2025-26 and 2026-27.

This rule was written after the component numbers were seen. **The test seasons are therefore no longer untouched**
for these choices.

`bet` is always "NO BET", except "WATCH: NHL totals at the opening line (OPENBL EV >= 0)". **No ice hockey rule has
passed its frozen test.**

## Keys

All log loss (ll) differences below are candidate minus reference, so negative means better. Intervals are 95% game
bootstrap intervals with 20,000 resamples. The sources are `results/best_components.csv` and
`results/best_e2e_ablation.csv`.

| key | format (REQUEST_INFO.md) | level | available before the game | measured value | if missing | best free source |
|---|---|---|---|---|---|---|
| Price | `Price: Rangers +1.5 @ 1.65; Flyers -0.5 @ 1.80; Over 5.5 @ 1.95; Under 5.5 @ 1.87` (decimal or American; `Team ML @ -135` also works) | **REQUIRED** | from the opener (usually the day before) to puck drop | NHL moneyline: price vs v4, pooled -0.0043 (-0.0061 to -0.0025); test -0.0066 (-0.0105 to -0.0026). Puck line ±1.5: pooled -0.0029 (-0.0047 to -0.0010); test tie +0.0013 (-0.0026 to +0.0052). Total: price vs the recalibrated model, pooled -0.0004 (-0.0018 to +0.0011), so not used for p (development +0.0006, test -0.0035 (-0.0061 to -0.0009)). The fitted price+model blends never beat the price (pooled ML +0.0001, PL +0.0001, totals -0.0004, all intervals spanning 0). | p = model (v4; totals recalibrated); market_p = 0.5 at the request's line, flagged market_p_assumed; quality MINIMAL or PARTIAL; "price" in info_missing | the owner's own bookmaker screen at bet time (no free archive after Nov 2022 except the third-party consensus files used for the test) |
| Opening | `Opening: Over 5.5 @ 2.00; Under 5.5 @ 1.83 (posted 16 December 2026 10:00 AEDT)`; `Opening: Flyers ML @ 1.70; Rangers ML @ 2.20` | RECOMMENDED (NHL totals and moneylines) | when the book first posts the market | Moneyline without a current price: OPENBL vs v4, pooled -0.0023 (-0.0039 to -0.0007). The opening price alone vs v4: -0.0016 (-0.0034 to +0.0003), not used. Totals: OPENBL vs recalibration +0.0002 (-0.0001 to +0.0005), so p is not changed. WATCH rule (frozen 18 Dec): development +5.9% (+2.3 to +9.5) on 2,712 bets; test +3.0% (-2.8 to +8.8) on 1,022 bets, CLV 86%. In the end-to-end replay the rule fired on 731 test rows at the request's line, and 52.6% of the 705 decided ones won. | no WATCH evaluation; "opening" in info_missing on NHL totals | record it yourself when the market opens (posted time included) |
| Rest | `Rest: Rangers 0 (back-to-back); Flyers 2` (days of rest; `back-to-back` or `b2b` also works) | RECOMMENDED | always (schedule) | Rest known vs unknown, mean ll over 11 events, untouched 2020-2026: NHL -0.00044 (-0.00084 to -0.00004); NHL games with a back-to-back or 4+ day gap -0.00093 (-0.00178 to -0.00007); all 17 competitions -0.00003 (-0.00019 to +0.00013); AHL -0.00033 (-0.00075 to +0.00008). End-to-end NHL test, rest unknown vs known: moneyline +0.0014 (-0.0010 to +0.0038), puck line +0.0015 (-0.0008 to +0.0037), totals -0.0004 (-0.0008 to -0.0000). The Rest line restores the known-rest result within 0.00001. | if the results state is more than a day older than the game (it ends 15 Dec 2026), rest is unknown: no back-to-back or long-rest flag; "rest" in info_missing | league schedule pages (NHL schedule API, flashscore fixtures) |
| Close | `Close: Over 5.5 @ 1.87` | OPTIONAL | at puck drop | All the price validation used closing prices. Close is used like Price when no Price is given. | nothing | recording at puck drop |
| Goalies / Starters | `Goalies: Rangers = Igor Shesterkin; Flyers = Samuel Ersson` | OPTIONAL (read, not used for p) | usually 1-3 h before puck drop | v4 + actual starter vs v4, mean ll over 7 events: test 2023-2026 -0.00011 (-0.00029 to +0.00006); development -0.00008 (-0.00021 to +0.00004). This is an optimistic upper bound. A starter predicted from the schedule: +0.00003 (-0.00006 to +0.00012). | nothing | team announcements; NHL starters from MoneyPuck shot files after the game (history) |
| Bet time | `Bet time: 17 December 2026 18:30 AEDT` | OPTIONAL | - | not measured; recorded only | nothing | - |
| Book | `Book: Pinnacle` | OPTIONAL | - | not measured. Margin removal uses the given prices themselves. | nothing | - |
| Out / Injuries | `Out: Flyers: Sean Couturier; Rangers: none` | OPTIONAL (not used) | from the day before | no free injury history for hockey: not measurable | nothing | team injury reports (record them) |
| Lineups | `Lineups: Flyers: ...` | OPTIONAL (not used) | morning skate / warm-up | no free line-up history | nothing | team line charts (record them) |
| Venue | `Venue: Avicii Arena (neutral)` | OPTIONAL (not used for p) | always | The 122,437-game history has no neutral-site games, so removing the home edge cannot be validated. The base model's existing `Home side: neutral` header line still removes it, as before. | nothing | - |
| Weather / Referee / Notes | as in REQUEST_INFO.md | not used | - | indoor sport; no referee history | nothing | - |

### Quality field

- **FULL:** this contract has a price (Price or Close), and every recommended key is present. Those are Rest when the
  results state is stale, and Opening on NHL totals.
- **PARTIAL:** a price, an opening price or a Rest line is present, but not everything.
- **MINIMAL:** none of them.

### Starting goalies (stated plainly)

Starting goalies add almost nothing to this model. The goalie who actually started, which is known only near puck
drop and is therefore an optimistic bound, improves the mean log loss by 0.0001 on both development and test. Both
intervals include 0. The market does move on starter news: the correlation of the model's gap with the opener-to-close
move rose from 0.187 to 0.230 on test. But the closing price already contains it. So a Goalies line is read and
reported in basis and never changes p.

## Information that would help but has no free historical source

How to start recording each of these: put the line in every request. `parse_message` stores it in game["info"], so
keep the request text with each card. After about one NHL season (~1,000 games) the WATCH rule can be tested at real
logged prices.

- **Opening and current prices with timestamps, all leagues.**
  - After November 2022, NHL prices exist only as a third-party consensus.
  - KHL, SHL, Liiga, DEL, AHL and the others have no free archive at all.
  - To record: add `Opening:` (with the posted time), `Price:` and, after the game, `Close:` to every request.
- **Confirmed starting goalies outside the NHL.** To record: add `Goalies:` to every request.
- **Injuries and line-ups (all leagues).** To record: add `Out:` and `Lineups:`. After a season, test them the way the
  goalie feature was tested.
- **Bookmaker identity and the price actually obtained.** To record: add `Book:` and `Bet time:`. This would let
  the opener rule be tested on single-book prices rather than consensus.
