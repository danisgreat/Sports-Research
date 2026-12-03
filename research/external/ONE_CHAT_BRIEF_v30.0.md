# One chat, one game: the brief for a research chat (ONE-CHAT-v3, v30.0)

v30.0 (CR-2026.12.03-R1, owner order of 3 December 2026, from the [audit of 3 December 2026](../verification/audit_2026-12-03-1/AUDIT_REPORT.md)).
It replaces [v29.5](ONE_CHAT_BRIEF_v29.5.md). What changes for you:

- Each game in your packet comes with a **repository data pack**: both sides' season, last-5, last-10 and last-20 scoring,
  rest days and back-to-backs, the competition average and, where the repository holds the competition, a **reference
  probability for every line**. Start from it.
- The kit is **SR-KIT-v30.0**: upload `sr_kit.py` with `KIT_PARAMETERS_v30.0.csv` and `KIT_CRICKET_PHASES_v30.0.csv`.
- Lines are ranked by **RANK-v6**: only well-researched, calibrated, independent lines become picks, and a card may have none.

Upload this file, `ml/kit/sr_kit.py`, the v30.0 kit parameter files, the do-not-open list and the source list for the game's
sport ([what to upload](README.md)). Up to ten games per chat, one card per game, all in one mini under the MINI_KEY the owner
gives you. The owner registers every request first and gives you a **chat packet**: each game's request, its data pack and
its **card skeleton**. Copy the skeleton's key, sport, competition, home, away, start and every PICKS label, family, side and
line exactly; fill only the fields marked `FILL` or ending in `?`. Never add, drop or rename a line.

## Part 1. How to forecast (read this every game)

1. **One game at a time, earliest start first.** Note when you begin. During the research, open one page that shows the game
   has not started, and note it and the time. If you see a live or final score, stop and say so under `outcome_exposure`.
   Research is never hurried: a game counts if the card is sealed before its first play.
2. **Start from the data pack.** Copy its figures into FACTS, citing the address of this request's published
   `DATA_PACK.csv` (the packet names it), and check them against an official page where you can. A pack marked `STALE` is
   missing the latest games: research those games yourself. Recent games weigh more than the season, and the season stays in.
3. **Get the decisive facts, both sides.** These decide whether a line can be a pick at all (`THIN_RESEARCH`):
   - basketball: who is out (`key_absences`), season and last-10 scoring for and against, rest days;
   - ice hockey: the same, plus the confirmed starting goalie;
   - soccer and the football codes: who is out, season and last-10 scoring for and against;
   - baseball: the confirmed starting pitcher and his ERA, season and last-10 runs for and against;
   - cricket: who is out, last-5 first-innings scores, the venue's first-innings average;
   - tennis: surface Elo, last-10 win share, matches in the last 14 days.
   Availability comes from the latest official report or team news; in leagues that publish one (NBA, WNBA, NFL, NHL goalies,
   MLB lineups) read the latest report published in the three hours before the start (AVAIL-LATE-v1). Write `MISSING` with
   the reason only after working down the sport's source order (SRC-CYCLE-v1). Never get round a site that refuses AI agents.
4. **Move the reference only with sized, sourced research.** The reference is arithmetic on both sides' last 20 games; your
   research adds what it cannot see:
   - a **measured absence**: the team's own games this season with and without the player, at least three without, the
     difference shrunk by n/(n+5); mark the line `MEASURED` (AVAIL-SIZE-v1);
   - an absence you **cannot measure**: if removing the player's scoring (half replaced) flips your side, write the line
     `UNPRICED` (you may mark a `LEAN`); otherwise price it `UNMEASURED` and state the stress result. An `UNMEASURED` line is
     never ranked;
   - a confirmed starter, goalie or pitcher, rest and travel: move by what the figures show, and say by how much.
   A move of more than 0.06 from the reference on a line that is not `MEASURED` is kept and scored but not ranked
   (`UNSUPPORTED_DEPARTURE`). Without a reference, run the kit on your own centre and say what you moved.
5. **Price both sides of every line** from one centre (the kit row the packet names), so every line agrees with every other.
   A number near 0.50 says you have no direction: write it as it is. Name in `sensitivity_flips` every line whose side flips
   under a scenario your card prints (SENS-FLIP-v1); those lines are not ranked.
6. **Name the result page** for each line, or `NONE_FOUND` (that line is not ranked).
7. **Hand the card over as soon as it is finished**, before the next game, with the full card kept in the mini
   (CARD-RETAIN-v1). A sealed card is final.

**How lines are ranked (RANK-v6, SEL-2026.12.03-v6), for requests from 4 December 2026 (AEDT).** The repository turns your
number on each favoured side into a calibrated chance: on a line with its own settled record (for example soccer first-half
Over 0.5) it keeps 0.40 of your departure from that line's win rate; on any other line it keeps 0.74 of your departure from
0.50. Both factors were measured on the settled cards. A line becomes a pick only when that chance is at least 0.58, the
card has its decisive facts, no absence was priced unmeasured, the line is not flagged by your own checks, its sport and family
have not lost more than they won as picks, and no higher pick already uses the same driver (the margin, the score or the
corners). A card may have one pick or none, and that is a good outcome when the evidence is thin. Every line is still scored.

**Not allowed.** Odds, prices, bookmakers, line movement, tips or anyone else's prediction, anywhere. Invented figures,
invented player effects, or a source you did not open. Settling, grading or auditing a game. Changing a card after its game
has started.

## Part 2. The block that ends every card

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

## Part 3. Before you hand over a card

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

### If you register the request yourself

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

### Signs and the original request

If a handicap gives the plus line to the side your first look shows is the clear favourite, by more than the line, ask the
owner to confirm the sign before registering (SIGN-CHECK-v1); register exactly what the owner confirms. The owner freezes the
supplied request, its contract definitions and the frozen reference before research. Keep period, endpoint, units, action and
native event identity consistent with that request. Do not retrieve later outcomes to fill pregame gaps.

## What happens to the card

The repository reads the block as written, refuses one that is incomplete or does not add up (and says why), and never changes
a number. It scores every priced line against 0.5 and against the frozen reference, game by game
([plan](EVALUATION_PLAN_v29.0.md), [v30.0 amendment](EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-03.md)), and ranks the lines by
RANK-v6. A card counts when all of its research happened before the first play, nothing of the outcome was seen, and the owner
sealed it before the first play (GitHub's own push time is the proof).
