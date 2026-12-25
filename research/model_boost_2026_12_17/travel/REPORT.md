# Travel and altitude: does it improve the forecasts?

**Altitude does, in three places. Distance over the last five locations and time zones do not, except for a tiny gain in college basketball.**

- **Rugby union totals:** games at Pretoria, Johannesburg and Bloemfontein finish 7 to 8 points above the forecast. Cape Town and Durban finish slightly below it. That is about 5 points per
  1,000 m. The same number, unchanged, improved Currie Cup totals, which were not used to find it.
- **Soccer goal margins in Bolivia, Ecuador and Peru:** the home side gains about 0.23 goals per 1,000 m the visitors climb. When visitors climbed over 1,500 m in Bolivia, the home side won 72.9%;
  the forecast said 65.5% without altitude and 73.1% with it. The same number, unchanged, improved Copa Libertadores and Copa Sudamericana margins. Goal totals did not improve.
- **College basketball margins:** real but tiny (squared error -0.18%).

## What was measured

For each team, from its earlier games only: distance to this game, distance over the last five locations, distance per day, number of places, games in a row away, time-zone shift, altitude against
home and against the last five locations. After more than five days off a team is assumed to have gone home first. Rest days and back-to-backs were already in the comparison, so travel gets no credit
for tiredness that rest explains. Rules were fixed in [plan.md](plan.md) before any result.

## All 38 tests

Change in squared error against the same forecast with rest only; negative is better. Each season was forecast from earlier seasons. Intervals are 95%, resampling whole dates.

| Competition | Forecast | Games | Change | 95% interval (points or goals squared) | Decision |
|---|---|---:|---:|---|---|
| Bolivia soccer | margin | 4,810 | -5.10% | -0.1928 to -0.1144 | **keep** |
| Ecuador soccer | margin | 4,280 | -2.16% | -0.0727 to -0.0278 | **keep** |
| NCAA men | margin | 54,244 | -0.18% | -0.3255 to -0.1468 | **keep** |
| Peru soccer | margin | 4,832 | -1.64% | -0.0566 to -0.0218 | **keep** |
| Super Rugby + URC | total | 4,316 | -1.98% | -5.8859 to -2.3666 | **keep** |
| AFL | margin | 4,920 | +0.06% | -1.7352 to +3.4998 | off |
| AFL | total | 4,920 | -0.06% | -3.4826 to +2.2082 | off |
| AHL | margin | 14,749 | +0.01% | -0.0038 to +0.0051 | off |
| AHL | total | 14,749 | +0.00% | -0.0036 to +0.0038 | off |
| Bolivia soccer | total | 2,771 | +0.72% | +0.0019 to +0.0467 | off |
| Colombia soccer | margin | 7,146 | -0.53% | -0.0184 to -0.0024 | off |
| Colombia soccer | total | 4,689 | +0.01% | -0.0029 to +0.0033 | off |
| Ecuador soccer | total | 2,656 | +0.04% | -0.0061 to +0.0081 | off |
| KHL | margin | 10,100 | -0.01% | -0.0062 to +0.0059 | off |
| KHL | total | 10,100 | +0.07% | -0.0010 to +0.0077 | off |
| MLB | margin | 35,486 | -0.01% | -0.0115 to +0.0063 | off |
| MLB | total | 35,486 | -0.02% | -0.0120 to +0.0049 | off |
| MLS | margin | 6,837 | +0.11% | -0.0010 to +0.0067 | off |
| MLS | total | 5,610 | -0.05% | -0.0068 to +0.0033 | off |
| Mexico soccer | margin | 6,504 | +0.13% | -0.0057 to +0.0120 | off |
| Mexico soccer | total | 4,287 | +0.07% | -0.0028 to +0.0065 | off |
| NBA | margin | 12,699 | +0.05% | -0.0893 to +0.2886 | off |
| NBA | total | 12,699 | +0.04% | -0.1771 to +0.4601 | off |
| NBL Australia | margin | 977 | +0.17% | -1.5564 to +2.1716 | off |
| NBL Australia | total | 977 | +0.03% | -1.5807 to +1.9033 | off |
| NCAA men | total | 54,244 | -0.01% | -0.1192 to +0.0756 | off |
| NFL | margin | 3,176 | +0.02% | -0.3762 to +0.4729 | off |
| NFL | total | 3,176 | +0.04% | -0.3612 to +0.5223 | off |
| NHL | margin | 17,082 | +0.06% | -0.0003 to +0.0074 | off |
| NHL | total | 17,082 | -0.04% | -0.0065 to +0.0028 | off |
| NRL | margin | 2,629 | +0.45% | +0.0503 to +2.6497 | off |
| NRL | total | 2,629 | -0.11% | -0.8812 to +0.5058 | off |
| Peru soccer | total | 3,308 | +0.09% | -0.0064 to +0.0112 | off |
| Super Rugby + URC | margin | 4,316 | -0.36% | -1.7793 to +0.2651 | off |
| UK rugby league | margin | 5,333 | +0.25% | -0.8323 to +2.7025 | off |
| UK rugby league | total | 5,333 | -0.17% | -1.0203 to +0.2943 | off |
| WNBA | margin | 2,221 | +0.02% | -0.1850 to +0.2525 | off |
| WNBA | total | 2,221 | -0.04% | -0.8410 to +0.5446 | off |

All five kept results also pass a correction for running 38 tests (one-sided p below 0.00066).

## Limits

- **Do not simply add 0.23 goals per 1,000 m in soccer.** The ordinary home edge already holds a league's average climb, so a plain addition made win/draw/loss forecasts worse on 2016-2022
  (log loss +0.0037, +0.0001 to +0.0075). These tests refitted the level each season, which is why the effect passed here. The soccer model uses a centred version: fitted on 2016-2022, it improved
  2023-2026 by 0.0065 (-0.0103 to -0.0027), and in those years the gain came from Bolivia and Peru, not Ecuador. See `soccer/free/REPORT_FREE.md`.
- Super Rugby alone improved overall but not from 2023 on; the United Rugby Championship alone was not significant. The case rests on the two together, the by-ground pattern and the Currie Cup check.
- The soccer model on file forecasts totals and corners, not winners, so the soccer altitude gain cannot be used until a winner or handicap forecast is added.
- City centres stand in for grounds. Real flight routes, arrival times and rested players are not known. Games at unlisted neutral grounds are left out.
- Seasons 2023 to 2026 had been looked at in earlier work, so they are not a fresh test.
- The first hockey run gave arenas without a GeoNames id an altitude of 0 m, Denver included. That was fixed and hockey rerun; the answer did not change.

## Two rest faults found on the way, both fixed in `ml/boost`

1. **Old schedule:** rest was counted from the last saved game (15 December), so a team that played yesterday looked rested. `ml/boost/schedule.py` now keeps a table of game dates (no scores or prices)
   and passes each side's last game date to the models that accept it. If the table is too old, it says so.
2. **Australian dates:** basketball read the date straight from the AEDT time, so a US evening game sat on the next day and back-to-backs were missed. Cleveland at Oklahoma City on 16 December: 75.1%
   with the US date, 70.8% with the AEDT date. Start times are now converted to the league's own time zone first.

## Use

- Update the schedule with finished games (columns sport, date, home, away; optional competition, neutral): `python -m ml.boost.schedule RESULTS.csv`
- Or give it in the request: `Rest: Spurs 0 (back-to-back); Raptors 2`, or the date last played: `Rest: Spurs = 2026-12-21`
- Rerun the tests: `python -m research.model_boost_2026_12_17.travel.test_value`, then `... test_value report`; extra checks in `stress.py` and `replicate.py` (output: results/checks.txt)

Places: GeoNames cities1000 (CC BY 4.0), downloaded 22 December 2026, SHA-256 48e96a180c2bc542416cb4e7c4b5cac91b35f82c435d7f9573c6b2cfccfc0639. No bookmaker line or price is read in this folder.
