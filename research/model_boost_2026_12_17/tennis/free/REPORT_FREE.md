# Tennis without bookmaker inputs (22 December 2026)

**Verdict: the new model is better than main's on handicap, total and winner, in every tier and in every year from 2016
to 2026.** The gain is clear for handicap and winner and small for totals. It is still worse than closing match prices, so
nothing here says it beats a bookmaker. The clean test is games from 16 December 2026 on: also better there (last section).
`predict_free.py` reads no price, the winner's market blend is gone, and the line is only the threshold.

## Main's model against the new one
Log loss, lower is better. Every half-point line where main's chance is 20-80%; winner: one row per match. Each year is
predicted by a model fitted only on earlier results. Brackets: 95% interval, whole matches resampled.

| market | tier | matches 2023-26 | main | new | change 2018-22 (used to choose) | change 2023-26 (seen before) | slope main / new |
|---|---|---|---|---|---|---|---|
| Handicap | all | 189,972 | 0.6276 | 0.6191 | -0.0101 [-0.0107, -0.0094] | -0.0083 [-0.0089, -0.0078] | 1.02 / 1.00 |
| | ATP/WTA | 32,721 | 0.6281 | 0.6158 | -0.0120 [-0.0136, -0.0106] | -0.0119 [-0.0133, -0.0104] | 1.04 / 1.00 |
| | Challenger/125 | 46,152 | 0.6302 | 0.6222 | -0.0095 [-0.0108, -0.0082] | -0.0079 [-0.0090, -0.0068] | 1.02 / 1.01 |
| | ITF | 111,099 | 0.6264 | 0.6187 | -0.0095 [-0.0103, -0.0085] | -0.0075 [-0.0081, -0.0068] | 1.01 / 1.00 |
| Total | all | 189,900 | 0.6209 | 0.6191 | -0.0024 [-0.0027, -0.0021] | -0.0021 [-0.0023, -0.0018] | 1.04 / 1.04 |
| | ATP/WTA | 32,720 | 0.6239 | 0.6217 | -0.0022 [-0.0028, -0.0016] | -0.0022 [-0.0028, -0.0015] | 1.05 / 1.03 |
| | Challenger/125 | 46,151 | 0.6225 | 0.6205 | -0.0024 [-0.0030, -0.0018] | -0.0022 [-0.0027, -0.0018] | 1.05 / 1.05 |
| | ITF | 111,029 | 0.6191 | 0.6175 | -0.0025 [-0.0029, -0.0021] | -0.0020 [-0.0023, -0.0016] | 1.04 / 1.04 |
| Winner | all | 189,972 | 0.5711 | 0.5616 | -0.0111 [-0.0118, -0.0102] | -0.0094 [-0.0101, -0.0088] | 1.03 / 1.02 |

Brier 2023-26, main / new: handicap 0.2186 / 0.2148, total 0.2154 / 0.2146, winner 0.1951 / 0.1913.
A slope under 1 would mean overconfident. At the line nearest the new model's own centre it is 1.02 [0.94, 1.10] for handicap and
1.08 [0.98, 1.18] for total, so no overconfidence is seen there. Other splits, and the winner by tier, are in `results/`.

## What was tried (9 runs, one more than planned; rules in `plan.md`)
| run | change | handicap, 2018-22 | kept |
|---|---|---|---|
| A | the branch's v3 correction, refitted with admissible inputs | -0.0030 vs main | no, C5 is better |
| C1 | rating doubt by tier, known matches and staleness; best-of-five terms | -0.0006 vs main | yes |
| C2 | age, ranking gap, experience, schedule, retirements | -0.0055 vs C1 | yes |
| C2nr | C2 without schedule load | C2 is 0.0005 better | load stays |
| C3 | surface serve/return deviation, recent-form surprise | -0.0002 vs C2 | yes |
| C4 | number of sets depends on how one-sided the match is | 0.0000 | no |
| C5 | boosted trees for margin and total, fed into the chain | -0.0038 vs C3 | yes |
| C6 | separate correction per line on top | -0.0002 (under the 0.0005 bar) | no |
| D | real match dates known the next day, not after 21 days | -0.0014 in 2025, -0.0013 in 2026 | yes |

D was tested on C3 and holds on C5; it is in the served model. Retirement history moves totals by under 0.1 game. The first tree fit
could see which player lacked an age; that was removed before scoring, because birth dates are filled in later for players who matter.

## Schedule load
Average effect on one player in the served model (200 real pairings per tier), against a normal 3-5 days of rest.

| case | Tour: win chance, margin | Challenger | ITF |
|---|---|---|---|
| played yesterday, 1 match in 7 days | -0.9 points, -0.12 games | -0.8, -0.11 | -1.4, -0.21 |
| played yesterday, 3 matches in 7 days | +2.1, +0.26 | +1.7, +0.22 | +0.5, +0.07 |
| played a 34-game match yesterday | -2.8, -0.35 | -2.7, -0.35 | -3.4, -0.50 |
| 60+ days off | -2.7, -0.34 | -1.9, -0.25 | -2.5, -0.36 |

More recent matches help on balance: a player still in the draw is winning. This is association, not proof of fatigue. Evidence
(C2nr to C2): handicap -0.0005 [-0.0007, -0.0004] in 2018-22 and -0.0008 [-0.0009, -0.0007] in 2023-26; total -0.0001 in both.
Optional keys: `home_last_played`, `away_last_played`, `home_matches_7d`, `away_matches_7d`. Without them, a match after 16 December
gets the tier's typical rest and `info_missing` says so. Not modelled: travel, time zones, doubles, minutes on court.

**Joint distribution.** `joint()` returns the exact grid of games, sets and winner that `predict()` sums. All corrections are inside it, so
the two agree to 1e-8 and no case is outside the 0.02 limit.

## Checks on the branch and on main
- "v3 was refitted with the round-label fix": **partly true**. Its base treated quarter-finals correctly, but its table still carried
  26,583 quarter-finals labelled as qualifying, and it lacked main's later Slam quarter-final date.
- v3's schedule features **break main's known-date rule**: they use results before their known date. Its published gain does not count.
  `predict_improved.py` fails on main (KeyError `unk_win`) because main removed those inputs.
- **Main's event lookup is wrong or blank for 30 of 173 tour events in 2026** ("ATP Madrid Masters" and "ATP Brisbane" become
  Challengers). The new lookup misses 4. Main's file was not changed.
- **Main as served is weaker than its own test.** On 873 matches of 2-15 December (mostly ITF) its log loss was 0.622, against 0.569 for the
  same model kept up to date and 0.554 for the new one. It uses the 1 December state, and returning players are missing from it.
- Leak check: a later round was already "known" in 200 of 606,485 matches; without them the gain is the same.
- Closing match odds, looked at once after the model was fixed: 0.5955 new, 0.6039 main, **0.5863 closing price** (43,145 tour matches).

## Not proven
Earlier rounds also looked at 2023-26. No closing lines for games handicap or total were found to test against. The scores assume daily fresh
results, but the saved state ends on 15 December 2026, so accuracy will fade. D rests on two seasons, mostly ITF. Injuries and
conditions are not inputs. Retired matches are outside the model.

**Data that would help most:** 1. A daily results refresh with real match dates, above all ITF. 2. Current rankings and each player's last match date. 3. Serve
statistics for ITF and women's Challenger matches. 4. Closing games-handicap and total lines, for testing only.

## Where the inputs came from
| input | Drive bundle |
|---|---|
| ATP results and statistics | `model_boost_2026_12_17__tennis__raw` |
| ITF, Challenger and WTA results, ages, rankings | `audit_20261217__gap_fill__tennis` |
| ESPN and Wikipedia results | `audit_20261217__gap_fill__tennis_r2` |
| extra ITF results, real match dates | `model_boost_2026_12_17__tennis__improve_data` (first 10 of 17 parts) |
| closing match odds, check only | `model_boost_2026_12_17__tennis__closing` |

The ratings code is the copy already in the work folder, not from Drive. The `best` (82 parts) and `improve_model` (62) bundles were not restored because
of the 40-part limit; v3's stored state was not needed.
**Extra public downloads: none.** `lightgbm` 4.7.0 was installed for training only; serving does not need it.
Rebuild: `checks/table_free.py`, `train_free.py feats [exact]`, `gbm_free.py`, `train_free.py folds C5`, `live_free.py C5 exact`.

## Fresh games, 16 to 22 December 2026
Log loss, lower is better; brackets: 95% interval, whole games resampled. Old = `python -m ml.boost`, new = `--free`.

| run | games | old model | new model | new minus old | verdict |
|---|---|---|---|---|---|
| First look, before any fix: **the clean result** | 447 | 0.6376 | 0.6105 | -0.0276 (-0.0438, -0.0111) | better |
| Final code, after fixes: not a clean test | 421 | 0.6329 | 0.6105 | -0.0230 (-0.0380, -0.0075) | better |

The final run gives full player names, as a request does. The first look used the short names of the results file ("Uchijima M."), and that showed a fault, fixed on 22 December 2026: when a short name fitted several players, the most recently
active one was taken. That was the wrong player in 23 of 62 checked cases, and when two were last active on the same day the choice changed from run to run (one match: 13% or 84%). Such a name now gets no number and the reply lists the players. A name with no past
results gets no number either (26 of 447 matches): a newcomer and a misspelt name cannot be told apart. No fitted number changed, and the 2016-26 tables above use full identities, so they are not affected.

The years 2023-26 were also used to drop some variants during this work, so the gains shown for those years are slightly flattered.

## Full retrain, 23 December 2026
**Training cut-off: 22 December 2026, 12:00 AM AEDT = 2026-12-21 13:00 UTC**, set by the owner. The lists give days only, so the last playing day used is 20 December 2026.
Everything fitted was fitted again on 924,869 matches with one key per player: rating constants, trees, serve/return chain, spread, sets step. The served design is now **D1**:
C5 plus facts of the place (games per set, tie-breaks and serve points at earlier matches of the tournament; home country; the player's own record there; `derived.py`, `place_free.py`).
Change in log loss against the files of the release (below zero is better; same matches, each year forecast from earlier results; 95% interval, whole matches resampled):

| matches | years | games | handicap | total | winner |
|---|---|---|---|---|---|
| all | 2018-22 (used to choose) | 149,399 | -0.0012 [-0.0015, -0.0009] | -0.0005 [-0.0007, -0.0004] | -0.0011 [-0.0014, -0.0007] |
| all | 2023 to 15 Dec 2026 | 187,901 | -0.0008 [-0.0010, -0.0005] | -0.0003 [-0.0004, -0.0002] | -0.0008 [-0.0011, -0.0005] |
| ITF | 2023 to 15 Dec 2026 | 111,071 | -0.0002 [-0.0006, 0.0002] | -0.0001 [-0.0003, 0.0000] | -0.0002 [-0.0007, 0.0002] |
| best of five | 2023 to 15 Dec 2026 | 2,010 | -0.0006 [-0.0033, 0.0021] | +0.0010 [-0.0007, 0.0027] | -0.0005 [-0.0037, 0.0024] |

Rules, variants and what failed: `plan_20261223.md`. No price is an input. Nothing taken from Flashscore on 23 December 2026 is inside; its terms forbid scraping. Older rows from it remain
in the training table until the owner decides. ITF and WTA 125 results have no permitted source after 20 December, so those ratings age.
Rebuild: `train_free.py feats exact`, `gbm_free.py exact 2019 2026`, `derived.py`, `live_free.py D1 exact`; the private table and its README are in `data/tennis/final_training/`.
