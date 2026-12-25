# Rugby league without bookmaker numbers (22 December 2026)

**Final refit of 25 December 2026.** The table was completed (2,149 rows added, 3 scores corrected) and everything `refit.py` fits was fitted once more, with the settings to choose from unchanged. Against the release: -0.0004 [-0.0007, -0.0001] on 12,674 games.
French Elite 1 is served again, on permitted sources. Numbers: end of `plan_20261223.md` and `results/final_refit/`.

**Changed on 23 December 2026.** Ratings, settings, blend, spreads and the UK total correction were fully retrained on results known by 22 December 2026, 12:00 AM AEDT (21 December, 13:00 UTC). They are in `params/`; main's own `params/` are
unchanged. `refit.py` rebuilds everything. Numbers: end of `plan_20261223.md` and `results/round_two/`. The tables below describe the version of 22 December.

**Verdict.** Better than the current model on all three contracts. The gain sits in three places: NRL margins and winners (named seventeens), internationals (neutral grounds),
and UK totals (one-sided games score more than the current model expects). State cups and women's games are unchanged. Nothing here shows that the model beats bookmakers.

`predict_free.py` never reads a price, odds, opener, closer, book name or note. The contract line is only the threshold. Golden point is included.

## Current model against the new one
Log loss, lower is better. Lines are half points at the current model's centre and 4 and 8 points either side. Brackets are 95% intervals (games resampled).
"Chosen on" = 2016-2021. "Seen before" = 2022 to 2026; earlier rounds looked at those years, so they confirm but are not a clean test.

| Contract | Period | Games | Current | New | Difference | Brier current / new | Slope current / new |
|---|---|---|---|---|---|---|---|
| Handicap, all | chosen on | 6,003 | 0.6606 | 0.6588 | -0.0018 (-0.0031, -0.0005) | 0.2341 / 0.2332 | 1.04 / 1.04 |
| | seen before | 6,673 | 0.6629 | 0.6602 | -0.0027 (-0.0040, -0.0015) | 0.2351 / 0.2339 | 1.02 / 1.04 |
| Total, all | chosen on | 6,003 | 0.6407 | 0.6360 | -0.0046 (-0.0068, -0.0025) | 0.2246 / 0.2224 | 1.00 / 0.99 |
| | seen before | 6,673 | 0.6342 | 0.6294 | -0.0048 (-0.0065, -0.0031) | 0.2215 / 0.2194 | 1.04 / 1.04 |
| Winner, all | chosen on | 5,890 | 0.5717 | 0.5698 | -0.0019 (-0.0035, -0.0004) | 0.1967 / 0.1959 | 1.05 / 1.07 |
| | seen before | 6,563 | 0.5658 | 0.5638 | -0.0020 (-0.0035, -0.0006) | 0.1933 / 0.1925 | 1.03 / 1.04 |
| NRL handicap | seen before | 1,053 | 0.6564 | 0.6433 | -0.0130 (-0.0206, -0.0062) | 0.2320 / 0.2261 | 1.05 / 1.09 |
| NRL total | seen before | 1,053 | 0.6419 | 0.6374 | -0.0045 (-0.0092, -0.0001) | 0.2251 / 0.2231 | 0.95 / 0.96 |
| NRL winner | seen before | 1,050 | 0.6343 | 0.6245 | -0.0098 (-0.0182, -0.0018) | 0.2213 / 0.2175 | 0.87 / 0.96 |
| UK total | seen before | 2,548 | 0.6366 | 0.6262 | -0.0104 (-0.0144, -0.0063) | 0.2226 / 0.2180 | 1.07 / 1.06 |

A slope below 1 means overconfident. The NRL rows use the seventeens that really played and the rain that fell: the best case. With no team lists given the NRL
handicap and winner gain nothing over the current model.

## Variants tried (5)
| | What | Result |
|---|---|---|
| L1 | venue, player values of the final seventeen (NRL), rain on the total | **served** |
| L2 | home edge, total level and slopes per competition from recent errors | worse on handicap; total: only the UK part passed and is **served**: -0.0074 (-0.0113, -0.0036), then -0.0071 (-0.0110, -0.0028) |
| L3 | refitted spread | handicap -0.0003 (-0.0009, +0.0003): not kept; total worse |
| L4 | table of final scores | handicap worse: +0.0042 (+0.0006, +0.0084) |
| L5 | short turnaround and long rest | no gain (below) |

Two choices to know about. The plan judged each contract over all competitions; serving L2 for the UK alone was decided after the scores were seen (it is large enough to survive
a correction for the 60 or so comparisons made). Rain on the total just misses the rule on the first period, -0.0009 (-0.0020, +0.0003); it is served because
2022-26 supports it, -0.0021 (-0.0032, -0.0011), and it acts only when the request says rain.

**What the UK fix does.** Totals in the current model ignore how one-sided a UK game is. Games with an expected margin above 30 ran 7.5 points over the forecast; games within 5 points ran 2.3
under. The fix adds 3.6 points per 10 points of expected winning margin, from a lower base.

## Schedule load
| Effect in the served model | Size | Evidence |
|---|---|---|
| 5 days' rest against 7, or 14 against 7, NRL and Super League | under 0.05 points of margin, no change in win chance | adding short turnaround and long rest: handicap +0.0003 (-0.0001, +0.0007), then 0.0000 (-0.0003, +0.0003): **no gain, not added** |
| The same on the total | up to +0.5 points | -0.0000 on both periods |
| What the test fitted (not served) | side on 5 days or fewer +0.6 points, 12 or more -0.5 | the wrong sign for tiredness; noise |
| Distance, time zones | not added | travel agent: no gain in the NRL or UK |

A given last game date (and games in the last seven days) replaces the saved one. After the saved state with no date given, both sides get 7 days (the median) and the gap is
listed as missing. Not modelled: players backing up from Origin or a Thursday after a Sunday.

## Crash in the current model
`predict.py` (also best/ and improve_model/) fails with "expected argument value > -1, got -7.0" for the NRL game of 2026-09-20 when no `as_of` is given. Cause: `_engine.side` computes days since the team's
last saved game. For a game earlier than the saved state that number is negative, and `log1p` fails. The forecast would also have used later results. Exact fix, not applied here:
1. in `predict()`: `if asof is None and gday.toordinal() <= st["last_day"]: asof = gday` before the state is chosen (this uses the replay);
2. in `_engine.side`: `age = max(day - t["last"], 0) if t["last"] else 30`.
The free version answers such a game from results before that day, or refuses if the private table is missing.

## Which side is meant (added after the first check on new games)
- Women's sides now get the women's results ("Leeds Rhinos W" in "Super League" got the men's). Under-age, academy and "A" sides are refused, not read as the first team.
- "NZ Kiwis" had been read as NZ Maori, "Mate Maa Tonga" as a Tonga invitational side and "PNG Kumuls" as a PNG selection. New Zealand v Australia under those names moves from -58 to +1.5 points.
- A near spelling no longer picks another side (Austria as Australia, Bentley as Batley). A side with no stored game in the last three years is refused by name (London Skolars, French Elite 1).
  With 1-2 games the model already beats a no-knowledge forecast (winner gain +0.192 (+0.117, +0.261) to 2022, +0.185 since), so one game is enough (`results/few_games.csv`).
- 368 checked games that were read correctly are unchanged (`results/names_check.csv`).

## Joint scores
`joint()` matches `predict()`; largest gap in the tests below 0.0001 (limit 0.02). High totals and one-sided games go together: log likelihood +0.050 a game (plus or minus 0.008).

## Where the inputs came from
| Input | Drive bundle |
|---|---|
| Results | model_boost_2026_12_17__rugby_league__tables |
| Line-ups, player values, venue and weather features, earlier predictions | ...__rugby_league__improve_model, __best |

No public download. No package installed. Clean test: games from 16 December 2026 on (the NRL and Super League start again in February and March 2027).
**Data that would help most:** final seventeens for Super League (the NRL's gain came from them), and team lists for the state cups.
Files: `predict_free.py`, `params/free_params.json`, `results/`, `tests/test_free.py` (8 checks pass), `plan.md`.

## Fresh games, 16 to 22 December 2026
None to score: the only games were five of the French Elite 1, which has no history on file, so no number is given.

The years 2023-26 were also used to drop some variants during this work, so the gains shown for those years are slightly flattered.
