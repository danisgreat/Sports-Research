# Cricket gap-fill, second pass (cricket_r2), 17 December 2026

## Result in one paragraph
The second pass re-did the cricket scopes from the original source (cricsheet.org) and added Wikipedia as a
labelled secondary source. The count of filled scope-years does not change: 13 of 125 are filled and 112 stay
open, because every open one is a year with no edition or no match (reasons and evidence in `still_open.csv`).
What does change: the 13 filled scope-years no longer rest on third-party mirrors, the first pass is confirmed
row for row (216 of 216 agree), and four partial tournaments are now complete or nearly so through Wikipedia rows.
Nothing was committed and the first-pass folders were not touched.

## Sources
| source_id | type | what it is | reaches |
|---|---|---|---|
| `cricsheet_org_all_json_2026_12_16` | original | `cricsheet.org/downloads/all_json.zip`, every match Cricsheet has released (23,621 files; server Last-Modified 16 Dec 2026) | 16 Dec 2026 |
| `wikipedia_en_cricket_pages_2026_12_17` | secondary | 17 tournament articles (scorecard templates) plus 4 overview pages used only as evidence | as edited on 17 Dec 2026 |

- Cricsheet licence: Open Data Commons Attribution License 1.0 (read from `cricsheet.org/licensing/`, also
  `LICENSE.txt` inside the zip); attribution to Cricsheet is required. Wikipedia text: CC BY-SA 4.0.
- Access: `cricsheet.org/robots.txt` disallows only `/data/`; five requests were made (`/robots.txt`, `/downloads/`,
  `/licensing/`, `/missing/`, `/downloads/all_json.zip`). `en.wikipedia.org/robots.txt` disallows `/w/` and `/api/`
  for generic agents, so only plain `/wiki/<title>` article pages were fetched (25 requests, three of them 404s for
  titles that turned out to be wrong and were replaced). One request per second, User-Agent
  `sports-research-gapfill/1.0`, everything cached in the private `raw/` folder.
- No betting, odds or fantasy fields exist in either source.

## What a row means
- One row per match per source; the two sources are never merged.
- Cricsheet rows: `home`/`away` are team1/team2 as listed (not a home-ground claim). Scores are innings run totals,
  summed from every delivery plus recorded penalty runs. Super-over runs are not included.
- Wikipedia rows: `home`/`away` are team1/team2 of the article's scorecard (normally the side batting first is
  team1). Scores are the run figure printed in the scorecard. `season` holds the article title.
- `endpoint` (the score endpoint): `ODI` or `T20` = full innings totals of a completed match; `ODI_DLS` = totals of
  a match decided by Duckworth-Lewis(-Stern), so the two totals are not directly comparable; `ODI_TIE` = tied
  match, totals level. Winner, margin, wickets and overs are in `source_ref`.
- `date` is the match's first day. One Wikipedia scorecard says "7-8 July" (reserve day); its row is dated 7 July,
  which is also Cricsheet's date, and the text as written is kept in `source_ref`.
- A Wikipedia date without a year takes the year from the same article's infobox, and only when the whole
  tournament lies in one calendar year. No row needed anything else, so `undated.csv` is header only.

## Scope mapping (unchanged from the first pass, by gender + format + Cricsheet event name)
`ODI Tri-Series` = men's ODIs in an event named Tri-Series / Tri-Nation / Triangular, plus the hand-listed
three-team "Commonwealth Bank Series" 2011/12. `Namibia T20I Tri-Series` = men's T20Is in "Namibia T20 Tri-Series" /
"Namibia T20I Tri-Series". `Women's T20 Asia Cup` = women's T20 matches in the three Asia Cup event names.
The repository's own mapping uses the same Cricsheet event names ("Pakistan ODI Tri-Series", "UAE ODI Tri-Series",
"Women's Asia Cup"), which is why they were kept. Wikipedia pages were limited to the tournament's own dates and to
scorecards between two national sides, which kept out 15 scorecards (warm-up games against A sides and the
League 2 ODIs printed on the Namibia page); they are listed in `checks.txt`.

## Filled scope-years: expected against obtained
Expected sizes are the fixture counts on the Wikipedia article, which I also know from memory.
| scope | year | fixtures | Cricsheet rows | Wikipedia rows | state |
|---|---|---|---|---|---|
| ODI Tri-Series | 2012 | 15 | 15 | 15 | complete |
| ODI Tri-Series | 2013 | 7 | 7 | 7 | complete |
| ODI Tri-Series | 2014 | 7 | 7 | 7 | complete |
| ODI Tri-Series | 2015 | 13 (Carlton Mid 7, Dubai 6) | 7 | 11 | complete for played games through Wikipedia; the other 2 had no result (one never started) |
| ODI Tri-Series | 2016 | 17 (West Indies 10, Zimbabwe 7) | 15 | 15 | all completed games; 2 no-results in `incomplete.csv` |
| ODI Tri-Series | 2017 | 9 (UAE 3, Ireland 6) | 8 | 8 | all completed games; 1 no-result in `incomplete.csv` |
| ODI Tri-Series | 2018 | 13 | 13 | 13 | complete |
| ODI Tri-Series | 2019 | 7 | 6 | 6 | all played games; 1 abandoned without a ball |
| ODI Tri-Series | 2025 | 4 | 4 | 4 | complete |
| Namibia T20I Tri-Series | 2024 | 6 | 6 | 6 | complete |
| Women's T20 Asia Cup | 2012 | 15 | 4 | 14 | complete for played games through Wikipedia (1 abandoned); Cricsheet alone is partial |
| Women's T20 Asia Cup | 2016 | 16 | 1 | 16 | complete through Wikipedia; Cricsheet alone has the final only |
| Women's T20 Asia Cup | 2018 | 16 | 15 | 16 | complete through Wikipedia |

The 30 rows that only Wikipedia has (4 Afghanistan games of the 2015 Dubai series, which Cricsheet withholds by
policy, and 26 Women's Asia Cup games) rest on one secondary source and could not be cross-checked here.

`incomplete.csv` (private) has 11 rows for 7 matches with an exact date and teams but no score for at least one
side (no result or abandoned). They are kept out of `matches.csv` rather than given a zero.

## Cross-checks
1. First pass against the original (`crosscheck.csv`): all 216 first-pass rows (108 matches in each of its two
   mirror sources) were compared by date + teams + both scores. 216 agree, 0 disagree. The mirrors were faithful
   copies of Cricsheet for these scopes.
2. Wikipedia against Cricsheet (`crosscheck_secondary.csv`): 108 matches held by both, 107 agree, 1 disagrees.
   The disagreement is in `conflicts.csv`: Commonwealth Bank Series second final, 6 March 2012, Sri Lanka's total is
   274 in Cricsheet (ball by ball) and 272 in the Wikipedia scorecard. Not resolved, because no third source was
   fetched. From memory the scorecard total was 274/2, which would make Wikipedia the one in error, but memory is
   not a source.

## Checks run
1. Duplicates on (scope, date, home, away, source_id): none.
2. Dates: all 246 rows inside 2011-12-16 to 2026-12-15.
3. Scores: all numeric and non-negative.
4. Completeness: table above.
5. Spot checks from memory. Cricsheet: tie of 14 Feb 2012 (236 each); India 321/3 chasing 320 on 28 Feb 2012;
   Zimbabwe beat Australia 211/7 v 209/9 on 31 Aug 2014; Carlton Mid final 1 Feb 2015 (278 v 166); Pakistan 355/4
   chasing 352 on 12 Feb 2025; all match. Wikipedia: Women's Asia Cup finals 2012 (India 81, Pakistan 63), 2016
   (India 121, Pakistan 104) and 2018 (Bangladesh 113, India 112); Scotland beat Afghanistan by 150 runs (213 v 63)
   on 14 Jan 2015; West Indies Tri-Nation final 11 Jul 2013 (India 203/9 v 201); all match. One mismatch: the
   6 March 2012 total described above. The 2024 Namibia scores were not checked from memory, but the two sources
   agree on all six.

## Still open (112 scope-years)
- 78 are years before the competition existed. The original archive now gives the first match date for each
  (`scope_evidence.csv`): CPL 30 Jul 2013, WBBL Dec 2015, The Hundred July 2021, WCPL 31 Aug 2022, ILT20
  13 Jan 2023, ECB Women's One-Day Cup (the repository's Metro Bank One Day Cup Women) 23 Apr 2025, European T20
  Premier League 26 Aug 2026. Cricsheet's earliest WBBL file is 18 Dec 2015, a few days after that season began;
  that does not affect the open years 2011-2014.
- 5 are the 16-31 Dec 2011 sliver: the archive holds only three men's Tests on those dates, and Wikipedia's
  2011-12 season page shows the same.
- 14 are Namibia T20I Tri-Series years with no such event, and 10 are Women's T20 Asia Cup years with no edition
  (Wikipedia's edition list: 2004, 2005-06, 2006, 2008, 2012, 2016, 2018, 2022, 2024, 2026).
- 5 are ODI Tri-Series 2020-2024. Decision for the owner: Cricsheet has no event of that name in those years, but
  the three-team rounds of ICC Cricket World Cup League 2 are titled "<host> Tri-Nation Series" on Wikipedia and
  are in Cricsheet as league fixtures (men's ODIs: 2020 10, 2021 11, 2022 62, 2023 19, 2024 45). They were not
  mapped, in line with the first pass and the repository's event-name mapping. If the owner counts them, those five
  years can be filled from data already downloaded.

## Extension to 15 December 2026
The gap list holds no 2026 cricket scope-year, so nothing was due. The original reaches 16 Dec 2026, and the
2026 matches of the three event scopes are in the private `extension_2026.csv` (36 rows, not gap rows, not counted
above): ODI Tri-Series 8, Women's T20 Asia Cup 15, Namibia T20I Tri-Series 13. The 13 are two Cricsheet events,
"Namibia T20 Tri-Series" (6) and "Namibia T20I Tri-Series" (7); the repository's own 2026 log has 7.

## Limits
- Cricsheet withholds 388 matches involving Afghanistan men or the Afghanistan Premier League. A men's tri-series
  with Afghanistan is visible only through Wikipedia, and only the 2015 Dubai series was looked up.
- "Not held" is shown by absence from an archive that covers these competitions from their first season, not by a
  statement from the organiser.
- `normalize.py` reads the gap list from the scratchpad path given in the spec and the first pass's private
  `matches.csv` (read only).

## Re-running
`python3 -I capture.py` (about 157 MB into the private folder), then `python3 -I normalize.py` (about 20 seconds).
matches.csv sha256 at hand-off: b0170f7fdbac8577778412fc98288d2d3ebd2b3ebfa3ca5e5a41c8e0a152a5d2
