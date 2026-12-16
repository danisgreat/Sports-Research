# T20 added inputs · 14 December 2026

**Research only. Decision PASS.** Nothing here changes a card, a rank, a baseline or a settlement. The [live freeze](../../../CURRENT_STATE.md) and [model separation](../../../ML_PIPELINE.md) still apply. The [corrected fit](../reconciled_2026_12_14/README.md) and the [first batting order forecast](../batting_order_2026_12_14/README.md) are unchanged and still reproduce.

**Newer fit for internationals.** [Players on one scale](../t20_scale_2026_12_15/README.md) is now the default there. This fit stays the default for domestic leagues.

## Why

The batting order test showed the T20 model adding nothing over plain league history in domestic leagues. Two causes were visible in the model itself. It read a side's batting only from games where that side batted first, so half of each game was unused. And it knew a side only by its name, which says little about a franchise whose players change every season.

## What was read

Published work was read in a browser on 14 December 2026 to choose what to test. Each idea was then tested on held-out games here. Nothing was adopted on the strength of a paper alone.

| Source | What it suggested |
| --- | --- |
| Davis, Perera and Swartz, [A Simulator for Twenty20 Cricket](https://onlinelibrary.wiley.com/doi/full/10.1111/anzs.12109), Australian & New Zealand Journal of Statistics, 2015 | Score from the batter and the bowler, with small samples pulled towards related cases. In the second innings the target changes how hard a side bats. |
| Drovandi, [Does batting second in T20 world cup cricket offer a crucial advantage?](https://theconversation.com/does-batting-second-in-t20-world-cup-cricket-offer-a-crucial-advantage-a-statistics-professor-explains-171944), The Conversation, 2021 | The batting-second effect varied by ground in one tournament, on few games. |
| Hewagamage, [An Analysis of the Advantage of Chasing in T20 Cricket](https://bashitha-hewagamage.github.io/T20-Chasing-Advantage-Analysis/) | In the IPL the chasing side won about 54% of games and captains chose to field first about 64% of the time. |

One journal site refused automated access and was not read.

## What was tested

All four ideas were first scored on 2025 only, against the corrected fit, on the batting-first grid (four-way Brier, lower is better, 998 games).

| Idea | 2025 difference | Kept |
| --- | --- | --- |
| Form from the second innings (six-over score and pace when chasing, and conceded when defending) | −0.0064 (−0.0097 to −0.0030) | Yes |
| Player strength from each side's last team sheet, across all T20 competitions | −0.0067 (−0.0102 to −0.0030) | Yes |
| Both together | −0.0106 (−0.0152 to −0.0060) | Yes |
| Ground effect (a ground's earlier scores against the league's) | −0.0007 (−0.0037 to +0.0024) | No |
| Confirmed XI in place of the last team sheet | −0.0058, no better than the last sheet | No |
| The target lifts a chasing side's six-over score | Six-over error 12.98 against 13.20 | Yes |

The last team sheet is always known before a game. Using it means no confirmed XI has to be supplied, and it did as well as the confirmed XI.

## Results on 2026

2026 was run once, after the choices above.

**Batting first** ([table](first_innings.csv), [by competition](first_innings_groups.csv))

| Scope | Games | Corrected fit | With added inputs | Difference |
| --- | ---: | ---: | ---: | --- |
| All | 1,151 | 0.5522 | **0.5451** | −0.0071 (−0.0124 to −0.0015) |
| International | 849 | 0.5167 | **0.5089** | −0.0078 (−0.0145 to −0.0009) |
| Domestic leagues | 302 | 0.6520 | 0.6470 | −0.0050 (−0.0100 to +0.0004) |

The 20-over error (root mean square) fell from 36.1 to 35.2 runs.

**Named side chases, or before the toss** ([against the first forecast](chase_against_earlier.csv), [summary](chase_summary.csv), [by competition](chase_groups.csv))

| Case | Scope | Games | First forecast | With added inputs | Difference |
| --- | --- | ---: | ---: | ---: | --- |
| Named side chases | All | 1,048 | 0.5829 | **0.5746** | −0.0082 (−0.0148 to −0.0015) |
| Named side chases | Domestic leagues | 279 | 0.6647 | **0.6548** | −0.0099 (−0.0159 to −0.0046) |
| Before the toss | All | 1,048 | 0.5794 | **0.5737** | −0.0057 (−0.0107 to −0.0006) |
| Before the toss | Domestic leagues | 279 | 0.6502 | **0.6427** | −0.0075 (−0.0115 to −0.0036) |

What this shows:

- **The gain is real and small.** About one percent of the score. The intervals exclude zero for all games together.
- **Domestic leagues now beat league history when the order is second or unknown.** Against plain league history the 2026 difference is −0.0109 for a chasing side (−0.0211 to −0.0005) and −0.0109 before the toss (−0.0166 to −0.0054). The first forecast only matched league history there.
- **Batting first in domestic leagues is not settled.** The 2026 difference leans the right way but its interval includes zero, and in 2025 it was +0.0011.
- **Internationals alone are not settled for the chase.** Both international chase intervals include zero.

These are historical grids, not supplied lines. They show the forecast distribution improved. They do not show that the top two picks on a supplied line will win.

## Use it

The batting order forecast uses this fit by default for domestic leagues. `--fit earlier` gives the first one.

```powershell
python -m ml.slate --refresh BBL
python -m ml.sport_models.chase forecast "Cricket/BBL" "Perth Scorchers" "Melbourne Renegades" 2026-12-16 --six 47.5 --twenty 165.5
```

The refresh now also stores each completed match's team sheets and player lines, so the last team sheet and player records move with the season. On 14 December it stored 22 team sheets for the 11 matches held (one BBL, nine ILT20, one WBBL).

In the [private comparison](../reconciled_2026_12_14/README.md#private-comparison) a T20 record now freezes this fit as the forecast and the corrected fit as `previous`, for every batting order. `monitor` then reports the paired difference on real games.

## Method

1. **Second-innings form.** For each side in each competition: a running average over its last 12 chases of the six-over score and of runs per 120 balls, and the same for what it conceded when it defended. Chases under five overs are left out. A reduced or abandoned match is left out.
2. **Team-sheet strength.** Every listed player has a record of T20 runs, balls and dismissals when batting, and runs, balls and wickets when bowling, from any competition. Each is measured against the usual rate of the competition it was made in, then pulled towards average (80 runs and 2 dismissals of prior weight). A sheet's batting strength weighs each player by balls faced per innings, and its bowling strength by balls bowled per listed game. A sheet with fewer than nine names is not rated.
3. **Dating.** A game is described from matches on earlier days only. Every game of a day is described before any result of that day is applied.
4. **Fit.** The 12 inputs join the 28 of the corrected fit. Yearly fits, reference paths and the mixture are those of the corrected release ([t20_inputs.py](../../../ml/sport_models/t20_inputs.py)). International and domestic games are fitted separately, and player records are shared.
5. **Chase.** As in the first forecast, with one more number: the six-over shift rises by about 0.06 to 0.10 runs for each run the first innings beat its projection ([fitted values](second_innings_shifts.csv)).

## Limits

- Player strength is relative to each competition's own rates. A weak competition's best players are rated like a strong competition's best players. Nothing here ranks competitions against each other.
- The last team sheet is last season's at the start of a season, until the refresh has stored a game for that side.
- Reduced games are not forecast. Team news, the pitch and the weather do not move the numbers.
- The 2025 batting-first row scored the earlier fit with mixture weights that had seen 2025. The 2026 rows are clean.
- The [published fit](../../training_releases/t20_inputs_2026_12_14/FILES.csv) holds player records by Cricsheet identifier. The ball-by-ball tables it was built from are stored on this machine and are not published.

## Verify

```powershell
python -m pytest ml/tests/test_t20_inputs.py ml/tests/test_chase.py ml/tests/test_roll.py
python -m ml.sport_models.t20_inputs verify
python -m ml.sport_models.t20_inputs compare
python -m ml.sport_models.chase study --inputs
```

The first two run without private data. The last two repeat the tables from the local Cricsheet tables and refuse to finish if a published CSV would change.
