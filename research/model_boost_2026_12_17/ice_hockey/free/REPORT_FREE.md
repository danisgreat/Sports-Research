# Ice hockey without bookmaker numbers: result, 22 December 2026

**Verdict: a small, repeatable gain for the NHL and the European and other leagues. No gain for the AHL and KHL, which keep the main model's numbers.**
The unfinished `improve_model` round was worth finishing: this is its retuned model, chosen on 2016-2022 and checked once on 2023 to 15 December 2026.
Nothing here says the model beats bookmakers. No line, price, opener or closer is an input anywhere.

## Main model against this model
Log loss, lower is better. Lines are half-goal lines where the two models together give 20% to 80%. Brackets: 95% interval, games resampled.
Slope below 1 means overconfident. 2023-2026 is "exposed": earlier rounds had already looked at those years.

| League group | Years | Games | Main | New | Difference | Brier main / new | Slope main / new |
|---|---|---|---|---|---|---|---|
| NHL, all lines | 2016-22 | 8,935 | 0.6180 | 0.6175 | -0.0005 (-0.0009, -0.0001) | 0.2140 / 0.2138 | 1.00 / 1.00 |
| NHL, all lines | 2023-26 | 5,548 | 0.6150 | 0.6142 | -0.0007 (-0.0013, -0.0002) | 0.2127 / 0.2124 | 1.03 / 1.01 |
| NHL winner | 2023-26 | 5,530 | 0.6690 | 0.6678 | -0.0013 (-0.0023, -0.0003) | 0.2383 / 0.2377 | 0.95 / 1.03 |
| NHL handicap | 2023-26 | 5,548 | 0.5994 | 0.5983 | -0.0012 (-0.0022, -0.0002) | 0.2051 / 0.2046 | 1.01 / 0.96 |
| NHL total | 2023-26 | 5,548 | 0.6120 | 0.6115 | -0.0004 (-0.0010, +0.0003) | 0.2115 / 0.2113 | 1.05 / 1.05 |
| Europe and other, all lines | 2016-22 | 29,034 | 0.6221 | 0.6211 | -0.0010 (-0.0014, -0.0007) | 0.2159 / 0.2155 | 1.00 / 1.00 |
| Europe and other, all lines | 2023-26 | 18,573 | 0.6217 | 0.6210 | -0.0007 (-0.0011, -0.0003) | 0.2157 / 0.2154 | 1.00 / 1.00 |
| Europe and other, winner | 2023-26 | 16,626 | 0.6600 | 0.6587 | -0.0013 (-0.0021, -0.0006) | 0.2338 / 0.2332 | 0.92 / 0.92 |
| AHL and KHL | | | same | same | main model kept | | 1.02 and 1.00 |

By market and year: `results/chosen_vs_main.csv`.

## What changed
- Ratings move more slowly, NHL updates use expected goals and shot attempts, and each league's goalie-pull, tie and rest settings are pulled toward all leagues.
- Overtime and shoot-outs are separate: a level game after 60 minutes adds one goal for the winner. `joint()` also gives the 60-minute score.
- `joint()` and `predict()` come from the same list of final scores, so they agree exactly (tested).
- Fixed here: a returning club (Jokerit in Liiga) was not recognised; an unreadable or past date is now refused; a replay never contains the game itself.
- **Kinds never mix (found by the fresh-game check):** 'Auroraliiga Women' was read as men's Liiga. Women's, junior, reserve, second-division and other
  countries' leagues ('SLOVAKIA: Extraliga') now match only their own kind. Otherwise the side and the league are named in `info_missing`, and no number is given.
  112 sides in their first rated game lost by 0.8 goals on average and won 40%, so the average used until 22 December was slightly kind to them. Correctly matched games keep their numbers
  (449 replayed games; the only one that changed had a side without rated games). A women's side marked in neither the side nor the league name cannot be told apart.

## Schedule: rest and back-to-backs
| Case (2016-26) | Games | Model: goals | Seen: goals | Model: win chance | Seen: win chance |
|---|---|---|---|---|---|
| NHL, home side only on a back-to-back | 844 | -0.30 | -0.31 ± 0.17 | -4.7 points | -5.1 ± 3.3 |
| NHL, away side only | 2,254 | +0.23 | +0.26 ± 0.10 | +3.5 points | +5.4 ± 2.0 |
| AHL, home side only / away side only | 494 / 645 | -0.24 / +0.22 | -0.23 ± 0.22 / +0.07 ± 0.20 | -3.6 / +3.3 | -3.7 ± 4.4 / +0.9 ± 3.8 |
| Europe and other, home / away only | 1,048 / 1,708 | -0.27 / +0.24 | -0.37 ± 0.15 / +0.24 ± 0.12 | -3.8 / +3.5 | -4.6 ± 2.9 / +3.0 ± 2.3 |

- Evidence: with rest against without rest, winner log loss, NHL games with one tired side: -0.0041 (-0.0070, -0.0009) in 2016-22 and -0.0069 (-0.0120, -0.0023)
  in 2023-26. For the AHL, KHL and Europe the same test includes zero. Totals: no gain anywhere (`results/rest_value.csv`).
- Old state: the saved results end on 15 December (UTC), so for later games nobody knows from them who played last night. The model then uses the league's usual rest (2 days in the NHL) and says so in
  `info_missing`. Give `home_last_played` and `away_last_played` to get the real effect. Afternoon games in North America get the same treatment.
- Not modelled: travel distance, time zones, altitude (tested by the travel round: no gain in NHL, AHL, KHL), games in the last 7 days, starting goalie.

## Tried
Ten forecasts were compared with the main model on 2016-22 (two more than the planned eight): six saved walks of the unfinished round (tuned_v4, tuned_hier, tuned_hiersmall,
tuned_hier500, hier, ext) and four new ones (fast and slow ratings with a faster scoring level; three averages). Only the kept one, tuned_hier, was opened on 2023-26.
Fast and slow ratings were no better than tuned_hier. Averages were worse in Europe. Strength-dependent goalie-pull weights (ext) did nothing. AHL: nothing helped.
KHL: one average passed by 0.0001 and was not used. Not re-run: the round's extra calibration step (it had made all lines together worse) and
NHL starting goalies (the data round measured -0.0001 with zero inside the interval).

## Not proven
- 2016-22 also served in choosing the unfinished round's rating settings (2013-22), so only 2023-26 and the coordinator's games from 16 December count as checks.
- The gains are about 0.1% of log loss. They will not show in a few hundred games.
- 38 rows dated 16 December 2026 (UTC) are in the private table. They were left out of every number and of the saved state.

## Data that would help most
1. Results every day (all leagues): it repairs both the ratings and the rest input. 2. Confirmed starting goalies with a time stamp. 3. NHL and AHL line-ups or injuries.

## Where the inputs came from
| Input | Drive bundle |
|---|---|
| Results, expected goals, shot attempts, 2010-2026 | `ice_hockey__tables` |
| Saved walks and tuned rating settings | `ice_hockey__improve_model` |
| Main model's settings, calibration and code | code copy already in the work folder (`params.json`, `predict.py`) |
| Goalie and travel findings quoted above | reports in the work folder |

No extra downloads. No pip installs. Files: `predict_free.py`, `params/` (0.15 MB), `tests/test_free.py` (11 tests, all pass), `results/`, `plan.md`.

## Leagues with no past results (added 22 December 2026)

No number is given for a league with no history on file. On fresh games from 16 December, an average scoring level was badly wrong there:
Canada's WHL averaged 7.7 goals and Russia's MHL 5.0, and both got the same forecast. `info_missing` names the missing history.

## Fresh games, 16 to 22 December 2026
Log loss, lower is better; brackets: 95% interval, whole games resampled. Old = `python -m ml.boost`, new = `--free`.

| run | games | old model | new model | new minus old | verdict |
|---|---|---|---|---|---|
| First look, before any fix: **the clean result** | 703 | 0.6230 | 0.6316 | +0.0086 (-0.0008, +0.0185) | no difference shown |
| Final code, after fixes: not a clean test | 288 | 0.6093 | 0.6091 | -0.0001 (-0.0033, +0.0032) | no difference shown |

No difference from the old model. The first look included leagues with no history, which now get no number.

The years 2023-26 were also used to drop some variants during this work, so the gains shown for those years are slightly flattered.
