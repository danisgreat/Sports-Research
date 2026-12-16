# Opponent-adjusted ratings, all ten sports · 15 December 2026

**Research only. Decision PASS.** Nothing here changes a card, a rank, a baseline or a settlement. The [live freeze](../../../CURRENT_STATE.md) and [model separation](../../../ML_PIPELINE.md) still apply. The [14 December fits](../refresh_2026_12_14/README.md) and the [reconciled fits](../reconciled_2026_12_14/README.md) are unchanged.

## Why

The earlier fits described a side by averages of its recent games, whoever it had played. Here every side's scoring and conceding are solved together, so a result counts against the strength of the opponent. T20 cricket has the same idea applied to players in a [separate fit](../t20_scale_2026_12_15/README.md).

## Results

Each choice was made on 2025 games. 2026 was then scored (see the reruns under Limits). The score is the four-way Brier over nine historical line pairs per game. A negative difference is better. The interval is from weekly blocks.

| Sport | 2026 games | 2025 difference | 2026 difference | Top pair both won, 2026 | Stated | Better? |
| --- | ---: | ---: | --- | --- | ---: | --- |
| Basketball | 7,274 | −0.0086 | −0.0075 (−0.0101 to −0.0050) | 53.5% → 54.2% | 54.5% | Yes |
| Soccer | 3,994 | −0.0008 | −0.0007 (−0.0013 to −0.0002) | 53.3% → 53.4% | 53.9% | Yes |
| Ice hockey | 3,888 | −0.0006 | −0.0003 (−0.0012 to +0.0005) | 47.7% → 47.8% | 47.7% | Not settled |
| American football | 1,848 | −0.0075 | −0.0068 (−0.0114 to −0.0025) | 52.2% → 53.0% | 53.4% | Yes |
| Rugby league | 1,114 | −0.0030 | −0.0028 (−0.0067 to +0.0006) | 52.2% → 52.7% | 52.3% | Not settled |
| Rugby union | 493 | −0.0050 | −0.0009 (−0.0055 to +0.0033) | 50.0% → 50.4% | 50.2% | Not settled |
| Baseball | 3,339 | −0.0007 | −0.0011 (−0.0020 to −0.0003) | 47.8% → 47.9% | 48.3% | Yes |
| Australian rules | 845 | −0.0055 | −0.0053 (−0.0085 to −0.0025) | 51.4% → 51.7% | 51.5% | Yes |
| Tennis | 13,376 | −0.0025 | −0.0033 (−0.0040 to −0.0026) | 50.3% → 50.7% | 50.6% | Yes |

"Top pair" is the pair of results the model rated most likely on each historical line pair. [Full table](sports.csv) · [By competition](groups.csv)

- The gains are small: about 0.1 to 0.8 percentage points more pairs won.
- Of 65 competitions with at least 80 games in 2026, 51 improved.
- **No gain in the NFL, the CFL or the NHL.** The American football gain comes from college games.

| Competition | 2026 games | 2025 | 2026 |
| --- | ---: | ---: | ---: |
| Basketball/NBA | 1,152 | −0.0018 | −0.0046 |
| Basketball/NBL | 154 | −0.0084 | −0.0036 |
| Basketball/WNBA | 345 | −0.0025 | −0.0030 |
| Basketball/NCAA Division I Men | 5,268 | −0.0108 | −0.0089 |
| American Football/NFL | 209 | +0.0007 | +0.0017 |
| American Football/NCAA FBS | 885 | −0.0099 | −0.0056 |
| Ice Hockey/NHL | 1,225 | −0.0002 | +0.0004 |
| Ice Hockey/Liiga | 507 | +0.0014 | −0.0007 |
| Baseball/MLB | 2,463 | −0.0005 | −0.0009 |
| Soccer/Premier League | 251 | −0.0030 | −0.0011 |
| Rugby League/NRL | 213 | +0.0005 | −0.0068 |
| Australian Football/AFL | 218 | −0.0028 | −0.0027 |

These are historical grids, not supplied lines. They do not show that the top pair on a supplied line will win.

## Use it on a pasted request

Save the usual "Upcoming … Game" blocks to a text file. Several blocks can go in one file.

```powershell
python -m ml.sport_models.lines request.txt
python -m ml.sport_models.lines request.txt --surface Hard      # tennis needs the surface
python -m ml.sport_models.lines request.txt --neutral           # no home side
python -m ml.sport_models.lines request.txt --order first       # T20, once the toss is known
python -m ml.sport_models.lines request.txt --name "Man United=Manchester United FC"
```

It prints the chance of each line and of each pair of lines. It collects no evidence and checks no status, so the research steps of a prediction log still come first. It refuses a game dated on or before the fit's last day, and reports a name it cannot match.

The [private comparison](../reconciled_2026_12_14/README.md#private-comparison) now freezes these fits as the forecast, with the fit before each as `previous`.

## Two data faults found and fixed

- **Split players.** The sources spell some tennis names two ways (Moeller and Möller). For 230 players each spelling held part of the record. These fits join them, which changed 17,067 matches. A few soccer, hockey, basketball, American football and Australian rules names were joined too. The earlier fits still have the split.
- **Shared codes.** NBA and WNBA sides share codes such as CHI and MIN. Ratings cross competitions, so men's and women's sides are kept apart.

## What was read

The browser connection dropped partway, so part of this came from web search summaries and was not read in full.

| Source | Read | What it suggested |
| --- | --- | --- |
| [Fine Margins, T20 method](https://www.fine-margins.com/t20/method) | Page | One scale across competitions, tied together by players who appear in more than one |
| [Ganjoo, T20 Metrics](https://hganjoo.github.io/t20basics/) | Part of page | Shrinkage set by how much a level varies |
| [Dew in the IPL, OPSEARCH](https://link.springer.com/article/10.1007/s12597-025-00964-4) | Abstract | Dew lifts second-innings scoring. Not tested, no weather held |
| [Schedule-adjusted basketball metrics](https://www.sportsvideo.org/2020/10/22/svg-tech-insight-creating-schedule-adjusted-metrics-in-ncaa-basketball-for-differentiating-content-more-accurate-team-evaluation/) | Search summary | Ridge regression on team, opponent and home edge |
| [Corner kicks as a compound Poisson count](https://arxiv.org/abs/2112.13001v2) | Search summary | Corners arrive in clusters. Not tested, no data |
| [Combining player statistics in tennis](https://vuir.vu.edu.au/8502/) | Search summary | Rate serve and return against the opponent |

## What was tested and not kept

All on 2025 games, on top of the ratings.

| Idea | 2025 difference | Why not |
| --- | --- | --- |
| Boosted trees on the remaining error | −0.0022 to +0.0025 by sport | No interval excluded zero (tennis not run) |
| Player ratings from the last team list (rugby league, hockey, NBA and WNBA) | −0.0015 to +0.0005 | No interval excluded zero |
| Goalie strength, last starter or actual starter | −0.0004 to 0.0000 | No interval excluded zero |
| Player ratings from who actually played (NBA and WNBA) | −0.0027 (−0.0046 to −0.0009) | Promising, but the lists were written after the game |

Rugby union lists cover only 37 test games, too few to judge.

## Method

1. Points equal a competition level, a home edge, the side's attack and the opponent's conceding. All are solved together by ridge regression, once a week, from results already known.
2. Four sets use half-lives of 50, 120, 365 and 730 days. A fifth is updated after every game. Tennis adds a set for each surface. The same sets are used in every sport.
3. A side keeps one rating across competitions, so a European or cup game uses its league results. Australian rules is the exception, because junior and second-tier sides reuse club names.
4. The ratings join the earlier inputs. The regression, reference paths and mixture are those of the earlier fits ([ratings.py](../../../ml/sport_models/ratings.py)).

## Limits

- **2026 was not untouched.** Earlier work had already used those games. After the first 2026 run, basketball was rerun for the shared codes, and six sports for the joined names. Neither rerun tuned a setting.
- **No corners.** No bulk corner data is held for the Premier League. The main open source refuses AI agents and was not used.
- **Other sports do not update themselves.** Only T20 carries new results into a stored fit. The rest stop at 12 December until refitted.
- Injuries, line-ups, pitch and weather do not move these numbers.
- The Australian rules fit is private and is not in the [published files](../../training_releases/ratings_2026_12_15/FILES.csv).

## Verify

```powershell
python -m pytest ml/tests/test_ratings.py
python -m ml.sport_models.ratings verify
python -m ml.sport_models.ratings compare rugby_league
```

The first two run without private data. The last repeats one sport from the local tables.
