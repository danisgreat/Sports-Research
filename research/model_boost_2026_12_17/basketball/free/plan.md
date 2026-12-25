# Plan (written 22 December 2026, before any new run): basketball and ice hockey, bookmaker-free

No bookmaker line or price is read by anything below. Periods: tuning of rating settings on games before 2016; choice of variants on
2016-2022 (development); 2023-01-01 to 2026-12-15 is reported once per kept variant and is EXPOSED (earlier agents looked at it).

## Scoring
Shared scorer (harness/score.py), paired by game. Incumbent = main's predict.py model (its stored walk-forward forecasts).
Lines: half points around a neutral centre = the midpoint of the two models' centres (so neither model owns the line).
Basketball: margin centre + {-6,-3,0,3,6}, total centre + {-9,-4,0,4,9}; winner. Hockey: margin half-lines -2.5..2.5 and total half-lines
within 1.5 of the centre, kept only where the midpoint probability is in 0.2-0.8; winner.
## Choice rule
Per class (NBA, NCAA, WNBA, other pro; hockey: NHL, AHL, KHL, Europe+other) and family: keep a change only if the development 95% interval
of the log-loss difference is below 0 and the exposed-year point estimate is not above 0. Otherwise main's model stays for that cell.

## Basketball variants (8)
1 AVAIL    main + played-last-game availability shift (NBA; committed box-score state)
2 BATCH    whole-season ridge ratings (points, time decay, last-season prior), stacked with main's fast/slow/main ratings
3 LUCK     as 2 but tempo-free (possessions x efficiency) with 3-point and free-throw luck shrunk
4 GBM2     gradient boosting refitted on the stack's residual with the new inputs, per class weights, stronger regularisation
5 BLEND    mean of main's forecast and 4
6 SPREAD   log-sd regression on mismatch, expected total, pace, early season, playoffs (margin and total)
7 TAILS    Student-t tails instead of the class residual bank
8 SHRINK   walk-forward shrink of the forecast toward the rating-free centre (fixes slope < 1 if present)
## Hockey variants (8)
1 TUNED_HIER, 2 TUNED_HIERSMALL, 3 EXT: the unfinished round's saved walks (chosen on 2016-2022, not refitted)
4 AVG      average of v4, ext and the tuned walk's distributions
5 FASTSLOW ratings at 3x and 1/3 of the gain added to the goal-rate GLM
6 PLATT    rolling post-calibration of the margin and total CDF
7 LEVEL    faster league scoring level for totals
8 B2B      home/away-specific back-to-back effect per league group
Goalies: not re-run. The data round measured the announced NHL starter at -0.00007 (interval includes 0) and there is no free feed at prediction time.
## Added after the owner's schedule question (22 December, before any stage-2 run)
Basketball variant 8 (SHRINK) is replaced in the list by TRAVEL (college travel/time-zone/altitude margin inputs); a slope check is still reported.
Both sports: effect sizes of back-to-back, short rest and travel are reported with walk-forward evidence (model with minus model without the rest inputs).
## Changes made during the work (22 December), each after seeing only 2016-2022 results
Hockey 7 (LEVEL) was run inside 5 (one walk with fast/slow ratings and a faster scoring level). Hockey 8 (B2B) is replaced by AVG2, the plain average of v4 and
TUNED_HIER, because 3 (EXT) added nothing to the three-way average. PLATT was not re-run: the unfinished round had already measured it as worse than no PLATT on
all lines together. Basketball: the trees' share of the correction (0, half or all) was picked per class from variants 2-5 on 2016-2022.
