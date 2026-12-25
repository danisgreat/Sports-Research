# Australian rules: plan written before any comparison was run by this agent (22 Dec 2026)

Incumbent B0 = the score model `main` serves (`predict.py`: rating, ridge and tree means; resampled residuals). No bookmaker line, price, opener or closer
is an input, centre, feature, weight or calibrator anywhere.

Variants (5, the cap):
- F1 the improvement round's price-free score model: AFLW-tuned rating, player values, weather. Two readings are scored: with everything known on the day,
  and F1u, what a request without team lists or weather gets (usual teams; when no weather is given, the average weather of that state and month in earlier years). They count as one variant.
- F2 F1u + mean recalibration from recent out-of-time errors (margin slope, total slope and level per competition, two-year half-life), aimed at the
  overconfidence at real lines.
- F3 spread refit: spread from projected total, projected margin, early season and competition; tails by likelihood; light smoothing of single scores.
- F4 a joint score model: P(home points, away points) table built from the F3 spreads with the learned margin/total dependence.
- F5 schedule load: days of rest and interstate travel re-estimated on the final means' errors.

Development years 2016-2022 choose; 2023 to 2026 is "exposed". Every fit for year Y uses only games before 1 January Y.
Rule, per family: keep a change only if the development interval of the log-loss difference is below 0 and it is not worse on the exposed years.
Judged at half-point lines at main's centre and 9 and 18 points either side, plus the winner (draws dropped).

Amendment (22 Dec 2026, after F1, F2, F3 and F5 were scored, before the row below was scored): the scores showed that the improvement round's weather
correction is negative in every game (it was fitted without a level), so its totals sit 2 to 5 points too low on average. The F4 slot, whose joint table
needs no separate score, is therefore used for the repair:
- F4 total = main's total + (weather effect of the weather given - weather effect of that state's and month's normal weather); nothing when no weather is
  given; rain before the bounce is left at normal because a request does not carry it. Spread as F3. Margin = main's, plus the AFLW-tuned rating for AFLW only.
  Two readings: with the observed weather (F4) and without any (F4n). This is a choice made after seeing results on the same years; it is said so in the report.

Amendment (22 Dec 2026, after a check on new games showed sides read wrongly; that check's games and results were not opened, only the faults named to us were used): names only, no refit.
A side is matched only within its own kind (senior men, women, under-age, second side). A side with too few stored games is refused. The limit was set on games to 15 Dec 2026:
the served forecast against one that knows only the usual home edge and spread, by the smaller number of games of the two sides in the three years before (log loss).
Limit 1, by judgement: 13 newcomer games are too few to choose with.
