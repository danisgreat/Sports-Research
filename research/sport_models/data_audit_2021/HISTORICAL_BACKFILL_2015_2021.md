# Historical sports data backfill, 2015–2021

The calendar window is 1 January 2015 through 31 December 2021, inclusive. Source season names remain separate from calendar years. The existing 2020–21 season register and its alternate-source crosswalks are part of the audit. This release is partial.

The [annual trends and awards section](ANNUAL_TRENDS_AND_AWARDS_2015_2021.md) adds scoring and defensive trends, weather comparisons, availability observations, yearly leaders, published award winners, and gaps by competition and year.

## Coverage and what it means

| Register | What it measures |
| --- | --- |
| [Top 20 by sport and calendar year](top20_scope_2015_2021.csv) | The 200 inherited rank groups across seven years. Each row records linked fixture-provider coverage, replacement evidence, and gaps. Some groups contain several competitions. |
| [Competition and provider coverage](context_coverage_2015_2021.csv) | Dates, venue, game-day observations, named officials, and head coaches or managers by feed and calendar year. An official count can represent one known official. A source row proves coverage of that field for that row. |
| [Edition and replacement exceptions](edition_exceptions_2015_2021.csv) | Verified pre-launch periods, postponements, and inactive editions, with the evidence for candidate replacements. Replacements are research choices based on active competition and source availability. |
| [Dated coaching and officiating news](staff_news_2015_2021.csv) | Selected contemporary and retrospective reports with event and publication dates. This is a partial news archive. |
| [Venue facts and policies](venue_facts_2015_2021.csv) | Published playing surfaces, capacities, dimensions, roof capabilities, and specific conditions where evidence is available. |
| [Tennis archive inventory](tennis_archive_2015_2021.csv) | Separate annual ATP, WTA, Challenger, and ATP qualifying files. The historical TennisMyLife calendar field identifies the tournament date. Individual match dates remain open where the source has no separate date. |

Private source receipts and tables are under `~/sports_private_data/history_2015_2021/`. The fixture table contains 65,305 provider-scoped records. Different feeds can describe the same game. The team-coverage table tracks head coach or manager, any official, and venue at fixture level for each team in the covered feeds. The observation timeline supplies each person's first and last dated match observation, counts, and source URLs. An observation date establishes that the person appears in the source for a fixture. The dated news ledger adds 48 sourced appointments, staff transactions, and officiating developments.

## Recovered sources and fields

- **MLB.** Retrosheet supplies 15,749 fixtures, two named in-game managers and four base or plate umpire assignments per fixture, additional outfield umpires where published, 1,570 coaching-stint records, and 42 ballpark IDs. The private tables include 462,185 batting, 135,534 pitching, and 428,974 fielding rows at game level. Player run sums match both team scores in all 15,749 games. Source temperature zero is a missing-value sentinel. An unknown wind speed is distinct from recorded calm wind. The data used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711. [CSV archive](https://www.retrosheet.org/downloads/csvdownloads.html) · [Field definitions](https://www.retrosheet.org/downloads/csvcontents.html) · [Conditions and missing-value conventions](https://www.retrosheet.org/eventfile.htm)
- **NFL.** The schedule compilation supplies the two head coaches for 1,855 games and a lead referee for 1,854. All seven Super Bowls played in the window have seven on-field officials and a replay official from gamebooks or team records. The schedule includes roof state, surface, and published game-day conditions. [Schedule source](https://github.com/nflverse/nfldata) · [Super Bowl LV gamebook](https://static.www.nfl.com/gamecenter/10012021-0207-0069-5207-a78dd8bf8075.pdf#page=1)
- **Soccer.** StatsBomb match metadata supplies named head coaches, venues and lead referees in its selected competitions. Its open coverage varies by year, league and team. The 51 Euro 2020 lead referees reconcile to tournament fixtures by date and teams. The nine roles for the final are source-linked. FA Cup results supply the 2015–2020 pre-launch Conference League replacement. The early archive adds 1,864 qualifying matches. In the 2015–2018 main-draw comparison, 505 results agree by exact date, team names and scores. Another 26 still need a crosswalk. [StatsBomb Open Data](https://github.com/hudl/open-data) · [UEFA lead referee assignments](https://www.uefa.com/uefaeuro/history/news/026a-127ef5f13962-515e3a43402c-1000--who-is-the-referee-which-officials-are-in-charge-of-the-eu/) · [UEFA final crew](https://www.uefa.com/news-media/news/026b-12b506e86164-126d10674ad9-1000/) · [RSSSF 2015 FA Cup](https://www.rsssf.org/tablese/eng2015.html#facup) · [OpenFootball England](https://github.com/openfootball/england) · [Football Web Pages archives](https://www.footballwebpages.co.uk/archives)
- **NBA.** The historical archive adds 228,184 published player box rows and 17,826 team box rows for 8,913 games. Player point sums agree with published team points for all 17,826 team rows. Derived effective field-goal percentage and true shooting using the 0.44 free-throw coefficient carry source game and team IDs. [NBA historical archive](https://github.com/NocturneBear/NBA-Data-2010-2024)
- **NHL.** The MoneyPuck archive holds 8,771 games, 1,459,845 skater situation rows, 87,170 goalie situation rows and 746,334 shot events in the calendar window. Private tables retain the original situation codes, vendor xG and shot event fields. Shot records use the team archive's game-date key. The published shot archive excludes blocked attempts. [MoneyPuck archive, dictionary and attribution](https://moneypuck.com/data.htm)
- **Cricket.** The historical Cricsheet backfill reconciles 3,758,607 recorded deliveries to 7,340 matches. The stored match, innings, player, over, partnership, wicket, and delivery tables retain the source match and person keys. The provider's missing-match list informs the coverage table. [Cricsheet archive](https://cricsheet.org/downloads/) · [Known missing matches](https://cricsheet.org/missing/)
- **Tennis.** The Tokyo organising committee results book supplies dates, venues and court numbers for all 208 draw entries, 206 named chair-umpire observations and 205 detailed statistics sheets. Two draw entries were walkovers. The Murray/Salisbury–Krawietz/Pütz match has a scorecard and a chair umpire. Its aggregate statistics sheet remains absent. The independent Olympedia comparison identifies 112 previously missing dates, 18 date conflicts, 3 set-count disagreements, and 4 retirements requiring an endpoint rule check. The official and independent values are visible together. [Official results book catalogue](https://digital.la84.org/digital/collection/p17103coll8/id/96712) · [Olympedia](https://www.olympedia.org/editions/61/sports/TEN)
- **Arizona Fall League.** The MLB schedule adds 556 completed games for the active editions in 2015–2019 and 2021. In relevant years it fills a replacement slot for the World Baseball Classic finals. The Fall League did not hold a 2020 edition. [Arizona Fall League history](https://www.mlb.com/arizona-fall-league/history/champions) · [2020 cancellation](https://www.milb.com/news/2020-arizona-fall-league-season-canceled)
- **American Association.** The 2020 replacement supplies 183 completed games. All games have agreeing date, teams and scores in two team schedule entries. Three games have conflicting box-score links. The crosswalk retains both links for review. [Season and team schedules](https://aabaseballfan.com/2020-2/)
- **AFL and NRL.** AFL Tables adds 1,196 AFL results with quarter-end scores for 2015–2020, plus 264 player boxes and coaching and umpiring assignments from the six grand finals. Rugby League Project adds 1,174 NRL results across the same years with published venue and referee identities. Source referee abbreviations and IDs remain available. [AFL Tables](https://afltables.com/afl/seas/2015.html) · [Rugby League Project](https://www.rugbyleagueproject.org/seasons/nrl-2015/results.html)

## Online checks on the 2021 records

The receipt audit confirmed the URL, held bytes and body hash for 2,381 original source captures. Another 82 receipts documented failed acquisitions with no body. Replay reproduced 41 normalized tables and all 13 derived tables. The held NHL skater-gap tracking file was outside that normalized replay.

161 source URL readbacks include 121 exact body matches, 29 changed bodies, nine unavailable responses, and two newly recovered sources. Rebuilding the available affected lanes against refreshed responses reproduced 32 normalized tables. Some changed pages fall outside those rebuildable lanes. Online readback and deterministic replay establish the scope of the verification. Independent source agreement is recorded where a second series can be joined.

All 494 original report entries were checked online. The audit verified 414 fixture-specific articles and 23 exact game sections within the [NHL's playoff roundup](https://www.nhl.com/news/lightning-game-by-game-recap-of-stanley-cup-repeat-325596546). The other 57 entries carry weaker content evidence, an access restriction, or a match verification gap. Nine Carlton narratives were recovered from Blueseum and checked online against a held fixture crosswalk. Three add an outlet link for fixtures that previously had no report in this ledger. Narrative coverage is indexed by publisher link, with article identity and verification metadata.

The row-level ledgers are under `~/sports_private_data/backfill_2021/verification_2021/`. The principal files are `REPORT_RECHECK.csv`, `CARLTON_SUPPLEMENT_REPORTS.csv`, `ONLINE_SOURCE_RECHECK.csv`, `HELD_SOURCE_RECEIPTS.csv`, `NORMALIZED_REPLAY.csv`, `NORMALIZED_LIVE_REPLAY.csv`, and `DERIVED_REPLAY.csv`. The Tokyo official tables are in its `la84/` subdirectory.

## Open gaps

| Historical context field | Provider records with the field | Provider records without it |
| --- | ---: | ---: |
| Exact fixture date | 65,094 | 211 |
| Venue name | 43,557 | 21,748 |
| At least one named official | 32,566 | 32,739 |
| Both sides' head coaches or managers | 20,311 | 44,994 |
| Temperature, wind, or weather text | 17,087 | 48,218 |

The top-20 register has 226 group-years with linked fixture context, plus candidate replacements in years with verified edition exceptions. The other 1,174 group-years lack a direct link to this context table. The register retains the previous 2021 inventory status and the independent replacement evidence.

- The historical context register links a qualified source subset. Fixture censuses, roster denominators, coverage of replacement competitions and complete player boxes are open for many groups. The original 2021 scoreboard and player field gaps remain tracked in the [2021 register](top20_register.csv).
- Lead coaches and referees are held much more often than assistant coaches, substitutions and interim duties, replay crews, line officials, or league-wide appointment and disciplinary stories. NBA box rows and NHL metrics do not independently establish these personnel fields.
- Many fixture sources omit venue names. Venue names also need further crosswalks between providers. Season-specific capacity, changes in turf or dimensions, indoor configuration, and match-day weather remain sparse. Roof capability and recorded roof state are distinct fields. Later descriptions of a venue do not establish the conditions of an earlier match.
- Thousands of 2021 fixtures still lack checked post-match narratives. The historical range adds a substantially larger match-report backlog. Some organizers publish only results. Some archives refuse automated access, require credentials, or have no discoverable historical edition. The source logs retain these statuses.
- Match-day conditions, dated news, and post-match statistics have different availability times. A predictive backtest needs a forecast cutoff and a time-qualified join before using any of these fields.

## Rebuild commands

Run these from the repository. The offline options read and validate the held receipts. The historical context builder can regenerate MLB box tables with `--include-box-scores`.

```powershell
python -m ml.bulk.tokyo_tennis_book --offline
python -m ml.bulk.historical_boxes_2015_2021 cricket --offline
python -m ml.bulk.historical_boxes_2015_2021 nba --offline
python -m ml.bulk.historical_boxes_2015_2021 nhl --offline
python -m ml.bulk.history_context_2015_2021 --offline
python -m ml.bulk.verify_online_2021 report-summary
python -m ml.bulk.verify_online_2021 source-summary
```
