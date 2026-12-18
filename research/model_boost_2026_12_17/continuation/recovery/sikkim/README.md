# Sikkim fixture recovery, 18 December 2026

This is a partial reconstruction of two missing round 7 inputs. The normalized rows, captured pages, source URLs and score observations remain private under `~/sports_private_data/claude_20261218/`. The original ZIP, prior recoveries and manifest are unchanged. Neither reconstructed CSV matches the missing file's digest.

| Private round8 output | Rows | Coverage |
| --- | ---: | --- |
| soccer_r7b/matches.csv | 30 | 26 of 28 Sikkim 2017 fixtures, one 2014 annotation and three Cambodian results |
| coordinator_extra/matches.csv | 12,435 | 12,426 previously recovered extra rows and 9 of 28 Sikkim 2018 fixtures |
| coordinator_extra/within_window_new.csv | 11,909 | Excludes 524 rows before 16 December 2011 and two exact matches already in soccer_r6 |
| soccer_r7b/unresolved.csv | 21 | Two unverified 2017 pairings and nineteen 2018 pairings. Team order is alphabetical. |

The historical window ends on 15 December 2026 AEDT. The additional Sikkim records all precede that date by several years. Keep the raw coordinator input separate from the filtered file. Add only the filtered rows to an existing history, or use the full nine-game 2018 group in place of the older two-game group after applying the date filter. Do not concatenate the two outputs.

## Evidence and limitations

- **2017**. Dated results surfaced in ChatGPT search from MatchEnDirect team histories, including [Aakraman and Dzongri](https://www.matchendirect.fr/statistique/aakraman-xi-contre-d-zongri.html) and [Aakraman and State Sports Academy](https://www.matchendirect.fr/statistique/aakraman-xi-contre-state-sports-academy.html). Private observations retain the source URL for each row. The provider groups these games under Other Competition Matches. League assignment uses the eight-team roster and 11–25 September event window in the earlier audit. The site permits the ChatGPT reader but restricts automated collection. The rebuild reads the saved observations offline. Missing scores against Royal United Sikkim FC remain open. The earlier [points discrepancy](../../../../audit_2026_12_17/gap_fill/soccer_r7b/NOTES.md) remains unresolved.
- **2018**. [Northeast Now](https://www.nenow.in/north-east-news/premier-division-sikkim-league.html) identifies the eight entrants and 21 July–27 August window. [StatisticSports](https://statisticsports.com/it/united-sikkim-fc-vs-sikkim-boys-club-at-2018-07-31) match pages supply eight dated scores with two completed clocks and a terminal minute of at least 90. Two pages showing only the first minute were excluded. Two previously normalized Northeast Now reports supply [18 August](https://nenow.in/north-east-news/united-sikkim-fc-pull-off-spectacular-win-crucial-sikkim-premier-league-match.html) and [24 August](https://nenow.in/north-east-news/sikkim-league-2018-united-sikkim-fc-lifts-champions-trophy.html). The latter agrees with a StatisticSports row. The combined source identifier `sikkim_2018_reviewed` preserves these nine unique fixtures during single-source season selection. The original provider remains in each source reference. Listed order does not establish home advantage.
- **2014 and Cambodia**. The 2014 date and score are an explicitly labeled inherited observation in the [prior normalizer](../../../../audit_2026_12_17/gap_fill/soccer_r7b/normalize.py). The original article was unavailable. The three previously recovered Cambodia results are labeled Club Friendly on Flashscore. The KCC classification, including one inferred group fixture, is an earlier interpretation and needs review.
- The original Common Crawl archive route was unavailable under the source checks. No result was inferred from the final standings. The unresolved pairings assume one round robin within each roster.

## Offline reproduction

From the repository root run `python research/model_boost_2026_12_17/continuation/recovery/sikkim/rebuild.py` with Beautiful Soup installed. Required private inputs are the previous `recovery/recovery.csv` and both corresponding partial match files, `gap_fill_data/soccer_r6/matches.csv`, and the round8 soccer_r7b search observations, capture receipts and raw StatisticSports pages. The script verifies input digests, checks competition rosters, checks for repeated pairings or teams playing twice on the same day, and prints output digests. It writes only the four round8 outputs listed above.
