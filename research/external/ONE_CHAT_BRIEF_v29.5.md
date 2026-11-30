# One chat, one game: the brief for a research chat (ONE-CHAT-v3, v29.5)

v29.5 adds the [research rules from the 29 November 2026 audit](#research-rules-v295): StatMuse first for statistics,
availability sized or left unpriced, availability read in the last three hours, sensitivity flips stated, the full card
kept in the mini, and a sign check before registering. The ranking changes too (RANK-v5, for requests from 30
November 2026): only lines with a direction that pass the card's own checks are ranked. The kit and the scoring are
unchanged.

v29.2 adds the [checklist before you hand over a card](#before-you-hand-over-a-card-v292) and the
[rules for writing a request yourself](#if-you-register-the-request-yourself-drops-v292). Every rule in them was
already enforced; they are written out because six drops between 18 and 22 November 2026 were refused for them.

Upload this file, `ml/kit/sr_kit.py`, the kit parameter files, the do-not-open list and the source list for the game's sport ([what to upload](README.md)). It replaces the profile, the lane briefs and the audit supplement for new games. Up to ten games per chat, one card per game, all in one mini under the MINI_KEY the owner gives you.

The owner registers every game's request before you start and gives you a **chat packet**: each game's request as sent and its **card skeleton**. The skeleton already holds the card key, sport, competition, home, away, scheduled start and every PICKS label, family, side and line. Copy those exactly; fill only the fields marked `FILL` or ending in `?`. Never add, drop or rename a line. This brief replaces the old lane profiles for this workflow.

## What you do

1. **Work the games in the packet's order** (earliest start first), one at a time. Read the game's request; price exactly its lines, both sides of each.
2. **Check the game has not started.** Note when you began. Then, during your research, open one page that shows the game has not started, and note the page and the time. That check must fall between your research start and end. If the start is delayed, carry on. If you see a live or final score for this game, stop and say what you saw under `outcome_exposure`.
3. **Research.** Both sides: last 5, 10 and 20 games (results and scoring), season figures, rest days, home or away, who is confirmed out and who starts, and the competition's average. Recent games weigh more than the season, and the season stays in. Use only pages your reader may open (the do-not-open list, then the page's own rules). A page that also shows prices or tips may be used for its sporting figures only: never read, copy or use a price, a line movement or a tip.
4. **Work out each number.** Run the kit for the expected score and spread where it has a row; otherwise reason from the figures you found. Then move it for what the research shows that the figures cannot. Give one probability for each side of each line. The two sides sum to 1 (a whole-number line may leave room for a push).
5. **Be honest about what you cannot price.**
   - An absence with no measured effect: mark the line's `availability_basis` UNMEASURED. Prefer UNPRICED to a guess; from v29.5 a top-rotation absence must be measured or, when its stress case flips your side, left UNPRICED ([rule 2](#research-rules-v295)).
   - A number that contradicts a figure on your own card is wrong: fix the number or explain the figure.
   - A number near 0.50 says you have no direction. Write it as it is; do not dress it up as a pick.
   - If you cannot support a number at all, write `UNPRICED` on both sides. You may mark one side `LEAN`. An unpriced line is kept but never scored or ranked.
6. **Find where the result will be published.** For each line, give the page that will show the figure that settles it (the final score, the first-half score, the corner count, the score after six overs). If you cannot find a permitted page for that figure, write `NONE_FOUND`, and say so at the top of the card so the owner knows before the game.
7. **Write the card**, end it with the filled skeleton, and hand it over **as soon as it is finished**, before you start the next game; each card must reach the owner before its game actually starts. A late start is normal: the scheduled time is not a deadline, the first play is. When you re-send the whole mini, copy every earlier card byte for byte: a changed earlier card is refused and the first version stays the forecast of record. The owner seals the file in the repository before play; a card sealed after play has begun is kept as research but never counts. The owner settles later; you never settle or audit.

## The block that ends every card

Start from the skeleton in your chat packet. Without one, copy the sport's template from [research/external/templates/](templates/) on the main branch; its FACTS rows are the required fields for that sport.

```text
<!-- BEGIN ONECHAT_V1 <MINI_KEY>-G0001 -->
format: ONECHAT_V1
card_key: <MINI_KEY>-G0001
sport: Basketball
competition: <exact competition>
home: <home side>
away: <away side>
scheduled_start: 2026-11-20T19:05:00+09:00
request_at: 2026-11-20T15:02:00+11:00
research_start_at: 2026-11-20T15:03:00+11:00
research_end_at: 2026-11-20T16:10:00+11:00
not_started_source: https://<page that showed the game had not started>
not_started_observed_at: 2026-11-20T16:05:00+11:00
outcome_exposure: NONE
sensitivity_flips: NONE

PICKS
label,family,side,line,p,lean,centre,availability_basis,result_source
L1,WINNER,HOME,,0.61,,,NONE,https://<result page>
L1,WINNER,AWAY,,0.39,,,NONE,https://<result page>
L2,HANDICAP,HOME,-3.5,0.52,,4.1,NONE,https://<result page>
L2,HANDICAP,AWAY,3.5,0.48,,-4.1,NONE,https://<result page>
L3,TOTAL,OVER,158.5,UNPRICED,LEAN,,UNMEASURED,https://<result page>
L3,TOTAL,UNDER,158.5,UNPRICED,,,UNMEASURED,https://<result page>

FACTS
side,field,value,source,observed_at
HOME,season_games,12,https://<page>,2026-11-20T15:20:00+11:00
HOME,key_absences,MISSING,no injury report is published for this league,
...
<!-- END ONECHAT_V1 <MINI_KEY>-G0001 -->
```

**Header.** Every time carries its offset. `outcome_exposure` is `NONE` or a plain sentence of what you saw. `sensitivity_flips` (v29.5) is `NONE` or the labels whose side flips under a scenario the card prints, such as `L1;L2`.

**PICKS.** One label per supplied line, one row per side.

| Column | What to write |
|---|---|
| family | WINNER, HANDICAP, TOTAL, TEAM_TOTAL, PERIOD, CORNERS, PLAYER or OTHER |
| side | HOME or AWAY (winner, handicap); OVER or UNDER (totals); DRAW where a draw is a result |
| line | The supplied line. A handicap is written from each side: HOME -3.5 and AWAY 3.5. Empty for a winner |
| p | A number strictly between 0 and 1, or UNPRICED on every row of the line |
| lean | Empty, or LEAN on one side of an UNPRICED line |
| centre | Your expected value: the total for a totals line; that side's expected margin for a handicap. Empty if you have none |
| availability_basis | NONE (no absence matters), MEASURED (a sourced with-and-without effect), UNMEASURED (it matters and you could not measure it) |
| result_source | The page that will publish the settling figure, or NONE_FOUND |

**FACTS.** One row per side for every required field of the sport (the template lists them). An observed value needs its page and the time you read it, and that time falls between `research_start_at` and `research_end_at`. A value you could not find is `MISSING` with the reason in `source`; never fill it with a league average.

## Before you hand over a card (v29.2)

Check every line of the block against this list. A card that fails any of them is refused and **cannot be fixed
after the game starts**, so check before you push.

1. **Every `source` in FACTS is one `https://` address and nothing else.** No words before or after it, no two
   addresses, no "same venue as last game / https://…". A value you did not read on a page — your own choice, an
   assumption, a scenario, "no adjustment" — is not an observed value: write `MISSING` as the value and put the
   reason in `source` (for example `MISSING,no adjustment made: no measured absence effect,`).
   *Refused 18 Nov (NBA POR @ MIN) and 22 Nov (NBL Brisbane v Sydney, `ANALYST_UNMEASURED_SCENARIO`).*
2. **Every PICKS label has all its sides**: HOME and AWAY, OVER and UNDER, YES and NO, or HOME, AWAY and DRAW. A
   requested "Lakers -4.5" (Lakers at home) is one label with two rows, `HOME,-4.5` and `AWAY,4.5`.
   *Refused 22 Nov (NHL CBJ @ TOR).*
3. **A winner row's `line` is empty.** Never `ML`.
4. **`not_started_source` is the `https://` address of the page that showed the game had not started**, and
   `not_started_observed_at` is filled and falls between `research_start_at` and `research_end_at`. **From v29.9
   (SEAL-COND-v1)**, if no permitted page shows live match status, write `NONE_FOUND`: the card can still be sealed
   provided your research ended before the scheduled start. It is then timed from the scheduled start, never from a
   later actual start, so finish and hand over before the scheduled time. If you begin after the scheduled start (requests
   may come late, and games often start late), open the official live page or match centre first. If it shows the
   game has not begun, research and hand over as usual: the card is a full game and counts if it is sealed before the
   first play. If play has begun, say so and stop.
   *Refused 20 Nov (CSL soccer, research began one minute after kick-off).*
5. **The labels, families, sides and lines match the registered request exactly.**

If you push to the drop branch: push a draft to `drops/check/<CARD_KEY>.md` first. It is checked exactly as a seal
would be and nothing is published. A red check lists every reason; fix them and check again. Then push the card to
`drops/cards/`. If a real card comes back red, it was not sealed: fix it and push the corrected card as a new file
(`drops/cards/<CARD_KEY>-fix1.md`) before first play. A sealed card is final.

## If you register the request yourself (drops, v29.2)

When you push a game's `CONTRACTS.csv` to `drops/requests/<CARD_KEY>/` yourself, it is checked by the same rules
as the card, so a request that registers can always be carded:

- **Both sides of every line, one row each, under one label.** A request is refused if any label has only one side.
- **A moneyline is `WINNER` with `line` empty**; `ML` may appear only in `request_excerpt`. A non-number in `line`
  is refused with that reason.
- **One contract, one label.** Where no draw is possible (basketball; ice hockey including overtime and the
  shootout; baseball including extra innings; tennis), "Side ML", "Side -0.5" and "Other side +0.5" all settle as
  "Side wins". Register them once, as one `WINNER` label with a `HOME` row and an `AWAY` row (line empty), each row
  keeping its own excerpt from the request:

  ```text
  L1,WINNER,AWAY,,FULL_GAME,FINAL_SCORE,INCLUDE_OT_SO,games,Americans -0.5,,UNAVAILABLE:NO_FROZEN_SPORTING_BASELINE
  L1,WINNER,HOME,,FULL_GAME,FINAL_SCORE,INCLUDE_OT_SO,games,Crunch -0.5,,UNAVAILABLE:NO_FROZEN_SPORTING_BASELINE
  ```

  A second label for the same contract is refused. Where a draw is possible (soccer, or hockey settled on
  regulation time), "A -0.5" and "B -0.5" are two different contracts and stay two labels.
- A handicap's two lines are equal and opposite (`HOME,-1.5` and `AWAY,1.5`); a total's two rows carry the same line.
  Two different spreads in one request ("Aktobe +4.5" and "Torpedo -3.5") are two contracts: two labels, each with
  both sides (`L1` HOME +4.5 / AWAY -4.5 and `L2` AWAY -3.5 / HOME +3.5), never one label with both numbers.
  *Refused 22 Nov (Aktobe U20 v Torpedo U20: one label held +4.5 and -3.5, so no card could pass).*

## Research rules (v29.5)

Owner order of 29 November 2026, from the audit of P-704 to P-716
([audit](../verification/mini_import_P-704_P-716_2026-11-29-1/AUDIT_REPORT.md)). Each rule says which loss it comes from.

1. **StatMuse first for statistics (STATMUSE-PRIMARY-v1).** For the NBA, WNBA, NFL, college football (CFB), NHL, MLB
   and the soccer StatMuse FC covers, take every statistical figure from StatMuse first. StatMuse FC covers the top
   European leagues and competitions: Premier League, La Liga, Serie A, Bundesliga, Ligue 1 and the UEFA club
   competitions. The figures are:
   - season and last 5, 10 and 20 scoring for and against, and game logs;
   - rest days and back-to-backs from the StatMuse schedule;
   - pace and offensive and defensive ratings;
   - with-and-without splits and player season and recent averages.

   Use the game page (`https://www.statmuse.com/<nba|wnba|nfl|cfb|nhl|mlb|fc>/game/...`) or an `ask` answer, and put
   its exact address in FACTS. Check every answer's dates and scope: season, regular season or playoffs, and the team
   asked about. Use another permitted source only when StatMuse has no such figure, the page fails or its answer
   conflicts with an official page; name the substitute and the reason on the card.

   Official league and club pages stay the authority for the schedule and start time, injury reports and lineups,
   the not-started page and the result source. StatMuse has no college basketball pages, so NCAAB keeps its current
   routes. StatMuse is `ALLOWED` for every reader (checked 29 November 2026); recheck it with the do-not-open list
   like any other host.
2. **Availability is sized, or the line is not priced (AVAIL-SIZE-v1).** This is the standing rule that research moves
   the forecast its way, applied to absences. A player listed OUT, doubtful or questionable counts if he or she is:
   - among the team's top five by minutes (basketball);
   - a top-six forward, a top-four defender or the starting goalie (ice hockey);
   - the quarterback or a top-three skill player (American football);
   - the starting pitcher or a top-four bat (baseball);
   - a regular starter (soccer).

   For each such player:
   - **Measure it** where you can: use the team's own games this season with and without the player (a StatMuse
     with-and-without answer). Require at least three games without, and shrink the difference towards zero by
     n/(n+5) for n games. Move the centre by that amount and mark the line `MEASURED`.
   - **If it cannot be measured,** run this stress case: remove the player's season points (goals) per game, with
     half of it replaced. If that case flips which side your number favours, write the line `UNPRICED` on both sides
     (you may mark one side `LEAN`). Do not price it as if the player plays. If it does not flip the side, price it,
     mark the line `UNMEASURED` and state the stress result.

   *From P-716 (76ers +13.5 at 0.644 without Brown, Embiid and James; the card's own −10 case flipped it; lost by 38)
   and P-715.*
3. **Availability is read in the last three hours (AVAIL-LATE-v1).** This applies in leagues with an official injury
   or lineup report: NBA, WNBA, NFL, NHL goalies and lineups, and MLB lineups. Research availability from the latest
   report published in the three hours before the scheduled start. If the request arrives earlier, or its date is
   wrong by more than six hours, register it, then research and seal the card in that window. The card must still be
   sealed before the first play, and research is never hurried. *From P-711: sealed 24 hours early; the four Knicks
   listed doubtful or questionable were all ruled out before tip.*
4. **Say when a lean flips (SENS-FLIP-v1).** Sometimes a scenario printed on the card flips which side a line
   favours. List those labels in the block header, `sensitivity_flips: L1;L2` (or `NONE`), and say why in the opening
   paragraph: `SENSITIVITY_FLIPS: L1 (−10 points for PHI), L2 (league prior only)`. Back-to-back and rest scenarios
   count. A listed line keeps its numbers and is scored, but it is not ranked (RANK-v5, below). *From P-705, P-709,
   P-715 and P-716: all four flipped under their own printed scenarios, and all four lost.*
5. **The full card stays in the mini (CARD-RETAIN-v1).** The mini you return is a mini-log-10 file holding every
   card's full bytes, its `ONECHAT_V1` block included. A summary table or a list of percentages is not a mini and
   cannot be imported. If the drop or seal cannot be made, put the finished card in the mini at once and say so.
   *From T0949A G0002 (Pacers @ Bulls): only rounded percentages survive, so it has no canonical ID.*
6. **Check a handicap's sign before registering (SIGN-CHECK-v1).** This applies when you register the request
   yourself. Sometimes a handicap gives the plus line to the side your first look shows is the clear favourite, by
   more than the line. Ask the owner to confirm the sign before registering. Register exactly what the owner
   confirms; never correct it yourself. *From P-710 (Illinois +26.5 against Western Kentucky).*
7. **Cycle through sources (SRC-CYCLE-v1, owner order 1 December 2026).** If a source does not give you a figure, do not
   stop there or write `MISSING`. First open that source's own linked pages: a report links its scorecard, and a
   scorecard links its commentary or play-by-play. Then work down the sport's source order in SOURCES (SRC-CYCLE-v1).
   Try any site, including one that refused before: check its rules at that moment. If it refuses AI agents, note
   that and move to the next; never get round a refusal. Write `MISSING` only when the order is exhausted, and name
   the sources you tried and what each answered.

**How lines are ranked (RANK-v5, SEL-2026.11.29-v5).** Owner order of 29 November 2026. For a request made on or
after 30 November 2026 (AEDT), the repository ranks the favoured side of each priced line by its probability given a
decision (your p divided by the sum of the line's priced sides), highest first. A line is not ranked when that
probability is below 0.55 (no direction), or when it contradicts your own centre, contradicts another of your lines,
has no result page, or is listed in `sensitivity_flips`. An unranked line keeps its numbers, is scored like every other
line and is marked `RANK_EXCLUDED`. A card may have one ranked line or none. Requests made earlier keep the previous
ranking (highest stated p first, every priced line), so no earlier rank changes.

## What happens to the card

The owner's repository reads the block as written. It refuses a block that is incomplete or does not add up, and tells the owner why. It never changes a number. It computes the comparison itself: your numbers on the supplied lines against a constant 0.5, game by game, and ranks your lines by your own numbers (RANK-v5 above). The test is described in the [plan](EVALUATION_PLAN_v29.0.md); it can show an advantage as soon as the evidence is strong enough, and does not get easier to pass by being checked often. It also notes, without changing anything, a number within 5 points of 0.5, a number that sits on the wrong side of your own centre, a priced line with an unmeasured absence, a plus handicap and (v29.2) lines whose prices contradict one another (a higher Over more likely than a lower one, a harder handicap more likely than an easier one), so those can be tested on results. A check drop warns you about contradicting lines before you seal.

**Kit row (v29.2).** Each game in the packet names the kit row its competition reaches. Pass that exact key to the kit. If the packet says the game falls to a family prior, say so on the card, or name the row that is this competition and why.

A card counts when all of your research (start, the not-started check, every fact and the end) happened before the first play, you saw nothing of the outcome, and the owner sealed it before the first play (GitHub's own push time is the proof). Research is never hurried to beat a start: a card that misses it is kept as research and simply does not count.

## Not allowed

Odds, prices, bookmakers, line movement, tips or anyone else's prediction, anywhere. Invented figures, invented player effects, or a source you did not open. Settling, grading or auditing a game. Changing a card after its game has started.

## Original request and learning data

The owner freezes the supplied request and contract definitions before research. Your card must match those labels, families, sides and lines exactly. Keep period, endpoint, units, action and native event identity consistent with that request. The operator freezes any league comparator; do not construct it in the chat. In FACTS, include the template's L20, venue, travel, opponent strength, method, measured availability effect and adjustment basis. MISSING with a reason is valid. Keep raw histories and player observations in the existing LEARNLOG packet schemas when available. Do not retrieve later outcomes to fill pregame gaps.
