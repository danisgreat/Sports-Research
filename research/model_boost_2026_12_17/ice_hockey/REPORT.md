# Ice hockey model boost (17-18 December 2026)

## In short

- **Data.** The table has 122,437 dated games from 17 competitions, covering 1 July 2009 (in practice from September
  2010) to 16 December 2026. Each row has the regulation score and the final score, including the OT goal or the
  shootout goal. The previous table had 63,383 games: KHL, AHL, DEL, Swiss National League, Metal Ligaen and AIHL
  are new, and the Liiga and Czech Extraliga seasons before 2019 have been added.
- **Winner.** The winner is a dynamic Poisson attack/defence rating on regulation goals. On top of it sit:
  - a regulation score grid that inflates regulation ties and moves probability between one-goal and two-goal
    margins (the empty-net effect);
  - a logistic model for who wins the OT/shootout;
  - a rest and schedule GLM with fast "recent residual" features;
  - a shrink that pulls total projections toward the league's level.
  Every part was refitted each 1 January on earlier rows only.
- **Against the current approach** (the repository's ridge on rolling ratings with kernel probabilities), measured on
  the same 52,786 untouched 2020-2026 games:
  - mean log loss over 11 margin/total events improves from 0.5638 to 0.5601, and Brier from 0.1908 to 0.1894;
  - margin MAE improves from 2.123 to 2.087 goals; total MAE is about equal (1.852 vs 1.851);
  - the boost is better in 16 of 17 competitions; the exception is NHL preseason.
- **Book-line test (final exam, never used for fitting or choice).** It covers 282 of 284 ice hockey rows (56
  games).
  - On every logged side, the model's side hits 58.4% (136/233). The game-bootstrap 95% interval is 50.2-66.4%,
    which is **not above the 52.38% break-even**.
  - Moneyline rows inflate that rate (a favourite is not priced at -110). Without them the model hits 55.8%
    (91/163, interval 45.6-65.7%).
  - The only subsets whose interval clears 52.38% are the strong-opinion tiers (|p-0.5| >= 0.08). For example,
    totals hit 30/39 (77%, game bootstrap 57-95%). But these are post-hoc slices of a 56-game sample, and an
    almost identical earlier model version had totals at 46.7% on the same rows.
  - **No edge against the books is demonstrated.**
- **Monte Carlo.** 126,583,500 simulated games (1,500 per walk-forward test game, 2016-2026) plus 30,100,000
  book-line bootstrap resamples: 156,683,500 draws in all (`results/simulation.json`).

## Data used

All the data stays in the private folder `~/sports_private_data/model_boost_2026_12_17/ice_hockey/`. It is built by
`data.py`, and its receipts are in `tables/receipts.csv` (1,124 files, each with its URL, retrieval time and
sha256).

- **Flashscore season results pages** are the main source: 11 competitions, seasons 2010-11 to 2026-27.
  - They were loaded in the pre-installed headless Chromium by
    `research/audit_2026_12_17/gap_fill/ice_hockey_r4/fs_browser.js`, one page at a time with 2 s gaps.
  - The script clicks "Show more matches" and keeps only the page HTML and the results feed blocks the page itself
    received. Only date, clubs, final score, regulation score and status are read.
  - No odds field is read or written: the result feeds carry no price fields.
  - 22 pages (DEL 2022-23 onward and all of the Swiss National League) were captured on 18 December, after the
    first capture crashed.
- **Gap-fill rows** (`audit_20261217/gap_fill/combined.csv`, fit_allowed=1 only, one source per
  competition-year) are used for the Czech U20 (hokej.cz), Finland U20 (Flashscore/leijonat), Jastar, Kazakhstan
  and Latvia.
- **NHL API rows are not used for fitting** (they are coverage only).
- **MoneyPuck game-level xG** is joined to 20,901 of the 21,135 NHL games. It enters only through the rating update,
  after the game (wx = 0.5 blends xG with goals in the update).
- **Cross-check against official sources.** Each official row was matched to a Flashscore row on date ±1 day and
  score:

  | competition | source | rows matched |
  |---|---|---|
  | Liiga | liiga.fi API | 3,659 / 3,659 |
  | Czech Extraliga | hokej.cz | 3,411 / 3,411 |
  | HockeyAllsvenskan | swehockey | 1,263 / 1,264 |
  | SHL | swehockey | 147 / 147 |

- **Skipped rows:**
  - 66 all-star games;
  - 28 abandoned or awarded games;
  - 14 rows with a regulation status but level scores;
  - 8 rows marked OT whose margin was not 1.

Games per competition and year (UTC dates). The table also has 2010 rows, which serve as warm-up:

| competition | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | all (2010-2026) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| AHL | 1262 | 1188 | 1218 | 1219 | 1189 | 1182 | 1218 | 1206 | 1218 | 434 | 849 | 1292 | 1225 | 1250 | 1267 | 1206 | 18938 |
| AIHL | 0 | 109 | 115 | 113 | 115 | 115 | 115 | 115 | 115 | 0 | 0 | 64 | 135 | 155 | 117 | 154 | 1537 |
| Czech Extraliga | 438 | 445 | 452 | 440 | 440 | 458 | 454 | 417 | 456 | 327 | 491 | 444 | 411 | 428 | 460 | 357 | 7161 |
| Czech U20 Extraliga | 11 | 388 | 332 | 455 | 398 | 449 | 409 | 491 | 433 | 138 | 258 | 485 | 472 | 465 | 471 | 442 | 6097 |
| DEL | 396 | 405 | 407 | 414 | 395 | 416 | 438 | 383 | 401 | 158 | 506 | 460 | 438 | 391 | 427 | 353 | 6608 |
| Denmark Metal Ligaen | 209 | 204 | 220 | 220 | 244 | 264 | 310 | 281 | 233 | 205 | 241 | 251 | 265 | 246 | 261 | 231 | 3989 |
| Finland U20 SM-sarja | 11 | 28 | 258 | 418 | 415 | 465 | 321 | 431 | 429 | 307 | 371 | 483 | 510 | 459 | 434 | 419 | 5759 |
| HockeyAllsvenskan | 430 | 400 | 393 | 439 | 407 | 388 | 414 | 422 | 425 | 308 | 445 | 411 | 407 | 416 | 423 | 397 | 6738 |
| Jastar Hokei Ligasy | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 82 | 322 | 297 | 304 | 325 | 356 | 317 | 2003 |
| KHL | 681 | 794 | 834 | 894 | 971 | 940 | 918 | 762 | 816 | 732 | 837 | 617 | 856 | 797 | 855 | 764 | 13504 |
| Kazakhstan Pro Hokei Ligasy | 18 | 296 | 180 | 307 | 310 | 303 | 302 | 318 | 340 | 304 | 383 | 319 | 321 | 249 | 275 | 299 | 4524 |
| Latvia Premjerliga | 8 | 75 | 109 | 123 | 126 | 143 | 119 | 124 | 150 | 102 | 156 | 166 | 164 | 142 | 178 | 176 | 2061 |
| Liiga | 460 | 477 | 471 | 451 | 498 | 498 | 513 | 486 | 488 | 339 | 554 | 499 | 497 | 524 | 533 | 535 | 8065 |
| NHL | 1319 | 757 | 1407 | 1270 | 1329 | 1312 | 1363 | 1363 | 1371 | 596 | 1441 | 1489 | 1388 | 1424 | 1433 | 1314 | 21135 |
| NHL Preseason | 101 | 0 | 104 | 104 | 104 | 105 | 108 | 108 | 104 | 12 | 103 | 105 | 111 | 104 | 104 | 65 | 1541 |
| SHL | 400 | 408 | 400 | 387 | 403 | 420 | 426 | 404 | 421 | 343 | 434 | 410 | 416 | 413 | 428 | 353 | 6665 |
| Swiss National League | 353 | 344 | 380 | 352 | 361 | 355 | 363 | 324 | 373 | 233 | 440 | 380 | 428 | 401 | 442 | 371 | 6112 |

The share of games settled in regulation is close to the known values: 77.0% in the NHL (14.3% OT, 8.7% SO), and
77-89% elsewhere (`tables/coverage.csv` and the `decided` column).

## Models tried (walk-forward only)

The rules:

- Every prediction uses results dated before the game's UTC date. Games on the same date never update each other.
- Calibration is refitted each 1 January on the four previous calendar years.
- Model choices were made on the 2016-2019 games. 2020-2026 is reported as untouched.

| version | what | mean ll 2016-19 (choice) | mean ll 2020-26 (untouched) |
|---|---|---|---|
| current approach | ridge on rolling ratings, kernel probabilities (`ml/sport_models/engine.py` reproduced) | 0.56437 | 0.56384 |
| v2 | Poisson ratings retuned on all 17 competitions, plus a rest GLM and EWMA residual features (ew = 0.1) | 0.56003 | 0.56068 |
| v3 | v2 + a total shrink toward the pool's mean log rate | 0.55980 | 0.56011 |
| **v4 (final)** | v2 + a total shrink toward an EWMA of the league's pre-game mean log rate | **0.55959** | **0.56009** |
| blend v4 + current approach | logit blend with w = 0.9 (margins) and 0.8 (totals), chosen on 2016-19 | margin 0.54993 vs 0.55003; total 0.57088 vs 0.57106 | margin 0.55394 vs 0.55413; total 0.56675 vs 0.56724 |

- **Rating tuning** (`validate.py tune`, `results/tuning_log.csv`) maximised the regulation-goal Poisson
  likelihood on 2012-2015 only.
  - It ran coordinate descent on the global settings, then on per-competition settings for the 9 competitions with
    at least 1,500 tuning games.
  - The global settings chosen were k = 0.01, shrink 0.8 at a season break of 90 or more days, and newcomer
    defence -0.3. The newcomer setting was checked against -0.4 and -0.5: the difference was under 0.0002.
  - The per-competition k ranges from 0.004 (AHL) to 0.008 (Czech).
- **EWMA residual features.** For each club, the fast average (alpha) of its recent total and margin residuals
  against the ratings enters the rest GLM. The alpha was chosen from {off, 0.05, 0.1, 0.2, 0.3} by the
  out-of-time GLM likelihood on 2016-2019: 0.1 won (+0.001 per game against off).
- **Total shrink.** The walk-forward showed that total projections were too wide: the calibration slope of the
  actual total on the predicted total was 0.3-0.75 in most leagues. The grid now multiplies the game's deviation
  from the league level by exp(k), with k fitted per competition (k about -0.3 in the NHL and -0.7 in the Swiss
  league).
  - v3 shrank toward the pool's rating level. That under-predicted totals by 0.07 goals, because the rating level
    and the average projection drift apart.
  - v4 shrinks toward an EWMA of the league's pre-game projections. It is unbiased: mean predicted total 5.875 vs
    actual 5.876, and P(over 5.5) 0.4998 vs 0.4997.
- **Ensemble with the current approach.** It improves log loss by only 0.0002-0.0005, and it would mean committing
  the kernel archive. It is not used.

Not tried, or left out because there was no data:

- line-ups and goalies (no reliable history, and the spec says not to invent them);
- shots/xG outside the NHL;
- a GBM stacker (the rating/GLM residuals left little structure: the margin calibration slopes are 0.94-0.98 in the
  main leagues).

## Walk-forward results against the current approach (untouched 2020-2026, same games)

Log loss of P(event) is averaged over home margin > -2.5, -1.5, -0.5, 0.5, 1.5, 2.5 and total > 3.5 ... 7.5
(lower is better). The full table is in `results/walkforward_metrics.csv`, which also has the 2016-2026 and
2016-2019 periods and the Brier/MAE/RMSE columns.

| competition | games | mean ll, boost | mean ll, current | winner ll, boost | winner ll, current | home -1.5 ll, boost | home -1.5 ll, current | over 5.5 ll, boost | over 5.5 ll, current |
|---|---|---|---|---|---|---|---|---|---|
| ALL | 52786 | 0.5601 | 0.5638 | 0.6452 | 0.6519 | 0.5981 | 0.6031 | 0.6702 | 0.6714 |
| AHL | 7511 | 0.581 | 0.5815 | 0.6848 | 0.686 | 0.6163 | 0.6176 | 0.6875 | 0.6874 |
| AIHL | 620 | 0.4686 | 0.5075 | 0.5696 | 0.6181 | 0.5955 | 0.6238 | 0.3718 | 0.419 |
| Czech Extraliga | 2914 | 0.5582 | 0.56 | 0.6599 | 0.6604 | 0.612 | 0.6141 | 0.6741 | 0.6746 |
| Czech U20 Extraliga | 2723 | 0.5685 | 0.5724 | 0.6475 | 0.6573 | 0.6141 | 0.6179 | 0.6715 | 0.6718 |
| DEL | 2721 | 0.5642 | 0.5676 | 0.6499 | 0.6584 | 0.6137 | 0.619 | 0.689 | 0.6906 |
| Denmark Metal Ligaen | 1700 | 0.5546 | 0.5562 | 0.6246 | 0.6275 | 0.6067 | 0.6109 | 0.6836 | 0.6822 |
| Finland U20 SM-sarja | 2953 | 0.5658 | 0.5663 | 0.639 | 0.6388 | 0.5974 | 0.5981 | 0.6615 | 0.6624 |
| HockeyAllsvenskan | 2779 | 0.5662 | 0.5689 | 0.6462 | 0.6535 | 0.6077 | 0.609 | 0.6921 | 0.691 |
| Jastar Hokei Ligasy | 1573 | 0.4795 | 0.4952 | 0.479 | 0.5154 | 0.4631 | 0.4946 | 0.5774 | 0.5734 |
| KHL | 5458 | 0.549 | 0.5532 | 0.6458 | 0.6526 | 0.571 | 0.5778 | 0.6632 | 0.6662 |
| Kazakhstan Pro Hokei Ligasy | 2136 | 0.521 | 0.5282 | 0.5541 | 0.5662 | 0.5193 | 0.5301 | 0.6658 | 0.6725 |
| Latvia Premjerliga | 1060 | 0.4673 | 0.4865 | 0.466 | 0.4959 | 0.4716 | 0.4943 | 0.5823 | 0.5876 |
| Liiga | 3477 | 0.5676 | 0.5692 | 0.6672 | 0.6678 | 0.6077 | 0.6094 | 0.6734 | 0.675 |
| NHL | 9085 | 0.5736 | 0.5778 | 0.6657 | 0.6735 | 0.61 | 0.6151 | 0.6817 | 0.6832 |
| NHL Preseason | 596 | 0.5801 | 0.5755 | 0.6733 | 0.6776 | 0.6779 | 0.665 | 0.7029 | 0.6981 |
| SHL | 2793 | 0.5722 | 0.5735 | 0.6683 | 0.6695 | 0.6293 | 0.6304 | 0.6803 | 0.6797 |
| Swiss National League | 2687 | 0.568 | 0.5699 | 0.6579 | 0.6626 | 0.631 | 0.6347 | 0.6913 | 0.6865 |

Calibration (deciles of every event probability, 2016-2026) is in `results/calibration.csv`.

- For margins, predicted 0.063 / 0.453 / 0.935 came out at observed 0.071 / 0.454 / 0.927.
- For totals, predicted 0.156 / 0.448 / 0.753 came out at 0.157 / 0.446 / 0.761. The over side of the 0.6-0.8 deciles
  is under-predicted by about 1 point (the v3 version was under by 1.5-2 points).
- The extreme deciles are slightly over-confident.

## Outcome distributions and contract families

`predict.py` returns, for every contract the owner's format produces:

- **HANDICAP** (including OT and the shootout goal; -0.5 equals the winner);
- **WINNER**;
- **TOTAL goals** including OT/SO;
- **TEAM_TOTAL**;
- 60-minute (regulation-only) endpoints, when a card asks for them.

Integer lines get `p_push`.

How the distributions are built:

- The regulation score grid includes the regulation-tie inflation (log weight t0) and the one-goal to two-goal
  transfer (t1, t2). Together these give the regulation-tie share and the empty-net effect on ±1.5.
- When regulation ends level, the OT/SO winner adds one goal.

Monte Carlo check (`results/simulation_checks.csv`): simulated frequencies against actual frequencies over 2016-2026.
The NHL regulation-tie share is 0.223 simulated against 0.224 actual, and the home -1.5 cover rate is 0.321
against 0.322.

| comp | games | home_win_sim | home_m15_sim | away_p15_sim | over55_sim | reg_tie_sim | home_win_act | home_m15_act | away_p15_act | over55_act | reg_tie_act |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NHL | 14494 | 0.5395 | 0.3208 | 0.6792 | 0.5324 | 0.2228 | 0.5376 | 0.3221 | 0.6779 | 0.5362 | 0.2243 |
| AHL | 12347 | 0.5325 | 0.3109 | 0.6891 | 0.5283 | 0.2249 | 0.5285 | 0.3134 | 0.6866 | 0.5354 | 0.2263 |
| KHL | 8894 | 0.5375 | 0.2932 | 0.7068 | 0.3754 | 0.2262 | 0.5449 | 0.2958 | 0.7042 | 0.3736 | 0.2272 |
| Liiga | 5466 | 0.5465 | 0.3051 | 0.6949 | 0.3988 | 0.2312 | 0.5527 | 0.3108 | 0.6892 | 0.4065 | 0.2327 |
| Czech Extraliga | 4703 | 0.584 | 0.3382 | 0.6618 | 0.4148 | 0.216 | 0.5773 | 0.3355 | 0.6645 | 0.4023 | 0.222 |
| Finland U20 SM-sarja | 4629 | 0.5557 | 0.3452 | 0.6548 | 0.5829 | 0.1883 | 0.5487 | 0.3435 | 0.6565 | 0.5926 | 0.1875 |
| Czech U20 Extraliga | 4513 | 0.5529 | 0.351 | 0.649 | 0.5994 | 0.1784 | 0.5537 | 0.3607 | 0.6393 | 0.6005 | 0.1748 |
| SHL | 4468 | 0.5742 | 0.3384 | 0.6616 | 0.4173 | 0.2124 | 0.5781 | 0.3413 | 0.6587 | 0.3995 | 0.2124 |
| HockeyAllsvenskan | 4456 | 0.56 | 0.3371 | 0.6629 | 0.4528 | 0.2201 | 0.5613 | 0.3357 | 0.6643 | 0.4509 | 0.2226 |
| DEL | 4371 | 0.5633 | 0.3361 | 0.6639 | 0.4968 | 0.2029 | 0.5701 | 0.3372 | 0.6628 | 0.5058 | 0.2084 |
| Swiss National League | 4110 | 0.5748 | 0.3477 | 0.6523 | 0.4627 | 0.2119 | 0.5776 | 0.3557 | 0.6443 | 0.4606 | 0.2114 |
| Kazakhstan Pro Hokei Ligasy | 3413 | 0.5391 | 0.3394 | 0.6606 | 0.4713 | 0.1888 | 0.533 | 0.3384 | 0.6616 | 0.4694 | 0.1837 |
| Denmark Metal Ligaen | 2788 | 0.5667 | 0.3569 | 0.6431 | 0.5231 | 0.1948 | 0.5621 | 0.3637 | 0.6363 | 0.5287 | 0.1951 |
| Jastar Hokei Ligasy | 2003 | 0.5299 | 0.3838 | 0.6162 | 0.7407 | 0.1406 | 0.5362 | 0.3869 | 0.6131 | 0.7214 | 0.1148 |
| Latvia Premjerliga | 1620 | 0.5358 | 0.3874 | 0.6126 | 0.7101 | 0.139 | 0.5272 | 0.3846 | 0.6154 | 0.6685 | 0.1414 |
| AIHL | 1085 | 0.5275 | 0.37 | 0.63 | 0.8096 | 0.1486 | 0.529 | 0.3908 | 0.6092 | 0.8046 | 0.1281 |
| NHL Preseason | 1029 | 0.5843 | 0.3549 | 0.6451 | 0.5114 | 0.2107 | 0.586 | 0.3673 | 0.6327 | 0.5053 | 0.206 |

## Book-line test (final exam)

`BOOK_LINES.csv` has 284 ice hockey rows from 56 games, July-December 2026. The model gives p(side wins | decided)
using only results dated before the matched game's UTC date. The two unmatched upper-bound rows, if there were any,
would use results dated at least 4 days before.

- **Matching.** All 284 rows were matched to the results table. In a series (the same two clubs on consecutive
  days), the card's game is the one whose final score reproduces the logged grades. This fixed two AHL cards that
  had first been matched to the wrong game of the series. After that, the logged grades agree with this table's own
  grading on 99.3% of rows.
- **8 repaired rows.** `BOOK_LINES.csv` holds 8 rows with line 20.0 on TOTAL/TEAM_TOTAL that are really team
  handicaps (contract text "Liberec U20 +1.5 goals", "MHK Aktobe U20 +4.5"). They were rebuilt as HANDICAP rows
  (`repair_book_rows`). **The book-lines agent should fix its parser for these.**
- **Probability scores over all 282 covered rows:** Brier 0.2333 against 0.25 for a coin flip, and log loss 0.656
  against 0.693.
- **Intervals.** Wilson intervals assume independent rows. The game-level bootstrap resamples games, and the rows
  within a game are correlated. The verdict needs both lower bounds above 0.5238.
- **Moneylines.** WINNER rows are moneylines, so 52.38% is not their break-even; for them the hit rate is not a
  measure of value.

| set | edge_at_least | n | games | hits | hit_rate | wilson_lo | wilson_hi | game_boot_lo | game_boot_hi | beats_breakeven_with_interval |
|---|---|---|---|---|---|---|---|---|---|---|
| logged | 0.0 | 233 | 56 | 136 | 0.584 | 0.52 | 0.645 | 0.502 | 0.664 | False |
| logged | 0.03 | 173 | 54 | 102 | 0.59 | 0.515 | 0.66 | 0.5 | 0.674 | False |
| logged | 0.05 | 146 | 50 | 93 | 0.637 | 0.556 | 0.711 | 0.559 | 0.712 | True |
| logged | 0.08 | 109 | 43 | 74 | 0.679 | 0.586 | 0.759 | 0.59 | 0.765 | True |
| logged_unique | 0.0 | 233 | 56 | 136 | 0.584 | 0.52 | 0.645 | 0.502 | 0.662 | False |
| logged_unique | 0.03 | 173 | 54 | 102 | 0.59 | 0.515 | 0.66 | 0.5 | 0.676 | False |
| logged_unique | 0.05 | 146 | 50 | 93 | 0.637 | 0.556 | 0.711 | 0.559 | 0.711 | True |
| logged_unique | 0.08 | 109 | 43 | 74 | 0.679 | 0.586 | 0.759 | 0.59 | 0.764 | True |
| all_rows | 0.0 | 144 | 56 | 86 | 0.597 | 0.516 | 0.674 | 0.522 | 0.669 | False |
| all_rows | 0.03 | 114 | 54 | 69 | 0.605 | 0.514 | 0.69 | 0.523 | 0.682 | False |
| all_rows | 0.05 | 100 | 50 | 64 | 0.64 | 0.542 | 0.727 | 0.566 | 0.71 | True |
| all_rows | 0.08 | 76 | 43 | 51 | 0.671 | 0.559 | 0.766 | 0.586 | 0.753 | True |
| logged_excl_WINNER | 0.0 | 163 | 56 | 91 | 0.558 | 0.482 | 0.632 | 0.456 | 0.657 | False |
| logged_excl_WINNER | 0.03 | 115 | 45 | 67 | 0.583 | 0.491 | 0.669 | 0.461 | 0.699 | False |
| logged_excl_WINNER | 0.05 | 102 | 42 | 62 | 0.608 | 0.511 | 0.697 | 0.485 | 0.721 | False |
| logged_excl_WINNER | 0.08 | 78 | 34 | 53 | 0.679 | 0.57 | 0.773 | 0.551 | 0.797 | True |
| logged_HANDICAP | 0.0 | 52 | 34 | 27 | 0.519 | 0.387 | 0.649 | 0.346 | 0.691 | False |
| logged_HANDICAP | 0.03 | 48 | 32 | 27 | 0.562 | 0.423 | 0.693 | 0.383 | 0.733 | False |
| logged_HANDICAP | 0.05 | 46 | 31 | 27 | 0.587 | 0.443 | 0.717 | 0.405 | 0.76 | False |
| logged_HANDICAP | 0.08 | 35 | 25 | 21 | 0.6 | 0.436 | 0.744 | 0.4 | 0.788 | False |
| logged_TEAM_TOTAL | 0.0 | 4 | 3 | 2 | 0.5 | 0.15 | 0.85 | 0.0 | 1.0 | False |
| logged_TEAM_TOTAL | 0.03 | 4 | 3 | 2 | 0.5 | 0.15 | 0.85 | 0.0 | 1.0 | False |
| logged_TEAM_TOTAL | 0.05 | 4 | 3 | 2 | 0.5 | 0.15 | 0.85 | 0.0 | 1.0 | False |
| logged_TEAM_TOTAL | 0.08 | 4 | 3 | 2 | 0.5 | 0.15 | 0.85 | 0.0 | 1.0 | False |
| logged_TOTAL | 0.0 | 107 | 55 | 62 | 0.579 | 0.485 | 0.669 | 0.448 | 0.708 | False |
| logged_TOTAL | 0.03 | 63 | 33 | 38 | 0.603 | 0.48 | 0.715 | 0.431 | 0.766 | False |
| logged_TOTAL | 0.05 | 52 | 28 | 33 | 0.635 | 0.499 | 0.752 | 0.451 | 0.815 | False |
| logged_TOTAL | 0.08 | 39 | 22 | 30 | 0.769 | 0.617 | 0.874 | 0.575 | 0.946 | True |
| logged_WINNER | 0.0 | 70 | 42 | 45 | 0.643 | 0.526 | 0.745 | 0.486 | 0.789 | False |
| logged_WINNER | 0.03 | 58 | 36 | 35 | 0.603 | 0.475 | 0.719 | 0.431 | 0.766 | False |
| logged_WINNER | 0.05 | 44 | 29 | 31 | 0.705 | 0.558 | 0.818 | 0.523 | 0.867 | False |
| logged_WINNER | 0.08 | 31 | 20 | 21 | 0.677 | 0.501 | 0.814 | 0.452 | 0.875 | False |

Verdict:

- On all logged sides, and on all non-moneyline sides, the interval includes the 52.38% break-even.
- Only the strongest-opinion slices (|p-0.5| >= 0.08) clear it, and they rest on 21-43 games. The slice was chosen
  among four thresholds and five families, and the totals result moved from 46.7% (v3) to 57.9% (v4) on the same
  rows after a small model change.
- **This is not evidence of beating the sportsbooks.** It would need several hundred more logged games to confirm or
  reject.

## Limits

- No line-ups, goalie starts or injuries; ratings react to them only after the fact.
- Internationals (IIHF, Euro Hockey Tour) are not modelled. Any competition not modelled gets a generic hockey
  prior with average teams, and the `basis` says so.
- AIHL, Jastar and Latvia are small and lopsided leagues. Their log losses are low because of mismatched clubs, not
  because of model skill.
- NHL preseason is a little worse than the current approach (596 games, rosters unknown).
- The 2020 and 2021 seasons are short and unusual (COVID).
- The book-line set is small (56 games). Its results are dominated by noise.

## Files

Committed folder (`research/model_boost_2026_12_17/ice_hockey/`):

- `data.py`: training table and receipts.
- `model.py`: ratings, grid, GLM and the reproduced baseline.
- `validate.py`: tune, walk, export, mc, book and blend.
- `predict.py`: needs numpy only. It uses the committed `params.json` (rater settings and per-competition
  calibration for every refit year 2016-2027), `state.csv` (club ratings and EWMA residuals as of 15 December 2026)
  and `pools.csv` (league level and home edge).
- `tests/test_predict.py`.
- `results/`.

Private folder (`~/sports_private_data/model_boost_2026_12_17/ice_hockey/`):

- `raw/` (the captures);
- `tables/games.csv`;
- `fold_predictions*.csv.gz`;
- `book_line_predictions.csv`;
- earlier-version metrics.

Order of the full rebuild: `python3 -I data.py`, then `validate.py tune`, `walk`, `export`, `mc`, `book`, `blend`.
