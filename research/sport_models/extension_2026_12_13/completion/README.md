# Sports coverage and model checks for 14 December 2026

The [calendar register](coverage.csv) carries forward all 1,400 keys from the [previous audit](../recovery/README.md). These are 20 inherited rank groups in each of ten sports for each calendar year from 2015 to 2021. A group can include several competitions. The ranking itself has not been independently established for each historical year.

**1,132 groups have dated results**, up from 899. Of the 233 newly dated groups, 59 have five or fewer observations in their largest new series. A final alone can account for a group. No full schedule has been independently certified.

| Sport | Previously dated | Added | Now dated | No edition in this calendar year | Unresolved |
|---|---:|---:|---:|---:|---:|
| American football | 70 | 14 | 84 | 24 | 32 |
| Australian rules | 51 | 25 | 76 | 15 | 49 |
| Baseball | 98 | 20 | 118 | 22 | 0 |
| Basketball | 61 | 69 | 130 | 10 | 0 |
| Cricket | 111 | 4 | 115 | 19 | 6 |
| Ice hockey | 126 | 13 | 139 | 1 | 0 |
| Rugby league | 88 | 18 | 106 | 17 | 17 |
| Rugby union | 87 | 33 | 120 | 20 | 0 |
| Soccer | 128 | 4 | 132 | 6 | 2 |
| Tennis | 79 | 33 | 112 | 18 | 10 |

Use `current_status`, `next_action` and `gained`. The previous status and action columns describe earlier work. The [268 groups without dated direct results](remaining.csv) include 86 pre-launch years, 46 outside the competition cycle, 15 cancellations, three years on hiatus and two postponements. Only 23 of these 152 have prior substitute evidence. Replacement rankings still require verification. The [116 unresolved groups](unresolved.csv) include 103 unlinked, six with tournament weeks, six with annual results and one with a substitute alone. Some may turn out to have no edition. In particular, a cancellation after play began cannot explain away missing earlier games.

## Data and validation

The supplement holds **69,338 source observations**. Earlier archives overlap. Do not add their counts together to estimate unique matches. [Annual statistics](annual.csv), [highest observed totals](highest_totals.csv), [game phases](phases.csv) and [source counts](source_counts.csv) keep feeds and scoring units separate. Recorded leaders are sample leaders. Official awards require separate evidence.

- [Score comparisons](score_comparisons.csv) matched exact dates and unambiguous pairs across sources. 3,051 of 3,053 agreed initially. [Honda's account](https://www.honda-heat.jp/game/result/62/) supports the [league's 42–12 result](https://www.top-league.jp/schedule/detail/13047/). [Omsk–Amur](https://www.championat.ru/hockey/_superleague/tournament/1277/match/497098/) finished 2–1 after a shootout. Use 1–1 for regulation and disregard the old period split. Two websites may use the same underlying provider.
- The [results archive](https://bet-done.com/en/knowledge/databases) supplied 60,215 active observations. Hockey and soccer use regulation scores. Basketball uses the final including overtime. Tennis uses completed sets. Years follow the archive's dated rows, which can differ from local dates. Some provider club names reflect subsequent rebrands. The 262 additional ITF finals required a matching tournament week, two player names and set scores. [Exclusions](exclusions.csv) cover ambiguous prize levels, source overlaps and 137 Cuban games with suspect game links.
- All 704 Japanese Top League fixtures matched detailed pages by date, teams and score. 665 had running scores that passed the progression and final-total checks. [Weather and ground descriptions](japan_conditions.csv) are match observations. The [ELF season archive](https://elfdata.eu/seasons/ELF/ELF%202021/index.html) supplied 43 games with 8,679 play-table rows. The [X League library](https://www.xleague.jp/library) supplied 156 selected games. Its linked PDFs were unavailable through the approved downloader.
- [Australian rules](player_summary.csv) includes 1,851 matches and 80,961 player lines from 1,775 matches. Each retained line reconciles kicks plus handballs to disposals. The 209 venue entries matched game pages after accounting for the historical North Ballarat name. The other 76 games have no validated player lines.
- The [manual evidence register](manual_sources.csv) includes finals and match reports. The [RFL](https://www.rugby-league.com/article/32300/) and an [eyewitness account](https://bradfordbullsbullieve.blogspot.com/2017/) support 50–16 in the 2017 Women's Challenge Cup final. The competing 50–18 claim remains documented. Across the supplement, 1,592 observations have report or external reference fields. These are links of varying quality, without comprehensive full-text verification.

## NFL personnel and availability

Use the [final annual counts](nfl_calendar_final.csv). The earlier roles-open file records an intermediate state. All 1,855 games have seven distinct on-field assignments, or 12,985 positions. The [nflverse officials file](https://raw.githubusercontent.com/nflverse/nfldata/master/data/officials.csv) was reconciled with [105 official gamebooks](gamebook_references.csv). The Chicago–Seattle gamebook left the line judge blank. [LeagueStation](https://www.leaguestation.com/games/3872) and [Football](https://football.nathanite.com/game/4294) list Tim Podraza. Two [referee spelling corrections](referee_corrections.csv) preserve the prior values. The 2017 Detroit–Baltimore book prints Walt Coleman VI, a suffix requiring identity review. A filled position does not guarantee independent identity verification.

[Coaching changes](nfl_coach_changes.csv) show differences between successive recorded games. Appointment times and full assistant histories remain open. [36,506 weekly injury rows](weekly_calendar.csv) matched season, week, team and opponent across 1,852 games. Another 637 relate to January 2022. Publication times were unavailable, so the model excludes these weekly reports.

## Historical experiments

The [new simulations](simulations.csv) fit through 2020 and score 10,446 observations from 2021 in 45 series across eight sports. Each qualifying series has at least 80 training and ten test games. Shrunk team scoring and defensive effects weight paired outcomes. Each game uses 2,000 draws, with direct evaluation of the discrete distribution. The comparison uses unweighted historical outcomes from the same series.

- First-listed win Brier score improved in 38 of 45 series. Total-score CRPS improved in 29. First-period CRPS improved in 16 of 34 eligible series over 9,846 observations. Lower scores are better. The NBA preseason and summer league win checks both worsened. Source ordering, sparse histories and overlapping games can affect results.
- [Selection checks](roster_checks.csv) use the preceding five observed team sheets with a reset after a gap of more than 70 days. Conditional listing or start frequencies are shrunk toward the training mean. All six checks improved on a constant historical rate over 16,614 player-target observations combined. New arrivals are outside this candidate set. These checks cannot establish injury cause, minutes or the value of a replacement.
- The earlier [tennis](../recovery/tennis_results.csv) and [cricket](../recovery/innings_results.csv) checks remain separate. Complete event simulators, special-format models, awards, archived forecasts with independent provenance, availability and staff/news timelines remain incomplete. The six [historical requests](../replayed.csv) remain retrospective. The live monitor recorded zero eligible or settled events. No deployed predictor was promoted.

## Reproduction and custody

Modules live in `ml/pair_lab/extension/completion`. The private directory is `~/sports_private_data/expansion_20261213/completion`. Use `samples.csv.gz` as the selected supplement and `paths.csv.gz` for model output. Player lines, leaders, team years, weekly availability and the final NFL assignments are private. The old source files and previous reports are preserved.

With the frozen download cache and prepared inputs, run `python -m ml.pair_lab.extension.completion.register`, then the `stats` and `verify` modules under the same package. The [source receipts](receipts.csv) cover 3,311 machine-read result, detail and gamebook URLs. Manually researched references are separate. The [manifest](manifest.csv) covers 83 outputs and code files. Hashes establish readback integrity. They cannot establish factual accuracy, historical publication time or forecast skill.
