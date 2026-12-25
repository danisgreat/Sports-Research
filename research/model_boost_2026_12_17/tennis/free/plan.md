# Tennis, bookmaker-free round: plan (written 22 Dec 2026, before any variant was run)

## Inputs
Table rebuilt from the Drive backup with main's corrected `data.py` (QF is not qualifying; Slam QF offset 9 days; a
tournament-dated row is known 21 days after the tournament start, a match-dated row the next day). ITF rows added on
18 Dec from results pages (match-dated) come from the Drive bundle `improve_data`. No price, line or odds is read.

## Years
* Development (choices): walk-forward 2018-2022, each year fitted only on results known by 1 January of that year.
* Exposed (check only): 2023 to 15 Dec 2026. Earlier agents already looked at these years many times.
* Clean test: games from 16 Dec 2026. Not touched here.

## Scoring
Shared scorer (`harness/score.py`), whole-match bootstrap. HANDICAP and TOTAL: every half-point threshold where the
REFERENCE model's p is in [0.2, 0.8]; WINNER: one row per match. All models are scored on the same rows.

## Variants (8, all counted)
| code | change |
|---|---|
| B0 | reference: main's full_ixcal (ratings -> serve probabilities -> exact chain -> sets step), refitted walk-forward on the corrected table |
| A | the branch's v3 threshold layer with every feature that broke main's known-date rule removed, refitted |
| C1 | inside the chain: rating uncertainty by tier, number of known matches (overall, on surface, with serve stats) and staleness; the rating gap shrinks for little-known players; separate best-of-five terms |
| C2 | C1 + pre-match facts in the strength gap: official rank gap, experience, age curve, strict schedule and retirement facts |
| C3 | C2 + new online ratings: surface serve/return deviation with shrinkage, recent-form surprise from known results only |
| C4 | C3 + the sets step also depends on how one-sided the match is |
| C5 | best of the above + a boosted-tree correction of the expected game margin and total, cross-fitted, fed into the chain |
| C6 | best of the above + the threshold layer of A on top |
| D | data: rows with a real match date from the later sources (ITF pages, tour lists) become known the next day instead of after 21 days |

(B0 is the reference, not a variant. A, C1-C6 and D are the 8.)

## Choice rule
Steps are taken in order. A step is kept when, in development, the 95% interval of the log-loss difference to the model
kept so far is below 0 for HANDICAP or TOTAL, and no family (HANDICAP, TOTAL, WINNER) has an interval above 0. It must
then not be worse on the exposed years. C6 breaks the single coherent score distribution, so it is kept only if it
also gains at least 0.0005 in one family. D has almost no rows before 2025, so its development year is 2025 and its
check is 2026.

## Added later on 22 Dec, still before any variant had been scored (schedule-load note from the coordinator)
C2 holds the schedule-load terms (days since the last known match, matches and games in the last 7 days, a long match in
the last 3 days, weeks played in a row). One extra run, **C2nr** = C2 without those terms, measures what they are worth.
The load terms stay in the model only if C2 beats C2nr in development (95% interval below 0 for HANDICAP or TOTAL, no family
above 0). That makes 9 runs, one above the 8 planned; it is counted in the report.
