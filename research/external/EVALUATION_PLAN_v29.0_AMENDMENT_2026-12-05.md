# Amendment to EVALUATION_PLAN_v29.0 · 5 December 2026 · LATE-GRACE-v1 (SCV-2026.12.05-v23)

Owner order of 5 December 2026: "sometimes games start later than the official start time, especially in the NBA, like
today's 76ers game started like 15 minutes after 11:00 am … so add a rule that pre game research can go on up to 15
minutes past the official start time, and this should be treated as a normal thing."

The plan file itself is unchanged; this amendment governs from SCV-2026.12.05-v23. The method, kit, selection rule and card
format are unchanged (FREEZE-v2 holds).

## What prompted it

On 5 December 2026 the request for 76ers @ Hawks was registered about two minutes before the listed start. The research
was stopped at the listed time and no card was written, although the game began about 15 minutes later. The rule of
22 November 2026 already let a card be researched and sealed after the scheduled start, but two things stood in the way:

- nothing said that working past the listed time is ordinary, so the research was stopped;
- such a card was counted only when settlement captured the actual first play. No permitted page gives a wall-clock
  first play for most games ([amendment of 1 December](EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-01.md)), so the game
  fell back to its scheduled start and the card was read as sealed after it.

## The rule (LATE-GRACE-v1)

- **Working past the listed time is normal.** Research and the seal may run up to **15 minutes** past a game's scheduled
  start. The research is not stopped, hurried or flagged for it, and the card is a full game log.
- **What the card must show.** Once the research passes the scheduled start, the not-started page is opened again and
  that later time is written in `not_started_observed_at`. If the page shows play has begun, the research stops and the
  card says so under `outcome_exposure`.
- **How it is timed.** Where a game is timed from its scheduled start ([FIRSTPLAY-PROXY-v1](EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-01.md):
  no first-play evidence on any outcome row), that start is moved 15 minutes later for a card whose not-started page was
  read at or after the scheduled start. The usual test then applies to the moved start: the research, the not-started
  observation and a GitHub-timed seal all fall before it, with no outcome exposure. A seal at or after the fifteenth
  minute does not count.
- **Evidence wins.** A supplied first-play capture or `actual_start` always takes precedence, as before. A game whose
  captured first play is earlier than the seal does not count, inside the window or not. A game whose captured first
  play is later than the seal counts however late it began (rule of 22 November 2026).
- **No observation, no window.** A card whose only not-started observation is from before the scheduled start is timed
  from the scheduled start, as before. So is a `NONE_FOUND` card ([SEAL-COND-v1](../one_chat/RUNBOOK.md)): nothing on
  such a card shows play had not begun, and its research must still end before the scheduled start.
- **Sports.** The same fixed-start sports as FIRSTPLAY-PROXY-v1. Tennis and other sports with estimated start times keep
  the capture requirement.
- `ml one-chat score` reports `games_first_play_late_grace`: eligible games that counted through the window.

## What it does not change

- The scheduled start itself, the registered request and the card format. No field is added.
- Research that begins more than 15 minutes after the scheduled start: the rule of 22 November 2026 still applies (open
  the live page first; the card counts when settlement captures a first play later than the seal).
- The confidence sequence, its constants, the 600-game horizon and the first-100 checkpoint.
- A seal time is never changed.

## Games already sealed (owner decision of 5 December 2026: count them)

Games scored before this amendment are rescored by the same rule. Seven sealed games of 18 to 26 November 2026 meet it:
each card read its not-started page after the listed start and was sealed 3 to 14 minutes after it (five basketball, one
ice hockey, one cricket). The sequence goes from 13 games to 20 and its mean from −0.0217 to −0.0118; the verdict does not
change. These seven results were known when the rule was made
([record](../verification/framework_change_2026-12-05-1/IMPLEMENTATION.md)).

## The remaining gap, stated plainly

The window rests on the card's own not-started observation. Play could begin between that observation and the seal, a
gap of at most 15 minutes and normally one or two. A first-play capture at settlement closes the gap and always wins.
