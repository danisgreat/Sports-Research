# Rugby league: plan written before any comparison was run by this agent (22 Dec 2026)

Incumbent B0 = the score model `main` serves (`predict.py`). No bookmaker line, price, opener or closer is an input, centre, feature, weight or
calibrator anywhere.

Variants (5, the cap):
- L1 the improvement round's price-free pieces: venue, player values of the final 17 (NRL), weather on the total. Known already from that round, re-scored here.
- L2 L1 + mean corrections from recent out-of-time errors per competition (home edge, total level, slope), shrunk, two-year half-life.
- L3 spread refit: spread depends on projected margin and total, few earlier games and competition (shrunk); tails by likelihood; key-number weights from
  recent seasons (home/away symmetric).
- L4 a joint score model: P(home points, away points) with score-popularity and margin-popularity weights learned from earlier results.
- L5 schedule load: short turnaround (5 days or fewer) and long rest (12 or more) for each side in club competitions.

Development years 2016-2021 choose (as in the improvement round); 2022 to 2026 is "exposed". Every fit for year Y uses only games before 1 January Y.
Rule, per family: keep a change only if the development interval of the log-loss difference is below 0 and it is not worse on the exposed years.
L4 may also be used for joint() alone if its probabilities agree with the served ones.
Judged at half-point lines at main's centre and 4 and 8 points either side, plus the winner (draws dropped).

Amendment (22 Dec 2026, after L1-L5 were scored): L2's total correction failed the rule on all games together but passed clearly in the UK competitions
(development -0.0074, interval -0.0113 to -0.0036; 2022-26 -0.0071, -0.0110 to -0.0028). It is served for UK totals only. This is a choice by competition made after
seeing the scores (about 60 comparisons were on the page; it survives a correction for that many). The served mix was then scored once as a whole (served.csv).
Rain on the total (part of L1) has a development interval that just includes zero (-0.0020, +0.0003); it is served because an earlier round had already
chosen it and 2022-26 supports it (-0.0032, -0.0011). It acts only when the request says rain.

Amendment (22 Dec 2026, after a check on new games showed sides read wrongly; that check's games and results were not opened, only the faults named to us were used): names only, no refit.
A side is matched only within its own kind (senior men, women, under-age, second side). A side with too few stored games is refused. The limit was set on games to 15 Dec 2026:
the served forecast against one that knows only the usual home edge and spread, by the smaller number of games of the two sides in the three years before (log loss).
Limit 1: at 1-2 games all three families gain in both periods; at 0 games internationals and women's games do not, and the gain of the UK cup ties did not hold for the winner and total since 2023.
