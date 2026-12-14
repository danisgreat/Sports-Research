# Annual competition trends and awards, 2015–2021

The main trend tables use calendar-year fixtures dated from 2015 through 2021. Award records keep the published season or edition label. When a season spans two years and the publisher gives a season range, the ending year is the reporting year. That places the 2020–21 NBA awards under 2021. The Premier League season comparison includes the entire 2014–15 edition because it overlaps calendar 2015. ATP and WTA performance uses the archive’s tournament edition year. Many of those archives supply the tournament date without a separate date for each match.

The backfill produces 335 source-specific fixture trend rows, 258 tennis competition and surface breakdowns, and 707 player leaderboard entries. The awards file holds 769 winner records across 27 named competitions or programmes, including 300 corroborated by two publishers and 469 held from one publisher. Sources document 10 additional award categories or editions that were cancelled or went unawarded.

## What the comparisons show

| Competition or venue | Observation | Evidence |
| --- | --- | --- |
| NBA regular season | Mean points per team game rose from 102.7 in 2015–16 to 112.1 in 2020–21. Three-point attempts per team game rose from 24.1 to 34.6. The archive agrees with the independent published values at their displayed precision across six complete seasons. | [Basketball Reference league averages](https://www.basketball-reference.com/leagues/NBA_stats_per_game.html) · [Historical box archive](https://github.com/NocturneBear/NBA-Data-2010-2024) |
| MLB regular season | Scoring rose from 8.50 runs per game in 2015 to 9.66 in 2019, then fell to 9.06 in 2021. The crosswalk matches dates, teams and scores, with both publishers’ labels preserved for the 35 games whose home and away designations differ. The comparison deduplicates resumed games by MLB game ID and includes two 2018 tiebreakers under the MLB regular-season convention. | [Retrosheet game-info definitions](https://www.retrosheet.org/downloads/csvcontents.html) · [MLB league schedule](https://www.mlb.com/schedule) |
| Premier League | The league and OpenFootball publish matching goal and game totals for the seven seasons ending from 2015 through 2021. The 2015–16 season is also covered by Football Web Pages and StatsBomb. | [Premier League goal totals](https://www.premierleague.com/en/news/3490140) · [OpenFootball results](https://github.com/openfootball/football.json) · [Football Web Pages archives](https://www.footballwebpages.co.uk/archives) · [StatsBomb open data](https://github.com/hudl/open-data) |
| Coors Field | The mean recorded game-time temperature was 72.1°F in 2015, 76.1°F in 2016 and 74.8°F in 2021. Nearby station data supplies the daily minimum, maximum and precipitation on those same game dates. The two temperature series describe different sites and time windows. | [Retrosheet game conditions](https://www.retrosheet.org/eventfile.htm) · [NOAA Denver station](https://www.ncei.noaa.gov/cdo-web/datasets/GHCND/stations/GHCND%3AUSW00003017/detail) |
| IPL | Across the Cricsheet innings held, scoring was 8.65 runs per six legal balls in 2018 and 8.05 in 2021. Wickets per innings, legal balls, matches and boundary counts are available alongside these rates. The result depends on the played innings in the archive. | [Cricsheet data downloads](https://cricsheet.org/downloads/) |
| Grand Slam tennis | The four majors’ men’s and women’s singles champions are cross-checked against the archived final results. Both 2020 Wimbledon singles titles are recorded as cancelled. | [Australian Open honour roll](https://ausopen.com/history/honour-roll) · [Roland-Garros champions](https://www.rolandgarros.com/fr-fr/palmares) · [Wimbledon compendium](https://www.wimbledon.com/pdf/Wimbledon_Compendium_2021v3.pdf#page=367) · [US Open champions](https://en.wikipedia.org/wiki/List_of_US_Open_champions) |

## Annual tables

The private CSV files live under `~/sports_private_data/history_2015_2021/annual_2015_2021/`. The workbook-style index below includes coverage limits so readers can tell where a change is supported.

| Table | Contents |
| --- | --- |
| `COMPETITION_YEAR_TRENDS.csv` | Scoring, score margins, consecutive-year changes, and counts for venue, wind, temperature, roof, surface, field condition, sky and precipitation. Each row keeps its source and score convention. |
| `TEAM_OFFENSE_AND_DEFENSE_BY_YEAR.csv` and `TEAM_LEADERS_BY_YEAR.csv` | Team scoring, concession, margin, and observed-game totals. Rate leaders share ties and qualify after playing at least half of the most-observed team’s games, with a five-game minimum. The denominator uses observed games. |
| `PLAYER_STAT_LEADERS_BY_YEAR.csv` and `PLAYER_STAT_TOTALS_BY_YEAR.csv` | Observed NBA points and other box stats, MLB batting and pitching, NHL skater and goalie stats, plus cricket batting and bowling across the covered competitions. Calendar totals and voted awards answer different questions. |
| `AWARD_WINNERS_2015_2021.csv` | Named season or edition, award, recipient, source and corroboration status. The table includes co-winners where listed and explicit non-award records where documented. |
| `NBA_BOX_AVAILABILITY_BY_CALENDAR_YEAR.csv` | Listed box rows, positive-minute appearances, explicit injury or illness nonappearances, explicit coach decisions, other comments, and records with no comment. Players omitted from the box are outside this denominator. |
| `VENUE_YEAR_WEATHER_COMPARISON.csv` | Retrosheet game-time conditions and NOAA station observations at five MLB parks across seven years. Separate columns preserve the station’s location and daily measurement window. |
| `CRICKET_SCORING_AND_BOWLING_BY_YEAR.csv` | Runs, wickets, boundaries and legal-ball denominators by competition and format. Runs per six legal balls use that common denominator. A separate table records player leaders. |
| `NHL_REGULAR_SEASON_TEAM_TRENDS.csv` and `NBA_SHOOTING_AND_TURNOVERS.csv` | NHL regular-season goals, shots and MoneyPuck xG, plus NBA effective field-goal percentage, true shooting, three-point attempt share and turnovers. MoneyPuck goals exclude the deciding shootout tally. |
| `TENNIS_TOUR_SURFACE_AND_SERVICE_TRENDS_BY_EDITION_YEAR.csv` | ATP and WTA main-draw service performance by surface, publication year and observed service-box coverage. |
| `TENNIS_COMPETITION_TRENDS_BY_EDITION_YEAR.csv` | Singles draw size, court surface, walkovers, retirements or defaults, sets played and service-box availability by competition group, tour and published tier. The WTA Premier and International tiers are grouped alongside successor tiers with their original codes retained. |
| `MLB_SCORE_CROSSWALK_TWO_SOURCES.csv`, `NBA_REGULAR_SEASON_SCORING_AND_THREES_TWO_SOURCES.csv`, `PREMIER_LEAGUE_SCORING_BY_SEASON_TWO_SOURCES.csv` | Independent comparisons at the available game, season or published statistic grain. |

## Gaps and treatment

- The trend index covers 1,400 requested competition-group years. At least one relevant trend source is linked for 315 group-years. The other 1,085 have no linked trend rows. A linked result can cover as little as a final or a subset of matches. At least one field-condition observation appears in five group-years. [Trend coverage by top-20 group-year](annual_scope_coverage_2015_2021.csv)
- Awards are linked for 172 of the 1,400 group-years. The other 1,228 have no linked award records. There are 40 missing category-years within the award programmes identified so far. League groups can span multiple competitions, and award programme coverage remains open. [Award coverage by group-year](annual_award_scope_2015_2021.csv) · [Award category gaps](annual_award_category_gaps_2015_2021.csv)
- NBA injury reports and an independent ESPN game archive were identified, but the tested data download paths could not be acquired under the workspace source-access rules. Box flags therefore remain a narrower measure of observed nonappearance. Injury reporting, player selection, suspension, rest and substitution require their own evidence.
- Recorded venue conditions and station weather support descriptive comparisons. Match-level pitch moisture, grass state, soil, drainage, preparation and changes in surface are generally missing. Scoring rates and venue weather remain separate measurements.
- Year-to-year comparisons require the same provider and scoring convention for consecutive years. A change in league size, schedule, playoff mix, tournament coverage, roster or reporting practice can change the average.

## Preseason, midseason and postseason coverage

The phase tables use game dates for calendar-year summaries and retain the published season on fixture rows. NBA and NHL headline team trends and the annual player leaderboards use the regular-season filters described above. Some existing fixture feeds pool phases, including the broader NFL and Retrosheet trends. Compare phase-specific scores using `PHASE_TRENDS_BY_CALENDAR_YEAR.csv`.

| League | Phase results held for calendar 2015–2021 | Remaining phase gaps |
| --- | --- | --- |
| NBA | 578 playoff scores, seven All-Star Game results and seven Play-In scores. All-Star and Play-In scores have two published sources. The first NBA Cup was held in 2023–24, with Cup games counting toward the regular season except the final. | Historical preseason and exhibition census, All-Star weekend side events, and phase-specific player box coverage for All-Star and Play-In. [NBA All-Star history](https://www.nba.com/news/history-nba-all-star-game) · [All-Star results archive](https://www.landofbasketball.com/allstargames/year_by_year_results.htm) · [NBA Play-In history](https://www.nba.com/news/play-in-tournament-history) · [Sports Illustrated Play-In results](https://www.si.com/nba/full-history-results-of-nba-play-in-tournament) · [NBA Cup announcement](https://www.nba.com/news/2023-in-season-tournament-debut-official-release) |
| MLB | 3,170 spring-training and 97 exhibition scores from the official schedule. MLB and Retrosheet independently agree on the event counts and run totals for 269 postseason games and six All-Star Games. MLB cancelled the 2020 All-Star Game. | Independent spring-training and exhibition census and complete phase-specific player boxes. [MLB game-type codes](https://statsapi.mlb.com/api/v1/gameTypes) · [Retrosheet game information](https://www.retrosheet.org/downloads/csvcontents.html) · [2020 All-Star cancellation](https://www.mlb.com/press-release/mlb-cancels-2020-all-star-game-dodgers-to-host-in-2022) |
| NHL | 652 games carrying MoneyPuck’s playoff flag, including the provider’s 2020 restart classifications. | Separate reconciliation of playoff rounds, historical preseason and All-Star schedules, and a second-source count. [MoneyPuck data](https://moneypuck.com/data.htm) · [NHL’s 2020 return-to-play plan](https://www.nhl.com/news/nhl-announces-return-to-play-plan-317031134) |
| NFL | 79 postseason scores from nflverse with Wild Card, divisional, conference championship and Super Bowl labels. | Historical preseason and Pro Bowl schedule and a second-source postseason count. [nflverse schedule dictionary](https://nflreadr.nflverse.com/articles/dictionary_schedules.html) |

The [phase coverage register](annual_phase_coverage_2015_2021.csv) indexes all 1,400 competition-group years. The four leagues above account for 28 group-years checked against the selected sources. The other group-years still need a phase audit. A blank count means the run holds no score for that phase. Known cancellations and competitions that had yet to start have an edition note. `PHASE_FIXTURE_SCORES_2015_2021.csv` preserves source identities and results. MLB official schedule team fields contain MLB team IDs, and Retrosheet retains its own team codes. `MLB_PHASE_TOTALS_TWO_SOURCES.csv` compares counts and runs by calendar year and round.

Run the rebuilds from the repository after the historical captures are available.

```powershell
python -m ml.bulk.annual_trends_2015_2021
python -m ml.bulk.annual_awards_2015_2021
python -m ml.bulk.annual_phase_coverage_2015_2021
```
