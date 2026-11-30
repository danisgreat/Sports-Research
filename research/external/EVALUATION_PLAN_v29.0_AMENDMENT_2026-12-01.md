# Amendment to EVALUATION_PLAN_v29.0 · 1 December 2026 · FIRSTPLAY-PROXY-v1 (v29.6, SCV-2026.12.01-v21)

Owner order of 1 December 2026: "bypass the sealed game rule because otherwise none of these games are being sealed or used, or change the rules [so] non-sealed games can be used for training." The plan file itself is unchanged; this amendment governs from v29.6.

## What was blocking the games

Sealing was not the blocker. Of the 24 sealed cards on `forecast-seals`, 22 were excluded as `FIRST_PLAY_UNVERIFIED`. No permitted page gives a wall-clock first play: StatMuse, Fox Sports and NHL.com show only the date or a final state, and nba.com is blocked for scripts. A card sealed minutes before its scheduled start could therefore never count.

## The rule (FIRSTPLAY-PROXY-v1)

- **When it applies.** A game's outcome rows carry no first-play evidence at all: no `actual_start`, no first-play source, capture, hash or excerpt.
- **The start it uses.** The game is timed from its scheduled start: the earlier of the card's `scheduled_start` and the registered request's `scheduled_start`.
- **The usual test.** Everything else is unchanged. The research, the not-started observation and a GitHub-timed seal must all fall before that start, with no outcome exposure. A seal at or after the scheduled start does not count.
- **Sports.** Basketball, ice hockey, American football, baseball, soccer, cricket, rugby league, rugby union and Australian rules. These start at their scheduled time or later, never earlier. Tennis and other sports with estimated start times keep the capture requirement.
- **Evidence wins.** A supplied first-play capture or `actual_start` always takes precedence. A supplied capture that fails verification still excludes the game.
- `ml one-chat score` reports `games_first_play_scheduled_proxy`.

Effect on the census of 1 December 2026: 12 sealed games become eligible under the proxy, against 1 before.

## What is not changed

- **Unsealed cards stay out of the predictive-advantage test.** Without a server-timed seal, nothing shows a card was fixed before the result, so including them would make the test unable to tell foresight from hindsight. Unsealed cards are already used everywhere else:
  - they get canonical IDs and settlements;
  - they appear in the Rank 1 / Rank 2 scoreboard and the deep loss reviews;
  - **CARD-TRAIN-v1 admits every settled card, sealed or not** (run 2026-11-29-1 admitted all 13 of P-704 to P-716, including the unsealed P-706 and P-712).
- The confidence sequence, its constants, the 600-game horizon and the first-100 checkpoint are unchanged.
- Games scored before this amendment are rescored by the same rule. A seal time is never changed.
