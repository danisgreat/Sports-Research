# other_r4 — round 4 gap fill for Baseball, Rugby Union and Tennis (17 Dec 2026)

My rows in OPEN_AFTER_R3.csv: Baseball/CPBL 2012-2019, Rugby Union/In Extenso SuperSevens 2020-2026,
Tennis/UTR PTT Clemson Men 2011-2026 (all OPEN). There were NO Tennis rows with status HELD, so there were no held
ESPN tennis rows to verify. The Shanghai / US Open qualifying leads concern rows already closed as NOT_PLAYED
(event not held or out of window), so nothing was fetched for them.

This run continued an earlier run that a usage limit cut off. Its cache (archive pages, CPBL 2015-CURRENT, Supersevens
legs 1-3) was reused. Only the Supersevens leg-3 current page and the Finals pages were fetched now, plus 4 plain pages
looking for UTR (tennis index, exhibition-men, 2 guessed URLs).

## Source: Flashscore (source_id `flashscore`, source_type secondary, results aggregator)
- How a results page carries its data: the plain HTML of `/<sport>/<country>/<league>-<season>/results/` embeds
  `cjs.initialFeeds['results']` with a `data:` string of ¬-separated records: `ZA` stage header, then for each event
  `AA` id, `AD` unix start time, `AB/AC` status (3/3 = finished, AC 10 = after extra time), `AE/AF` home/away,
  `AG/AH` final score, `ER` round. The embedded block holds only the latest ~50 events (CPBL 2015: 53 of 247).
  Older blocks arrive when "Show more matches" is clicked. The page itself requests `global.flashscore.ninja/.../feed/tr_...`.
  `fs_browser.js` loads the page in the pre-installed headless Chromium, using its own unchanged identity. It clicks
  until the button disappears and saves only the responses the page receives. It never builds or signs a request,
  and no x-fsign header is used. A CPBL season needed 4 clicks (5 blocks). Supersevens pages fit in the embedded
  block (0 clicks).
- Only the time, teams, scores, status, round and stage are read. Odds are never read or stored.
  `date` = the UTC date from `AD` (`date_basis=UTC` in source_ref). Taiwan games start at 05:00-12:00 UTC, so the
  UTC date equals the local date.
- Robots: /results/ and /archive/ paths are allowed by robots.txt. Every Flashscore row is still labelled
  `robots_overridden_by_owner_2026-12-17` as the round-4 rules require. No 403, 429 or challenge pages were seen.
  The headless page also tried a push websocket at *.fsdatacentre.com, which the session proxy refused. That host is
  not needed and was not pursued.
- Team names are Flashscore's current franchise names applied to old seasons: "Rakuten Monkeys" = Lamigo Monkeys
  (to 2019), "Uni Lions" = Uni-President 7-Eleven Lions, "Eda Rhinos" = EDA Rhinos (became Fubon Guardians in 2017).

## Baseball/CPBL — 2015-2019 filled (matches.csv, 1,235 rows)
- Map: the "TAIWAN: CPBL" league page, all stages. First stage and Second stage map to REG. Play Offs map to PLAYOFF
  (Taiwan Series and, in 2017-2018, the semi-final playoff). Endpoint `FINAL_INCL_EXTRA` (final run total; CPBL
  allows ties after 12 innings, and these appear as ties).
- Completeness: the regular season has 240/240 games in every year 2015-2019 (4 teams x 120).
  Taiwan Series compared with the series scores in en.wikipedia "Taiwan Series" (cached by gridiron_baseball_r2):
  2015 4-3, 2016 4-2 and 2019 4-1 match exactly. **2017 (Wikipedia 4-1) and 2018 (Wikipedia 4-2) each lack one
  Lamigo win in Flashscore** (3-1 and 3-2 are present). So 2017 and 2018 are complete in the regular season but
  partial in the postseason by 1 game each. Nothing was "fixed".
- 2012-2014: Flashscore's CPBL archive starts with 2015, so these years stay NO_SOURCE.
- 20 same-day pairs of the same teams are real doubleheaders: different event ids and start times, e.g. 05:05Z and
  09:05Z. They break the (scope,date,home,away,source_id) uniqueness key, so they are kept and flagged here. Use the
  `fs_event=` id in source_ref to tell them apart.
- **Cross-check (measured):** all 377 CPBL rows admitted by earlier passes in combined.csv (2026: lokcyi_cpbl 368 +
  derek_cpbl 2, with Chinese team names mapped; 2020 Taiwan Series: wikipedia_en 7) were compared with Flashscore
  rows on date within 1 day, teams, score and home/away orientation. Result: **377/377 agree (100%)**, 0 reversed,
  0 not found (crosscheck.csv). This is above the 98.5%-on-30 threshold, so the 2015-2019 rows go to matches.csv.
- Spot checks (5): 2015 TS Lamigo 4-3 OK; 2016 TS EDA 4-2 OK; 2019 TS Lamigo 4-1 OK; 240 regular-season games per
  year OK; 2017 TS 4-1 MISMATCH (one game missing; 2018 likewise).

## Rugby Union/In Extenso SuperSevens — obtained, but held in unverified.csv (463 rows, 2020-2026)
- Flashscore "FRANCE: Supersevens", "Supersevens 2", "Supersevens 3" (the summer legs) and "Supersevens Finals". All of
  them are the LNR men's Supersevens: team names "<club> 7s", all Top 14/Pro D2 clubs plus French Barbarians.
  Year = calendar year of the UTC date. The finals of the 2024 and 2025 seasons were played on 1 Feb 2025 and
  7 Feb 2026.
- Rows per year against the expected count (16-team knockout = 22 games per leg, 12 per finals):
  2020: 28/28 (single tournament, 1 Feb 2020). 2021: 76/78 (see conflict). 2022: 78/78. 2023: 78/78.
  2024: 66/66 (summer legs). 2025: 78/78. 2026: 59/60 (Feb finals lack the 3rd-place match; 2026 has 2 summer legs,
  48/48, a format change confirmed by en.wikipedia).
- Endpoint `FT`. Two matches are `AET` (status "after extra time"; the score includes the golden-point period).
  `neutral` is blank: the events are single-venue tournaments, but the source does not say this.
- Conflict: on 14 Aug 2021, two different event ids carry the identical result Racing 92 7s 43-14 Stade Francais
  Paris 7s at 17:12Z. One is filed as a semi-final and the other as the 5th-8th place final, which cannot both be
  true. Both were excluded and written to conflicts.csv.
- Cross-check: no second match-level source exists on the permitted hosts, and no earlier pass holds rows. The only
  check available is the en.wikipedia "Supersevens" placings table (winner, runner-up and third for each season
  2020-2025). **11/11 placings agree** with Flashscore's finals and 3rd-place matches: the six finals and five
  3rd-place matches, since 2025's is missing in Flashscore. This is fewer than 30 compared games, so under the
  round-4 rule every row stays in the private unverified.csv and none goes into matches.csv.

## Tennis/UTR PTT Clemson Men — NO_SOURCE
- The Flashscore tennis index and exhibition-men pages show no UTR Pro Tennis Tour category or Clemson event. Two
  guessed tournament URLs answer 404. Earlier passes found nothing on ESPN, Wikipedia or GitHub.
- The repository request behind the scope is a single match: P-077, Vincent Weaver vs Aryan Jit Singh, event date
  **2026-08-25** ("UTR men Clemson USA", hard court). Sources: register_status.csv under audit_2026_12_16/source_refresh
  and the P-077 entries of LOG_SOURCE_OCCURRENCES. The other 15 years have no request behind them.

## Checks
No duplicate keys except the 20 genuine CPBL doubleheaders above. All dates are inside 2011-12-16..2026-12-15. All
scores are numeric and non-negative. No odds columns. normalize.py is deterministic (`python3 -I normalize.py`), and
capture.py is cache-first: rerunning it fetches nothing already cached.
