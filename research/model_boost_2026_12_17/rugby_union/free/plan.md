# Rugby union: plan written before any comparison was run (22 Dec 2026)

Incumbent B0 = what `main` serves (`predict.py`: attack/defence ratings + ridge means, normal spread, key-number weights).
No bookmaker line, price, opener or closer is an input, centre, feature, weight or calibrator anywhere.

Variants (5, the cap), each built on the previous one if that one passed, otherwise on the last one that did:
- R1 more results: Pro D2 2020-2026 and the ten missing League One games added to the ratings (Drive bundle improve_data). This is a coverage
  change: main's Pro D2 ratings stop in 2020. Keep it if it is much better on Pro D2 and not worse on main's own games.
- R2 mean corrections learned from recent out-of-time errors: home edge and total level per competition, shrunk, two-year half-life, and slopes on the
  projected margin and total ("home edges by competition, totals by era").
- R3 spread refit: spread depends on projected margin, projected total, rating uncertainty, few earlier games and competition (shrunk); fat tails chosen
  by likelihood; key-number weights from recent seasons.
- R4 a joint score model: P(home points, away points) with score-popularity and margin-popularity weights learned from earlier results.
- R5 the team-sheet term (share of regular starters in the named fifteen), refitted walk-forward, used only when both line-ups are given.

Development years 2016-2022 choose; 2023 to 15 Dec 2026 is "exposed" (earlier agents looked at it). Every fit for year Y uses only games before
1 January Y. Rule, per family: keep a change only if the development interval of the log-loss difference is below 0 and it is not worse on the
exposed years. R4 may also be used for joint() alone if its probabilities agree with the served ones.
Also reported, not a variant: the size and the evidence of the rest-day effect (model with and without rest inputs).
Judged at half-point lines at main's centre and 4 and 8 points either side, plus the winner (draws dropped).

Amendment (22 Dec 2026, after R1-R4 were scored, before the row below was): R6, asked for by the coordinator after another agent's test: ground altitude
in the total. Effect = b x altitude (1,000 m) plus a level for each of Super Rugby, URC and Currie Cup, fitted on this model's earlier out-of-time errors
(all years before Y, shrunk). Altitude = the home team's base in ml/boost/travel (team table), none at neutral grounds. This is a sixth variant, above the cap,
by instruction. Same rule. R5 was mis-coded in the first run (it used the away side's share only) and is re-scored here with home minus away.

Amendment (22 Dec 2026, after a check on new games showed sides read wrongly; that check's games and results were not opened, only the faults named to us were used): names only, no refit.
A side is matched only within its own kind (senior men, women, under-age, second side). A side with too few stored games is refused. The limit was set on games to 15 Dec 2026:
the served forecast against one that knows only the usual home edge and spread, by the smaller number of games of the two sides in the three years before (log loss).
Limit 3: at 0 games no gain; at 1-2 the total does not gain; at 3-5 all three families gain in development and hold up after. Two alternatives were scored and failed: a wider spread for few games
(winner at 0 games -0.007 (-0.017, +0.001)) and a centre pulled further to the average.
