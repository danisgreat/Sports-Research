# Plan: toss and pitch report in the cricket model. Written 22 Dec 2026 (UTC) before any result was seen.

Owner's request: get the toss and the pitch report before the game starts, use them in the cricket model, find more sources.

Known before starting: knowing the batting order improves T20 totals (18 and 22 Dec reports). 2023-2026 was already looked at by
earlier rounds, so nothing here is a clean test. The clean test starts with games logged after this file.

Data: Cricsheet all_json (toss winner, decision, runs by over). Pitch reports: dated preview articles from sites whose robots.txt
allows reading (CREX, CricketAddictor). An article counts only if it was published before the match day ended in play, i.e. its
first-published time is before the match date's play; articles on or after the day following the match are dropped. The words are
turned into fields by fixed rules (no hand reading of single matches, no result seen while writing the rules).
No price, tip, prediction or bookmaker number is read from any article.

Outcome: runs relative to the walk-forward mean of the 17 Dec model (run / mean - 1), first innings total, T20 over 6, ODI over 10.
Questions, each fitted on earlier games only, whole-match bootstrap, 95% interval:
 T1 toss choice   does "winner chose to bat" against "was sent in" say anything beyond the batting order itself?
 T2 surprise      the same, relative to how often captains at that ground / competition choose to bat (past games only)
 P1 pitch words   batting-friendly / bowling-friendly / slow or spin / seam / dew, one shrunk ridge correction of the mean
 P2 stated score  the article's stated average or par first-innings score relative to the model's mean
 P3 both          P1 + P2 + T2 together
Keep rule: a piece moves the probability only if log loss at the five usual lines improves out of time with the interval below 0.
Otherwise it is collected, shown and logged, and does NOT move the probability.
