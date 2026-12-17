# Basketball gap-fill, 17 December 2026

Only GitHub-hosted files were used. Every source is a third-party scrape of the data owner, so every source is
labelled `workaround`. Nothing was committed. Raw files and `matches.csv` / `undated.csv` are in
`~/sports_private_data/audit_20261217/gap_fill/basketball/` (not in Git).

Result: 55,518 dated rows, 57 of the 522 missing basketball scope-years filled across 11 scopes; 465 stay open
(`still_open.csv`). 1,889 further results have a season but no date and are held back in `undated.csv`.

## Sources

| source_id | What it is | Used for | Limits |
|---|---|---|---|
| `sdv_espn_nba` | sportsdataverse/hoopR-nba-data, ESPN NBA schedule, one row per game (CC BY 4.0) | NBA Cup 2023-2026 | The files hold regular season and playoffs only. There are no preseason rows, so NBA Preseason stays open. |
| `sdv_espn_mbb` | sportsdataverse/hoopR-mbb-data, ESPN men's college schedule (CC BY 4.0) | NCAA Division I Men 2011-2019 | Includes Division I teams' games against lower-division opponents. Exhibition rows (`EXH`) are left out. |
| `sdv_espn_wnba` | sportsdataverse/wehoop-wnba-data, ESPN WNBA schedule (CC BY 4.0) | WNBA 2012-2020 | All-Star games left out. One 2018 forfeit has no score and is not in the file. |
| `nblr_results` | JaseZiv/nblr_data release `match_results` (no licence stated) | NBL (Australia) 2011-2020 | Game 5 of the 2018 Grand Final (2018-03-31) and one 2012-13 game have no score in the source and are missing. |
| `euroleaguer_results` | JaseZiv/euroleagueR_data release `match_results` (no licence stated) | EuroLeague 2011-2019 | Date is the date part of the source's UTC timestamp. Unplayed fixtures (stored 0-0) are left out. |
| `plusminus_il` | noamt6/Basketball-Analytics, scrape of basket.co.il (no licence stated) | Israel Super League 2016-2026 | Starts October 2016. Team names are the source's own short labels ("M. Tel-Aviv"). 2024-25 final series shows two games (1-1) and no decider. |
| `krepsinis_lkl` | tomlebedev-cloud/krepsinis, scrape of lkl.lt (no licence stated) | Lithuania LKL 2026 | Current 2026-27 season only (17 Sep to 6 Dec 2026). The file also holds model predictions; they are not read. |
| `wwc2026_viewer` | ismayc/fiba-womens-world-cup-viewer, FIBA schedule plus ESPN scores (MIT) | FIBA Women's World Cup 2026 | All 36 games. All played in Berlin: neutral=1 except Germany's games, left blank. |
| `francaises_europe` | eliottcaillotTaille6/francaises-europe-2026, scrape of fiba.basketball (no licence stated) | EuroLeague Women 2026, EuroLeague Women Qualifiers 2026 | Partial by design: only games with a French player on a roster. Six such games are listed by the source as unreadable and are missing. |
| `vass_wnbl` | vass1138/wnbl (MIT) | WNBL 2020 | The 52 regular-season games of the 2020 hub season. The four finals games (to 20 Dec 2020) are missing. |
| `wnblr` | jacquietran/wnblr team box scores 2014-2020 (MIT) | cross-check and `undated.csv` only | No game date in the files. |
| `octonion` | octonion/basketball EuroLeague and EuroCup team-game rows to 2015-16 (MIT) | cross-check and `undated.csv` only | No game date in the files. |

## How complete each filled year looks

- NCAA Division I Men: 5,804 to 6,039 rows per full season (2012-13 to 2018-19), which matches a full ESPN Division I
  slate. Calendar 2011 holds 16-31 December only; calendar 2019 runs to 31 December.
- WNBA 2012-2020: 219-225 rows per season (204 regular-season games plus playoffs); 2020 has 147 (132 + 15). Complete.
- NBA Cup: 67 games per edition (60 group, 4 quarter-finals, 2 semi-finals, 1 final) for 2023, 2024, 2025 and 2026.
  Complete. Group, quarter-final and semi-final games also count as NBA regular-season games.
- NBL: 118-120 rows per season from 2012-13 to 2018-19 and 135 for 2019-20, the expected size, less the two games
  noted above. Calendar 2011 holds 16-31 December only (13 games); 2020 is January to March (52 games).
- EuroLeague: 250-260 rows per season from 2012-13 to 2018-19, the expected size. Calendar 2011 holds 12 games.
- Israel Super League: 182-218 rows per season, regular season plus playoffs. Calendar 2016 is October to December.
  Calendar 2026 is January to June only (season 2025-26); the 2026-27 season is not in the source.
- Lithuania LKL 2026: partial (60 games of the season in progress). January-June 2026 (season 2025-26) is not covered.
- FIBA Women's World Cup 2026: complete (36).
- EuroLeague Women 2026: partial (40 regular-season games). Qualifiers 2026: partial (6 games).
- WNBL 2020: regular season complete (52), finals missing.

## Checks done

1. No duplicate (scope, date, home, away, source_id); none in either home/away order on the same day.
2. All dates inside 2011-12-16 to 2026-12-15. Only years listed as missing are written.
3. All scores are whole numbers, none negative, no ties.
4. Two rows carry `endpoint=TECHNICAL_RESULT_SUSPECTED` because the score line looks awarded rather than played:
   Hampton 2-0 Morgan State (2018-02-24) and Hapoel Tel-Aviv 20-1 Hapoel Jerusalem (2026-06-07). They are kept as the
   source gives them.
5. Cross-checks between sources: 1,081 EuroLeague games (2011-12 to 2015-16) matched by season and game code against
   `octonion` with no score difference; 52 WNBL 2020 games matched by game id against `wnblr` with no difference.
   The other scopes have one source each and are not cross-checked.
6. `conflicts.csv` has one row: ESPN lists New Orleans v Houston Christian (2013-02-09) under two event ids with the
   same score; the first is kept.
7. Spot checks from memory, all matching except where noted:
   - NCAA: Kentucky 67-59 Kansas (2012-04-02), Louisville 82-76 Michigan (2013-04-08), Villanova 77-74 North Carolina
     (2016-04-04), UMBC 74-54 Virginia (2018-03-16), Villanova 79-62 Michigan (2018-04-02), Virginia 85-77 Texas Tech
     (2019-04-08), Southern 116-12 Champion Christian (2013-12-30).
   - WNBA: Fever 87-78 Lynx (2012-10-21), Sparks 77-76 Lynx (2016-10-20), Storm 98-82 Mystics (2018-09-12), Mystics
     89-78 Sun (2019-10-10), Storm 92-59 Aces (2020-10-06).
   - NBA Cup finals: Lakers 123-109 Pacers (2023-12-09), Bucks 97-81 Thunder (2024-12-17), Knicks 124-113 Spurs
     (2025-12-16).
   - NBL: Breakers 79-73 Wildcats (2012-04-24), Breakers 83-81 Taipans (2015-03-08), Wildcats 75-52 Breakers
     (2016-03-06), Wildcats 97-84 United (2019-03-17). MISMATCH: Melbourne United 100-82 Adelaide (2018-03-31) is not
     in the data (source has the fixture with an empty score).
   - EuroLeague finals 2012 to 2019 (Olympiacos 62-61 CSKA through CSKA 91-83 Efes): all eight match.
   - Israel finals: Hapoel Jerusalem 83-76 Maccabi Haifa (2017), Maccabi Tel Aviv 95-75 Holon (2018), Maccabi Tel Aviv
     89-75 Rishon (2019): match.
   - WNBL: the 2020 Grand Final (Southside 99-82 Townsville, 2020-12-20) is not in the data, as noted.
   - Not checkable from memory: LKL 2026-27, Women's World Cup 2026, EuroLeague Women 2026-27, the December 2026 NBA
     Cup rows and Israel 2025-26. These rest on the single source alone.

## Things to know before using the rows

- ESPN dates (`game_date`) are US Eastern calendar dates. NBL, Israel, LKL, WNBL and Women's World Cup dates are
  local dates. EuroLeague and EuroLeague Women dates come from a UTC time or the source's own date field.
- `endpoint` is `FINAL_INCL_OT` everywhere: all these sources give the final score including overtime.
- `neutral` is filled only where the source says so (ESPN flag, NBL flag, Berlin for the Women's World Cup).
- No betting columns were read or written. hoopR-nba-data has an `nba/betting_lines` folder and krepsinis has
  betting scripts; neither was downloaded.
- NBA Preseason: no scores found on GitHub. The hoopR schedule crosswalk
  (`nba/crosswalk/parquet/nba_schedule_crosswalk_<season>.parquet`) lists dated preseason pairings with NBA game ids,
  which would help a later fill from a source that has the scores.
- Japan B.LEAGUE Premier / ONE begin with 2026-27. rintaromasuda/bleaguer has dated B1/B2 results for 2016-17 to
  2021-22, but those are the predecessor divisions, so they were not mapped to these scopes.
- EuroCup: results for 2011-12 to 2015-16 exist without dates (`undated.csv`, 1,289 games). A source with game codes
  and dates would let these be dated without guessing.
- Searched and found nothing usable on GitHub for: ABA League, Algeria, Asian Games, Champions League qualification,
  China NBL, Czech women, El Salvador, FIBA qualifiers, Finland (both), Germany BBL, Greek Basket League, LBA Serie A,
  Liga ACB, Lithuania NKL, Mexico LNBP, PBA Governors' Cup, women's friendlies.
