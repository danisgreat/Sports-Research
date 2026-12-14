# Sports Research data inventory for calendar 2021 and season 2020–21

The [14 December review](../reconciled_2026_12_14/README.md) links the [joined 200-group inventory](../reconciled_2026_12_14/inventory_2021.csv) and [match decisions](../reconciled_2026_12_14/adjudications.csv). The original backfill register retains its acquisition-time statuses.

[Backfill results and remaining gaps](BACKFILL.md) records the subsequent downloads, confirmed corrections and current coverage. The [alternative-source report](ALTERNATIVE_SOURCES.md) records match-level recoveries, source tests and access requirements.

The [top-20 backfill](TOP20_BACKFILL.md) extends the original scope and links the 200-group register.

The [2015–2021 historical backfill](HISTORICAL_BACKFILL_2015_2021.md) records the extended coverage, coaching and officiating evidence, venue observations, edition replacements, and online verification of the 2021 tables and report links.

**No sport has verified coverage of every requested competition, every played fixture and every player and game statistic for both windows.** Some individual feeds have a result or box-score row for every locally held game. The depth of those rows varies.

I used the owner's [required competition and statistic list](../../bulk_history/REQUIRED_COVERAGE_v30.1.md), including competitions grouped together on a single line. I counted the [main local feeds](primary_competitions.csv), the supplemental `research/bulk_stats` exports and the private `sports_private_data` tables. These collections overlap and sometimes use different IDs. Counts in one feed cannot be added to counts from another without a fixture crosswalk.

## How to read the inventory

- **Calendar 2021** uses recorded fixture dates from 1 January through 31 December 2021. Cricket uses the start date. Round dates and tournament start dates do not establish exact fixture days. An undated result can still appear in a season count.
- **Season 2020–21** uses the source season label, including 2020 fixtures where retained. The companion tables also include 2020 and 2021 season labels separately because some leagues use single years, even for seasons crossing January. Check the sport notes for those conventions.
- **Game result** means scores or another recorded outcome. **Team rows** and **player rows** mean at least one associated row unless explicitly stated. A line-up, scoring entry or season total does not establish a complete per-game player box. Values and schedule counts can be incomplete even where table coverage is high.
- The audit measures holdings. It does not reconcile every competition against an official historical fixture list. Preseason, qualifying, playoffs, abandoned games, doubles and similar phases can have different source scopes.
- Supporting material includes fixtures and schedule grids, venues, lineups and rosters, officials, coaches, standings, game events, period scores, team and player season summaries, derived form features, source receipts and report links. The verified history, learning store, prediction records and portable model files serve other purposes. They are not complete league archives.

## Competition breakdown

### Soccer

| Requested competition | Calendar 2021 results held | Season 2020–21 and detail |
|---|---:|---|
| UEFA Champions League | 125 | 125 scored rows, 119 with linked events. Supplemental 11v11 has 96 records dated in 2021 under its 2021–22 label. |
| Premier League | 408 | 380 scored rows, 350 with half-time scores. Supplemental 11v11 has 183 dated 2021, all labelled 2021–22. |
| La Liga | 407 | 380. Scorelines, some half-time scores and season summaries. |
| Serie A | 431 | 380. Scorelines, some half-time scores and season summaries. |
| Bundesliga | 342 | 306. Events on 320 calendar-year games and 286 season games. |
| Ligue 1 | 400 | 380. StatsBomb adds detailed player and team events for 11 late-2021 games. |
| World Cup / Euro / Copa América | 609 WC qualifiers, 51 Euro, 28 Copa América in the private international results | Euro 2020 was played in 2021. The international feed includes results, venues and separate scorer or shootout records where available. Full player boxes were not established. [UEFA Euro schedule](https://www.uefa.com/MultimediaFiles/Download/competitions/General/02/56/07/72/2560772_DOWNLOAD.pdf) |
| EFL Championship | 573 | 552. Supplemental 11v11 has 281 dated 2021, labelled 2021–22. |
| Brasileirão Série A / Libertadores | 492 / 160 | Calendar-year competitions. The separate 2021 Brazil league file has 380 games with corners, shots and shots on target for both teams. The 492 and 160 include prior-season games played in 2021. Libertadores is primarily results. |
| Eredivisie / Primeira Liga / MLS / Europa League | 342 / 348 / 472 / 159 | Eredivisie 306, Primeira 306, Europa League 205 scored rows. MLS uses a calendar-year season. Player boxes are sparse or absent. |

The main feed has zero linked player-stat rows for the listed 2020–21 competitions. The supplemental lineup tables identify players and may include substitutions and cards. Most leagues lack full minutes, shooting, chance creation, goalkeeper and tracking statistics for the requested periods. Team rows often restate the score and selected basic fields.

### Basketball

| Requested competition | Calendar 2021 | Season 2020–21 and detail |
|---|---|---|
| NBA | 1,631 games with team rows, 10 with player boxes | 1,171 results and team boxes. Player boxes link to 10 games played from 1–3 April 2021. |
| EuroLeague | 335 dated results | 329 results, 328 dated. No linked team or player boxes in the main feed. |
| FIBA World Cup / Olympics | Tokyo 2020 took place in 2021. No Tokyo player-box archive found in the audited collections. | Other editions in the private tables do not fill this window. [FIBA Tokyo 2020 results](https://www.fiba.basketball/en/history/320-mens-olympic-basketball-tournament/9562/games) |
| Liga ACB | 29 dated results across season labels | 390 results, 32 dated, no main-feed boxes. Private modern box files start later. |
| WNBA | 209 games with team boxes, no 2021 player boxes in the audited main feed | Calendar-year season. The player table starts in 2024. |
| Australian NBL | 196 games with team and player boxes in the main feed | 171 games with both kinds of box. Advanced statistics and individual field completeness vary. |
| NCAA Division I men | 5,349 results with team rows | 4,274 with team rows, including standard shooting and assist fields. No linked player boxes. |
| B.League | No game archive found | No game or player-box archive found. |
| EuroCup / Turkish BSL / Greek Basket League | EuroCup and BSL have undated season grids. The private Greek feed has 63 dated late-2021 games and 1,613 player-stat rows. | EuroCup 168 and BSL 240 results, all undated in the main 2020–21 feed, with no boxes. Greek game files begin with 2021–22. |
| NBA G League / KBL | No game archive found | No game or player-box archive found. |

The same-year evidence includes basic team and player boxes where available. Advanced player figures, lineup stints, on/off, impact estimates and pregame availability do not have full coverage.

### Ice hockey

| Requested competition | Dated 2021 results | Season 2020–21 results and detail |
|---|---:|---|
| NHL | 1,445 | 952 results with team and shot rows. Skater rows cover 868 regular-season games and zero of 84 playoff games. Goalie rows link to 868 games in total. |
| IIHF Worlds / Winter Olympics | 64 World Championship results | World Championship held as a 2021 event. The results feed has no corresponding complete skater or goalie boxes. |
| KHL | 759 | 769 results, 690 dated. No linked player boxes. |
| SHL | 434 | 408, all with team, skater and goalie rows. |
| Swiss National League | 403 | 341 results, 304 dated. No linked player boxes. |
| Liiga | 555 | 456 with team rows, 455 with skater rows and 423 with goalie rows. |
| Czech Extraliga | 441 | 414 results, 364 dated. No linked player boxes. |
| DEL | 487 | 285 results, 265 dated. Private detailed skater and goalie files begin later. |
| AHL | No full fixture archive found | The league played an abbreviated season. Season summaries exist for later labels and cannot fill this gap. [AHL playoff and calendar announcement](https://theahl.com/news/ahl-2021-playoffs-calendar) |
| CHL / Danish Metal Ligaen | 99 / 208 | CHL cancelled 2020–21, with 2021 fixtures coming from 2021–22. Denmark has 242 season results, 206 dated, with no linked player boxes. [CHL season history](https://www.chl.hockey/en/chl-history/chl-history-season-2020-21) |

NHL data includes shot locations, xG, situation, on-ice context and goalie information. Liiga and SHL have useful box and lineup detail. Many other competitions chiefly hold scores or periods. Complete shot quality, strength-state player rates and confirmed starters are unavailable across the set.

### Baseball

| Requested competition | Data held for the requested period |
|---|---|
| MLB | The main feed has 2,466 calendar-2021 results. The supplemental MLB Stats API export has batting, pitching and fielding rows for 2,466 game IDs each, plus lineups, line scores, plays and officials. Retrosheet logs and play records are also present. The extra files include season stat tables. Pitch-level and Statcast exports described in the packaging notes are absent from the checked-out export. |
| NPB | 876 main-feed results, six linked team-detail games and no linked player boxes. FanGraphs batting/pitching is a season supplement. |
| KBO | 11 main-feed results, no linked team or player box. Season batting and pitching tables are separate. |
| World Baseball Classic | No 2021 edition. [MLB tournament history](https://www.mlb.com/world-baseball-classic/history) |
| MiLB / Triple-A | Supplemental 2021 International League and Pacific Coast League tables have 1,300 and 650 distinct game IDs respectively, with batting, pitching and fielding rows for 10 per league. Other levels are not covered as a full archive. |
| CPBL | Four main-feed games with team rows and no player boxes. Season totals exist separately. |
| LMB | Two games in the main feed. Supplemental 2021 archive has 668 game IDs, including cancelled or otherwise non-played entries, and detailed player rows for 10. |
| LIDOM | Supplemental archive has 20 IDs under season 2020 and 159 under 2021. Both season groups have batting, pitching and fielding rows for 10 games each. |
| Premier12 | No game rows in the requested window. The later private edition does not cover 2021. |
| ABL / NCAA Division I | ABL has 78 IDs under season 2020, including cancelled records, and player boxes for 68. NCAA has 40 detailed 2021 IDs in the supplemental export. The much larger private NCAA archive starts in 2022. |

MLB, NPB and KBO use single-year season labels. Check actual dates for winter leagues. The repository records unresolved source eligibility questions for the MLB Stats API, Statcast and Retrosheet mirror. These files are counted as present. [Repository source notes](../../bulk_history/COMBINED_INDEX_v30.1.md)

### Cricket

| Requested competition | Calendar 2021 and season 2020–21 |
|---|---|
| Men's T20 World Cup and T20Is | 289 T20Is dated in calendar 2021, including 40 labelled Men's T20 World Cup. 19 T20Is carry 2020/21 in the main table. |
| Men's ODI World Cup and ODIs | 65 ODIs in calendar 2021, including League 2 and Super League records. 14 ODIs carry 2020/21. The main archive documents specific missing games. |
| World Test Championship and Tests | 42 men's Tests in calendar 2021, including one explicitly labelled World Test Championship and three Ashes games. 16 men's Tests carry 2020/21. |
| IPL | 60 match records in 2021 with innings, over and batter rows. A recorded match count does not by itself certify all full-length games. |
| BBL | 67 calendar-2021 match records across seasons, including 40 labelled 2020/21 in the main feed. The older corrected innings table has 61 for 2020/21, including 21 played in late 2020. |
| WBBL / Women's T20I / ODI / WPL | 55 / 101 / 45 calendar-2021 matches in the first three categories. 12 women's T20Is and 14 women's ODIs are labelled 2020/21 in the main feed. The older corrected archive has innings for 54 WBBL matches labelled 2020/21, all played in 2020. WPL began in 2023. [WPL inaugural schedule](https://www.wplt20.com/news/article/bcci-announces-schedule-for-womens-premier-league-2023) |
| PSL | 34 calendar-2021 records, with 14 labelled 2020/21 and 20 labelled 2021. |
| SA20 | Debuted in 2023. [ICC inaugural SA20 coverage](https://www.icc-cricket.com/news/sa20-on-icctv-all-you-need-to-know) |
| T20 Blast / The Hundred | 120 Blast games and 32 in each of the men's and women's Hundred archives. |
| CPL / BPL / ILT20 / MLC / LPL | 33 CPL and 24 LPL for calendar 2021. No 2021 records for the other three in the audited fixture tables. |

The main archive retains innings, overs, batting, bowling, fielding, partnership, wickets, toss and listed XIs. The separate normalized Cricsheet export retains individual deliveries. Both start on 1 January 2021. The older corrected v24.15 innings archive contains 192 late-2020 match IDs under the 2020/21 label, across nine formats and leagues.

All 22 v30.1 Cricsheet JSON archives were present in the local cache and matched their recorded SHA-256 hashes. They contain **347 match records labelled 2020/21**, including **207 played in late 2020** and all 192 IDs above. All 347 have deliveries and listed players. Only the 140 matches starting in 2021 reached the normalized v30.1 tables. The raw cache adds, among others, the late-2020 BBL, WBBL, IPL and LPL records, six men's Tests and nine Sheffield Shield matches. The raw data is extractable from the retained cache. The archive still reflects the provider's missing scorecards and withheld Afghanistan matches, and does not supply complete handedness, bowling style, weather or pitch data. [Raw cricket coverage](cricket_raw_periods.csv) · [Older cricket provenance](../../bulk_history/DATA_PROVENANCE.md) · [Current cricket provenance](../../bulk_history/cricket/v30.1/PROVENANCE.md)

### Tennis

| Requested competition | 2021 data held |
|---|---|
| Australian Open | 127 men's and 127 women's singles draw records. |
| Roland-Garros | 127 men's and 127 women's singles draw records. |
| Wimbledon | 127 men's and 127 women's singles draw records. |
| US Open | 127 men's and 127 women's singles draw records. |
| ATP Finals / WTA Finals | 15 draw rows each. |
| ATP Masters 1000 | 707 draw rows including any qualifying captured by the main source. |
| WTA 1000 | 677 draw rows including qualifying captured by the main source. |
| ATP 500 / WTA 500 | 475 / 790 draw rows. |
| Davis Cup / Billie Jean King Cup / United Cup | No complete team-event fixture and player-stat archive found. The United Cup first ran for the 2023 season. [ATP announcement](https://www.atptour.com/en/news/united-cup-to-kick-off-2023-tennis-season) |
| ATP 250 / WTA 250 / ATP Challenger | 1,626 / 1,353 / 4,591 draw rows. WTA 125 adds 579. |

The four main singles files have 11,979 rows with a 2021 season label, including 11,514 completed matches. Their exact match-date column is empty for this pool. Tournament dates and round labels remain available. The Match Charting Project has 371 men's and 313 women's 2021 charted matches. A separate tour export lists 2,380 ATP and 2,239 WTA matches labelled 2021 and adds match statistics. The two archives overlap and have different IDs. Full qualifying, doubles, date and duration coverage, rankings histories and serve, return and rally detail have not been established. There is no unified 2020–21 tour season to compare.

### American football

| Requested competition | Calendar 2021 and season coverage |
|---|---|
| NFL | 240 date-filtered games in calendar 2021 with linked team, player and line-score rows. The 2021 season has 285 games in the supplemental NFL file. The main calendar count does not establish coverage of January and February games from the 2020 season. Player fields cover standard passing, rushing, receiving, kicking and selected defense. |
| NCAA FBS | 879 dated games, 316 with team box rows and 473 with line scores. The leaders table is separate from a full player box. |
| CFL | 68 dated games with scores. Supplemental Grey Cup player stats are a single-game exception to the regular box gap. |
| NCAA FCS | 669 dated games, 55 with team rows and 67 with line scores. No main-feed player boxes. |
| UFL | The current UFL's first season was in 2024. [League launch](https://www.theufl.com/news/united-football-league-ufl-set-to-launch-as-the-premier-spring-football-league) |
| ELF | 41 dated games with results, no linked team or player game stats. |
| GFL | Private detail begins in 2023. |
| X-League | Private game and play-by-play files cover 2026. |
| LFA | Private results begin in 2022. |
| IFAF World Championship | No archive for the requested window. Private extracts concern other editions. |

Historical 2020 NFL and 2020 college-season backfill is unverified. EPA, pressure, route-level usage, coverage assignments and pregame QB and injury evidence are not complete in the audited tables.

### Rugby union

| Requested competition | Dated 2021 results and available detail |
|---|---|
| Rugby World Cup | No senior men's final tournament in the audit window. |
| Six Nations | 15 scores, with team and player scoring rows in the main collection and supplemental box data. |
| The Rugby Championship | 12 scores, with scoring rows and supplemental team and player stats. |
| Champions Cup | 24 in the main feed, which starts with 2021–22. A supplemental source has 71 IDs tagged 2021 and player boxes for 60. Its year label alone does not establish calendar dates or the full 2020–21 season. |
| Super Rugby | 43 main-feed scores with player scoring rows. A supplemental 2021 group has 69 IDs under its own scope. |
| Top 14 | 91 scored rows using a round date in the main feed. Zero exact 2021 dates and no linked player rows among those matches. The main file starts with 2021–22. |
| URC | 49 dated results in the first part of 2021–22 in the main file, with scoring rows. The separate URC tables have team possession, territory, set-piece, discipline and carrying fields. Complete 2020–21 predecessor Pro14 coverage was not established. |
| Premiership | 66 scored games, 65 with player scoring rows. The primary archive starts at 2021–22. |
| Japan League One / predecessor | 73 scored 2021 rows under the repository label, 14 with player scoring rows. |
| NPC / Currie Cup / Challenge Cup | 55 / 46 / 12 scored in the main 2021 date window. Supplemental box archives add some team and player stats under their own season labels. |

Main team and player tables outside the detailed boxes primarily cover scoring. Supplemental RugbyPass material has additional match-level stats and disputed source terms recorded locally. Detailed set piece, breakdown and territory fields are not consistently present. [Repository source notes](../../bulk_history/COMBINED_INDEX_v30.1.md)

### Rugby league

| Requested competition | Calendar 2021 and available detail |
|---|---|
| NRL | 201 games. The supplemental NRL match-centre tables contain detailed player records for all 201 held IDs. |
| State of Origin | Three men's games with match-centre player stats. Women's Origin has one dated 2021 game. |
| Super League | 138 games with scoring and lineup-derived player rows. The private detailed Super League game feed starts in 2025. |
| World Cup / Pacific Championships | The event labelled Rugby League World Cup 2021 was moved to 2022. The main feed has 12 other calendar-2021 internationals. [International Rugby League annual report](https://www.internationalrugbyleague.com/uploads/docs/irl-annualreport_2021-final.pdf) |
| NRLW | The 2021-labelled season has 18 games and supplemental player boxes. All were played in 2022. [NRL season comparison](https://www.nrl.com/news/2022/12/22/nrlw-2021-v-nrlw-2022-the-numbers-behind-the-rise-in-quality/) |
| Challenge Cup | 27 scores and linked player scoring or lineup rows. |
| NSW Cup | 94 scores, 70 with linked player rows. |
| Queensland Cup | 128 scores with linked player rows. |
| RFL Championship | 146 scores with linked player rows. |
| Elite 1 / Super XIII | No complete fixture and player-stat archive found. |

Most non-NRL rows cover lineups, tries, goals and disciplinary entries where available. They do not establish full run metres, tackles, errors, play-the-ball speed and minutes. These competitions mainly use a calendar season rather than a shared 2020–21 label.

### Australian rules

| Requested competition | 2021 data held |
|---|---|
| AFL | 207 home-and-away and finals games with team and player boxes in the private feed. Quarter scores, disposals, tackles, marks, clearances, hitouts and other box fields are present. A separate wiki file has additional rows under a broader scope. |
| AFLW | 68 results. |
| VFL | 108 results. |
| SANFL | 97 results. |
| WAFL | 97 results. No corresponding 2021 private WAFL box archive. |
| VFLW | Six results. |
| SANFLW / WAFLW | Four results each. |
| Coates Talent League / predecessor | No full game and player archive found. |
| TSL / QAFL / NTFL | 67 TSL results. No complete 2021 QAFL or NTFL archive found. |
| AFL International Cup | No 2021 event. [AFL 2021 annual report](https://resources.afl.com.au/afl/document/2022/03/10/76a16be1-6439-4020-af33-1cac86639f7e/2021-AFL-Annual-Report.pdf#page=44) |

Below AFL level the 2021 holdings are mostly results, including finals-only slices. The AFL box does not cover every tracking statistic. Time-on-ground percentage exists for some AFL player rows. Centre-bounce attendance, expected scores and pre-match availability are not complete.

## Machine-readable files

- [Primary competition counts](primary_competitions.csv) shows the main-feed date, season, outcome and same-ID companion table coverage. For AFL it uses the private competition files. For tennis a player match means a charted match linked to a main draw ID. Zero linked rows can coexist with externally keyed rows in another collection.
- [Local history tables](bulk_history_tables.csv), [supplemental tables](bulk_stats_tables.csv) and [private tables](private_tables.csv) list schemas, row counts, sizes and date, season and event ID columns for 754 tables. The split is 338 local history, 293 supplemental and 123 private.
- [Local history by period](bulk_history_periods.csv), [supplemental tables by period](bulk_stats_periods.csv) and [private tables by period](private_periods.csv) group table rows by source competition and season. Exact season labels and date filters are separate. Tables without a direct date or season field remain visible in the schema inventory. Use their parent fixture IDs to assign them to either window.
- [Raw cricket archive counts](cricket_raw_periods.csv) gives match, delivery and listed-player coverage by archive and window. The periods overlap.
- The schema inventory covers normalized tabular bulk datasets and their supporting tables. Raw caches outside the targeted cricket check, backups, model files and detailed historical research ledgers outside the bulk collections are outside the inventory. The files contain no copied player records or private raw tables.
