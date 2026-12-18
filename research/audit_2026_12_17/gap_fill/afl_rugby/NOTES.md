# Gap fill, 17 December 2026: Australian Football, Rugby League, Rugby Union (agent `afl_rugby`)

## Result in one paragraph

Of the 82 missing scope-years listed in GAPS.csv for these three sports, 36 now have dated match rows and 46 stay
open. Of the 46, 39 are years in which the competition was not played or had no match inside the window
(16 Dec 2011 to 15 Dec 2026). The other 7 are In Extenso SuperSevens 2020-2026, for which no match-level source
exists on the allowed hosts. `matches.csv` holds 4,204 rows from 13 sources (kept separate by `source_id`).
The private file is `~/sports_private_data/audit_20261217/gap_fill/afl_rugby/matches.csv`.

## Filled scope-years

| Scope | Years filled | Sources (type) | Complete? |
|---|---|---|---|
| Australian Football/AFL | 2012, 2013, 2014 | `squiggle_afl`, `afltables_afl` (both original) | Yes: 207 games a year = 198 home-and-away + 9 finals |
| Australian Football/AFLW | 2017-2020 | `wikipedia_aflw` (secondary) | Yes: 29, 29, 38, 46 games. 2020 has no grand final (season stopped after the semi-finals) |
| Rugby League/NRL | 2012, 2013, 2014 | `rlp_nrl` (original), `wikipedia_nrl` (secondary), `gh_uselessnrlstats` (workaround) | Yes: 201 games a year = 192 + 9 finals |
| Rugby League/NRLW | 2018, 2019, 2020 | `rlp_nrlw` (original), `wikipedia_nrlw` (secondary), `gh_uselessnrlstats` (workaround) | Yes: 7 games a year = 6 + grand final |
| Rugby League/Men's Rugby League World Cup | 2013, 2017, 2022, 2026 | `rlp_rlwc` (original), `wikipedia_rlwc` (secondary) | Yes: 28, 28, 31, 18 games |
| Rugby Union/Bledisloe Cup | 2012-2020, 2026 | `wikipedia_bledisloe` (secondary), `gh_intl_rugby_results` (workaround, ends August 2024) | Yes: 3,3,3,2,3,3,3,2,4 tests, and 2 in 2026 |
| Rugby Union/NPC | 2012-2020 | `wikipedia_npc` (secondary) | Yes: 76 games a year = 70 round-robin + 4 semi-finals + 2 finals, both divisions |

The 2021-branded World Cup was played in October-November 2022: its rows carry `season=2021` and 2022 dates.

## What each source is

- `squiggle_afl`: api.squiggle.com.au games feed, one JSON per year. Date is the feed's `localtime` date.
- `afltables_afl`: afltables.com season page. Gives the score after each quarter, so the row can be checked to
  end after four quarters.
- `rlp_nrl`, `rlp_nrlw`, `rlp_rlwc`: rugbyleagueproject.org results pages. Only `/seasons/` and `/competitions/`
  pages were read; its robots.txt forbids `/matches/...` detail pages and any URL with a query string, and none
  was requested. The league pages give day and month plus weekday but no year: the year is the season year, or
  the next year when only that fits the printed weekday (this is how the NRLW 2021 season resolves to 2022).
  Team names are the site's short names ("St Geo Illa", "Sydney" = Sydney Roosters); the team page path is kept
  in `source_ref`.
- `wikipedia_*`: English Wikipedia page source (`?action=raw`), CC BY-SA 4.0, labelled `secondary`.
- `gh_uselessnrlstats`: GitHub uselessnrlstats/uselessnrlstats at commit 7077ff4, no licence stated. Its README
  says the data is scraped from Rugby League Project, so agreement with `rlp_*` is **not** independent
  confirmation. Labelled `workaround`.
- `gh_intl_rugby_results`: GitHub parker-torgersen/Rugby-Statistics-App at commit 3809e19, `results.csv`
  (international rugby union results 1871 to August 2024). No licence and no origin stated. Labelled `workaround`.

No source had betting prices or odds columns, so nothing had to be dropped.

## Meaning of `endpoint`

- `FT_REG`: score at the end of normal time in a match where the format has no extra time (AFL and AFLW
  home-and-away games, rugby union tests and NPC round-robin games), or, for `afltables_afl` finals, where the
  page shows exactly four quarters.
- `FINAL_INCL_OT`: final score including any golden-point extra time (all NRL, NRLW and World Cup rows; these
  sources do not mark which games went to golden point).
- `AET`: Wikipedia marks the score as after extra time (4 NPC play-off games).
- `UNKNOWN_ET`: play-off row where the source does not say whether extra time was played (other NPC play-offs,
  AFLW finals, `squiggle_afl` finals).

`neutral` is blank except in `gh_intl_rugby_results`, the only source with a neutral flag (2018 test in Yokohama = 1).

## Checks done

1. Duplicate (scope, date, home, away, source_id): 0.
2. Dates outside the window: 0 (rows outside it, or in non-gap years, are parsed and set aside; the script prints the counts).
3. Non-numeric or negative scores: 0.
4. Season sizes: see the table above; every filled year matches the expected number of games.
5. Printed weekday against calendar date (every row that has a weekday, in every source): 0 mismatches.
6. Running `normalize.py` twice gives byte-identical output.

### Cross-source agreement (date + teams + score + home/away order), full seasons, not samples

| Scope | Pair | Games compared | Agree | Disagree |
|---|---|---|---|---|
| AFL 2012-14 | afltables v squiggle | 621 | 621 | 0 |
| NRL 2012-14 | rugbyleagueproject v Wikipedia | 603 | 602 | 1 |
| NRL 2012-14 | rugbyleagueproject v uselessnrlstats (not independent) | 603 | 603 | 0 |
| NRLW 2018-20 | rugbyleagueproject v Wikipedia | 21 | 21 | 0 |
| World Cup 2013, 2017, 2022, 2026 | rugbyleagueproject v Wikipedia | 105 | 103 | 2 (home/away order only) |
| Bledisloe 2012-20 | Wikipedia table v GitHub table | 26 | 26 | 0 |
| Bledisloe 2012-20, 2026 | Wikipedia table v Wikipedia match boxes on the Rugby Championship / 2026 pages (same provider, not independent) | 18 | 18 | 0 |

Per-year numbers are in `crosscheck.csv`.

### Disagreements (all in `conflicts.csv`, none resolved by picking a winner)

- NRL, 13 May 2012, Cronulla v Melbourne: Rugby League Project (and the GitHub copy of it) say 12-10, the
  Wikipedia season table says 10-12. No independent third source was available. My own recollection is that
  Cronulla won 12-10, but the rows are left as each source gives them.
- World Cup 2013 semi-final (23 Nov) and final (30 Nov): same scores, but Rugby League Project lists England and
  Australia first while Wikipedia lists New Zealand first. Both games were at neutral or shared venues (Wembley,
  Old Trafford); treat home/away as not meaningful there.
- NPC: 6 rows where the Wikipedia link target and the visible label name different teams or the label is
  misspelt (`LINK_LABEL_MISMATCH`). Two are real differences: 23 Aug 2012 Hawke's Bay v **Auckland** (label says
  Southland) and 23 Aug 2013 away side **Wellington** (label says Taranaki). The row is written with the link
  target; the label is kept in `source_ref`. Both are supported by the page's own report link and scorer
  list for that match.

### Spot checks from my own knowledge (no mismatch found)

- AFL grand finals: 2012 Hawthorn 81 Sydney 91; 2013 Hawthorn 77 Fremantle 62; 2014 Sydney 74 Hawthorn 137.
- AFLW: first match 3 Feb 2017 Carlton 46 Collingwood 11; grand finals 2017 Brisbane 29 Adelaide 35, 2018
  Western Bulldogs 27 Brisbane 21, 2019 Adelaide 63 Carlton 18.
- NRL grand finals: 2012 Canterbury 4 Melbourne 14; 2013 Sydney Roosters 26 Manly 18; 2014 South Sydney 30 Canterbury 6.
- NRLW grand finals: 2018 Brisbane 34 Sydney Roosters 12; 2019 Brisbane 30 St George Illawarra 6; 2020 Brisbane 20 Sydney Roosters 10.
- World Cup: finals 2013 Australia 34 New Zealand 2, 2017 Australia 6 England 0, 2022 Australia 30 Samoa 10;
  2022 semi-final England 26 Samoa 27; 2013 Tonga 24 Scotland 26.
- Bledisloe: 2012 18-18 in Brisbane; 2014 12-12 in Sydney; 2019 Australia 47 New Zealand 26 in Perth; 2020 16-16 in Wellington.
- NPC Premiership finals: 2012 Canterbury 31 Auckland 18; 2014 Taranaki 36 Tasman 32; 2018 Auckland 40
  Canterbury 33 (after extra time); 2019 Tasman 31 Wellington 14; 2020 Auckland 12 Tasman 13.
- 2026 rows (World Cup, Bledisloe) are after my knowledge cut-off and could not be spot-checked this way. The
  World Cup rows agree across the two sources; the two 2026 Bledisloe tests rest on Wikipedia alone.

## Limits to keep in mind

- **AFLW 2017-2020 and NPC 2012-2020 rest on Wikipedia only.** No second source was reachable, so the required
  two-source sample check could not be done for them; only the knowledge spot checks above.
- **ESPN was not used.** `site.api.espn.com/robots.txt` answered 403. Before stopping I had made four test
  requests to its scoreboard endpoint (two returned rugby union data); nothing from them was kept. It may have
  NPC and Rugby Championship scores if access is cleared later.
- GitHub: the repository-contents API is not enabled for other owners' repositories in this session, so
  candidates were inspected by public read-only clone. `jimmyday12/fitzroy_data` holds AFL Tables player
  statistics only (no AFLW match table); `2622NSW/aflw18`, `2622NSW/AFLW19` and `numbats/AFLW` hold season
  summaries, not dated matches. `akareen/AFL-Data-Analysis` and `beauhobba/NRL-Data` were not needed because two
  original sources already cover AFL and the original covers NRL.
- Excluded on purpose: the 2015 Rugby World Cup final (Australia v New Zealand, not a Bledisloe Cup match);
  Ranfurly Shield pre-season challenges on the NPC pages; World Cup warm-up games; the under-20 and State
  Championship curtain-raisers listed on the 2014 NRL Grand Final page.
- `squiggle_afl` asks API users to identify themselves in the User-Agent; the plain agent string required by
  the round's rules was sent and only three requests were made.

## Files

`capture.py` (download, re-runnable, cached; it was already tracked in git from the interrupted first pass and
now lists 14 more Wikipedia page titles), `normalize.py` (raw to `matches.csv`, plus `coverage.csv`,
`conflicts.csv`, `crosscheck.csv`, `sources.csv`), `still_open.csv`, this file.
