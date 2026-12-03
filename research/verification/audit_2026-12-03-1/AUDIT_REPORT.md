# On-request audit of the whole framework (3 December 2026)

Owner request, 3 December 2026 (AUDIT-ANYTIME-v1): audit the entire framework, say what is going right and what needs
fixing, and say how it can research better, use better sources and get its top two picks right more often. Read at
`d6f0385` (v29.9). This report changes no forecast, rank, grade, rule or registered statistic. Every figure is
descriptive and outcome-exposed.

Figures without a mark were computed for this audit. Most can be rebuilt with `python -m ml audit-metrics`
([tables](metrics/)); the request lead times, the calibration slopes and the parallel-chat comparison were computed
directly from the same files. Figures marked † come from three parallel reviews (code, research and
sources, sport methods) and were spot-checked, not all re-derived. Statements about sites outside the repository are
from general knowledge and were not checked on the web.

## 1. The short answer

1. **On the lines you supply now, the cards have no measurable edge.** The 31 one-chat cards P-686 to P-716: Rank 1
   17–14, Rank 2 14–17, top two 31–31. All 130 priced rows: Brier 0.2492 against 0.2500 for a constant 0.5.
2. **The historical 63% Rank 1 rate measures easy lines, not insight.** Top-two picks stated below 0.65 won 53%
   (192 of 363). Only picks at 0.65 and above won more, and those are lines far from the middle: first-half Over 0.5,
   a +1.5 run line, a double chance.
3. **The research is too short and too thin to move a number.** On the 24 sealed cards the median request reached
   the chat 7 minutes before the scheduled start and the median research lasted 1.7 minutes. 53% of required facts are
   `MISSING`; opponent strength and the effect of absences are missing on every card.
4. **The forecast is a number the chat types.** The kit turns a typed centre into a probability with a fixed width.
   A plain formula in the repository already matches or beats the researched cards.
5. **The measurement cannot give feedback in useful time.** The registered test needs up to 600 games; 14 are
   eligible after two weeks. It also tests every line against 0.5, not whether the top two win.
6. **Most of the effort goes to custody.** About 2.6% of the code is forecast arithmetic on the card path†. The rules
   went from v29.0 to v29.9 in 13 days while FREEZE-v1 was in force.

The framework is honest and well measured. It is not yet a forecasting method. The fix is to move the forecasting
into the repository (data, ratings, a frozen prior), shrink what remains toward the line, pick less often, and cut the
process to what protects a result.

## 2. What is going right

Keep all of this.

- **Honesty.** Nothing is certified, missing is never zero, records are immutable and corrections are addenda.
  The scoreboard says plainly that Rank 1 does not beat Rank 2 and that covering pairs are mechanical.
- **Proper scoring and both sides priced.** Brier and log loss on both sides of every line is the right record.
- **A real pre-game seal.** GitHub's own push time is independent proof a card existed before play.
- **A correct sequential test.** The empirical-Bernstein confidence sequence reads correctly and its null simulation
  gave 0 false alarms in 400 runs†. Registering it with a power study before any game was good practice.
- **The framework found most of this itself.** CORE §6 already says stated probabilities between 0.40 and 0.65 "have
  not separated winners from losers". The 1 December baseline comparison says the cards "have not beaten a plain form
  model". LESSONS_PROMOTED says rule churn outruns evidence.
- **Data already held.** 6,124 results in the learning store (3,989 NBA, 1,741 NHL, 374 MLB†), 25,143 soccer matches
  and 19,899 cricket innings† in bulk history. This is enough to build real ratings for the sports you request most.
- **Sound shapes.** The kit's distributions and most widths are plausible. The NBA additive reference is validated
  (Brier 0.2106, slope 1.04†).
- **Loss reviews that name true causes.** `UNMEASURED_AVAILABILITY_PRICED` (7 reviews) is the right diagnosis.
- **A working test suite.** 1,156 tests pass†.

## 3. What the record says

### 3.1 The one-chat cards are at a coin flip

| P-686 to P-716 (31 cards) | Rows | Stated | Won | Brier |
|---|---:|---:|---:|---:|
| Rank 1 | 31 | 0.626 | 0.548 (17–14) | 0.2440 |
| Rank 2 | 31 | 0.554 | 0.452 (14–17) | 0.2567 |
| Top two | 62 | 0.590 | 0.500 | 0.2504 |
| All priced rows | 130 | 0.501 | 0.500 | 0.2492 |

The 95% interval for the top-two rate is 38% to 62%, so this does not prove there is no edge. It shows none, and the
stated probabilities claimed nine points more than was delivered.

### 3.2 The 63% depends on which lines were ranked

All 716 cards: Rank 1 446–263 (62.9%), Rank 2 385–290 (57.0%). By stated probability, top-two rows outside the
E3 wide-line cohort:

| Stated p of the ranked row | Rows | Won |
|---|---:|---:|
| below 0.55 | 128 | 53.1% |
| 0.55 to 0.60 | 132 | 50.0% |
| 0.60 to 0.65 | 103 | 56.3% |
| 0.65 to 0.70 | 50 | 66.0% |
| 0.70 to 0.80 | 57 | 71.9% |
| 0.80 and above | 32 | 84.4% |

Above 0.65 the numbers are well calibrated (slope 0.94, SE 0.11). Below 0.65 they carry little (slope 0.45, SE 0.26).
The high rows are lines set away from the middle. Soccer shows it: First-half Over 0.5 won 75% of the time across the
record, and soccer has the best top-two rate (70.4%) because its request template fixes the lines at 0.5, 2.5 and
10.5. Where the line is set at the market's middle the rates are near half: basketball handicaps 52.0%, tennis totals
50.0%, Australian rules 50.8%, American football 35.7%.

A hit rate therefore says nothing by itself. A 75% line pays far less than a 50% line. Without the price nobody can say
whether a pick was good.

### 3.3 A base rate with no research matches the cards

For each row, take the share of earlier cards' rows on the same sport, family, side and line that won. On the 292
rows with at least ten earlier examples:

| | Card | Same-line base rate | Constant 0.5 |
|---|---:|---:|---:|
| All (292 rows, 110 cards) | 0.2339 | 0.2354 | 0.2500 |
| Soccer (192 rows) | 0.2227 | **0.2166** | 0.2500 |
| Baseball (71 rows) | 0.2506 | 0.2635 | 0.2500 |

Most of the cards' advantage over 0.5 is knowing how often a fixed line wins. In soccer the base rate alone is better
than the researched card.

### 3.4 A formula matches the cards

The repository's own comparison of 1 December: 12 NBA and NHL cards, Brier 0.2428, against the team-strength formula
through the same kit, 0.2347 (difference +0.008, interval −0.020 to +0.040). On the NBA cards alone 0.2454 against
0.2284†. Twelve cards prove nothing, but the research has not yet been shown to add anything to arithmetic. The
adjustment value λ, the framework's own measure of what research adds, has never been estimated: the adjustment
ledger holds 0 rows.

### 3.5 Parallel chats disagree with each other

On 46 contracts from 12 games priced by three or more chats, the chats put different sides above 0.5 on 26%
of them. Averaging them did not help (Brier 0.2562 single, 0.2552 averaged). The chats add noise around the same thin
inputs, so more chats is not the remedy until the inputs improve.

## 4. Why: root causes, most important first

### 4.1 There is no time to research

| 24 sealed cards (intake 2026-11-29-1) | Median | Range |
|---|---:|---|
| Request to scheduled start | 7 minutes | −6 minutes to 24 hours |
| Declared research time | 1.7 minutes | 0.7 to 5.5 minutes |

Three requests arrived after the scheduled start. The RUNBOOK already records this ("research ran as short as 81
seconds"). AVAIL-LATE-v1 asks for the injury report from the last three hours, and SRC-CYCLE asks the chat to work
down a source order; neither can happen in two minutes. No source list or rule matters until this changes.

### 4.2 The decisive inputs are never obtained

| FACTS field (24 sealed cards) | Share `MISSING` |
|---|---:|
| All required fields (874 rows) | 53% |
| Opponent strength, and its method | 100% |
| Availability effect, adjustment basis | 100% |
| Travel | 100% |
| Lineup confirmed | 95% |
| Last 20 scoring | 95% |
| Starting goalie confirmed | 67% |
| Last 10 scoring | 40% |

All 98 priced rows carry `availability_basis: UNMEASURED`. None was left `UNPRICED`, although the brief says to
prefer that. What the card actually uses is season points for and against, a short recent window and rest days.
The effect table that should size an absence has empty rows for key player, goalie, pitcher, quarterback, weather and
travel (`EFFECT_TABLES.csv` `E-NEED-*`); the 485 injury-report snapshots added on 1 December are not yet joined to
results. AVAIL-SIZE-v1 asks
instead for a with-and-without split on three or more games, which for an NBA team has an error of roughly five to
nine points†: larger than the effect it measures.

### 4.3 The chat types the forecast

`ml/kit/sr_kit.py` computes `p` from a centre the chat supplies and a fixed width. The brief says to run the kit,
"then move it for what the research shows". `ml/one_chat.py` never runs the kit; a card with no kit receipt is only
reported (20 of 24 had none). The centre the kit suggests, `tb2_centre`, is season points for and against shrunk by
two pseudo-games: no opponent adjustment, no previous season, no lineup, pitcher or goalie. Every kit row is labelled
`REFERENCE_ARITHMETIC_UNCALIBRATED` or `SENSITIVITY_ONLY_UNVALIDATED`†.

### 4.4 The line is the best estimate on the page, and the method ignores it

A supplied spread or total sits where the market's money balances. BENCHMARK_PROTOCOL §4 says it: bookmaker odds "are
among the best public forecasters", and the repository's own soccer model lost to the closing price by 0.013. So when
a two-minute centre disagrees with the line by a lot, the likeliest explanation is a missing input, not an edge.
P-716 priced the 76ers +13.5 at 0.644 with three players out; they lost by 38.

Ranking then makes it worse. Rank 1 is the largest stated probability, which on a balanced line is the largest
disagreement with the market, which is most often the largest error. That is why Rank 1 is stated at 0.626 and wins
0.548. RANK-v5 ranks from 0.55, inside the band CORE says carries no information, and it was adopted from 13 games.

Other selection defects†: Rank 2 is simply the second-largest number, so two picks can share one driver (two unders
on one cricket innings; `AWAY −0.5` and `AWAY +0.5` ranked 1 and 2 on one card). The centre check tests the sign
only. `UNMEASURED_AVAILABILITY_PRICED` is flagged on every favoured row and excludes nothing.

### 4.5 The measurement gives no usable feedback

- **Pace.** 14 eligible games in about two weeks. At that rate 600 games takes about a year and a half and the
  100-game checkpoint about three months.
- **Power.** The plan's own study: a calibrated card whose favoured sides win 55–65% is shown within 600 games 46% of
  the time. A realistic edge on balanced lines is smaller than that.
- **Target.** The statistic is 0.25 minus the Brier of every line. Your goal is the top two. Ranks appear only in a
  descriptive table.
- **Comparator.** A constant 0.5 is right for a line set at the market's middle and wrong for a fixed line. A card
  that writes 0.75 on First-half Over 0.5 beats 0.5 with no skill (§3.3). The better comparator is switched off:
  `prepare` writes `baseline_p=""` on every row (`ml/one_chat_ops.py:234`).
- **No prices.** No closing price or offered price has ever been recorded for any card†, though BENCHMARK_PROTOCOL
  allows it after settlement. So the record cannot say whether a winning pick was a good pick.
- **The frozen thing is not frozen.** FREEZE-v1 holds statistics still until the verdict, yet the ranker changed and
  six card rules were added inside the cohort. The sequence now mixes policies, and the method being measured is one
  the framework's own evidence says does not work.

### 4.6 The process consumes the sample

- **Funnel.** 35 registered requests → 24 sealed cards and 11 `NO_FORECAST` → 14 eligible. Six cards were refused
  for block format between 18 and 22 November. Most `NO_FORECAST` dispositions are custody failures, not research
  judgements†.
- **Volume.** Cards per month fell from 307 in September to 79 in November while the rules grew.
- **Weight.** 44 root documents (about 268,000 words†), 232 distinct versioned rule codes in the Markdown, 55
  `framework_change` folders, 100 changelog releases. The chat brief is 3,331 words, about 70% of it block format,
  sealing and registration†; the research instruction is one paragraph.
- **Hypotheses never close.** 48 `PROPOSED_NOT_TESTED`, 13 `BLOCKED_DESIGN`, 8 `NOT_STARTED`, no accept or reject
  verdict found†.

## 5. Sources

The limiting factor is §4.1 and §4.2, not the list. Within the list†:

- **The chat rebuilds by browsing what the repository could hand it.** Ratings, schedules, rest and league averages
  for the NBA, NHL, MLB, soccer and cricket can be computed from data already held and pasted into the packet.
- **StatMuse is a question-and-answer site.** One question per figure, each needing a scope check, is slow and
  error-prone as a primary source. SOURCES.md lists it both as a "research accelerator (never field owner)" and as
  the "primary statistics source".
- **The robots rule treats your own script as eight AI crawlers.** One block on a training crawler removes the NHL
  API, Open-Meteo and football-data from automation, although these are built for programs.
- **High-value sources are blocked, unknown or contradicted.** Natural Stat Trick and Bart Torvik blocked; Understat,
  ClubElo, FBref, ESPNcricinfo rules unknown; RotoWire "prohibited" in SOURCES.md but shipped to chats as the lineup
  source; the `r.jina.ai` proxy both listed and banned; Open-Meteo named in the checklists and blocked for every
  reader; Sackmann's tennis data marked 404 in one file and OK in another.
- **The access lists expired** on 17 and 22 November; later cards ran on stale lists. 19 of 73 URLs on the P-686 to
  P-696 cards were pages the reader was not permitted to open.
- **No template has weather (except cricket rain) or officials.**
- **NCAAB has no ratings source at all** and falls back to a FIBA prior in the kit; four of the 24 sealed cards were
  NCAAB.

Sources worth adding, all structured and meant for programmatic use (general knowledge; verify terms before use):

| Sport | Source | Gives |
|---|---|---|
| NBA | Official injury report PDFs (already used); a player-impact table built offline from on/off or EPM-style data | Sized absences |
| NHL | `api-web.nhle.com`; MoneyPuck team and goalie files | Schedule, confirmed goalie, expected goals |
| MLB | `statsapi.mlb.com` probable pitchers and lineups; Baseball Savant leaderboards | Starter quality, lineup |
| Soccer | ClubElo; football-data.co.uk result files (sporting columns only, STATS-ONLY-v2); the openfootball data already held | Ratings, shots, corners history |
| Tennis | Sackmann `tennis_atp` / `tennis_wta` match files | Surface Elo of your own |
| Cricket | The Cricsheet data already held | Venue, team and phase rates |
| NFL | nflverse | EPA ratings, injuries, rest, roof |
| AFL | Squiggle API, AFL Tables | Ratings, travel |
| Weather | Open-Meteo, MET Norway | Match-window wind and rain |

## 6. Method defects by sport

| Sport | Defect | Evidence |
|---|---|---|
| All | Centre has no opponent adjustment, previous-season carry-over or lineup term | `sr_kit.py:301-310` |
| All | "Recent games weigh more than the season" contradicts the framework's own finding of no streak effect | brief step 3; CORE §5 |
| Basketball | TEAM-CENTRE-v1 averages attack with opponent defence; for NBA margins this under-separates teams | Replicated on 3,682 NBA games: slope 1.76, Brier 0.2211; additive form slope 0.89–1.06, Brier 0.2130–0.2140 |
| Basketball | Any competition not named NBA or G League gets the FIBA-40 prior (NCAAB) | `sr_kit.py:247`† |
| Ice hockey | Independent Poisson gives too few regulation ties: 0.163–0.168† against 0.208 observed (362 of 1,741) | learning store |
| Ice hockey | Puck line is a flat share of the win probability; home edge has three values in three documents; NHL overtime share applied to every league | † |
| Baseball | No starting-pitcher input; MLB dispersion reused for KBO, NPB and minors | † |
| Soccer | `dc_rho` is 0 on every row; first half is a fixed 0.43 of the match while RULES_SOCCER says it is not a fixed fraction; corners have no measured row | † |
| NFL | No key numbers in the kit: P(margin 3) 0.086 against about 0.15 | †; the code exists unused in `ml/models/gaussian.py` |
| Tennis | Points treated as independent; no WTA row; Over 22.5 games went 2 of 19 at a mean stated 0.594 | `TOP2` tables; † |
| Cricket, rugby union | No validated model; every number is hand-typed | † |
| AFL | One home edge for all venues ignores interstate travel | † |

## 7. Code health†

- 27,283 lines outside tests. Forecast arithmetic on the card path: `sr_kit.py` (720 lines) and a 32-line ranker.
  About 5,700 lines are modelling code, none of which feeds a card. The rest is custody and process.
- 49 modules (about 10,300 lines) are not imported by the active path, including `historical_pre_event`, `chat`,
  `pregame`, `hedge`, `shadow/lane` and `decision/` (which holds de-vig and Kelly code in a market-blind repository).
- `one_chat.py` is 1,777 lines mixing parsing, git custody, the GitHub API and statistics.
- Tests are mostly plumbing. There is no kit test file, `hockey_from_means` and `baseball_from_means` have no test,
  and no test compares a kit probability with an observed frequency.
- The fitted NBA model's parameters are a June snapshot. Of 171 model-status rows, 4 pass (all basketball, all on
  data hold), 25 fail and 142 are not modelled.

## 8. What to change

### 8.1 Three decisions only you can make

**D1. What does "correct" mean?** If the aim is that picks win more often, the cheapest route is easier lines, and
that proves nothing. If the aim is that picks are better than their price, the price has to be recorded.
*Recommendation:* enter the price of each supplied line when you send the request, and the closing price after the
game. Neither is shown to the research chat. This is within BENCHMARK_PROTOCOL option (b) and keeps research
market-blind. It turns every pick into evidence within weeks instead of years.

**D2. How market-blind?** Three positions:

| Option | What changes | Effect |
|---|---|---|
| (a) As now | Nothing | The centre keeps fighting the line and losing |
| (b) The line is a prior; prices stay out | The supplied line, already on the request, anchors the centre; the card states only its departure from it | Most numbers move to 0.50–0.56; the few larger ones mean something |
| (c) Full market prior | Prices enter research | Probably the most accurate; ends independence |

*Recommendation:* (b). It reads no price and uses nothing the card does not already hold. The 22 October review told
you (c) "would probably help most" and you chose independence; (b) keeps that choice and stops the method treating the
best number on the page as meaningless.

**D3. Breadth or depth?** Eleven sports and any league means no data for most requests (NCAAB from school sites,
Israel, Kazakhstan under-20s). *Recommendation:* rank picks only where the repository holds a rating (NBA, NHL, and
fixed-line soccer first). Price everything else without ranking it until its data exists.

### 8.2 Phase 1: stop the losses (days, mostly procedure)

1. **Send requests three to six hours early**, with one availability refresh 30 to 60 minutes before the start.
   Nothing else in this report matters at a seven-minute lead.
2. **Shrink before ranking.** On a balanced line use `p′ = 0.5 + s·(p − 0.5)` with `s` registered at 0.4 and
   re-estimated as results arrive (the record's slope below 0.65 is 0.45). On a fixed line shrink toward that line's
   base rate instead of 0.5.
3. **Rank less.** Rank a line only when the shrunk number is at least 0.58. No pick is a valid card. One pick per
   driver: never two ranks from the same margin or the same total. Never rank a line with an unmeasured absence.
4. **Treat a large gap from the line as a warning.** A centre more than about 0.4 of a standard deviation from a
   balanced line is unranked and listed as "check inputs".
5. **Stop ranking where the record is worst** until a model exists: American football (35.7%), rugby league (45.0%),
   Australian rules (50.8%), tennis totals (50.0%).
6. **Measure the goal.** Report top-two results by line class (balanced or fixed), against the line base rate and,
   with D1, against the price. `audit-metrics` now prints the first two after every import.

Expected effect of 2 to 5 on the record, for illustration only (outcome-exposed): ranking only rows stated at 0.65 or
more would have kept 139 of 502 top-two rows and won 72% of them.

### 8.3 Phase 2: move the forecast into the repository (two to four weeks)

7. **The repository computes the centre.** At `prepare`, freeze a model centre and a kit probability for every line
   and write it to `baseline_p`. This is the single largest change. It gives every card a reproducible prior and a
   paired comparator, which needs far fewer games than a test against 0.5.
8. **Fix the centre first.** Additive form for points sports (§6), a previous-season blend, opponent adjustment,
   rest and back-to-back (`ml/features.py` already computes them and nothing uses them). Refit weekly.
9. **The chat reports facts, not probabilities.** Its job becomes: who is out, who starts, the goalie, the pitcher,
   the weather, anything unusual. Each fact maps to a table value. A judgement move is allowed up to ±0.03, itemised,
   so λ becomes measurable within about 50 cards.
10. **Build the player-value table** that AVAIL-SIZE-v1 lacks: one row per regular player, from prior data, not
    from three games. Until it exists the linter enforces `UNPRICED` on a top-rotation absence.
11. **A daily data pack.** One owner-run script per league pulls the official structured feeds (§5) into the
    learning store and writes the day's ratings, rest and absences into the chat packet. Change SRC-ALT so the
    owner's own script reading an official API is not judged as an AI crawler.
12. **Fix the kit shapes** in §6 and add accuracy tests: each kit function checked against observed frequencies in
    the learning store.

### 8.4 Phase 3: cut the process to what protects a result (ongoing)

13. **One page for the chat.** Forecasting steps only. Every format rule moves into the drop linter, which already
    exists; a card that fails format is fixed by the linter's message, not lost.
14. **One custody rule.** Sealed on GitHub before the scheduled start, counted from the scheduled start. The
    1 December amendment is most of the way there.
15. **A real freeze.** After Phases 1 and 2 are registered once, no rule changes for 100 ranked picks. Changes queue
    as shadows scored on the same rows.
16. **Replace the 600-game verdict as the working measure** with three quick ones: closing-line value (D1), paired
    Brier against `baseline_p`, and top-two calibration. Keep the sequential test running in the background.
17. **Prune.** One live page per sport. Delete non-operative text instead of marking it. Move `archive/`, the old
    `research/verification/` folders and the 49 unused modules to a tagged release; git history keeps them.
18. **Close hypotheses.** Each gets a verdict or is withdrawn at the next 100-pick review.

## 9. What to expect

This is my judgement, not a result from the record.

- On lines set at the market's middle, no method using public information wins much above half. A well-built version
  of this framework might reach 52 to 55% on the picks it chooses to rank, and it will rank far fewer of them.
- On fixed lines, a calibrated model can rank rows that win 65 to 80%, and should. Whether those are worth taking
  depends entirely on the price (D1).
- The largest gains available now are not from better research. They are from not ranking the picks the record shows
  are noise, from sizing absences properly, and from having time to look.

## 10. Follow-through on the 16 November audit†

Done: the chat card as the measured forecast, both sides priced, sealing, one version file, the FACTS block, the loss
register. Not done: "hold the rules still" (v24.18 → v29.9, a new ranker, six new card rules), CORE at 16 KB (27 KB),
the two-page brief. Applied without a test: the no-direction rule (became RANK-v5) and chat availability sizing
(became AVAIL-SIZE-v1). The finding that recalibration gives no gain still holds (Platt +0.0002).

## 11. Limits and reproduction

- Rows on one card are dependent, parallel-chat rows repeat games, and every figure here was computed after results.
  The intervals are wide: 31 cards cannot distinguish 45% from 60%.
- Research times are the chats' own declared clocks.
- The three reviews read the code and documents; their † figures were spot-checked (the 7-minute lead, the empty
  effect rows, the NHL tie rate, the centre replication, the cited code lines) and otherwise taken as reported.
- No web page was opened for this audit.

```text
python -m ml audit-metrics --rows research/card_training/2026-12-01-1/ROWS.csv \
    --facts research/one_chat/intake/2026-11-29-1/FACTS.csv --out <new folder>
```

Tables: [TOP2_BY_GROUP](metrics/TOP2_BY_GROUP.csv) · [CALIBRATION](metrics/CALIBRATION.csv) ·
[LINE_BASE_RATE](metrics/LINE_BASE_RATE.csv) · [ONE_CHAT](metrics/ONE_CHAT.csv) ·
[FACTS_MISSING](metrics/FACTS_MISSING.csv).
