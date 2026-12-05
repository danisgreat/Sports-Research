# LATE-GRACE-v1: the first 15 minutes after the listed start are normal — 5 December 2026

Owner order of 5 December 2026: "sometimes games start later than the official start time, especially in the NBA, like
today's 76ers game started like 15 minutes after 11:00 am … so add a rule that pre game research can go on up to 15
minutes past the official start time, and this should be treated as a normal thing."

Scoring version SCV-2026.12.05-v23. The method, control revision, prompt suite and selection rule are unchanged. No
statistic, selection rule, kit or card format changes (FREEZE-v2 holds).
[Plan amendment](../../external/EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-05.md).

## What was changed

| Where | Change |
|---|---|
| [ml/one_chat.py](../../../ml/one_chat.py) | `START_GRACE_MINUTES = 15` and `late_grace()`. In `score`, a game timed from its scheduled start (FIRSTPLAY-PROXY-v1) is timed from that start plus 15 minutes when the card's not-started page was read at or after the scheduled start. New summary field `games_first_play_late_grace` |
| [ml/one_chat_ops.py](../../../ml/one_chat_ops.py) | The chat packet from `one-chat prepare` states the rule |
| [ml/drop_seal.py](../../../ml/drop_seal.py) | The seal note for a seal inside the window names the rule |
| [ml/tests/test_scv23_late_grace.py](../../../ml/tests/test_scv23_late_grace.py) | Eight tests (below) |
| RUNBOOK §7, RULES_REFERENCE, CHANGELOG, CURRENT_STATE, VERSIONS.csv | The rule and the scoring version |

One unrelated repair rides along. Two tests read today's clock: `test_omitting_a_sealed_intake_is_not_assessable`
(ml/tests/test_forecast_integrity.py) and `test_an_unsettled_earlier_game_holds_back_later_games_until_it_settles`
(ml/tests/test_one_chat.py). From 4 December 2026 their unsettled 20 November game passed the 14-day settlement deadline,
so both failed on `main` with or without this change. Each now passes a fixed `as_of`; what they check is unchanged.

Not changed: the card format, `check()` (a `NONE_FOUND` card must still end its research before the scheduled start),
`timing_label`, the seal itself and the brief v30.0, whose late-start wording already allows working past the listed time.

## What the tests show

- Research to 8 minutes past the start, a not-started page read at 6 minutes, a seal at 10 minutes: the game counts.
- The same card sealed at the fifteenth minute: it does not.
- Research past the start with the only not-started page read before it: timed from the scheduled start, as before.
- A card finished before the scheduled start: timed exactly as before.
- A captured first play earlier than the seal: the game does not count, inside the window or not.
- A captured first play later than the seal: the game counts, as it always did, and is not reported as a window game.
- `late_grace` gives 15 minutes, nothing for an observation one second before the start, nothing for `NONE_FOUND`.
- The seal note names the rule inside the window and not outside it.

## Effect on the cards already sealed (owner decision: count them)

Asked on 5 December 2026 whether the rule should also apply to games already sealed, the owner chose "Count the 7 as
well". All 29 sealed cards were scored twice on the same inputs (a fresh `one-chat intake --from-seals`, all four outcome
files, the same `--as-of`), once with the rule and once without. [RESCORED_GAMES.csv](RESCORED_GAMES.csv) ·
[SUMMARY_BEFORE_AFTER.csv](SUMMARY_BEFORE_AFTER.csv).

| Game | Sport | Not-started page read | Research ended | Sealed |
|---|---|---|---|---|
| Indiana Pacers v Houston Rockets, 19 Nov | Basketball | 0.8 min after the listed start | 2.8 min | 6.1 min |
| New Orleans Pelicans v Detroit Pistons, 19 Nov | Basketball | 0.8 min | 4.5 min | 6.2 min |
| Los Angeles Lakers v Utah Jazz, 19 Nov | Basketball | 10.8 min | 12.4 min | 14.3 min |
| Illawarra Hawks v Adelaide 36ers, 19 Nov | Basketball | 1.6 min | 6.1 min | 8.3 min |
| Melbourne Stars Women v Melbourne Renegades Women, 22 Nov | Cricket | 0.5 min | 1.6 min | 2.7 min |
| COL Avalanche v MTL Canadiens, 26 Nov | Ice Hockey | 4.6 min | 4.8 min | 6.0 min |
| POR Trail Blazers v SA Spurs, 26 Nov | Basketball | 8.6 min | 8.6 min | 9.7 min |

All seven were `POST_START` before and are eligible now. No other game changes.

| | Before | After |
|---|---|---|
| Games in the sequence | 13 | 20 |
| Mean advantage per game (Brier, against 0.5) | −0.0217 | −0.0118 |
| 95% lower bound | −0.335 | −0.220 |
| e-value (threshold 20) | 0.786 | 0.778 |

The verdict does not change: no advantage is shown. The mean is still below zero.

## Limits

- **These seven results were known when the rule was made.** The 15 minutes came from the owner's observation of an NBA
  start on 5 December, not from these games, but the games entered the test after their results. The table above keeps
  both counts so either can be read.
- **The window rests on the card's own not-started observation.** Play could begin between that observation and the
  seal: 1 to 6 minutes for these seven. The cricket match is the weakest: its page was read 0.5 minutes after the listed
  start and the seal came 2.7 minutes after it. A first-play capture at settlement closes the gap and always wins; none of
  the seven has one.
- **Run in the cloud session.** The run reported 111 custody problems, the same with and without the rule: 98 are result
  captures kept outside the repository (not present in this session), 8 are registered requests with no card or
  disposition in the intake, and 5 arise because the fresh intake was written outside the repository. So the run's label
  is `NOT_ASSESSABLE` both times, and the figures above are a comparison, not the registered result. The registered
  result is the owner's next `one-chat score` with the captures in place.
- The request registered on 5 December for 76ers @ Hawks (`MINI20261205T1100A-G0001`) has no card. It carried the wrong
  date, and the research was stopped at the listed time, which is what this rule now prevents.
