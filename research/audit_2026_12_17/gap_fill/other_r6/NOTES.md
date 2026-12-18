# other_r6: sixth-pass gap fill for Tennis/UTR PTT Clemson Men 2025-2026 and Baseball/CPBL 2012-2014 (17 Dec 2026)

Rows assigned: Tennis/UTR PTT Clemson Men 2025 and 2026 (complete them), and Baseball/CPBL 2012-2014 regular season.
I read other_r5 (NOTES.md, still_open.csv, scripts, raw/scores24 cache) and other_r4 first. Their folders were not modified.
other_r5's raw cache and matches.csv are read-only inputs to normalize.py: they supply group-stage labels and de-duplication.
Nothing was committed. Nothing from the owner's memory notes was used.

Result: **72 new rows** in the private matches.csv, all tennis and none duplicating other_r5. CPBL has 0 new rows.
- Tennis/UTR PTT Clemson Men 2026: **filled** (91 rows across the two passes = every match Sportradar lists as ended).
- Tennis/UTR PTT Clemson Men 2025: 91 rows across the two passes. It is probably complete, with one open question (below).
- Baseball/CPBL 2012-2014 regular season: **still open**. No reachable public source has dated games (still_open.csv).

## Owner approval and source
The owner typed this on 17 Dec 2026: "yes fetch the scores24 pages". On that basis:
- `scores24`: one page, https://scores24.live/en/tennis/l-utr-ptt-clemson-men-02-/standings?season=2025. It is server-rendered and holds the
  group tables of Clemson Men 02 2025. It is used only for the group labels (robots disallows `/*?`, so it is flagged
  `robots_overridden_by_owner_2026-12-17`).
- `scores24_rapi`: the same-site JSON the league pages load, `https://scores24.live/rapi/leagues/tennis/<league>/matches?status=ended&first=50&date_between[]=<day 00:00:00>&date_between[]=<day 23:59:59>`.
  It was fetched for one UTC day per request over each event window (+-3 days), for both leagues
  (`utr-ptt-clemson-men-01-`, `utr-ptt-clemson-men-02-`). Per-calendar-year probes 2015-2026 were also fetched, as an existence check.
  **No token, cookie or signed header was used.** The page state shows `anonToken: null`, and the endpoint answers 200 to a plain
  `sports-research-gapfill/1.0` request. Odds fields were never read. The page state also echoes the client IP address. That is
  in the private raw files only, not in the repository.
- `statshub_xcheck`: 16 statshub.sportradar.com match pages (plain HTML). They are a cross-check sample only.
Fetching was sequential, at 1.1 s or more per host. Every response is cached in raw/, and capture.py skips cached files.

Row form (same as other_r5): home = winner, away = loser, scores = sets won. The second ` | ` field of source_ref is the set
score, winner first; retirements are kept with `ret.` appended. Walkovers are excluded (4). Date = UTC date of the Sportradar
start time (`date_basis=UTC`, endpoint `MATCH_DATE_UTC` / `MATCH_DATE_UTC_RET`). All new start times are 13:00Z-23:59Z
(09:00-19:59 Clemson local time), so the UTC date equals the local date. Names are kept exactly as the source writes them
(some appear as "Last, First").
Stage: `RR_GROUP_x` if the match is in a scores24 group table. `PLAYOFF` if it is dated after the event's last group-table
match. One match is blank (Vukadin d. Karahan, 6 Oct 2025): it is on a group day but in no group table, probably because Karahan
withdrew and his group results were removed. The playoffs are placement brackets (xscores names "playoff 1-4", "9-12", ...),
not a single knockout.

## Completeness (obtained vs expected; other_r5 + other_r6)
| event (Sportradar) | UTR dates | other_r5 | other_r6 | total | note |
|---|---|---|---|---|---|
| Clemson Men 01 2025 | 6-12 Oct 2025 | 39 | 15 | 54 | ends with final Cherie Ligniere d. Vukadin 1-6 6-3 6-4 on 12 Oct |
| Clemson Men 02 2025 | 28 Oct-1 Nov 01:00Z | 0 | 37 | 37 | last listed match 31 Oct 17:45Z; 4 players are still unbeaten in the 1-8 bracket |
| Clemson Men 01 2026 | 21-24 Apr 2026 | 28 | 11 | 39 | + 1 walkover (25 Apr UTC) excluded |
| Clemson Men 02 2026 | 24-30 Aug 2026 | 43 | 9 | 52 | + 3 walkovers excluded |
The per-year probes show no ended match for either league in 2015-2024. The expected draw size is not published on any
reachable page: UTR's event records have no draw size, and its results need a login. So "complete" here means "every match the
data provider lists as ended". 2025 is left in still_open.csv as PARTIAL_POSSIBLE_GAP because the Men 02 2025 playoffs may lack
their last round, or that round may not have been played.

## Checks
1. No duplicate (scope,date,home,away,source_id); no player pair meets twice on one day; no overlap with other_r5/matches.csv.
2. All dates fall inside 2011-12-16..2026-12-15. 3. Scores are numeric and non-negative. The winner has more sets, except 3
   retirements (0-0 or 1-1 sets at retirement, marked `ret.`).
4. Cross-checks (crosscheck.csv): **125 AGREE, 0 DISAGREE**; conflicts.csv is header only.
   - All 110 other_r5 rows were found again in the rapi JSON, with the same date, players, sets and full set-score string (110/110).
     That is a parsing and consistency check: both come from scores24.
   - 15/15 statshub match pages agree with the new rows on date, players and sets. One more statshub page (64861260, a
     retirement) shows no score ("Limited coverage") and is recorded as NO_SCORE_ON_PAGE. statshub and scores24 both render
     Sportradar data, so **all tennis rows rest on one upstream (Sportradar)**, the UTR PTT data partner.
5. Spot checks: Edoardo Cherie Ligniere winning the first October 2025 Clemson event (reported publicly, noted by other_r5) matches
   the 12 Oct final. P-077 (Weaver d. Singh 25 Aug 2026) is in other_r5 and agrees with the rapi. I know no other results from
   these small events independently, so no further outside spot check was possible.

## CPBL 2012-2014 regular season: why still open
CPBL was played every year. 2012-2014 had 4 teams x 120 = 240 regular-season games each (ldkrsi/cpbl-opendata standings, per
other_r5). The Taiwan Series games are already filled by other_r5. Sources tried this pass, none usable:
- www.cpbl.com.tw: 404 on every path except "/", including robots.txt and /box/index?year=2014&kindCode=A&gameSno=1.
  en.cpbl.com.tw: 428 anti-DDoS challenge.
- Archives: web.archive.org is not reachable (the session egress closes the tunnel). The archive.org availability API returns no
  snapshot for the old schedule path. arquivo.pt CDX holds only 2019+ copies of cpbl.com.tw, with no schedule or box pages.
- **rebas.tw now answers 200** (it gave 526 last pass), but its public calendar API (`/api/formal/calendar?start=..&days=7`) returns
  0 games for weeks in 2012, 2013, 2014 and 2016; 2019 is present. Rebas does not cover 2012-2014.
- scores24 /rapi `baseball/taiwan-cpbl` has 0 ended matches for 2013-2016. The Flashscore archive starts in 2015.
- playsport.cc: Cloudflare challenge (403). twbsball.dils.tku.edu.tw: not resolvable from this session. TheSportsDB needs an API
  key, even its public test key, so it was not used.
- GitHub: about 40 repositories checked by blobless clone. None has dated 2012-2014 results. The 2014 play-by-play sets
  (wokeketm1/CPBL, Shih-Po/cpbl_project, hjhsu/CPBL_Advanced_Sabermetric logdata_2014.csv) are keyed by game number only, with
  no dates. JJW0220-gif/Cpbl_data_game's rebas box files are 2020 and 2025 only.
- News recaps (Taipei Times, chinatimes, udn, ltn) give the game date only relative to the publication day and cover games
  unevenly. They were not used: the date would have to be inferred.
If Wayback becomes reachable, the old-site pages `cpbl.com.tw/games/box.html?...&pbyear=YYYY` and the schedule pages remain the best
route, as other_r5 already noted.

## Suspicious / notes
- scores24 league pages embed the requesting client's IP in their state. That is kept only in the private raw files.
- Men 02 2025: four players were still unbeaten in the bracket at the last listed match. See the completeness table.
- The walkover dated 31 Aug 2026 (Men 02 2026) falls after UTR's event end, 30 Aug 23:00Z. It is excluded anyway.
