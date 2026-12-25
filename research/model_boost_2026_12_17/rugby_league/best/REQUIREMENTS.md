# Rugby league: information requirements for the best model (18 December 2026)

## What to put in a request for this sport

1. **The price** for every line you would bet, both sides, from the book you would use
   (`Price: Storm -6.5 @ 1.91; Tigers +6.5 @ 1.91; Over 44.5 @ 1.90; Under 44.5 @ 1.90`). Without it the model has no
   way to tell a good price from a bad one, so its probability must not be used for a bet.
2. **The opening line, the book and the bet time** (`Opening: Storm -4.5 @ 1.91 (posted 12 March 2027 18:50 AEDT)`,
   `Book: Betfair`, `Bet time: ...`). They feed the watch rules and the price arithmetic.
3. **The final team lists or the late outs** (`Out: Storm: Hughes; Tigers: none` or `Lineups: Storm: ...`), taken
   after the final changes an hour before kick-off. They are recorded, but measured on NRL 2014-2026 they did not beat
   the score model on development years or the Betfair price, so they do not change p yet.
4. **The weather on the day** (`Weather: rain, ground wet`). Rain or a wet ground lowers the score model's expected
   total by about 5 points and flags the under to watch; it does not change the betting probability.
5. Venue, round, rest and referee can be added; they are recorded but measured as worth nothing out of time.

Nothing in rugby league has passed a frozen betting test, so every row says "NO BET" or "WATCH: <rule>", never "BET".

## How the model uses the information

* p comes from the market: a Price (or Close) at the request's line is de-margined; a price at another line is moved
  to the request's line through the score model's distribution shape; the head-to-head is read off the handicap
  (price, or the request's handicap line at 50:50). With no price, p = 0.5 at the request's line, flagged
  `market_p_assumed`. These choices were made on Betfair development years (before 11 Aug 2024) and confirmed once on
  the test years (11 Aug 2024 to the end of 2026).
* p_model is the score model alone (walk-forward ratings, margin and total distributions), adjusted only by weather.
* quality: FULL = every requested family priced and team lists given; PARTIAL = some of those; MINIMAL = none.
* Gate for any information to change p or p_model: chosen on development years and at least 0.001 lower log loss
  on the test years (`params_best.json`, `gain_rule`).

## Requirements (log-loss changes: with minus without, negative = better, 95% intervals)

| Key | Level | Changes p? | Format | Available | Measured value (out of time) | If missing | Best free source |
|---|---|---|---|---|---|---|---|
| Price | REQUIRED | yes | side, then @ decimal (or American) odds, both sides of each line, ';' between: `Price: Storm -6.5 @ 1.91; Tigers +6.5 @ 1.91; Over 44.5 @ 1.90; Under 44.5 @ 1.90; Storm ML @ 1.35` | any time the market is open; the closing price (last minutes) is the best-informed | handicap at the priced line, test years (533 Betfair events): market price log loss 0.6940, score model 0.7170 (score model minus price +0.0229 (+0.0030 to +0.0440)); total at the priced line, test years (542 Betfair events): market price log loss 0.6926, score model 0.7092 (score model minus price +0.0166 (+0.0020 to +0.0321)); handicap at other lines (1-6 points away), test (4264): read off the price 0.6796; score model 0.7028 (+0.0233 (+0.0162 to +0.0305)); 0.5 at the request line 0.6931 (+0.0136 (+0.0085 to +0.0187)); total at other lines (1-6 points away), test (4336): read off the price 0.6731; score model 0.6872 (+0.0141 (+0.0089 to +0.0197)); 0.5 at the request line 0.6931 (+0.0201 (+0.0136 to +0.0266)); head to head, test (532): read off the handicap line 0.6316, read off the handicap price 0.6336, head-to-head price 0.6430, score model 0.6450 | p = 0.5 at the request's line (market_p_assumed=True), which equals the market only if the request line is the market's current line; the row cannot show value, so it must not be used for a bet. The no-price fallback itself is validated: no price, request line = market line, handicap test (533): 0.5 at the line 0.6931, score model 0.7170 (+0.0238 (+0.0036 to +0.0454)); no price, request line = market line, total test (542): 0.5 at the line 0.6931, score model 0.7092 (+0.0160 (+0.0017 to +0.0308)) | the bookmaker or exchange you would bet with, copied at bet time (Betfair exchange history for back-testing is private) |
| Close | OPTIONAL | yes (preferred over Price when both are given) | same as Price: `Close: Storm -7.5 @ 1.90; Tigers +7.5 @ 1.92` | after kick-off (for settling and closing-line value); before the game use Price | the 1-minute Betfair price was the best forecaster of every family tested (as Price) | Price is used | as Price |
| Opening | RECOMMENDED | only when no current price is given and it is at the request's own line | line @ odds and when it was posted: `Opening: Storm -4.5 @ 1.91 (posted 12 March 2027 18:50 AEDT)` | from when the market opens | an opening price carried to the current line, against 0.5 at that line, test: handicap +0.0030 (-0.0016 to +0.0078) (n 449); total +0.0073 (+0.0003 to +0.0140) (n 370) - worse, so an opening price is used only when it is at the request's own line and no current price is given. Used by the WATCH rule R7 (follow a 1.5-point move in the last hour): test +24.4% (+4.0% to +44.2%), but it lost on development and fails a multiple-testing correction | R7 cannot be checked; nothing else changes | the book's opening line, recorded when seen |
| Book | RECOMMENDED | only through the price arithmetic | `Book: Betfair` (or the bookmaker's name) | always | with one price only, an exchange is taken as margin-free and a bookmaker as a 4.5% two-way margin; R11 subtracts 5% commission on an exchange | a bookmaker margin is assumed | you |
| Bet time | RECOMMENDED | no | `Bet time: 12 March 2027 19:20 AEDT` | always | not measured (bookkeeping: lets a later check compare the price taken with the close) | nothing changes | you |
| Lineups / Out | RECOMMENDED | no (recorded only) | `Lineups: Storm: Hughes, Munster, ...; Tigers: ...` (1-17) or `Out: Storm: Hughes; Tigers: none` | 1-17 named on Tuesday (about 16:00 AEST); final changes one hour before kick-off | final team lists (who played, RLP match pages, NRL 2014-2026), regulars missing (spine x2), walk-forward residual fit, margin log loss: development 2017-2022 +0.0005 (-0.0047 to +0.0057) (1174 games), test 2023-2026 -0.0010 (-0.0063 to +0.0038) (849); richer version (spine, new spine players, experience) development -0.0006 (-0.0079 to +0.0066), test -0.0020 (-0.0092 to +0.0050). Against the Betfair handicap price (coefficient fitted on development): 60-minute price test -0.0013 (-0.0046 to +0.0019) (441 events), 1-minute -0.0005 (-0.0024 to +0.0013) (463). No version passed the development gate (>= 0.001 better), so team lists do not change p or p_model | quality cannot be FULL; p is unchanged | NRL.com team-list articles (Tuesday) and match centre (final 17); history: rugbyleagueproject.org match pages (final 17, free), NRL.com team-list articles 2016+ (Tuesday lists, no version history) |
| Weather | OPTIONAL | no; it moves p_model's total only | `Weather: rain, ground wet` (words rain / shower / storm / wet / heavy / soft mark a wet game) | forecast days ahead; observed on the day | rain or a wet ground (NRL.com match centre, NRL 2021-2026) lowers the expected total by 4.8 points; score-model total log loss development 2022-2023 -0.0019 (-0.0078 to +0.0034), test 2024-2026 -0.0015 (-0.0088 to +0.0055) (passes the >= 0.001 gate, so p_model uses it). Against the Betfair total price: 60-minute test -0.0098 (-0.0175 to -0.0021) (353 events), 1-minute test -0.0040 (-0.0086 to +0.0005) (452); the coefficient rests on few wet development games and NRL.com may fill the field in after kick-off, so p (market-anchored) is not changed. WATCH rule R12 (under when wet): 1-minute price test 62 bets, return +26.4% (+4.0% to +48.6%), development 18 bets, return +4.1% (-38.1% to +46.0%) | no weather adjustment; R12 not checked | Bureau of Meteorology forecast for the ground; NRL.com match centre (weather, ground conditions) on the day |
| Venue | OPTIONAL | no | `Venue: Suncorp Stadium` or `Venue: Allegiant Stadium (neutral)` | always | neutral-venue flag, 254 neutral games 2016-2026: ignoring the flag was not worse (margin log loss -0.0057 (-0.0172 to +0.0064)) | the home team named first gets the usual home edge (as validated in REPORT.md) | NRL.com draw |
| Round | OPTIONAL | no | `Round: 12` or `Round: Preliminary Final` | always | finals flag, 911 finals: ignoring it was not worse (margin log loss -0.0004 (-0.0026 to +0.0017)) | nothing changes | NRL.com draw |
| Rest | OPTIONAL | no | `Rest: Storm 7; Tigers 5` (days) | always | days since each team's last game, walk-forward: margin log loss +0.0002 (+0.0000 to +0.0003), total -0.0004 (-0.0008 to -0.0000) (10997 games) - below the 0.001 gate | nothing changes | the draw |
| Referee | OPTIONAL | no | `Referee: Ashley Klein` | named with the Tuesday team lists | shrunken referee total effect, walk-forward: total log loss development +0.0039 (-0.0012 to +0.0088), test +0.0029 (+0.0004 to +0.0053) - worse | nothing changes | NRL.com team-list articles / match centre |
| Notes | OPTIONAL | no | free text | always | ignored by the model | - | - |

## Watch rules (never "BET")

| Rule | Test-years result | Why only WATCH |
|---|---|---|
| R11 head-to-head price against the handicap market (EV > 0.08) | 89 bets, return +46.7% (-4.9% to +104.3%) | interval includes 0; nearly all underdogs |
| R4 head-to-head underdog against a 0.75+ favourite | 134 bets, +40.4% (-0.9% to +85.6%) | interval includes 0 |
| R6 under in a State of Origin week | 30 bets, +40.2% (+8.3% to +68.4%) | lost on development; fails multiple testing |
| R7 follow a 1.5-point move in the last hour | 81 bets, +24.4% (+4.0% to +44.2%) | lost on development; mirror rule flipped sign |
| R12 under when rain or a wet ground is reported | 62 bets, return +26.4% (+4.0% to +48.6%) (1-minute price) | written after a test-year look; development 18 bets, return +4.1% (-38.1% to +46.0%); weather may be recorded after kick-off |

## Information that would help but has no usable free history

| Information | Why there is no usable free history | How to start recording it |
|---|---|---|
| Tuesday-named 1-17 and reserves, as published on Tuesday | NRL.com team-list articles go back to 2016 for free, but articles are edited and some are re-published as 'updated' lists, with no version history, so the Tuesday state is not recoverable reliably | every Tuesday at about 16:30 AEST save the NRL.com team-list article (raw HTML + time + sha256) for NRL and NRLW; parse the teamsheet blocks (name, jersey number, position) into a dated table |
| Late changes and the confirmed 17 one hour before kick-off, with the time they were known | the match pages that survive (RLP, NRL.com match centre) show who played, not when it was known | snapshot the NRL.com match-centre data (<matchCentreUrl>data) 75, 60 and 5 minutes before each kick-off, keeping the players list and the timestamp; store the Betfair or bookmaker price taken at the same moment |
| The price at the moment each piece of team news broke | free odds history has no timestamps tied to team news; Betfair history is private and per-minute only in the last hour | when a Tuesday list or a late change is saved, save the book's handicap, total and head-to-head prices in the same run (private folder) |
| Weather forecast at bet time (rather than observed weather) | only observed weather / ground conditions are archived (NRL.com), and possibly after kick-off | save the Bureau of Meteorology forecast for the ground at bet time (rain chance, mm, wind) with the request |
