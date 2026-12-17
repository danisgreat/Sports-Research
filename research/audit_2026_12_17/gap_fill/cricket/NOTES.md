# Cricket gap-fill notes, 17 December 2026

## Result in one paragraph
Of the 125 cricket scope-years in GAPS.csv, 13 are filled with dated match rows and 112 stay open. Of the 112,
88 are years before the competition existed or years with no edition, 5 are the 16-31 Dec 2011 sliver in which
no match was played, and 19 are years where the sources show no event of that scope (the split is in
`still_open.csv`). Nothing was committed.

## Sources (both are third-party copies of Cricsheet, labelled `workaround`)
cricsheet.org is not reachable from this container, so the data owner's own files could not be fetched.
| source_id | what it is | reaches |
|---|---|---|
| `cricsheet_mirror_saravanan_2025_08` | unzipped Cricsheet JSON files (ODI 2,980, T20I 4,342) in Saravanan9698/Cric_Sheet_Analysis, pinned commit | 29 June 2025 |
| `cricsheet_mirror_yash006_2026_02` | the Cricsheet zip archives (ODI 3,085, T20I 4,972) as committed in yash-006/Cricsheet-Match-Data-Analysis, pinned commit | 4 Feb 2026 |

Licence: neither mirror repository has a LICENSE file and the README.txt inside the archives names Cricsheet but
states no licence, so `sources.csv` says `NONE_STATED`; the coordinator's hint is ODbL / CC BY with attribution to
Cricsheet. Neither README forbids reuse. No betting, odds or fantasy fields exist in these files.

**The two sources are not independent.** They are two snapshots of the same provider taken about seven months
apart. Their agreement shows the mirrors were not altered between snapshots; it does not confirm Cricsheet itself.
No non-Cricsheet source for these scopes was found on GitHub.

## What a row means
- One row per match per source. `home`/`away` are Cricsheet's team1/team2 as listed, not a home-ground claim;
  `neutral` is blank because the files give a venue but no host flag.
- `home_score`/`away_score` are innings run totals, summed from every delivery in the file plus any penalty runs
  the file records. Super-over runs are not included.
- `endpoint`: `ODI`, `T20`, `ODI_DLS` (result decided by D/L), `ODI_TIE`. Winner, margin, wickets and overs are
  in `source_ref`. The overs figure is counted from legal deliveries, so an umpire miscount shows as e.g. `20.1`.
- `date` is the first date in the file; a reserve-day match lists all dates in `source_ref`.

## Scope mapping rules (strict, by gender + format + Cricsheet event name)
- `Cricket/ODI Tri-Series`: men's ODIs whose event name contains Tri-Series, Tri-Nation or Triangular, **plus one
  hand-listed event**: "Commonwealth Bank Series" 2011/12 (Australia, India, Sri Lanka; 15 matches), which is a
  three-team tournament whose name lacks the word. If the merge wants name-only matching, drop the 2012 rows.
  Not mapped: "NatWest Series" 2013 (two bilateral series under one sponsor name), ICC World Cup League 2
  three-team rounds (league fixtures), women's tri-series.
- `Cricket/Namibia T20I Tri-Series`: men's T20Is in the event "Namibia T20 Tri-Series" (2024). Bilateral tours of
  Namibia and the 2013 four-team quadrangular were not mapped.
- `Cricket/Women's T20 Asia Cup`: women's T20Is in the events "Asian Cricket Council Women's Twenty20 Asia Cup",
  "Women's Twenty20 Asia Cup", "Women's Asia Cup". The 2008 ODI-format Asia Cup and the East Asia Cup are excluded.

## Filled scope-years and completeness
| scope | year | rows per source | complete? |
|---|---|---|---|
| ODI Tri-Series | 2012 | 15 | complete (Commonwealth Bank Series 12 + 3 finals) |
| ODI Tri-Series | 2013 | 7 | complete (West Indies Tri-Nation, 6 + final) |
| ODI Tri-Series | 2014 | 7 | complete (Zimbabwe Triangular, 6 + final) |
| ODI Tri-Series | 2015 | 7 | partial: Carlton Mid 6 of 7 (the 7th, Australia v India 26 Jan, is in `incomplete.csv`); Dubai Triangular 1 of 3 (Afghanistan games withheld by Cricsheet) |
| ODI Tri-Series | 2016 | 15 | West Indies 9 of 10 and Zimbabwe 6 of 7; the two missing are no-results in `incomplete.csv` |
| ODI Tri-Series | 2017 | 8 | UAE Tri-Nation 3 of 3; Ireland Tri-Nation 5 of 6 (one no-result in `incomplete.csv`) |
| ODI Tri-Series | 2018 | 13 | complete (Bangladesh 7, UAE 6) |
| ODI Tri-Series | 2019 | 6 | all played matches (Ireland Tri-Nation; a 7th fixture was abandoned without a ball and is not in Cricsheet) |
| ODI Tri-Series | 2025 | 4 | complete (Pakistan Tri-Nation, 3 + final) |
| Namibia T20I Tri-Series | 2024 | 6 | complete (double round robin of three teams) |
| Women's T20 Asia Cup | 2012 | 4 | partial: about 4 of 15; Cricsheet holds only the games with T20I status |
| Women's T20 Asia Cup | 2016 | 1 | partial: the final only |
| Women's T20 Asia Cup | 2018 | 15 | partial: 15 of 16 (one group game missing from Cricsheet) |

Expected sizes in this table are from my own knowledge of the tournaments, not from a second data source.

`incomplete.csv` (private folder) holds 4 matches (8 rows, one per source) where one listed team never batted
(rain no-results). They have an exact date and teams but no score for one side, so they are kept out of
`matches.csv` rather than given a zero.

## Checks run
1. Duplicates on (scope, date, home, away, source_id): none.
2. Dates: all 216 rows inside 2011-12-16 to 2026-12-15.
3. Scores: all numeric and non-negative.
4. Completeness: table above.
5. Spot checks from memory, all matched: CB Series tie 14 Feb 2012 (236 each); India 321/3 chasing Sri Lanka's
   320/4 on 28 Feb 2012; CB Series third final 8 Mar 2012 (Australia 231 beat Sri Lanka 215); West Indies
   Tri-Nation final 11 Jul 2013 (India by 1 wicket, 203/9 v 201); Zimbabwe beat Australia by 3 wickets 31 Aug 2014;
   Carlton Mid final 1 Feb 2015 (Australia 278/8, England 166); Bangladesh tri-nation final 27 Jan 2018 (Sri Lanka
   221, Bangladesh 142); Ireland tri-nation final 17 May 2019 (Bangladesh by 5 wickets, D/L); Pakistan 355/4
   chasing 352 on 12 Feb 2025 and the final 14 Feb 2025 (New Zealand by 5 wickets); Women's Asia Cup finals 2012
   (India 81, Pakistan 63), 2016 (India 121/5, Pakistan 104/6) and 2018 (Bangladesh 113/7 beat India 112/9).
   The 2024 Namibia tri-series scores were not checked from memory.
6. Cross-check of the two snapshots, match id by match id (date, teams, both totals, endpoint, result text):
   112 matches compared, 112 identical, 0 conflicts (`crosscheck_summary.csv`, `conflicts.csv` is header only).

## Limits
- Cricsheet withholds every Afghanistan men's match, so any tri-series involving Afghanistan is absent or partial.
- "Competition not held" reasons for franchise and county scopes rest on general knowledge and on the
  repository's own first dated row; no downloaded file proves a negative.
- `normalize.py` reads the gaps list from the scratchpad path given in the spec; it emits only gap scope-years.

## Re-running
`python3 -I capture.py` (about 820 MB in the private folder) then `python3 -I normalize.py`.
matches.csv sha256 at hand-off: 4c60cc3398a00349ed638154d10add0c2183c04d53250902a33243c41ed816c5
