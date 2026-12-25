# Soccer without bookmaker input: what is served, and what the tests say (22 December 2026)

## Refit of 25 December 2026
**Training cutoff: 22 December 2026, 12:00 AM AEDT (2026-12-21T13:00Z).** The model holds 979,326 games to 20 December 2026 and refuses a game that started before the cutoff. The sections below describe
the release of 22 December; the figures here replace them where they differ.
- **Data:** 89,052 results added since that release, from Wikipedia (CC BY-SA 4.0), RSSSF, openfootball, OpenLigaDB (ODbL 1.0), martj42, ALeagueStats (CC BY 4.0), LFF.lv, Foot Mercato, PortfolioSports, Protothema, Sport5 and league sites. Sources, terms and
  corrections: `final_training/README.md`. Nothing new was read from Flashscore or ESPN; 88,598 older rows still rest on them.
- **Everything was fitted again** by `refit.py`: ratings, yearly trees, correction layer, spreads, line calibration, the link between the halves (0.028) and the classes of unknown clubs. The rating speeds are those of
  23 December and lie in `params/base/`, so the older models keep theirs.
- **Against the release, same games, 2016 to 15 December 2026** (log loss, 95% interval, whole weeks resampled): goals -0.00059 (-0.00073, -0.00045) on 478,433 games; first half -0.00039 (-0.00060, -0.00018) on
  135,353; corners -0.00024 (-0.00038, -0.00010) on 102,938. No main group is worse (`results/refit_20261225.csv`).
- **Added after that comparison:** 180 league games of 3 to 20 December 2026 in 21 leagues, 16 of them (Israel) from 3 to 15 December, and club keys joined where the games prove one club
  (`cleaning/keys_joined_r3.csv`). Same settings, no new choice. The figures above were not run again.
- **Games whose day is not known** (19,930): the score is real, the day lies between two dates. They move later ratings and are never forecast or scored.
- **Cups:** a season teaches goals only if at most 2% of its ties lack the 90-minute score and it has not far too few draws. Most cups now have such seasons. Only the Israel State Cup and the Liechtenstein cup have
  none: their goals are priced as in an unseen men's cup, their corners are refused. Coupe de France ties are served by kind of tie (`results/cup_ties.csv`).
- **New competitions** (`results/new_competitions.csv`, `new_competitions_families.csv`, `refused.json`): goals of 3. Liga and International tournament are served, and the first half of International tournament and
  EFL Trophy. Refused: goals of EFL Trophy, Canadian Premier League, OFC Professional League and A-League Women, the first half of 3. Liga, and corners of all six, which have none on file.
- **First half with one unknown side in a known league** now passes its test and is served.
- **Names without Latin letters** are matched only to the club stored under that very name.
- **Misspelt country in a competition name** ("Sapin La Liga") is read as the clear match only if both clubs played there in the last 400 days.
- **Last game dates:** a table row of the same two sides up to 2 days before the start is read as this game, not as an earlier one.
- **Refit command:** `python refit.py --table games.parquet --teams teams.csv --work FOLDER`. No command reads a website, and there is no automatic refresh.

**Verdict.** `predict_free.py` gives small, consistent gains over the current model on total goals, first-half goals and corners.
No price, line or opener enters any fit; the contract line is only the threshold. The gains are about 0.1% of the log loss for goals
and corners and 0.2-0.3% for the first half. Nothing here shows that it beats a bookmaker. The years 2023-2026 have been looked at
many times by earlier rounds, so the only clean test is games from 16 December 2026 on.

## Current model (MAIN) against the new one (FREE)
Log loss at realistic lines (half lines where MAIN gives 20-80%). Difference = FREE minus MAIN with a 95% interval; below 0 is better.

| Family | Years | Games | MAIN | FREE | Difference | Brier MAIN / FREE | Slope FREE |
|---|---|---:|---:|---:|---|---|---:|
| 90-minute goals | 2016-22 development | 302,911 | 0.62519 | 0.62467 | -0.00059 (-0.00069, -0.00048) | 0.21737 / 0.21715 | 1.001 |
| | 2023-26 exposed | 153,981 | 0.62423 | 0.62368 | -0.00058 (-0.00073, -0.00043) | 0.21693 / 0.21669 | 0.997 |
| First-half goals | 2016-22 | 74,742 | 0.62066 | 0.61945 | -0.00171 (-0.00198, -0.00146) | 0.21486 / 0.21437 | 0.998 |
| | 2023-26 | 57,071 | 0.62054 | 0.61964 | -0.00147 (-0.00186, -0.00106) | 0.21489 / 0.21453 | 0.987 |
| Corners | 2016-22 | 54,412 | 0.62975 | 0.62924 | -0.00053 (-0.00074, -0.00031) | 0.21951 / 0.21929 | 0.998 |
| | 2023-26 | 48,588 | 0.62884 | 0.62849 | -0.00033 (-0.00058, -0.00009) | 0.21911 / 0.21895 | 1.003 |

The difference averages by game and the two loss columns by line, so they do not subtract exactly.
Slopes near 1 mean the model is not overconfident. Weak spots: the first half did not improve in 2026 (+0.00003, slope 0.96), and its
average gap between forecast and result per probability bin is slightly larger than MAIN's (0.40 against 0.27 points, 2023-26).

## Variants tried: 8, listed in plan.md before scoring (pieces 2-6 were each tested on 3 families, 15 tests)
| Variant | 90-minute goals | First half | Corners |
|---|---|---|---|
| 1 Score-only layer (earlier round) | confirmed | confirmed, served alone | confirmed |
| 2 One smooth calibration | worse | worse | worse |
| 3 Spread by competition and mismatch | **kept** -0.00007 | no change | no gain |
| 4 Fast scoring-level tracking | no gain | no gain | no gain |
| 5 Season stage and newcomers | **kept** -0.00018 | no gain | no gain |
| 6 Faster and slower ratings | no gain | just misses | **kept** -0.00010 |
| 7 Link between the halves | kept in `joint()` | | |
| 8 Link between corners and goals | not kept | | |

Season stage: about 5% fewer goals just after a break. Corners piece 6 is the weakest choice: its interval (-0.00017, -0.00001) would
fail a correction for 15 tests. Red cards were not tested: the games table has no such column.

## Why Premier League over 2.5 moved from 0.568 to 0.531
The Premier League's own offset is only +0.001, so it is not the cause (big leagues range from -0.019 to +0.053). For Arsenal v
Everton the ratings expect 2.39 goals and the trees 2.95. MAIN uses the trees alone; the layer blends both and expects 2.81.
Where the trees sit 15% or more above the ratings, over 2.5 came in 44.1% of the time in 2023-26: MAIN said 46.3%, the layer 44.4%.
The move is right on average. FREE gives 0.539 for that game.

## Outcomes together: `joint()`
- **First half and 90 minutes are strongly linked**, because one contains the other. Over 0.5 first half with over 2.5 total happened
  46.6% of the time in 2023-26; multiplying gives 36.2%, `joint()` 45.6%. It still runs about 1 point low on such pairs.
- **Corners are close to independent of goals.** The correlation is about -0.03, which moves a pair by half a point or less. The
  link missed the development rule (-0.00010; -0.00024, +0.00005) though it helped later (-0.00029), so corners are drawn independently.
- The home/away split comes from the ratings. It was not selected as a winner model, and it shows draws about 1 point too low.
  WINNER and HANDICAP are refused.

## Who is playing: the identity fault and its repair
Women's, under-age and reserve sides got the senior men's ratings, and an unrecognised competition became a similar name or the home
side's last one (Ghana's Premier League was read as Uganda's). Each side and competition now has a kind (`kinds.py`) and is matched only
inside it (`identity.py`). No rating or fitted number changed.
- **p is identical** on all 6,348 test fixtures that were matched rightly with both sides known. Of 951 fixtures since 15 December
  (names only), 528 now have another side or competition; the typical change in p for over 2.5, where still served, is 6 points.
- **Inside the history:** 1,624 of 895,167 games (0.18%; 411 in the last 3 years) have a side under a key of another kind, 1,531 of them
  reserve sides under the senior club. Largest: Zalgiris 333, Riteriai 244, Panevezys 168, Siauliai 152. Also 76 men's games of Red Star
  Belgrade and Apollon Limassol sit in the women's pool. The ratings are not repaired; the 15 worst clubs are flagged in `info_missing`.
- **No history** is named in `info_missing`. An unseen competition gets the average of its kind. Three centres were tried: no clear
  difference in 2016-22, and in 2023-26 the chosen one was worse than the home side's last competition for total goals (+0.0033;
  +0.0007, +0.0060). A wider spread was tried in 15 classes and is used in no served one.
- p is given only where it beat the plain over rate on earlier games. Of 45 classes these five pass, all senior men:

| Log loss against the plain over rate | 2016-22 | 2023-26 | Slope |
|---|---|---|---:|
| Total goals: unseen competition, both sides known | -0.0038 (-0.0057, -0.0018) | -0.0063 (-0.0099, -0.0031) | 0.97 |
| Total goals: unseen competition, one side known | -0.0066 (-0.0107, -0.0032) | -0.0018 (-0.0062, +0.0046) | 0.90 |
| Total goals: known competition, one side unknown | -0.0457 (-0.0524, -0.0389) | -0.0403 (-0.0507, -0.0298) | 0.93 |
| Total goals: known competition, both unknown | -0.0236 (-0.0422, -0.0050) | -0.0247 (-0.0454, -0.0055) | 0.86 |
| First half: unseen competition, both sides known | -0.0048 (-0.0073, -0.0023) | -0.0052 (-0.0076, -0.0030) | 0.97 |

- Everything else without history is refused: 96, 201 and 395 of the 951 recent fixtures for total goals, first half and corners. For
  unseen competitions the typical gap between forecast and result is 4 points per competition (7 with one side unknown).
- **Two spellings of one club** gave different p because the recent-schedule table (`ml/boost/schedule.py`) holds 238 soccer clubs under
  two names, so one name had an old last-played date. Dates are now found by side. A date typed by the owner still wins.

## Schedule load
| Effect of rest and congestion | Added value on test years | In the served model: both teams on 3 days' rest, not 7 |
|---|---|---|
| 90-minute goals | -0.00003 (-0.00014, +0.00008), 154,242 games | over 2.5: -0.1 points (95% of games within 1.0) |
| First half | +0.00006 (-0.00004, +0.00016), 57,071 | over 0.5: -0.2 points (within 0.7) |
| Corners | -0.00006 (-0.00017, +0.00004), 48,588 | over 9.5: -0.2 points (within 0.5) |

The added-value column is from earlier rounds; there is no proven gain. `home_last_played` / `away_last_played` replace the saved
dates. Without them a game after the saved state uses typical rest and says so in `info_missing`.

## Altitude
It moves only the home/away split of `joint()`; totals, first half, corners and `predict()` are identical with and without it (tested).
- The plain +0.23 goals per 1,000 m **made win/draw/loss worse** on 2016-22 (+0.0037; +0.0001, +0.0075), because the league's home
  edge already contains the average climb. I tried 3 versions. The served one subtracts that average and also counts coming down (0.216).
- With coefficients fitted on 2016-22 only (0.225 up, 0.202 down), 2023-26 improves by -0.0065 (-0.0103, -0.0027) on 3,776 league
  games. The gain is in Bolivia and Peru; Ecuador and Colombia show none. Copa games are few (158) and not proven.

## Where the inputs came from
| Input | Source |
|---|---|
| Games table (895,167 games to 15 Dec 2026), team names | Drive bundle soccer/tables, 2 parts |
| Saved layer fits, to check the rebuild (they match exactly) | Drive bundle improve_model, 1 part |
| Saved model bundle; list of the folds bundle | Drive bundles best (1 part) and folds (1 part) |
| Club altitudes | code copy: ml/boost/travel.py and travel/params/places.csv |
| Public downloads | none (16 improve_data parts were fetched by mistake and not used) |

## Checks and limits
- 100 tests pass: price and odds text never change p, p falls as the line rises, sides plus push sum to 1, bad input is refused, no
  match across kinds, both spellings give the same p.
- On 158 fixtures the served file matches the tested pipeline (largest gap 0.002), except reserve games that the pipeline still rates
  as the senior clubs.
- Other faults seen in the history, not repaired: about 1,012 UEFA club games are stored twice, and the keys of Tigres UANL,
  Guadalajara and Qingdao Jonoon also hold another club's games.
- Ratings stop at 15 December 2026 and go stale until new results are added.
- Most useful data next: results after 15 December; line-ups and expected goals before kick-off; more half-time and corner coverage.

## Fresh games, 16 to 22 December 2026
Log loss, lower is better; brackets: 95% interval, whole games resampled. Old = `python -m ml.boost`, new = `--free`.

| run | games | old model | new model | new minus old | verdict |
|---|---|---|---|---|---|
| First look, before any fix: **the clean result** | 949 | 0.6105 | 0.6103 | -0.0003 (-0.0018, +0.0011) | no difference shown |
| Final code, after fixes: not a clean test | 863 | 0.6116 | 0.6074 | -0.0059 (-0.0107, -0.0011) | better |

The gain is in the first-half market. Part of the change comes from fixing club and league names in both models.

The years 2023-26 were also used to drop some variants during this work, so the gains shown for those years are slightly flattered.
