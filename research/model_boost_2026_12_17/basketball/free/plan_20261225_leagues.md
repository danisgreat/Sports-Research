# Separate ratings for the leagues of data round three (written 25 December 2026, 14:07 AEDT, before anything below was scored)
**Leagues tried (both halves, one script, one rule):** FIBA Europe Cup, Spain Liga Femenina, Sweden Basketligan, Sweden Basketligan Women, Denmark Basketligaen, Portugal LPB, Italy Serie A1 Women, Hungary NB I. A, Romania Liga Nationala, Serbia KLS, Bulgaria NBL, Chile LNB,
Taiwan TPBL, Turkish Super League. By their counts alone, known now: TPBL (19 dated games this season) and the Turkish league (none) cannot pass and are refused. Norway is closed: the pages load from another host, and its robots.txt disallows everything.
**Settings:** extra.py as it is (decay 100 days, ridge 5, carry 0.9, average-league numbers of pooled.json from before July 2024). Nothing is tuned, no variant is tried, each league has its own ratings.
**Results used:** proven rows only, from 1 July 2022, finished before the cutoff. Rows without a day enter on the last day they can have been played, so only later games see them; they are never forecast or scored, and count neither as history nor for the spread.
Test per league that has them, as on 25 December for the main table: ratings with and without them on the same dated games after the first of them. They stay if the difference is at most +0.0005 and its 95% interval is not wholly above zero; else they stay out.
**Test:** walk-forward day by day, games of 1 July 2025 to 15 December 2026 that the serving rule would price (120 dated games in 18 months, 30 this season, 5 for each side). The Europe Cup uses FIBA's neutral flag.
**A league is served only if all hold:**
1. 120 dated games since 1 July 2025, 30 since 1 July 2026, 30 tested;
2. actual spread 0.8 to 1.25 times the forecast one, margin and total;
3. average total error within 3 points or 3 standard errors;
4. better than the league's own average (level and home edge known before the game) over sides and totals together: 95% interval wholly below zero.
Points 1 to 3 are the rule of 23 December for the leagues now in extra_leagues.json; point 4 is the one of 25 December for new competitions. No repair, no second try.
**Totals:** 95% interval of the total alone wholly below zero: plain. Estimate below zero but the interval reaches it: served with the words "its total is not proven better than the league average". Estimate at or above zero: the total is refused, sides stay.
**Old results:** more than 45 days after the newest result (the model's own break between seasons) a game counts as a new season with no games, which rule 1 does not price: refused. Before that the answer names the day and age of the newest result.
**No other league may move:** ratings file lines of the four leagues served now, and the 200-request check, must stay byte-identical.
