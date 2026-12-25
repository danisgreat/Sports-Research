# Plan, written 22 Dec 2026 BEFORE any run of mine (baseball + cricket, bookmaker-free)

Known before starting (read from the 17/18 Dec reports, so 2023-2026 is "exposed", and so is most of 2018-2022):
branch improve_model results; T20 chase shift x rho looked better than shift-only on 2018-2026; improved MLB run factor
helps run line, did not help totals inside a layer that used the bookmaker's line.

Walk-forward: every fitted number used in year Y comes from innings/games before 1 Jan Y (states: before the game day).
Development = 2016-2022 (chooses). Exposed check = 2023 to 15 Dec 2026 (one look per variant). Clean = 16 Dec 2026 on (coordinator).
Lines: half points where main's own pre-toss (cricket) / main's own score model (baseball) says P(over) or P(cover) is about
0.20, 0.35, 0.50, 0.65, 0.80. Same lines for every model. Scorer W/harness/score.py, whole-game bootstrap.
Keep rule: development interval of the log-loss difference against the current best below 0 AND exposed point estimate not worse.
Steps are cumulative: a variant is compared with the best kept so far. No bookmaker number is read anywhere in my scripts.

## Cricket (at most 8 variants)
Primary cell: T20/Hundred, both named sides, batting order unknown, first-innings total and over 6. Also order known; ODI.
Incumbents: main `p` (assumes the named side bats first) and main `p_pre_toss`. A model change must beat p_pre_toss.
 C1 imp1    branch improve_model as is (chase shift re-chosen yearly; residual states for T20 over 6 and ODI over 5)
 C2 chase2  chase simulation: shift x rho x spread of the chaser, chosen every 1 Jan on the previous six years
 C3 level   residual-state mean correction (alpha 300) for the full totals, ODI over 10 and T20 over 10 too
 C4 joint   joint time-decayed ridge ratings (level + bat + bowl + venue solved together, monthly) and powerplay / middle /
            death phase strengths as extra inputs of the residual correction (era drift, stronger venue shrinkage live here)
 C5 shape   spread multiplier and residual shape by family (men/women x league/international), shrunk to the pooled shape
 C6 gbm2    boosted mean model on residuals with the C4 inputs, averaged with the kept mean
 C7 temp    logistic slope/intercept calibration of the final probability per target and family, earlier years only
 C8 combo   the kept pieces together (this is what is served)
 Not repeated: toss-mixture weights other than 0.5 and weather (18 Dec: no gain).

## Baseball (at most 8 variants)
Groups: MLB; summer leagues (Triple-A x2, LMB, NPB, KBO, CPBL); winter/other. Families WINNER, HANDICAP +-1.5/2.5, TOTAL.
Incumbent: main predict.py (v1 ratings + score distribution), score-only.
 B1 imp     improved MLB run factor used for ALL families, totals included
 B2 size    overdispersion by total level: NB size x (E total / 8.8)^c, c from earlier years
 B3 drift   residual states (competition fast/slow, team, park) as a small ridge correction of the run means, all competitions
 B4 park    multi-season shrunk park factor outside MLB (inside the B3 ridge)
 B5 caltot  logistic calibration of P(over) near the line, per competition group, earlier years only
 B6 calmar  the same for run line and winner
 B7 extras  extra-innings table from seasons with the current rule only (runner on second) per competition
 B8 combo   kept pieces together (served)
Tue Dec 22 03:35:11 UTC 2026

## Added 22 Dec after the coordinator's third note (schedule load), before any result was seen
 S1 (both sports): the walk-forward value of rest / layoff / games in 7 days / travel: the kept model with real rest against the same
 model with a neutral median rest. This is a required evidence table, not a candidate; a new schedule feature would count as a variant.

## Clarified 22 Dec before any baseball result was seen
 One joint score distribution must serve winner, run line and total, so a baseball mean/shape variant (B1-B4, B7) is kept per group (MLB, summer,
 winter) on the pooled loss of the three families ("ALL"); the per-family rows are reported. Calibration (B5, B6) is decided per family.
 Cricket decisions are per target (over 6, over 10, first-innings total, ODI over 5 / 10 / total).

## Added 22 Dec AFTER the results were seen (written down so nobody mistakes it for a plan)
 C8 as served: the refitted T20 chase (C2) is used for internationals only. The by-group table showed no 2016-2022 gain in T20 leagues taken alone
 (+0.00008, -0.00073 to +0.00094), so the leagues keep main's chase. The same table also showed the leagues worse on 2023-2026, so this split was not blind.
 No other choice was changed after its results. The Drive cricket table also holds 7 matches of 16 Dec 2026; they are cut out of every fit and score.
