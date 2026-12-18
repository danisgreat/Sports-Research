# Gap fill, American football and baseball, second pass (agent key `gridiron_baseball_r2`), 17 Dec 2026

Result: 34,340 dated rows in the private `matches.csv`, covering 70 gap scope-years. 13 of the 36 scope-years the first
pass left open now have rows; 23 stay open (`still_open.csv`), none of which can be filled from a permitted source.
Nothing was committed. The first-pass folders were read only, never changed.

Re-run: `python3 -I capture.py statsapi`, `... npb`, `... wiki`, `... sources`, then `python3 -I normalize.py`
(needs pandas, lxml, beautifulsoup4). Every response is cached in the private `raw/`; a re-run fetches nothing.
Only calendar years listed as gaps in GAPS.csv are written.

## Access checks (robots.txt fetched first for every host)

| Host | robots.txt | What happened |
|---|---|---|
| `statsapi.mlb.com` | 404, nothing disallowed | Used. 79 cached requests, all 200, after 10 small exploratory calls (sport list, league ids, sample schedules) that were not kept. |
| `npb.jp` | 404, nothing disallowed | Used. 162 cached requests (106 pages, 56 404s for month pages that do not exist), after 4 layout probes that were not kept. |
| `en.wikipedia.org` | 200; disallows `/w/` and `/api/` for generic agents | Only `/wiki/<title>` article pages, one every 3 seconds. 178 requests (160 pages, 18 cached 404s). No 429 was received. |
| `site.api.espn.com` | **403 "Access Denied"** | Not used, in line with the other second-pass agents. One scoreboard probe was made before this was decided (it answered 200); its body was discarded and is not in `raw/` or in any row. The ESPN leads (NFL preseason, college scoreboards, CFL) are therefore undone. |
| `www.koreabaseball.com` | 200, `User-agent: *` / `Disallow: /` | Not used. No request other than robots.txt. |
| `www.cpbl.com.tw` | 404, nothing disallowed | Home page loads, but `/schedule`, `/box`, `/box/index?...` and `/standings/history` each answered 404 "NOT FOUND" to the plain client (6 requests in all). Its data calls need a token taken from a page script; that was not used. Site dropped. |

## Sources

| source_id | type | scopes | what it is | licence |
|---|---|---|---|---|
| `statsapi_mlb` | original | Triple-A PCL 2012-2019, 2021-2026; Mexico LMB 2012-2019, 2022-2026 | MLB Stats API schedule endpoint, one file per league-season: league 112 under sport 11 (PCL; named "Triple-A West" in 2021), league 125 under sport 11 to 2019 and sport 23 from 2021 (Mexican League). League of each club from the same season's team list. | TERMS_OF_SITE |
| `npb_official` | original | NPB 2012-2020 | npb.jp official calendar pages (`/bis/<year>/calendar/index_<mm>.html`), one line per game with the final score and section labels for the post-season | TERMS_OF_SITE |
| `wikipedia_en` | secondary | CFL 2012-2019; NFL Preseason 2013 and Hall of Fame games; MEAC/SWAC Challenge 13 years; NCAA FCS 2011 (2 games); CPBL 2020 (7 games) | English Wikipedia article HTML | CC BY-SA 4.0 |

No betting, odds or fantasy columns exist in any of these files.

## Rules applied

- **Stats API**: a game is kept when its state is "Final" or "Completed Early" and both scores are present; game types R
  (regular) and F/D/L/W (post-season). Exhibition, all-star and the Triple-A national championship game are left out (75),
  as are 1,175 postponed/cancelled/suspended/forfeit listings. A gamePk listed on two dates is written once (132 repeats).
  Date is `officialDate`. PCL: both clubs in league 112 = `REG`/`PLAYOFF`; one club in league 112 and a regular-season game
  = `REG_INTERLEAGUE` (48 a year in 2025 and 2026, same convention as the first pass). The 642 rows of 2021 carry
  `leagues=Triple-A West/Triple-A West` in `source_ref`. Second games of a doubleheader carry `_DH2` in `stage`.
- **NPB**: the first-listed club is the home club (checked on the 2012 opener, Giants 0-4 Swallows at Tokyo Dome). No label
  = regular season; labels "CS ファーストS", "CS ファイナルS", "クライマックスS" and "日本シリーズ" become `PLAYOFF_CS1`,
  `PLAYOFF_CSF`, `PLAYOFF_CS`, `PLAYOFF_JS`. All-star and Asia Series entries are left out (34). 299 calendar entries have
  no score (rained out) and are not rows. English club names are the same spellings the first pass used.
- **Wikipedia, two-article rule**: a CFL or 2013 NFL preseason game is admitted only when the season articles of *both*
  clubs give the same date and the same score for each side, and (CFL) the same home side. The year comes from the article
  title; CFL and preseason games all fall in that calendar year. Where an article prints a weekday, it must match the
  calendar; one row failed and was not admitted (2018 Grey Cup, both articles say "Sun, Nov 27", which is a Tuesday).
  Ten single-article reports (six games) failed the two-article rule and are in `conflicts.csv` (`WIKI_PAGES_DISAGREE_OR_SINGLE`), not in `matches.csv`.
- **CFL stages**: pre-season weeks (A, B, C) are left out. Grey Cup rows are `stage=FINAL`, `neutral=1`, with the two clubs
  in alphabetical order because the articles do not name a home side; `source_ref` says so.
- **NFL Hall of Fame Game**: date, score and the designated home and visiting sides come from the results table of the
  "Pro Football Hall of Fame Game" article; `neutral=1`, `stage=PRE_HOF`.
- **MEAC/SWAC Challenge**: the game article's table gives year, both sides and score but no date. The date is taken from
  the season article of one or both clubs, on the row with that opponent and that exact score. MEAC side is written as
  home with `neutral=1`; that order is not a designation.
- **NCAA FCS 2011**: the two semi-finals (16 and 17 Dec 2011) from the season articles of all four clubs, which agree.
  The season article's bracket gives only "December 16 and December 17" for the round, so it was not used for dates.
- **CPBL 2020**: the seven Taiwan Series line scores in the "2020 CPBL season" article (reached through the title
  "2020 Taiwan Series"). The date is in each line score's caption; the second line is taken as the home club, which is the
  line-score convention and not stated in words.
- Endpoints: `FINAL_INCL_OT` for football, `FINAL_INCL_EXTRA` for baseball (ties exist in NPB).

## Complete or partial, by scope-year

| Scope | Years | Rows obtained | Expected | Verdict |
|---|---|---|---|---|
| Triple-A PCL | 2012-2019 | 1,128-1,163 a year (1,115-1,151 regular + 11-14 play-off) | 1,152 scheduled, less cancellations | complete |
| Triple-A PCL | 2021-2026 | 642, 747, 749, 749, 774, 772 | 10 clubs, about 750 | complete; 2021 had no play-offs |
| Mexico LMB | 2012-2019 | 896-988 a year incl. 31-83 play-off | not known independently | looks complete; equals the first pass game for game, plus 67 play-off games it lacked |
| Mexico LMB | 2022-2026 | 858, 865, 975, 986, 997 incl. 67-73 play-off | not known independently | looks complete (every Final game the league's own feed lists) |
| NPB | 2012-2020 | regular 864, 864, 864, 858, 858, 858, 858, 858, 720; plus 18-22 post-season a year (6 in 2020) | 864 / 858 / 720 | complete, regular season and post-season |
| CFL | 2012 | 72 regular + 2 play-off | 72 + 5 | regular season complete; **partial play-offs**: West semi-final and West final present; East semi-final, East final and Grey Cup (25 Nov) missing (the Toronto article has no play-off rows) |
| CFL | 2013 | 72 + 5 | 72 + 5 | complete |
| CFL | 2014, 2015 | 81 + 5 | 81 + 5 | complete |
| CFL | 2016 | 81 + 5 | 81 + 5 | complete |
| CFL | 2017 | 81 + 4 | 81 + 5 | Grey Cup (26 Nov) missing: neither article row is marked as the Grey Cup and each lists itself as home |
| CFL | 2018 | 80 + 3 | 81 + 5 | **partial**: missing 20 Oct Saskatchewan at Calgary (articles disagree 29-24 / 29-25), 11 Nov East semi-final (home side disagrees), Grey Cup (weekday check failed) |
| CFL | 2019 | 80 + 5 | 81 + 5 | missing 25 Aug Montreal v Toronto at Moncton (home side disagrees) |
| NFL Preseason | 2013 | 65 | 65 | complete |
| NFL Preseason | 2012, 2014, 2015, 2017-2019, 2021-2024 | 1 a year | - | Hall of Fame Game only; adds the 2014, 2017, 2018 and 2019 games the first pass lacked |
| MEAC/SWAC Challenge | 13 years | 1 a year | 1 | complete (2016 no contest, 2020 cancelled) |
| NCAA FCS | 2011 | 2 | 2 | complete for the window (the only FCS games between 16 and 31 Dec 2011) |
| CPBL | 2020 | 7 | 240 regular + 7 | **partial**: Taiwan Series only, no regular season |

Still partial after both passes, and not changed here: NCAA FCS 2012 (nothing after 1 Dec 2012), and the regular-season-only
KBO 2012-2020.

## Checks

1. Duplicate key `(scope,date,home,away,source_id)`: 815 rows share it with another row; all are doubleheader games
   (PCL, LMB, NPB) with different game ids. With `stage` in the key there are no duplicates.
2. All dates are inside 2011-12-16 to 2026-12-15 (48 rows outside were dropped).
3. All scores are non-negative integers.
4. Season sizes: table above.
5. Spot checks from memory. Matched: NPB 2012 opener; 2013 Japan Series game 7 (Rakuten 3-0 Giants, 3 Nov); 2016 Japan
   Series game 6 (Fighters 10-4 at Hiroshima, 29 Oct); 2020 Japan Series game 4 (Hawks 4-1, 25 Nov); Las Vegas 10-2
   Sacramento, 9 Apr 2019; PCL final 13 Sep 2019; Serie del Rey deciders of 2019, 2023 and 2024; Grey Cups of 2013, 2014,
   2015, 2016 and 2019; 2013 Hall of Fame Game (Dallas 24-20 Miami); Seattle 40-10 Denver, 17 Aug 2013; FCS semi-finals
   of Dec 2011; MEAC/SWAC games of 2012, 2015 and 2023. **Mismatch found**: the 2018 Grey Cup was played on Sunday
   25 Nov 2018, but both Wikipedia club articles say 27 Nov. The row was not admitted (weekday rule); nothing was altered.
   CPBL 2020 could not be checked from memory beyond the series result (Lions 4-3).
6. NPB internal check: for 2016-2020 the calendar pages and the newer `games/<year>/schedule_<mm>_detail.html` pages
   list the same 4,237 games with the same scores; no difference.

## Cross-check of the first pass (`crosscheck.csv`, every disagreement in `conflicts.csv`)

| Scope | First-pass source | Checked against | Compared | Agree | Disagree |
|---|---|---|---|---|---|
| Triple-A PCL | `armstjc_milb` | `statsapi_mlb` (original), by gamePk | 13,705 | 13,705 | 0 |
| Mexico LMB | `armstjc_milb` | `statsapi_mlb` (original), by gamePk | 7,459 | 7,459 | 0 |
| Mexico LMB | `pickgold_lmb` | `statsapi_mlb` (original), by gamePk | 1,984 | 1,961 | 23 |
| NPB | `dentearl_npb` | `npb_official` (original) | 7,602 | 7,601 | 1 |
| CFL | `daattali_cfl` | Wikipedia (secondary) | 177 | 177 | 0 |
| CFL | `cq_cfl` | Wikipedia (secondary) | 324 | 201 | 123 |
| NFL Preseason | `ngs_sched` | Wikipedia (secondary) | 46 | 46 | 0 |
| NCAA FBS | `espn_cfb_sched` | Wikipedia (secondary) | 44 | 44 | 0 |
| NCAA FCS | `espn_cfb_sched` | Wikipedia (secondary) | 45 | 44 | 1 |
| MEAC/SWAC Challenge | `espn_cfb_sched` | Wikipedia (secondary) | 7 | 7 | 0 |
| KBO | `dentearl_kbo` | nothing permitted | 0 | - | - |
| CPBL 2026 | `lokcyi_cpbl`, `derek_cpbl` | nothing permitted | 0 | - | - |
| **Total** | | | **31,393** | **31,245** | **148** |

What the disagreements are:

- **`cq_cfl`, 120 date errors**: the first-pass date is exactly one day later than the date both club articles give
  (23 rows in 2016, 32 in 2017, 31 in 2018, 34 in 2019), with the same sides and score. The pattern fits evening games
  stored under their UTC date. Three more `cq_cfl` rows have no counterpart: 1 Jul 2016 Saskatchewan v Toronto, and the
  two games this pass also could not admit (20 Oct 2018, 25 Aug 2019).
- **`pickgold_lmb`, 23**: 17 rows are one day later than the league feed's official date; 4 rows are 30-47 days later
  (the feed keeps the original date of a suspended game, the first-pass file has the day it was finished); gamePk 809333
  is an all-star exhibition ("MEX v LMB"), not a league game; gamePk 846560 (25 Apr 2026, Campeche v Puebla) is 5-10 in
  the first pass and 3-12 in the league feed. The two conflicts the first pass left unsettled (809177 and 846560) are now
  settled by a third source: the league feed agrees with `axelmora_lmb` on both, against `pickgold_lmb`.
- **`dentearl_npb`, 1**: 4 Sep 2013 Fighters v Hawks is 6-9 in the first pass and 7-9 on npb.jp.
- **`espn_cfb_sched`, 1**: 22 Nov 2014 North Dakota State v Youngstown State is 38-14 in the first pass and 38-10 in the
  Wikipedia club article. No third source; no winner picked.
- The five NPB games the first pass flagged as present only in `armstjc_npb` (2018-2020) are not on the official
  calendar, which has exactly the first-pass game count; the first-pass file is right on those.
- College opponent names differ in spelling on two agreeing rows (UL Monroe / Louisiana-Monroe; hyphen / en dash).
- The college, preseason and CFL comparisons use Wikipedia, which is not independent proof; they are samples of 44-46
  games per scope (all rows for CFL and MEAC/SWAC), not a full audit.

## Things to know before relying on this

- `wikipedia_en` rows are secondary. The two-article rule guards against a typo in one article but not against the same
  error copied into both, as the 2018 Grey Cup shows. Where the first pass and Wikipedia both cover a CFL year, prefer
  neither blindly: scores agree on every compared game, dates differ on 120 `cq_cfl` rows.
- For PCL, LMB and NPB this pass duplicates years the first pass already filled, from the original publisher. The rows
  are kept apart by `source_id`; a merge should prefer `statsapi_mlb` and `npb_official` over the workaround rows.
- KBO 2012-2020 and CPBL 2026 remain unverified against any original source.
- Home/away order is not a real designation for Grey Cup and MEAC/SWAC rows (`neutral=1`).
- `undated.csv` is header only.

## Still open after both passes (23 scope-years, `still_open.csv`)

Out of window (9): the 2011 slices of CFL, MEAC/SWAC, NFL preseason, CPBL, KBO, MLB, LMB, NPB and PCL. Not held (5): CFL
2020, MEAC/SWAC 2020, NFL preseason 2020, LMB 2020, PCL 2020 (the last two now evidenced by empty league-feed schedules).
No contest (1): MEAC/SWAC 2016. No permitted source (8): CPBL 2012-2019.
