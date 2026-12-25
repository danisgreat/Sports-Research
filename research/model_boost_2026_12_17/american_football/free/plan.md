# American football: plan written before any comparison was run (22 Dec 2026)

Incumbent B0 = what `main` serves (`predict.py`: ratings + ridge/boosted-tree mean, t distribution, key-number weights).
No bookmaker line, price, opener or closer is an input, centre, feature, weight or calibrator anywhere.

Variants (5, the cap):
- A1 information in the means: NFL = the edge round's price-free quarterback, weather, roof and travel adjustment to
  margin and total; NCAA FBS = the starting-quarterback block on the margin (used for handicap and winner).
- A2 A1 + spread refit: scale from the final means' own out-of-time residuals, with rating uncertainty and early season as
  inputs, and the t degrees of freedom picked by likelihood on earlier years.
- A3 A1 + a joint score model: P(home points, away points) from a correlated bell curve times score-popularity and
  margin-popularity weights learned from earlier results, so margin and total share one consistent table.
- A4 A1 + mean recalibration: walk-forward regression of the result on the raw rating, ridge and tree means (stacking).
- A5 the pieces of A2/A3/A4 that pass, together.

Development years 2017-2022 choose. 2023 to 15 Dec 2026 is the confirmation period; earlier agents already looked at it, so it is
"exposed". Every fit for year Y uses only games before 1 January Y.
Rule, per competition and family (HANDICAP, TOTAL, WINNER): keep a change only if the development interval of the
log-loss difference against B0 (for A2-A5: against A1 as well) is below 0 and it is not worse on the exposed years. Otherwise keep the simpler model.
Score: W/harness/score.py. Handicap and total are judged at half-point lines at main's centre and 3 and 7 points either side.

Amendment (22 Dec 2026, after a check on new games showed sides read wrongly; that check's games and results were not opened, only the faults named to us were used): names only, no refit.
A side is matched only within its own kind (senior men, women, under-age, second side). A side with too few stored games is refused. The limit was set on games to 15 Dec 2026:
the served forecast against one that knows only the usual home edge and spread, by the smaller number of games of the two sides in the three years before (log loss).
Limit 3 for colleges, with a game in the last 800 days (the age at which the current model drops a team): at 1-2 games the total does not gain; at 3-5 all three families gain in both periods.
