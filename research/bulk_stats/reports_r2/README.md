# Post-match report links, pilot (6 December 2026)

Pilot index of links to post-match reports for games already in the repository's tables, finished 21 Nov to 5 Dec 2026.
Link and metadata only. No article text is stored. Nothing was written to /home/user/Sports-Research.

## What is here

| File | Content |
|---|---|
| `data/match_report_links.csv` | 221 links for 135 games (columns as requested; `game_id` is the source table's own id) |
| `COVERAGE.csv` | per sport and competition: sampled, checked, with 1+ report, with 2 reports |
| `SOURCES_TRIED.csv` | every host, its audit answer, what was fetched, what was link-only |
| `data/verification_30.csv` | the 30-link check (below) |
| `data/sample_frame.csv`, `data/frame_all.csv` | the frame (526 games in the window across the tables) and the stratified sample of 372 |
| `data/_links_with_sampleno.csv` | same links as the main file plus the sample number (working file) |
| `raw/` | search log (`searches.psv`), raw hits, NHL.com and RugbyPass fetch results, date notes, skip notes |
| `scripts/` | frame builder, NHL.com fetcher, RugbyPass crawler, enrich, output builder, verification |

## Read this first: sampled is not checked

372 games were sampled (stratified by sport and competition, seed 7), but I ran out of search budget and checked only **141**
(112 WebSearch queries plus fetch routes). The other 231 sampled games were never looked up, so they are not misses and are not in any hit rate.
`COVERAGE.csv` shows both numbers. The pilot did not reach the 400-game target. NBA (16 of 60 sampled), Top 14 (1 of 13), Syed Mushtaq Ali (2 of 10)
and several small cricket series (0 checked) are thinly covered or not covered at all.

## Hit rate per sport (of games checked)

| Sport | Sampled | Checked | 1+ report | 2 reports |
|---|---|---|---|---|
| American football (NFL) | 29 | 23 | 23 (100%) | 22 (96%) |
| Basketball (NBA) | 60 | 16 | 16 (100%) | 11 (69%) |
| Ice hockey (NHL) | 70 | 32 | 32 (100%) | 14 (44%)* |
| Soccer (PL, Bundesliga, La Liga, Serie A, CL) | 119 | 37 | 36 (97%) | 26 (70%) |
| Rugby union | 41 | 15 | 14 (93%)* | 3 (20%)* |
| Cricket | 49 | 14 | 11 (79%) | 7 (50%) |
| Tennis (ATP Finals) | 3 | 3 | 3 | 3 |
| Rugby league | 1 | 1 | 0 | 0 |

By competition: Premier League 11/11 (10 with 2), Champions League 8/8 (7 with 2), Bundesliga 5/6, La Liga 6/6 (3 with 2), Serie A 6/6 (2 with 2).
Serie A and La Liga often gave only Flashscore or one club page, so their 2-report rate is the weak spot among the big leagues.

\* NHL and rugby union are biased. 20 NHL games and 9 rugby games came from the free listing fetch (one NHL.com or RugbyPass article each) and were not also
searched, so most of them have exactly 1 report. Rugby union hits were mostly RugbyPass (PA copy), so a second distinct outlet was rare. Cricket: internationals, Sheffield Shield and WBBL were fine; the Indian domestic SMAT and the Plunket Shield
returned scorecards and previews but no report article (0 of 3 checked). The Nepal and Gelephu series and the women's emerging-nations games were not checked.

Not testable: no A-League or WTA game fell in the window of our tables, MLB is out of season, and rugby league has one game (Philippines v Japan), with no narrative report found.

## Outlets found (221 links)

ESPN 62 (plus africa.espn.com 2), NHL.com 33, Yahoo Sports 14, RugbyPass 11, Sky Sports 11, Cricinfo 9, Bundesliga.com 8, Flashscore (several country domains) 10,
NBC Sports 5, then a long tail (club sites, ABC News Australia, Detroit News, Washington Post, UPI, TimesLIVE, RTE, The National, Football Italia, SB Nation team blogs, local Nepali papers). 55 distinct outlet names in all.
Limits to know: 44 of 221 rows have an author and 63 have a published date. Search results show neither, so these fields are filled only for NHL.com and
RugbyPass (fetched) and where the URL or result carried a date. Paywall is `unknown` for every row: no result flagged a paywall.

Quality flags (kept, not hidden): some NFL/NBA links are Yahoo/Detroit News/KMBC "live updates" pages whose title is a post-game headline; the NBC Everton v Liverpool link is a live-updates URL with a
final-result headline; SB Nation team blogs (Can't Stop... style fan sites) and two Nepali papers are included where nothing better turned up; three rugby union pairs
share one round-up article (239/240 URC, 245/246 URC, 248/249 Nations Cup wrap), so that article covers both games. Premier League official page for Liverpool v Manchester United has only the title "Report".

## Verification of 30 links (`data/verification_30.csv`)

30 links on 30 different games, stratified over sports. Test: the headline or URL names both teams, and there is date evidence on or after the game date (published date, a date in the headline, or a date in the URL).
Only ALLOWED hosts may be fetched, so the others were checked on the search result alone.

- 16 PASS (both teams named, date evidence on or after the game date).
- 12 PARTIAL: both teams named, but no date in the result (mostly Sky Sports, Yahoo and Cricinfo, which show only a final score in the title). Date not verified.
- 1 PARTIAL: date fine, but the headline names only Glasgow (the shared URC round-up).
- 1 FAIL: Premier League official page, title just "Report", cannot be tied to the match from what the search gave.
- 0 links had a wrong team or a date before the game.

## Date mismatches in the tables

10 soccer games (listed in `raw/date_notes.psv`: Liverpool v Man Utd, Arsenal v Man City, Everton v Liverpool, Forest v Chelsea, Bayern v Paderborn, Real Madrid v Celta and v Alaves, Juventus v Venezia, Cagliari v Milan, Torino v Lazio)
have a table fixture date one day away from the date outlets give. Scores matched. `game_date` in the output is the table's date; the date check above allows a 1-day tolerance. A date-keyed join to the source tables (as in the CL composite id) is fragile for these.

## Searches per game and cost

- 112 WebSearch queries for about 112 searched games: **1.0 search per game** (a second search was almost never needed). Average 8.0 results per query, 1.7 kept (about 21%).
- Each query costs about 1.0 to 1.5k tokens of results. At one search per game, 10,000 to 15,000 games is roughly **13 to 20 million tokens** of search results, more if the context for each query is paid separately; allowing 1.2 searches per game to chase a second outlet (an estimate, not measured), **16 to 24 million**.
- Fetch route: NHL.com recaps (listing plus one page each) and RugbyPass news cost almost no tokens, but the listings only reach back about 5 days (NHL.com about 32 recaps for 1 to 5 Dec; RugbyPass 108 articles, 1 to 6 Dec). At 2 s a request that is about 70 s per 35 fetches.
- Time: about 112 queries plus about 55 fetches in this run.

## Recommendations for scaling

1. Run the ALLOWED-host crawlers (NHL.com, RugbyPass; also nfl.com, mlb.com, rugbyleagueproject.org, wtatennis.com, all audited ALLOWED but unused here) every day so each game is captured while it is still on the listing. This gives metadata (author, date) for free and costs no tokens. Test nfl.com and mlb.com listings first.
2. Use WebSearch only for the rest, one query per game ("<home> <away> <date> <competition> match report"), with a blocked-domain list (betting, odds, fantasy, prediction sites, content farms, foxsports.com; the list used here is in `SOURCES_TRIED.csv`). Run it as a batch in the background; it needs no per-game judgement for NFL, NBA, Premier League, Bundesliga, Champions League, ATP Finals.
3. Ask the owner whether to audit and allow ESPN, Bundesliga.com, Premier League, Cricinfo and BBC (all RULES_UNKNOWN today). ESPN is 28% of the links and Cricinfo/ESPN recaps are the standard source; if they pass, a metadata fetch could fill author and date.
4. Accept one report per game for Serie A, La Liga, Top 14, domestic cricket and rugby; 2 reports per game is realistic for NFL, NBA, Premier League and the Champions League.
5. Keep the title check: always store the headline, and reject results titled "Report", "Serie A" or only a competition name; they cannot be matched to a game.
6. Key every row by the source table's id; for the Champions League the id is a composite (`UEFA-CL-...`) and breaks if a date is off by a day.
7. Low-tier competitions (SMAT, Plunket Shield, Top 14 so far) mostly returned nothing usable here, so put them last in the queue and expect a lower hit rate (small sample).
