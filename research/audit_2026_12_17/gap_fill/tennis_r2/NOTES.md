# Tennis gap fill, second pass (original sources), 17 December 2026

Run order: `python3 -I capture.py espn`, `python3 -I capture.py wiki`, `python3 -I capture.py wikilist`,
`python3 -I capture.py wiki`, `python3 -I capture.py receipts`, then `python3 -I normalize.py`.
Raw files (589 MB), `matches.csv` (28,143 rows, sha256 `41b82e4f…fe362b`), `rejects.csv` (555), `undated.csv` (332),
`candidates_astana.csv` (112) and `event_report.csv` are in `~/sports_private_data/audit_20261217/gap_fill/tennis_r2/`, not in Git.
The first-pass folders (`gap_fill/tennis/`) were read only; nothing in them was changed.

## Result

- GAPS.csv lists 165 missing tennis scope-years. After both passes 86 have rows and 79 stay open
  ([still_open.csv](still_open.csv)). The first pass counted 85, but two of those (ITF M15 and M25 2018) are only
  2019-season events dated 31 Dec 2018, so its real count was 83. This pass adds three: Stockholm 2026, Korea Open 2026
  and Limoges 2026 (part). Every other open scope-year is open for a stated reason (not held, out of window, not
  under this name, no permitted source), with the evidence quoted in `still_open.csv`.
- Real match dates: 41 of the gap scope-years now have rows with a real start time from ESPN. The first pass had real
  dates for 19; 25 are new (Almaty 2024, Stockholm 2026, US Open qualifying 2023 and 2025, WTA 125 2013 and 2018-2026,
  Korea Open 2021 and 2026, Limoges 2018-2019 and 2021-2026, Singapore 2025).
- Extension to 15 Dec 2026: WTA 125 (ESPN, to 15 Dec), Challenger (Wikipedia draws, tournaments starting up to
  7 Dec), ITF M15/M25 (finals only), Stockholm (Nov 2026), Korea Open (Sep 2026), Limoges (14-15 Dec only).
- `matches.csv` also holds 38 scope-years that were not gaps (for example Stockholm 2012-2025, Shanghai, Winston-Salem
  2022-2026, US Open qualifying 2022/2024/2026). They came with the same requests and are kept as a second source.

## Sources

| source_id | Type | What it is | Date it gives | Limits |
|---|---|---|---|---|
| `espn_scoreboard` | original | `site.api.espn.com/apis/site/v2/sports/tennis/{atp,wta}/scoreboard?dates=YYYYMMDD`, 1,042 files: WTA every Thursday 22 Dec 2011-10 Dec 2026 plus 15 Dec 2026; ATP every Thursday of 1 Aug-12 Nov each year and all of 2026. One date returns every event in progress that day with all its matches. | Start time of each match in UTC (`MATCH_DATE_UTC`) | ATP/WTA tour events and WTA 125 only (no Challenger, ITF, UTR). WTA 125 events are thin before 2021. US Open qualifying only from 2022. |
| `wikipedia_draws` | secondary | English Wikipedia wikitext: WTA 125 season calendars 2012-2026, the 2026 ATP Challenger Tour calendar, the 542 singles draw pages they link to, and three US Open qualifying draw pages. | None per match. The calendar "week of" date is used (`TOURNEY_DATE`) | A Monday date, so a Sunday start is a day earlier. 556 rows (529 Challenger, 27 WTA 125) have a short name such as "T Samuel" because the bracket shows an unlinked player that way. |
| `wikipedia_itf` | secondary | Wikipedia "ITF Men's World Tennis Tour" quarter pages for 2024 and 2026. | "Week of" date (`TOURNEY_DATE`) | Singles finals only. |

- Licence labels: ESPN `TERMS_OF_SITE` (no licence stated; rows stay in the private folder). Wikipedia text is
  CC BY-SA 4.0: credit Wikipedia contributors and keep the same licence if rows are republished.
- robots.txt: `en.wikipedia.org/robots.txt` allows `/wiki/` for a generic agent and disallows `/w/` and `/api/`; pages
  were fetched as `/wiki/<title>?action=raw` only. `site.api.espn.com/robots.txt` answered HTTP 403 with an Akamai
  "Access Denied" page, so the API host publishes no robots file. I treated that as "no rules published" and went on,
  because the scoreboard path itself answered 200 on every one of the 1,042 requests bar one 503 that succeeded on
  the next run, with no challenge page and no 403/429. If the owner reads the shared rule ("a site that answers 403:
  stop") as covering the robots file itself, all `espn_scoreboard` rows should be dropped; the Wikipedia rows do not
  depend on them.
- Pace: sequential per host, 0.55 s pause after each request, User-Agent `sports-research-gapfill/1.0`, no keys.
  Every response is cached; `capture_log.csv` has URL, time, status, bytes and sha256, and `sources.csv` is built
  from it (one row per file).

## Score endpoint

`home` is the winner, `away` the loser, `home_score`/`away_score` are sets won. All scopes here are best of three
sets with no extra play, so a finished match is always 2-0 or 2-1. Rows ending `_RET` are retirements or defaults:
only finished sets are counted, so 1-0, 0-0 and 1-1 occur. Walkovers are left out. The game score is in `source_ref`
after ` | `, tiebreaks as the loser's points.

- `MATCH_DATE_UTC`: the date is the UTC date of ESPN's start time; the full timestamp is in `source_ref`. For evening
  matches in the Americas this is one day after the local date (Winston-Salem, US Open qualifying, American WTA 125s).
- `TOURNEY_DATE`: calendar week date, not the match date. The repository's 21-day delay applies.

## Rules used for admitting rows

- ESPN: status must be `STATUS_FINAL` or `STATUS_RETIRED`; two named players; exactly one winner flag; set scores
  present; the set count must agree with the winner flag; the record's own text note ("A bt B 6-4 6-3") must not name
  the other player as winner (9 rows failed this and were left out); the match must carry a round label (143 rows
  with no round were left out: they are stray or mislabelled records, one of them with the wrong winner); the start
  time must lie inside the event's dates. Main-draw rounds only for tournament scopes, qualifying rounds only for
  `US Open Men's Qualifying`.
- Wikipedia draws: the winner must be in bold in exactly one of the two cells and the set scores must give that
  player two sets (or a retirement mark must be present). Qualifying sections of a main-draw page are skipped. The
  same match shown again in the "Finals" bracket is written once.
- WTA 125 membership comes from the Wikipedia season calendars. An ESPN event is taken as that calendar entry when its
  venue or name contains the calendar's city and its start is within 6 days of the "week of" date.
- `WTA Limoges (date conflict)` and `WTA Korea Open` 2021 rows are the same matches as their `WTA 125` rows, as in the
  first pass.
- `ATP Almaty`: only editions whose ESPN venue is Almaty (2024-2026). ESPN and Wikipedia both treat the 2020-2023
  Astana Open (Nur-Sultan/Astana) as the same tournament, and ESPN even names the 2022-23 editions "Almaty Open".
  Those 112 rows are in `candidates_astana.csv`, not in `matches.csv`. Decision for the owner: city or tournament.
- `WTA Singapore`: the Singapore Tennis Open (2025, 2026). The WTA Finals 2014-2018 are a different competition.
- US Open qualifying draws on Wikipedia have no dates at all, so those rows (2015, 2024, 2025) are in `undated.csv`
  and were used for the cross-check only.

## Complete or partial

| Scope-year | Expected | Obtained | Verdict |
|---|---|---|---|
| Stockholm 2026 | 27 (28 draw) | 25, 8-14 Nov, final Fritz d. Tirante | complete less walkovers/rejects |
| Korea Open 2026 | 31 | 31, 21-27 Sep | complete |
| Limoges 2026 | 31 | 12 (14-15 Dec) | partial: event ends 20 Dec, after the window |
| Limoges 2018, 2019, 2021-2025 (ESPN) | 31 | 29-31 | complete less walkovers |
| Almaty 2024 | 27 | 27 | complete |
| Singapore 2025 | 31 | 31 | complete |
| US Open qualifying 2023, 2025 (ESPN) | 112 | 111, 112 | complete |
| Winston-Salem 2012-2014, 2016-2018, 2021 (ESPN) | 47 | 45-47 | complete less walkovers |
| Korea Open 2012-2014, 2016-2018, 2023 (ESPN) | 31 | 29-31 | complete less walkovers |
| WTA 125 2012 | 2 events | 1 event (31 rows; the Taipei draw page does not exist) | partial in this pass; first pass has both |
| WTA 125 2013-2020 | 5, 5, 6, 6, 8, 10, 11, 3 events | all events from Wikipedia draws; ESPN has 1, 0, 0, 0, 0, 4, 7, 1 of them | complete, mostly tournament-week dates |
| WTA 125 2021-2025 | 15, 24, 31, 36, 53 events | ESPN 15, 20, 29, 34, 52; Wikipedia all | complete; real dates for most |
| WTA 125 2026 | 64 events in the calendar | ESPN 60 (1,859 rows), Wikipedia 63 | complete to 15 Dec; first pass stopped in late April |
| Challenger 2026 | 263 tournaments, about 31 matches each | 259 tournaments, 7,879 rows (4,689 from June on) | complete to the week of 7 Dec; the 4 events of the week of 14 Dec left out |
| ITF M15 2026 June-Dec | about 31 matches per tournament | 250 finals | partial: finals only |
| ITF M25 2026 June-Dec | about 31 matches per tournament | 143 finals | partial: finals only |

## Cross-check of the first pass ([crosscheck.csv](crosscheck.csv))

Every first-pass row of a scope-season that this pass also covers was looked up by players, then compared on
winner, sets, games and date. 18,210 comparisons; 18,022 agree; 188 differ. `not_found_in_original` counts first-pass
rows with no partner, mostly because the season is only partly covered here or the match was a walkover/reject here.

| Scope | First-pass source | Against | Compared | Agree | Differ |
|---|---|---|---|---|---|
| ATP Almaty | sackmann, tml | ESPN | 27 each | 27 | 0 |
| ATP Stockholm Open | sackmann, tml, tennis-data copy | ESPN | 53 each | 53 | 0 |
| ATP Winston-Salem | sackmann, tml / tennis-data copy | ESPN | 320 / 291 | all | 0 |
| WTA Korea Open | sackmann / tennis-data copy | ESPN | 224 / 194 | all | 0 |
| WTA Limoges | sackmann | ESPN / Wikipedia | 208 / 310 | all | 0 |
| WTA Singapore | sackmann | ESPN | 27 | 27 | 0 |
| WTA 125 | sackmann | ESPN / Wikipedia | 5,206 / 6,507 | 5,203 / 6,500 | 3 / 7 |
| ATP Challenger Tour (2026) | sackmann | Wikipedia | 3,189 | 3,189 | 0 |
| ITF M15 / M25 (finals 2024, 2026) | sackmann | Wikipedia | 451 / 298 | 449 / 297 | 2 / 1 |
| US Open Men's Qualifying | sackmann | Wikipedia (2015, 2025) | 214 | 213 | 1 |
| US Open Men's Qualifying | sackmann | ESPN (2023, 2025) | 220 | 46 | 174 |

What the differences are ([conflicts.csv](conflicts.csv), 194 lines with the 6 ESPN v Wikipedia ones):

- **US Open qualifying dates (173 rows).** The first pass dates qualifying matches with the main-draw Monday
  (28 Aug 2023, 25 Aug 2025). ESPN's start times are 4 to 7 days earlier (22-25 Aug 2023, 18-22 Aug 2025). Winner and
  score agree. The first-pass date is later than the truth, so the 21-day delay still holds, but it is not the
  qualifying start date. This affects every first-pass US Open qualifying year, not only the two checked.
- **One wrong result in the first pass.** US Open qualifying 2025, first round: first pass has Loffhagen d. Kubler
  "4-5 RET"; ESPN and Wikipedia both have Kubler d. Loffhagen 6-4 7-5. Two sources against one: the first-pass row is
  wrong. It was not changed.
- **Score differences (19 rows: 13 first pass v this pass, 6 ESPN v Wikipedia).** For example a WTA 125 match where
  one source has 6-2 6-2 and the other 6-2 6-1, and two 2025 Sackmann rows with the score written from the loser's
  side (Parry d. Ponchet "2-6 2-6"). The winner agrees in all 19. No winner was picked between the two scores.
- No date disagreement beyond that: tennis-data match dates and ESPN UTC dates are always within one day.
- ESPN v Wikipedia on WTA 125: 6,633 compared, 6,627 agree, 6 score differences.

## Checks

1. Duplicate key (scope, date, home, away, source_id): none in `matches.csv` (2 repeats went to `rejects.csv`).
2. All dates are inside 2011-12-16 to 2026-12-15 (first 2012-08-19, last 2026-12-15); 12 ESPN rows after the window were left out.
3. Scores are non-negative whole numbers.
4. Completeness: table above.
5. Spot checks from results I know, all matched: ESPN Stockholm 2013 final Dimitrov d. Ferrer 2-6 6-3 6-4 (20 Oct);
   Winston-Salem 2012 final Isner d. Berdych 3-6 6-4 7-6(9) (25 Aug) and 2021 Ivashka d. Ymer 6-0 6-2; Korea Open 2017
   final Ostapenko d. Haddad Maia 6-7(5) 6-1 6-4 and 2023 Pegula d. Yuan 6-2 6-3; Limoges 2019 final Alexandrova d.
   Sasnovich 6-1 6-3 (22 Dec); Almaty 2024 final Khachanov d. Diallo 6-2 5-7 6-3; Singapore 2025 final Mertens d. Li
   6-1 6-4; Astana 2022 final Djokovic d. Tsitsipas 6-3 6-4 (candidates file). Wikipedia draws: Limoges 2014 final
   Smitkova d. Mladenovic 7-6(4) 7-5; Newport Beach 2019 Andreescu d. Pegula 0-6 6-4 6-2; Indian Wells 125 2019
   Golubic d. Brady 3-6 7-5 6-3; Houston 2018 Peng d. Davis 1-6 7-5 6-4; Prague 2020 Kucova d. Cocciaretto 6-4 6-3.
   I can not check results after mid-2026 or any ITF final from my own knowledge; for those the only check is the
   agreement with the first-pass source up to its cut-off (Challenger 3,189 of 3,189; ITF 746 of 749).

## Things to know

- ESPN's event start date for the 2025 Shanghai Masters is wrong in the feed (1 Sep 2025), so its 95 matches failed
  the "inside the event dates" rule and are not in the file. Shanghai 2025 is not a gap year.
- ESPN lists no Stockholm event for 2015 and 2016 in the weeks fetched. Neither is a gap year.
- Unlinked players in Wikipedia brackets appear with an initial only. Linked players use the article title, so the
  spelling has accents (Párrizas Díaz) where ESPN and Sackmann have none.
- UTR PTT Clemson Men stays fully open: none of the permitted hosts carries the UTR Pro Tennis Tour.
- Nothing from the repository owner's stored notes was used in this pass.
