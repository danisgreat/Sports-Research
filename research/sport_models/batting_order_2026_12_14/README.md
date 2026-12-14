# T20 batting order · 14 December 2026

**Newer fit.** The [added inputs fit](../t20_inputs_2026_12_14/README.md) of the same day improves on this forecast and is now the default. The results below describe the first forecast, which is still available with `--fit earlier` and still reproduces.

**Research only. Decision PASS.** Nothing here changes a card, a rank, a baseline or a settlement. The [live freeze](../../../CURRENT_STATE.md) and [model separation](../../../ML_PIPELINE.md) still apply.

## The gap this closes

A T20 request names a side ("Sixers 1st Innings Runs"), not a batting order. The fitted model only answers "this side bats first". Until now a request was refused unless the named side was confirmed to bat first, and four of the 33 replayed requests depended on an unverified order.

When the named side chases, its innings stops at the target. Across 6,800 normal T20 chases since 2021 the side batting second averaged 129 runs against 150 for the side batting first, and it won 51% of the time. Its six-over score was about 1.3 runs higher. Using the batting-first model for a chasing side therefore puts the 20-over line far too high.

The new forecast handles three cases for the named side.

| Toss evidence | Order | Forecast |
| --- | --- | --- |
| Named side bats first | `first` | The fitted model, unchanged |
| Other side bats first | `second` | The named side's innings, stopped at a target drawn from the other side's first innings |
| Toss not yet held | `unknown` | An equal mix of the two |

## Results

Each test year uses reference scores, yearly fits and second-innings shifts dated before that year. Lines are the quartiles of the reference years (nine line pairs per game: six overs with 20 overs). The score is the four-way Brier on over or under for both lines, so lower is better. Intervals are 95%, from a weekly block bootstrap. 2025 was used to choose the design. 2026 was then run as the test.

**2026 test, 1,048 games**

| Case | Scope | Games | League history | Batting-first model | New forecast | New minus batting-first | New minus league history |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| Named side chases | All | 1,048 | 0.6534 | 0.6455 | **0.5829** | −0.0627 (−0.0775 to −0.0489) | −0.0706 (−0.0878 to −0.0545) |
| Named side chases | International | 769 | 0.6490 | 0.6274 | **0.5532** | −0.0743 (−0.0941 to −0.0556) | −0.0958 (−0.1183 to −0.0751) |
| Named side chases | Domestic leagues | 279 | 0.6658 | 0.6954 | 0.6647 | −0.0307 (−0.0520 to −0.0082) | −0.0011 (−0.0107 to +0.0101) |
| Before the toss | All | 1,048 | 0.6437 | 0.5930 | **0.5794** | −0.0137 (−0.0189 to −0.0088) | −0.0643 (−0.0768 to −0.0531) |
| Before the toss | International | 769 | 0.6400 | 0.5689 | **0.5537** | −0.0152 (−0.0221 to −0.0090) | −0.0864 (−0.1021 to −0.0721) |
| Before the toss | Domestic leagues | 279 | 0.6536 | 0.6597 | 0.6502 | −0.0095 (−0.0179 to −0.0016) | −0.0035 (−0.0084 to +0.0016) |

"League history" is the competition's own earlier innings with no team information. "Batting-first model" is the existing fit applied to the named side whatever the order. Before the toss, each game is scored twice, once for each side.

What this shows:

- **The chase is now calibrated.** For a chasing side in 2026 the batting-first model gave the 20-over over 67.7% on average. It happened 52.5% of the time. The new forecast gave 52.9%.
- **Internationals gain a lot.** Men's and women's T20Is account for nearly all of the improvement over league history.
- **Domestic leagues do not beat league history.** In BBL, IPL, ILT20, CPL, PSL, T20 Blast and WBBL the new forecast removes the batting-order error but is no better than the league's plain history, in 2025 and in 2026. In those leagues a team-specific departure from the league's usual range has not been shown to carry information. [Group results](groups.csv) has every competition.
- 2025 gave the same pattern ([summary](summary.csv)). Before the toss in 2025 the gain over the batting-first model was not distinguishable from zero (−0.0024, −0.0082 to +0.0027).

These are historical grids, not supplied lines. They show that the distribution is right about batting order. They do not show that the top two picks on a supplied line will win.

## Use it

For a quick look at one named side, from the repository root:

```powershell
python -m ml.sport_models.chase forecast "Cricket/Men's T20I" Australia England 2026-12-15 --six 58.5 --twenty 192.5 --order unknown --fit earlier
```

The first team is the side the lines name. The output gives the requested order and all three orders side by side: over, push and under for each line, the four joint cells and the leading pair. For that example the 20-over under is 73.4% batting first, 88.4% chasing and 80.9% before the toss. Use exact model names (`python -m ml.sport_models groups cricket` lists the competitions).

In the [private comparison](../reconciled_2026_12_14/README.md#private-comparison) the toss evidence chooses the order:

- `HOME` or `AWAY`: the side confirmed to bat first, as before. If that is the other side, the named side is forecast as chasing.
- `NOT_YET_HELD`: the toss has not happened. Give a source and observation time showing that, like any other evidence.

A record made with `second` or `unknown` carries `batting_order` and the three orders, and has no earlier model to compare with.

## Method

1. **Both orders from one state.** [chase.py](../../../ml/sport_models/chase.py) repeats the fitted feature rows and adds the reversed order (the chasing side's batting record against the first side's bowling record) from the same earlier games. It refuses to run if its rows differ from the fitted design. The batting-first fit is not changed.
2. **Second-innings shifts.** From earlier chases only: the six-over shift is a plain average. The 20-over shift is a censored fit, because a won chase only shows that the side could reach the target. A share of the first innings' surprise carries into the chase (same pitch). The [fitted values](second_innings_shifts.csv) are small: about +1.4 to +1.9 runs after six overs, and between 0 and +4 runs over 20.
3. **Stopping at the target.** The other side's first innings is drawn from its own forecast. The named side's innings is drawn from its paths. If it would pass the target it ends on the target plus the usual winning-hit margin (0 to 5 runs, from earlier chases). The six-over score is not cut.
4. **Before the toss.** The two orders are mixed equally. A side that wins the toss chooses to bat about 40% of the time, but that applies to whichever side wins, so each side bats first half the time.

## Limits

- Full 20-over innings only. Reduced or interrupted games are excluded and are not forecast.
- An innings that ends inside six overs is not modelled for the six-over line.
- The 20-over shift moved between fits (about 4 runs in one part and 0 in the other, then the reverse). The first-innings projections themselves are off by up to 9 runs in a given year, in either direction, with no steady drift. Treat the shift as uncertain by a few runs.
- Team state comes from first innings only. A side's chasing record does not yet feed its features.
- The fit ends on 12 December and its last cricket observations are from 4 December. Completed innings stored since then by `python -m ml.slate --refresh BBL` are carried into the forecast without a refit, and the output lists them under `carried_forward`. On 14 December that was one BBL game, nine ILT20 games and one WBBL game. Early in a season most sides still have last season's form, and a game updates only the side that batted first and the side that bowled first.
- Team news, the pitch and the weather do not move the numbers.

## Verify

```powershell
python -m pytest ml/tests/test_chase.py
python -m ml.sport_models.chase study
```

The first command runs 14 checks without private data. The second repeats both years from the local Cricsheet tables (`research/bulk_history`, stored on this machine and not published) and the published corrected fit, and refuses to finish if any published CSV would change. It takes about five minutes.

The 2026 test was run three times: once after the design was chosen on 2025, once after a defect was fixed (a half-run line was given a small push chance in a chase, which lowered the under cells by under one point), and once to add the international and domestic rows. No setting was changed after seeing 2026.
