# What else is worth downloading (checked 22 December 2026)

This lists only what is missing from the Google Drive. Gains are from our own test reports, and a minus sign means a smaller error, which is better. "Not measured" means nobody has tested it yet.

> **Update, 25 December 2026.** Most of this list is done. The rows below are kept as they were written. What is still open is in [DATA_GAPS_OPEN.csv](../model_development_2026-12-23/data/DATA_GAPS_OPEN.csv).
>
> | Row | Now |
> |---|---|
> | 1 Private folders | Found on this computer and put back in `sports_private_data` |
> | 2 Stale soccer leagues | 45,449 dated matches added; eleven served leagues still lack December because their sites refuse or forbid copying |
> | 3 Corners and half-time scores | Half-time scores added; corners have no permitted source |
> | 4 NBA injury report | Not done: needs a daily job |
> | 5 ITF tennis | Main draws filled as far as permitted sources go; qualifying of 2025 still missing |
> | 6 Rain and wind forecasts | Not used: the site asks automated tools to stay out |
> | 7a, 7b Basketball, ice hockey and rugby leagues without results | Mostly filled; the rest is in the gap list |
> | 7c Vijay Hazare Trophy | On file, but the model failed its test and refuses it |
> | 7 NFL injury file | Tested: no gain |
> | 8 and 9 Betfair files | **Not downloaded.** Betfair's terms forbid collecting its data |
> | 10 and 11 Prices | Not collected |
> | Taiwan baseball 2012-14 and 2020-22 | **Left empty by owner decision.** Do not collect them |

**Short answer:** you need to do one thing, which is to find the missing project folders (row 1). Claude can fetch everything else that matters, free, if you say yes. No paid product is needed for the score models.

## Worth getting, best first

| # | What | Where | Cost | Who | Helps | How much |
|---|---|---|---|---|---|---|
| 1 | **Project folders the code reads that are not on the Drive**: claude_20261218, audit_20261216, derived, afl, soccer, rugby, basketball, hockey_baseball, missing_comps, backfill_2021, pregame_capture, models | Your computer or an older session, under `sports_private_data` | Free | **You** | All sports | Without claude_20261218 the trained and reviewed modes and re-fitting cannot run |
| 2 | **New results for 117 soccer leagues that have gone stale.** In the soccer games table, 93 of them stop between August and November 2025 (Thailand, Serbia, Ukraine, Israel, Iran, Peru, Ghana, Vietnam and others), so team ratings are over a year old | `https://www.flashscore.com/football/COUNTRY/LEAGUE/results/`, and ESPN (row 3) for nine or so of the leagues | Free | Claude (Flashscore asks for 5 seconds between pages) | Soccer | Not measured for soccer. The same kind of refresh was the biggest gain in tennis (row 5) |
| 3 | **Corners and half-time scores outside Europe** (Argentina, Mexico, Brazil, Colombia, Chile, Saudi Arabia, national teams). The soccer report lists these as missing | `https://site.api.espn.com/apis/site/v2/sports/soccer/all/scoreboard?dates=20240511&limit=900`, one page a day | Free | Claude, about 3,700 pages for ten years | Soccer corner and first-half lines | Lets the model price these leagues properly. Little gain where we already have corners (−0.00004) |
| 4 | **NBA official injury report**, saved every game day | `https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-21_05_00PM.pdf` | Free | Claude, daily job | Basketball (NBA) | −0.157 points of margin error |
| 5 | **ITF tennis results**, every week | `https://www.flashscore.com/tennis/`, then the event's results page | Free | Claude, weekly job | Tennis | −0.0274 on games handicaps, −0.0068 on totals. The Drive is up to date to 15 Dec 2026; a weekly refresh keeps about 70% of the gain |
| 6 | **Rain and wind forecast from the day before the game.** Rugby league has none. Australian rules and baseball are held to the end of 2026 and need it again for the 2027 season | `https://previous-runs-api.open-meteo.com/v1/forecast` | Free for non-commercial use, by our understanding; check the terms | **Your decision**, then Claude. The site's robots file asks automated tools to stay out | Australian rules, rugby league, baseball | AFL −0.0047; baseball −0.0037. Rugby league totals −0.004 to −0.016, but that used rain measured during the game, so expect less |
| 7a | **Leagues with no past results on file.** The new models give no number there. Seen last week: 55 basketball competitions (473 games) and 29 ice hockey ones (415 games); see the list below | `https://www.flashscore.com/`, results page of each league, several seasons back | Free | Claude (Flashscore asks for 5 seconds between pages) | Basketball, ice hockey | Not measured. It only matters if you bet on these leagues |
| 7b | **Rugby union below the top level, and women's clubs**: English Championship, Italy Serie A Elite, Super Rygbi Cymru, Scottish Premiership, Spain, Portugal, French Nationale, women's club leagues | `https://www.flashscore.com/rugby-union/` | Free | Claude | Rugby union | Not measured. No number is given there today |
| 7c | **Vijay Hazare Trophy** (India, 50 overs), ball by ball or scorecards | `https://cricsheet.org/downloads/` if it is covered there; otherwise scorecards | Free | Claude | Cricket | On 56 innings last week the model was about 50 runs too low. No number is given there today |
| 7 | **NFL injury report file**, every week | `https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_2026.csv` | Free | Claude, weekly job | American football (NFL) | −0.0019 |

## Prices, for testing only

These never go into a model. They only show whether the model beats the market.

| # | What | Where | Cost | Who | Why it matters |
|---|---|---|---|---|---|
| 8 | **Big Bash and women's Big Bash first-innings lines** at 6, 10, 15 and 20 overs, with prices 1, 30 and 60 minutes before the start. 14 files, about 39 MB | `https://betfair-datascientists.github.io/data/dataListing/`, files `BBL10` to `BBL16` and `WBBL06` to `WBBL12`, "All Markets" | Free, no login | Claude, or you in a browser | **The cricket report calls this its main gap and says it needs a Betfair login. It does not.** The 20-over line had both prices in 41 of 46 matches in BBL15 and 39 of 43 in WBBL12. The 10-over line is too thin to use |
| 9 | **Australian NBL basketball** winner, handicap and total; **A-League** goals, including first-half goals | Same page, files `NBL_...` and `A-League_...` | Free, no login | Claude, or you in a browser | Neither is held. The basketball report could not find NBL prices, and the soccer report found no first-half goal prices |
| 10 | **Opening and closing lines, saved every night** (NBA, college, NHL, NFL, about 40 soccer leagues) | `https://sports.core.api.espn.com/v2/sports/basketball/leagues/nba/events/GAME/competitions/GAME/odds` | Free | Claude, nightly job | The last six days gave 745 games. Already saved in `lines_eval_only.csv` |
| 11 | **Tennis closing match odds for 2026** | `http://www.tennis-data.co.uk/alldata.php`, the 2026 men's and women's files | Free | **You, in a browser.** The site blocks us. Read its terms first; we could not | Low. Earlier years are held, and it has no games handicaps or totals |

## Leagues with no past results (games played 16 to 22 December)

**Basketball:** NBA G League (37), CHINA: CBA (28), JAPAN: B.League One (24), ITALY: Serie A2 (20), CHINA: WCBA Women (18), BRAZIL: NBB (18), ARGENTINA: Liga A (13), JAPAN: B.League Premier (12), POLAND: Basket Liga Women (12), FRANCE: Elite 2 (10), SPAIN: Primera FEB (9), FRANCE: LNB (9), URUGUAY: Liga Uruguaya (9), GERMANY: Pro A (8), SPAIN: Liga Femenina Women (8), RUSSIA: VTB United League (8), FINLAND: Korisliiga Women (8), RUSSIA: Super League (8), POLAND: Basket Liga (8), UNITED KINGDOM: SLB (8), TURKEY: TBL (8), TURKEY: Super Lig (8), EUROPE: Latvian-Estonian League (8), SWITZERLAND: SB League (7), ISRAEL: Liga Leumit (7), ROMANIA: Divizia A (7), MONTENEGRO: Prva A Liga (7), HUNGARY: NB I. A (7), BULGARIA: NBL (7), UKRAINE: FBU Superleague (6), PORTUGAL: LPB (6), CZECH REPUBLIC: NBL (6), CROATIA: Premijer liga (6), BOSNIA AND HERZEGOVINA: Prvenstvo BiH (6), ICELAND: Premier League (6), ITALY: Serie A1 Women (6), EUROPE: BNXT League (6), FRANCE: LFB Women (6), CZECH REPUBLIC: ZBL Women (6), SOUTH KOREA: WKBL Women (6), TURKEY: KBSL Women (5), CYPRUS: Division A (5), GERMANY: DBBL Women (5), GEORGIA: Superleague (5), TAIWAN: TPBL (5), NORTH MACEDONIA: Super League (5), NORWAY: BLNO (5), SWEDEN: Basketligan (5), SLOVENIA: Liga OTP banka (5), DENMARK: Basketligaen (4), CHILE: LNB - Clausura - Play Offs (4), SLOVAKIA: Extraliga (4), TAIWAN: P. League+ (3), SOUTH KOREA: KBL (2), LATVIA: Latvian Cup (1).

**Ice hockey:** USA: ECHL (43), CANADA: WHL (26), RUSSIA: MHL (25), CANADA: OHL (23), RUSSIA: VHL (23), CZECH REPUBLIC: Maxa liga (21), AUSTRIA: ICE Hockey League (20), CANADA: QMJHL (17), USA: USHL (16), SWEDEN: HockeyEttan Sodra (15), USA: SPHL (15), BELARUS: Extraleague (14), GERMANY: DEL2 (14), HUNGARY: Erste Liga (13), SLOVAKIA: Tipsport liga (12), EUROPE: Alps Hockey League (11), FRANCE: Ligue Magnus (11), UNITED KINGDOM: Elite League (10), SWEDEN: HockeyEttan Norra (10), FINLAND: Mestis (9), SWITZERLAND: Swiss League (9), USA: PWHL Women (9), POLAND: Polish Hockey League (9), SWEDEN: SDHL Women (8), FINLAND: Auroraliiga Women (8), SLOVAKIA: 1. Liga (7), NORWAY: EHL (7), ITALY: IHL (5), NCAA Division I Men (ice hockey) (5).

**Where to save on the Drive:** row 1 under `sports_private_data` with the same folder names. Everything else in that sport's `raw` folder under `model_boost_2026_12_17`. Rows 8 to 11 in the sport's `closing` folder, away from model inputs.

## In season only

- **Baseball:** Japan's announced starters, saved each day from late March (`https://npb.jp/announcement/starter/`). Starters cut the runs error by 0.0197 in Japan. 2016 to 2026 is held.
- **Rugby league and Australian rules:** the Tuesday and Thursday team lists, saved the day they come out. Old versions cannot be recovered. Gain is small (−0.0014 in AFL).
- **College football:** the SEC injury reports (`https://www.secsports.com/fbreports`). You would need to look in a browser, as we could not see the files. No gain has been measured.

## Not worth your time

- **NHL announced goalies:** −0.00007, no real effect, and the main site blocks us.
- **Soccer expected goals and older line-ups:** −0.0009 and −0.0005 at best, for days of downloading.
- **Soccer referees, cricket toss and venue, rugby union referees and line-ups:** tested, no gain.
- **aussportsbetting.com:** blocks us. The free Betfair files already cover AFL, NRL and NBL.
- **OddsPortal, BetExplorer, Sofascore, FBref:** closed to automated tools.
- **Paid feeds** (The Odds API, SportsDataIO): they sell prices, which the models may not use.
- **Measured 2026 rain for Australia:** the free station files have none after February. The Bureau of Meteorology has it in a browser, but the forecast in row 6 is the more useful number.

Every site checked, with its answer, is in `data_checks.csv`.

## To clean in the data already on the Drive

- **Soccer:** games filed with a blank club name (46 countries or groups, 362 club appearances in the ratings). Their ratings are no longer used, but the clubs' own results are missing from their history.
- **Soccer:** 1,624 of 895,167 games (0.18%) sit under the wrong side, mostly Lithuanian reserve sides under the senior club. 76 men's games (Red Star Belgrade, Apollon Limassol) sit in the women's group. Aurora of Guatemala is filed under Aurora of Bolivia.
- **Soccer:** many clubs are stored twice under two spellings, each with part of the history (for example Slaven Belupo and Honved). `info_missing` now says when a club has few or old results.
