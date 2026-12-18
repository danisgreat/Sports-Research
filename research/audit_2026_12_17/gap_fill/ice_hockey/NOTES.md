# Ice hockey gap-fill, 17 December 2026

Result: 15,773 dated rows in `matches.csv`, covering 83 of the 168 missing ice hockey scope-years across 8 of
the 13 scopes. 60 of those are full fills from official feeds or complete finals series; 23 are playoff-only
partial fills from Wikipedia (AHL, SHL, HockeyAllsvenskan). 85 scope-years stay fully open (`still_open.csv`).
Nothing was committed. Raw files and the normalised files are in
`~/sports_private_data/audit_20261217/gap_fill/ice_hockey/` (not in Git).

## Sources

| source_id | Type | What it is | Used for | Rows |
|---|---|---|---|---|
| `nhl_api_web` | original | NHL schedule API, weekly pages, `gameType=1` | NHL Preseason 2013-2026 | 1,335 |
| `liiga_api_v2` | original | liiga.fi `api/v2/games`, regular season and playoffs | Liiga 2011-2019 | 3,886 |
| `hokejcz_elh` | original | hokej.cz Extraliga match lists | Czech Extraliga 2011-2019 | 3,412 |
| `hokejcz_elj` | original | hokej.cz Extraliga juniorů (U20) match lists | Czech U20 Extraliga 2011-2026 | 6,142 |
| `wikipedia_en` | secondary | English Wikipedia season and playoff pages, game boxes | AHL playoffs 2012-2019 and 2021, SHL playoffs 2012-2019, HockeyAllsvenskan post-season 2012 and 2015-2019, AIHL Goodall Cup 2012-2019 and 2022-2025 | 998 |
| `gh_tlondahl_shl19` | workaround | GitHub hand copy of the SHL 2019-20 schedule, no dates | `undated.csv` only (364 rows) | 0 |

Access: robots.txt was read for every host before use. api-web.nhle.com, liiga.fi, www.hokej.cz allow all paths;
Wikipedia was read only under `/wiki/`. One request at a time per host, 0.6 to 1.1 s apart, every response cached.
- **NHL robots.txt carries `Content-Signal: search=yes, ai-train=no, use=reference`.** The rows are kept as
  reference data; anyone training a model on the merged file should decide whether NHL rows may be used.
- site.api.espn.com answered 403 to its robots.txt, so ESPN was not used at all.
- lscluster.hockeytech.com (AHL feed) was not used: it needs a site key.

## What the fields mean

- `date` is the local game date the source gives (NHL: the schedule day; Liiga: Finnish local start date;
  hokej.cz: date printed on the match list; Wikipedia: date in the game box).
- `endpoint`: `FINAL_REG` ended in 60 minutes; `FINAL_INCL_OT` final score with the overtime goal;
  `FINAL_INCL_SO` final score where the shootout winner is credited one goal; `FINAL_INCL_OT_OR_SO` Liiga regular
  season before 2014-15, where the feed says only "ended in extended time" (227 rows); `AWARDED` hokej.cz
  "Kontumace", a league-awarded 5-0 (22 rows, the periods actually played are in `source_ref`);
  `UNKNOWN_OT_SO` the source says overtime or shootout but the margin is not one goal, so the score is kept as
  given and its meaning is not asserted (21 rows: 20 in the 2018-19 Czech U20 second phase, one 2015 NHL preseason game).
- Team names are the source's own. hokej.cz names change with sponsors ("HC ČSOB Pojišťovna Pardubice",
  "HC Dynamo Pardubice"); U20 teams carry the site's "J " prefix. NHL names are place + nickname from the API
  ("Koln Haie", "Berlin Eisbaren" are the API's spellings).
- `neutral`: NHL uses the API's `neutralSite` flag (151 rows). AIHL finals and the 2021 AHL rows are blank (unknown).

## Scope decisions

- Czech Extraliga: regular season, playoffs and the placement group. The "Baráž o extraligu" (relegation round
  with second-tier clubs) is left out: 175 match-list entries skipped.
- Czech U20 Extraliga: every phase of Extraliga juniorů between its own clubs. "Baráž" entries left out (97).
  369 future or unplayed fixtures have no result and are skipped.
- HockeyAllsvenskan: only games between HockeyAllsvenskan clubs. "SHL qualifiers" and qualifiers to
  HockeyAllsvenskan involve clubs from other leagues and are left out (91 boxes).
- AIHL Goodall Cup: only the finals series (semi-finals, preliminary finals, final). The regular-season tables
  on the 2012-2019 pages are a different competition stage, so their 890 rows are in
  `extra_not_in_gaps.csv`, outside `matches.csv` and outside all counts here.
- NHL Preseason: every `gameType=1` game, including games against European clubs and the 12 exhibition games of
  28-30 July 2020 before the bubble playoffs. Two cancelled games are skipped.
- Only scope-years listed as missing in GAPS.csv are written (333 Liiga and Czech rows from 2020 were dropped).

## How complete each filled year looks

- NHL Preseason: 102-110 games a year for 2013-2019 and 2021-2025, the normal size. 2020 has only the 12 July
  exhibitions (no autumn preseason was held). 2026 has 65, which fits the shorter four-game preseason. 14 real
  second games of same-day split-squad doubleheaders (same two clubs, same date) are in
  `doubleheader_second_games.csv` instead of `matches.csv`, only so the required key stays unique; they are
  listed in `conflicts.csv`.
- Liiga: complete. Regular season 420 games (2011-12 to 2014-15) or 450 (from 2015-16), playoffs 43-49.
  Calendar 2011 holds 16-31 December only (14 games); 2019 runs to 31 December.
- Czech Extraliga: complete. 364 regular-season games every season, 45-54 playoff games, 12-24 placement games.
  Calendar 2011 holds 25 games; 2019 runs to 31 December.
- Czech U20 Extraliga: complete as far as the site lists results. 2020 (138) and 2021 (258) are short because
  the 2019-20 and 2020-21 seasons were cut by COVID-19. 2026 runs to 13 December 2026.
- AHL: partial, playoffs only: 66-76 games a year 2012-2019, which matches the full Calder Cup bracket
  for each year; 2021 is the 11-game Pacific Division playoff. No regular season.
- SHL: partial, playoffs only: 34-47 games a year, the full bracket on each page. No regular season.
- HockeyAllsvenskan: partial: 12 games in 2012, 4-7 a year 2015-2019. No regular season.
- AIHL Goodall Cup: complete finals series: 3 games a year 2012-2019, 4 in 2022, 5 a year 2023-2025.

## Checks done (`verify.py` reruns 1, 5 and 6)

1. No duplicate (scope, date, home, away, source_id); all dates inside 2011-12-16 to 2026-12-15; all scores whole
   and non-negative; `normalize.py` run three times gives the same `matches.csv` hash.
2. Eight rows are level scores as the source gives them: four Czech U20 playoff games marked finished in
   regulation (two-leg ties), four among the `UNKNOWN_OT_SO` rows.
3. Cross-check of original feeds against Wikipedia playoff boxes (date + teams + score), in `crosscheck.csv`:
   Liiga 207 games compared, 206 agree; Czech Extraliga 45 compared, 44 agree. The two disagreements are in
   `conflicts.csv` and both look like slips on the Wikipedia page (a 2016 Liiga game dated 2015; a 2016 Czech
   playoff box naming Plzeň v Sparta where hokej.cz has Olomouc v Plzeň with the same score). The original
   feed rows are kept; nothing was adjudicated by a third source.
4. NHL Preseason, Czech U20, AHL, SHL, HockeyAllsvenskan and AIHL have one source each and no cross-check.
   The two slips in 252 compared boxes suggest roughly a 1% error rate for the Wikipedia-only rows.
5. Home side of Wikipedia boxes. The boxes do not label home and away, so the venue column was used as a test:
   the club seen most often at a venue is its home club. AHL 2012-2018 pages: first-listed club is home in all
   468 testable boxes; the 2019 page lists the home club second in all 69 testable boxes, so that page is
   swapped in the normaliser. SHL: first-listed is home in 331 of 331; HockeyAllsvenskan 109 of 109. The 11
   AHL 2021 rows could not be tested and are written in page order with `home_as_listed_unverified`.
6. AIHL regular-season rows (extra file): the Score column is away-home. On the 2019 page all 112 scores match
   the page's own Home \ Away grid; the 2012-2018 pages have no grid, so the same layout is assumed there.
7. Spot checks from memory, all matching: Flyers 3-2 Penguins OT (2020-07-28 exhibition); Devils 3-2 SC Bern OT
   (2018-10-01); Oilers 4-3 Kölner Haie OT (2018-10-03); Blackhawks 3-1 Eisbären (2019-09-29); Sabres 5-0
   München (2024-09-27). Liiga final deciders: Kärpät 1-0 Tappara OT (2014-04-26), Kärpät 2-1 Tappara OT
   (2015-04-25), Tappara 2-1 HIFK (2016-04-26), HPK 2-1 at Kärpät OT (2019-05-04). Czech finals: Plzeň 4-3 at
   Zlín in overtime (2013-04-21), Litvínov 2-0 at Třinec (2015-04-23), Třinec 4-2 Liberec (2019-04-28).
   Calder Cup clinchers: Norfolk 6-1 at Toronto (2012-06-09), Grand Rapids 5-2 at Syracuse (2013-06-18), Texas
   4-3 OT at St. John's (2014-06-17), Lake Erie 1-0 OT v Hershey (2016-06-11), Toronto 6-1 Texas (2018-06-14),
   Charlotte 5-3 at Chicago (2019-06-08). SHL: Brynäs 2-0 Skellefteå (2012-04-19), Växjö 3-2 OT Skellefteå
   (2015-04-23), HV71 2-1 OT Brynäs (2017-04-29). AIHL finals: Bears 5-2 Thunder (2019), Brave 4-3 OT Bears
   (2018), Mustangs 6-1 Ice (2014). No mismatch found. One point I could not confirm from memory: the 2022
   AIHL final is 3-2 in regulation on the page.

## Files

Repository folder: `capture.py`, `normalize.py`, `verify.py`, `sources.csv`, `coverage.csv`, `conflicts.csv`,
`crosscheck.csv`, `still_open.csv`, `NOTES.md`.
Private folder: `raw/` (393 cached responses, 109 MB, `raw/receipts.csv` has url, bytes, sha256 and time for
each), `matches.csv`, `undated.csv`, `extra_not_in_gaps.csv`, `doubleheader_second_games.csv`.
