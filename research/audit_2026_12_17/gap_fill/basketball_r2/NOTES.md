# Basketball gap-fill, second pass (original sources), 17 December 2026

Nothing was committed. The first-pass folders (`gap_fill/basketball/`) were read only. Raw files, `matches.csv`,
`receipts.csv` and logs are in `~/sports_private_data/audit_20261217/gap_fill/basketball_r2/` (not in Git). No earlier
`basketball_r2` files existed when this run started, so it began from an empty folder.

## Result in one paragraph

4,878 dated rows across 35 scope-years. 26 of those scope-years were open after the first pass (EuroCup 2011-2021,
NBA Preseason 2011-2020, FIBA World Cup African Qualifiers 2017-2019, Asian Games Men 2018, ABA League 2015); the other
9 are EuroLeague 2011-2019 again, this time from the official API. After both passes 83 of the 522 missing basketball
scope-years have dated rows and 439 are still open (`still_open.csv`). This pass fell well short of its brief because
two of its three sources had to be dropped under the access rule (next section).

## Access: two sources dropped (please read)

| Host | robots.txt | What happened |
|---|---|---|
| `site.api.espn.com` | **403 "Access Denied"** | Not used at all. No scoreboard request was made. The brief's ESPN leads (NBA preseason, NBA Cup, WNBA, college, NBL) therefore stay undone. |
| `api-live.euroleague.net` | 404 (no robots file, nothing disallowed) | Used. 53 requests (52 cached season pages and one probe), all 200. |
| `en.wikipedia.org` | 200; disallows `/w/` and `/api/` for generic agents | Only plain `/wiki/<title>` article pages were requested. After 310 pages (about 1.6 requests a second, one at a time) the site answered **429**. The rule says to stop using a site that answers 429, so no further request was made. Every page fetched before that is cached and was used. |

Because of the 429 the planned Wikipedia pages for these scopes were never requested: NBA team pages 2021-22 to
2024-25 (and 6 of the 30 for 2020-21), FIBA World Cup qualifiers Asia/Europe and the 2023 and 2027 Africa cycles,
Asian Games 2014/2022/2026, Women's World Cup 2014/2018/2022, EuroLeague Women, Champions League qualification, ABA
League (other seasons), Germany, Greece, Italy, Spain, Israel, Lithuania, Finland, Mexico, PBA, WNBL, and the
cross-check pages for WNBA and college basketball. `capture.py crawl` holds the full page plan and skips whatever
is cached, so a later, slower run would resume where this one stopped, if the owner decides a 429 pause is acceptable.
The same applies to ESPN if the owner decides that an unreadable robots file does not exclude the host.

## Sources

| source_id | Type | What it is | Used for | Score endpoint |
|---|---|---|---|---|
| `euroleague_api` | original | Euroleague Basketball's own API, `v2/competitions/{E,U}/seasons/{code}/games` (terms of site) | EuroLeague 2011-2019, EuroCup 2011-2021 | Final score including overtime. Three EuroCup two-leg games ended level (81-81, 91-91, 82-82) and carry `FINAL_TWO_LEG_TIE_NO_OT`. |
| `wikipedia` | secondary | English Wikipedia article pages (CC BY-SA 4.0; reuse needs attribution and share-alike) | NBA Preseason 2011-2020, African Qualifiers 2017-2019, Asian Games Men 2018, ABA League 2015 play-offs; cross-checks for NBL and NBA Cup | Final score including overtime as shown in the game box or game log. |

Dates: EuroLeague/EuroCup use the API's `localDate` (calendar date at the venue). Wikipedia rows use the date printed
in the game box or log. Where a box prints day and month only, the year comes from the page itself: 2018 for the
Asian Games page; for NBA pre-season logs the first year of the season in the page title (pre-season is always played
before the season starts), or the full date inside the `NBA game` template where present. If the template date and
the printed date differ the row is dropped (23 log rows).

Team names are the source's own labels. `neutral` is the API's `isNeutralVenue` flag for EuroLeague/EuroCup, 0 for
the ABA play-offs (home courts named in the boxes), blank elsewhere. For African Qualifiers and the Asian Games the
"home" column is simply the first-listed side; those games were played in tournament windows at one host.

## How NBA pre-season rows were admitted

Each NBA team's season page has a pre-season game log. A game is written only when **both** teams' pages list it with
the same date and the same score, and exactly one of them marks it as an away game (`@`). That gives 584 games.
Left out, and listed in the private `nba_preseason_unconfirmed.csv`:

- 156 games found on one team's page only (the other page has no pre-season log, or names the opponent differently);
- 7 games where both pages or neither page mark `@` (neutral-site games; no home side stated);
- 12 games where the two pages give different scores (in `conflicts.csv`; ten of them involve the 2014-15 Boston
  page, whose pre-season log does not match its opponents' pages);
- 105 log rows against opponents that are not NBA teams (touring clubs), which can never be confirmed by a second page.

19 of the 294 team pages have no pre-season log at all. One admitted row is not a completed game: Milwaukee 14-9
Toronto, 2013-10-25, carries `endpoint=ABANDONED_OR_PARTIAL_SUSPECTED` (that game was stopped early because of the
court surface). It is kept as the source gives it.

## How complete each filled year looks

| Scope | Years | Obtained | Expected | Verdict |
|---|---|---|---|---|
| EuroLeague | 2011-2019 | 12, 196, 245, 255, 257, 242, 259, 260, 284 | same counts as the first pass | Complete. 2011 holds 21-22 December only. |
| EuroCup | 2011 | 16 | one round inside the window (20 Dec) | Complete for the window. |
| EuroCup | 2012-2021 | 156, 301, 306, 306, 206, 186, 184, 186, 168, 144 | API season totals: 156, 157, 366, 306, 306, 146, 184, 186, 180 (12 unplayed), 185, 195 (6 unplayed) | Complete for every game the API marks as played. 2020 is short because the 2019-20 season was stopped in March. 2021 runs to 22 December. |
| NBA Preseason | 2011 | 19 | about 30 | Partial. |
| NBA Preseason | 2012-2019 | 85, 105, 34, 72, 81, 70, 59, 42 | roughly 100-115 games between NBA teams a year (my estimate, not from a source) | Partial every year; 2014 and 2019 are thin. |
| NBA Preseason | 2020 | 17 | about 49 | Partial (6 team pages not fetched). |
| FIBA World Cup African Qualifiers | 2017, 2018, 2019 | 12, 63, 9 | 84 for the 2019 cycle (48 first round, 36 second round) | Complete for that cycle. Later cycles not fetched. |
| Asian Games Men | 2018 | 28 | all 28 game boxes on the page | Looks complete; not checked against a second source. |
| ABA League | 2015 | 13 | 13 play-off games; the 182 regular-season games are a results grid without dates | Partial: play-offs only, 14-30 April 2015. |

## Cross-check of the first pass (`crosscheck.csv`)

| Scope | First-pass source | Checked against | Compared | Agree | Disagree |
|---|---|---|---|---|---|
| EuroLeague | euroleaguer_results | euroleague_api (original) | 2,010 (all rows) | 2,009 | 1 |
| NBL | nblr_results | Wikipedia "2012-13 NBL season" (secondary) | 108 | 108 | 0 |
| NBA Cup | sdv_espn_nba | Wikipedia "2023 NBA In-Season Tournament" (secondary) | 63 | 62 | 1 |

Totals: 2,181 compared, 2,179 agree, 2 disagree. Only the EuroLeague check is against an original source.

- EuroLeague: joined on season and game code. 104 of the agreeing rows carry a different sponsor name for the same
  club (for example "Fenerbahce Istanbul" in the first pass, "Fenerbahce Ulker" in the API); that is a label
  difference, not a conflict. The one disagreement is a date: Nizhny Novgorod 82-86 CSKA Moscow, game E2014:216,
  first pass 2015-03-03, API 2015-03-27 (all three of its date fields). Not settled; no third source.
- NBL: 10 first-pass games of that season have no box on the page and 38 page boxes are not in the first pass
  (the page also lists pre-season games). Neither group was counted as a disagreement.
- NBA Cup: San Antonio v Sacramento, 2023-11-17, first pass 120-129, Wikipedia 120-127. Not settled. Four first-pass
  games have no box on the page.
- **Not cross-checked at all** (no reachable second source): NCAA Division I Men, WNBA, Israel Super League,
  Lithuania LKL, FIBA Women's World Cup 2026, EuroLeague Women and its qualifiers, WNBL, and NBA Cup 2024-2026. These
  rows of the first pass still rest on one workaround source each. They appear in `crosscheck.csv` with 0 compared.

## Checks done

1. No duplicate (scope, date, home, away, source_id), and no same-day repeat of a pair in either order.
2. All dates inside 2011-12-16 to 2026-12-15; only years listed as missing in GAPS.csv are written.
3. All scores are whole numbers and non-negative. Three ties (EuroCup two-leg games, see above). Lowest scores looked
   at by hand: the abandoned 14-9 game above; Chad 33-75 Angola and Senegal 62-38 Mali are as the page gives them.
4. Completeness: table above.
5. Spot checks from memory, all matching: EuroCup finals 2012 (Khimki 77-68 Valencia), 2013 (Lokomotiv Kuban 75-64
   Bilbao), 2014, 2015, 2016, 2017, 2018, 2019 and 2021 (Monaco 89-87 and 86-83 over UNICS); EuroLeague finals
   2012-2019 are the same rows the first pass verified; Asian Games 2018 final China 84-72 Iran and bronze game South
   Korea 89-81 Chinese Taipei; ABA 2015 final series Crvena zvezda 3-1 Cedevita; Cleveland 91-87 at Detroit,
   2011-12-16. I could not check NBA pre-season scores in general or the African qualifier scores from memory.

## Things to know before using the rows

- `euroleague_api` supersedes the first pass's `euroleaguer_results` for EuroLeague 2011-2019 (same games, official
  feed). If both are merged the same game will appear twice under two source ids; pick one.
- EuroLeague 2019-20 and EuroCup 2019-20 were stopped in March 2020 and the 2021-22 results of Russian clubs were
  annulled; the API marks those fixtures as not played and they are not written (374 unplayed fixtures skipped over
  all seasons, most of them the 2026-27 fixtures still to come).
- The first pass's 1,289 undated EuroCup results (2011-12 to 2015-16) are now covered with dates by the API rows.
- Step 2 of the brief (extend first-pass scopes to 15 December 2026: Israel October-December 2026, LKL January-June
  2026, WNBL 2020 finals) could not be done; no reachable source.
- Wikipedia is an edited secondary source. The NBA pre-season rows have the two-page agreement as their only check.
