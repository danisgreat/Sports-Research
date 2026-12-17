# other_r7: seventh-pass gap fill (round 7 rules), 17 Dec 2026

**Assigned rows:**
- Basketball/Algeria Super Division 2011 (16-31 Dec 2011) and 2020
- Basketball/El Salvador LMB 2019
- Basketball/Women's international friendly 2011 (16-31 Dec 2011)
- Extra: Baseball/CPBL 2012-2014 regular season. Before this pass it held only the Taiwan Series, filled by other_r5.

**Read first:** basketball_r5, basketball_r6, other_r5 and other_r6 (NOTES.md and still_open.csv). Their private caches were read only, as cross-check inputs. Nothing in their folders was changed.

Nothing was committed. Nothing from the owner's memory notes was used.

**Result:** 976 rows in `~/sports_private_data/audit_20261217/gap_fill/other_r7/matches.csv`.

| scope | year | rows | source | assessment |
|---|---|---|---|---|
| Baseball/CPBL | 2012 | 240 | zxc22 | regular season complete (240 of 240). With other_r5's 5 Taiwan Series games the year is complete |
| Baseball/CPBL | 2013 | 240 | zxc22 | complete (240 of 240, plus 4 TS from other_r5) |
| Baseball/CPBL | 2014 | 240 | zxc22 | complete (240 of 240, plus 5 TS from other_r5) |
| Basketball/El Salvador LMB | 2019 | 215 | genius_esbf | complete: Apertura 90 regular + 27 play-off, Clausura 72 regular + 26 play-off |
| Basketball/Algeria Super Division | 2011 | 6 | afriquebasket | partial: round 11 on Fri 30 Dec 2011 (about 6 of 12-13 games in the window) |
| Basketball/Algeria Super Division | 2020 | 35 | radioalgerie_old | partial: 35 of about 70-75 games, 31 Jan-14 Mar 2020 |

- **Still open:** Basketball/Women's international friendly 2011, NO_SOURCE.
- **Partial:** Algeria 2011 and 2020 are filled only in part. Both are listed in `still_open.csv` as FILLED_PARTIAL, with the reasons.

## The Internet Archive route (round 7 instruction)

**web.archive.org could not be used.**
- The container's egress resets the connection.
- The WebFetch tool answers "unable to fetch from web.archive.org" for both the CDX API and `.../web/<ts>id_/...` snapshots.
- `wayback.archive.org` only redirects to web.archive.org.

**Other archives:**
- archive.org's availability API answers through WebFetch, but it returned no snapshot for the old CPBL schedule path. From the container it answered 429.
- arquivo.pt has only 2019+ copies of cpbl.com.tw (earlier pass).
- webarchive.loc.gov serves a Cloudflare challenge. It was not worked around.

So **no row comes from an archive**. Everything below was found by searching the open web, as the owner's fallback instruction says.

## Sources

| source_id | type | what |
|---|---|---|
| `zxc22` | secondary | zxc22.idv.tw, a long-running CPBL fan statistics site. Its per-season archives (`cpbl23`, `cpbl24`, `cpbl25`) list every regular-season game: game number, date, venue, visitor, home, score (visitor:home), duration, attendance and notes. One POST to `allgame.asp` with `PgSz=300` returns all 240 games on one page. The site has no robots.txt. Its pages carry a request that anyone quoting its data cites the URL and informs the webmaster. **The URL is cited in every `source_ref`. The webmaster has not been contacted; that is the owner's decision.** Data stays private. |
| `genius_esbf` | original | Official FESABAL results on Genius Sports hosted pages, competitions "LMB APERTURA 2019" (24306) and "LIGA MAYOR DE BALONCESTO CLAUSURA 2019" (25789). These are the all-round schedule pages (`roundNumber=-1`) for the regular phase and the play-off phase. The HTML is server-rendered, its robots.txt is empty, and no key, token or cookie was used. |
| `radioalgerie_old` | secondary | The old Radio Algérienne news portal, radioalgerie.dz/news/fr, a Drupal site with dated article URLs. Its basketball category listing leads to the 2019-20 Super Division round reports, which have a results table with the home side first. Earlier passes used news.radioalgerie.dz, which starts in Dec 2021; this older portal still serves 2015-2021. |
| `afriquebasket` | secondary | afrique-basket.blogspot.com, a French-language African basketball digest that relays Algerian press dispatches. Its public Blogger JSON feed for 10 Dec 2011 to 20 Jan 2012 holds the round programmes and results lists. |

**Probes that gave no rows:**
- stats.cpbl.com.tw, the new official CPBL stats site. Its schedule API (`/api/proxy/v1/games/schedule`, robots `Disallow: /api/`, `robots_overridden_by_owner_2026-12-17`) returns 0 games for 2013, 2014, 2016 and 2019. It only holds recent seasons.
- www.cpbl.com.tw still answers 404 to every path except "/", also through WebFetch.
- Sofascore and AiScore answer 403. Not worked around.
- jeune-independant.net's WordPress API needs a login. Not used.
- algeriematch.dz and planetesport.dz start in late 2019 and 2022 respectively, with no 2020 league reports.

## How rows were admitted

**CPBL.**
- Every game in the season list becomes a row.
- Home is the 主隊 column. The score column is visitor:home. This order is confirmed by the 2014 play-by-play logs, the Taiwan Series pages and the Taipei Times reports (cross-checks below).
- Endpoint `FINAL_INCL_EXTRA`. The `source_ref` notes keep extra-inning games ("延長至12局") and rain-shortened games ("因雨裁定...提前結束"). **16 games are ties** (2012: 5, 2013: 3, 2014: 8), which matches the official W-L-T.
- **22 date/home/away keys occur twice.** These are real doubleheaders, with distinct official game numbers and different scores (one note says "單日雙重賽"). Both rows are kept. merge.py's duplicate key includes the score, so neither is dropped.

**El Salvador.**
- Every game marked "Final" becomes a row: date and tip-off are local, and home and away are as the federation lists them.
- `neutral=1` is set when the venue is the Gimnasio Nacional "Adolfo Pineda" and the home side is not San Salvador BC, whose home it is. This covers play-off and finals games moved to the national gym.
- Endpoint `FINAL_INCL_OT`.

**Algeria.** These are press rows with the same rules as basketball_r6. The 41 rows are hand-annotated in `dz_annotations.csv`.
- **Date:** the game day must be stated relative to publication: "disputée ce vendredi", "disputée mardi", "jouée samedi", "ce vendredi". The phrase is quoted in `source_ref`.
- **Home side:** the first-named team in the results list. The narrative text confirms it in many cases ("hôte de", "battue chez elle").
- **Verification:** `normalize.py` checks that the score pair is in the cached article and that the game day is 0-4 days before publication. 0 rows were rejected.
- **CSC Gué de Constantine v NB Staouéli (11 Feb 2020):** the text says CSC "s'est incliné à domicile face au NB Staouéli (63-53)". So CSC (home) 53, NBS 63.

**Not admitted** (`undated.csv` and `excluded.csv` are in the private folder; `conflicts.csv` is in the repository folder):
- 26 results from 2020 rounds 9, 10 and 13 with no stated game day, plus the 2011 game CRBDB 72-78 TBB Blida. These are in `undated.csv`.
- A forfeit (USMB-ASSOB 20-0) and an abandoned game (ABS-WOB 13-62). These are in `excluded.csv`.
- 2 text/table score conflicts and 1 date conflict. These are in `conflicts.csv`.

## Years each competition existed (window 2011-12-16..2026-12-15)

All four of my competitions were played in the assigned years, so nothing is closed as COMPETITION_NOT_HELD:

- **Algeria Super Division.** The 2011-12 season ran 27 Oct 2011-29 May 2012 (en.wikipedia), with rounds 10 and 11 on 16-17 and 30 Dec 2011. The 2019-20 season was played until 14 Mar 2020 and then stopped (COVID).
- **El Salvador LMB.** 2019 had an Apertura (4 May-28 Jul) and a Clausura (24 Sep-8 Dec).
- **CPBL.** Played every year.
- **Women's international friendlies.** These happen every year. No game was found for 16-31 Dec 2011, but absence cannot be proven, so the row stays NO_SOURCE.

## Cross-checks (`crosscheck.csv`; CPBL per-game detail in `crosscheck_cpbl_rows.csv`)

**CPBL, all agree; conflicts.csv has no CPBL row:**
- **Season W-L-T** rebuilt from the 720 rows against ldkrsi/cpbl-opendata standings: **12/12** team-seasons agree, including ties.
- **2014 final scores by official game number** against the wokeketm1/CPBL play-by-play logs, an independent collection: **133/133 agree**. 107 logs had no parseable final line.
- **Taiwan Series** pages on zxc22 against other_r5's zh.wikipedia rows: **14/14** agree on date, sides and score order.
- **Taipei Times** reports, with the date taken as the day before publication ("last night"): **7/7** agree on date, teams, score and venue.
- **Season first and last dates** match the zh.wikipedia season pages for all three years.

**El Salvador 2019** (single official source), consistency checks:
- 4/4 against press scores: lapagina 26 Nov and 8 Dec, and La Prensa (Nicaragua) 29 Jul.
- 2/2 finals series winners match the en.wikipedia titles list and FESABAL's 8 Dec post: Santa Tecla 3-1 Metapán; San Salvador 3-1 Quezaltepeque.

**Algeria:**
- **2011:** 6/6 agree with the en.wikipedia 2011-12 matrix on home side and score. The matrix is undated.
- **2020:** single source. Its own narrative and table agree on 33 games and disagree on 2, which were not admitted. No second source was reachable.

**Single-source scope-years:**
- Algeria 2011 and 2020: press.
- El Salvador 2019: the official federation.
- CPBL 2012-2014: the date and venue come from zxc22 alone. The scores are independently confirmed in aggregate (W-L-T) and for 133 games of 2014; 7 dates are confirmed by the press.

## Checks (`checks.py`)

1. **Duplicates.** None, apart from the 22 CPBL doubleheaders explained above.
2. **Window.** All dates fall inside the window.
3. **Scores.** All are numeric and not negative. No game has the same team on both sides. The only team appearing twice on one day is in those doubleheaders.
4. **Completeness.** See the table at the top.
5. **Spot checks from my own knowledge.** I found no mismatch:
   - 2012: Uni-President had the best record, 71-48-1.
   - 2013: EDA Rhinos won the first half. The regular season was extended to 15 Oct.
   - 2014: Lamigo had the best record (66-51-3) and won the Taiwan Series.
   - The 2013 opener, Lamigo 10-8 Uni-President at Taoyuan, has MVP 林智勝 (Lamigo).
   - San Salvador BC were the 2019 Clausura champions, and Santa Tecla the 2019 Apertura champions.

## Leads for later passes

- **FESABAL's Genius Sports hosted site also lists:** LMB APERTURA 2020 (27407), APERTURA 2021 (29499), CLAUSURA 2021 (30865), and women's LMBF / LFB 2019-2021 competitions. They may fill other El Salvador scope-years. They were not fetched: these are not my rows.
- **The old radioalgerie.dz portal** (basketball category, about 20 pages back to 2017) may hold dated Algerian league reports for 2015-2021.
- **zxc22.idv.tw** has per-season archives for every CPBL season back to 1990 (`cpbl1` ... `cpbl37`). They could cross-check other CPBL years.
