# Toss and pitch report: what was tested, 23 December 2026

**Result:** the batting order changes the forecast and is now used by both cricket models. Who chose it, why, and what the pitch report says did not make past forecasts better, so they are shown on the card and saved, but do not move the probability.

The plan and the rule for keeping a piece were written before any result was seen (PLAN.md). The rule: a piece moves the probability only if it lowers the forecast error (log loss) on later games, with the whole 95% range below zero.

## 1. The batting order: used

Before the toss the model averages batting first and batting second. Once the order is known it uses the right one. Earlier rounds measured this gain: 0.036 lower error on T20 innings totals overall, 0.011 in the Big Bash. The old model ignored the toss line until today and always assumed the named team batted first; that is fixed.

## 2. Who chose, and how unusual the choice was: not used

Tested on 2018 to 2026, each year forecast from earlier years only, against the model that already knows the batting order.

| Line | Innings | Change in error | 95% range |
|---|---|---|---|
| T20 innings total | 11,458 | −0.00041 | −0.00091 to +0.00007 |
| T20 after 6 overs | 12,011 | −0.00002 | −0.00027 to +0.00021 |
| One-day innings total | 2,732 | −0.00003 | −0.00033 to +0.00028 |
| One-day after 10 overs | 3,005 | −0.00008 | −0.00073 to +0.00067 |

Teams that chose to bat scored about 2.5 runs fewer than expected compared with teams that were sent in. That gap is real in the averages but too small to improve a forecast.

## 3. The pitch report: not used

2,754 dated articles from CricketAddictor and CREX were matched to 2,157 games. 2,048 of those games are in the test below (1,632 T20, 416 one-day). Each month was forecast from earlier months only.

| Line | Games scored | What the report says about the pitch | Stated average or par score | Both |
|---|---|---|---|---|
| T20 innings total | 1,531 | +0.00003 (−0.0029 to +0.0029) | −0.00075 (−0.0023 to +0.0009) | −0.00016 (−0.0035 to +0.0031) |
| T20 after 6 overs, batting first | 1,531 | +0.00035 (−0.0018 to +0.0024) | +0.00063 (−0.0006 to +0.0019) | +0.00109 (−0.0012 to +0.0034) |
| T20 after 6 overs, chasing | 1,501 | −0.00085 (−0.0034 to +0.0019) | −0.00049 (−0.0020 to +0.0011) | −0.00083 (−0.0037 to +0.0021) |
| One-day innings total | 299 | +0.00072 (−0.0044 to +0.0060) | −0.00223 (−0.0067 to +0.0025) | −0.00065 (−0.0068 to +0.0054) |
| One-day after 10 overs, batting first | 299 | −0.00379 (−0.0120 to +0.0043) | +0.00029 (−0.0051 to +0.0054) | −0.00266 (−0.0121 to +0.0074) |
| One-day after 10 overs, chasing | 298 | −0.00554 (−0.0131 to +0.0019) | +0.00010 (−0.0020 to +0.0021) | −0.00483 (−0.0125 to +0.0030) |

Negative is better. No range is wholly below zero.

- In T20, pitches called good for batting gave 2.4 more runs than the model expected (848 games) and pitches called good for bowling 8.7 fewer (40 games). The direction is right, but one innings varies far more than that.
- The model already knows the ground's scoring history, which is what most pitch reports repeat.
- **Weak points of this test.** Most of the articles do not prove the hour they were last edited. On the 729 T20 games whose article was not changed later, adding the pitch words made the forecast slightly worse (+0.0024). The years 2023 to 2026 had been looked at in earlier work. One-day numbers are small.
- **What was seen on the way.** The test was also run on 1,522 and 2,049 matched games while articles were still arriving. On the first run one of 18 results passed the rule (one-day, first 10 overs of a chase). It no longer passes on the full set. It is the first thing to check on new games.

## 4. How it will be tested properly

Every live check saves a receipt (`<request>.live.json`) with the toss, the pitch fields, the pages read and the time. Those games are new to the model. Once about 300 have finished, repeat section 3 on them. Switch the pitch step on only if it passes the same rule.

Files: `results/toss_backtest.txt`, `results/pitch_backtest.txt`, `results/pitch_report_fields.csv` (one line per article: address, date, match, fields; no article text), and the three scripts.
