# Ice hockey gap-fill, fourth pass (ice_hockey_r4), 17 December 2026

Result: 13,229 dated rows in the private `matches.csv`, filling 53 of the 78 ice hockey scope-years that were
still OPEN (50 as full as the source's season, 3 autumn-only partials). 25 scope-years stay open
(`still_open.csv`). Nothing was committed; no earlier folder was touched.

| Scope | Years filled | Source | Rows |
|---|---|---|---|
| Denmark Metal Ligaen | 2011-2019 (2011 = 16-31 Dec, 12 games) | flashscore_results | 1,992 |
| Finland U20 SM-sarja | 2018-2026, 2017 partial | flashscore_results | 4,164 |
| Kazakhstan Pro Hokei Ligasy | 2014-2026, 2013 partial | flashscore_results | 4,210 |
| Latvia Premjerliga | 2013-2026, 2012 partial | flashscore_results | 2,047 |
| AIHL Goodall Cup | 2026 (5 finals games, 28-30 Aug) | flashscore_results | 5 |
| HockeyAllsvenskan | 2011 (16-31 Dec, 21), 2013 (363), 2014 (409) | swehockey_stats | 793 |
| SHL (Elitserien) | 2011 (16-31 Dec, 18 games) | swehockey_stats | 18 |

## How a Flashscore results page carries its data (learned on Denmark 2018-19 before the bulk run)

- `https://www.flashscore.com/hockey/<country>/<league>/archive/` lists the seasons (JSON in the page).
- `.../<league>-<season>/results/` (current season: `.../<league>/results/`) embeds the newest block of the season in
  plain HTML as `cjs.initialFeeds['results'] = { data: \`...\` }`, records split by `¬~`, fields by `¬`, key/value by `÷`.
  The same script block states `allEventsCount`, the number of finished events in the season. Denmark 2018-19:
  105 events embedded of 242.
- Older blocks are fetched by the page when "Show more matches" is clicked (same-site feed, about 100 events each).
  A plain script cannot ask for them without the page's signing header, so `fs_browser.js` loads the page in the
  pre-installed headless Chromium (its own, unmodified identity), clicks the button until it disappears and saves
  only the responses the page itself received. No request is built or signed by our code.
- Fields read: `AD` unix start time, `AE`/`AF` home/away, `AG`/`AH` final score (including overtime/shootout goal),
  `AT`/`AU` score after regulation, `AC` status (3 finished in regulation, 10 after overtime, 11 after penalties;
  54 seen on 46 events and skipped as not understood), `ER` round, stage header `ZA`. No odds field is read or stored.
- Completeness: for all 60 season pages the number of unique events read equals the page's own `allEventsCount`
  (private `fs_season_completeness.csv`).

## Sources and access

- `flashscore_results` (secondary, results aggregator). robots.txt was read first; the archive and results paths are
  not among its Disallow lines, so the owner's robots override was not actually needed for them. One page at a time,
  at least 2 s apart, every response cached. No 403/429/challenge was met.
  Honest wrinkles: (1) after a few page views in one browser context the site opens a "switch language version?"
  dialog that covers the button; an ordinary UI prompt, handled by using a fresh context per page. Before I found
  that, 17 season pages were loaded once or twice without result (kept in `raw/flashscore/_failed_attempts/`), so
  roughly 35 page loads were wasted. (2) Each page load also makes the site's live-push connection attempt to
  `p*.fsdatacentre.com`, which the session proxy refuses; nothing was done about it and nothing depends on it.
- `swehockey_stats` (original, federation site). No robots file (404). 16 plain fetches, 1.2 s apart. Season ids come
  from the season menu on the league page.

## Scope identity (why each mapping is explicit)

- Denmark: Flashscore's "Metal Ligaen" archive; stage headers read "AL-Bank Ligaen" (2011-13), "Ishockeyligaen"
  (2013-14), "Metal Ligaen" (2014-), the sponsor names of the same top league.
- Finland U20: headers "Nuorten SM-Liiga" (to 2019-20) and "SM-sarja U20" (from 2020-21).
- Kazakhstan: Flashscore "KAZAKHSTAN: Championship", the top league now called Pro Hokei Ligasy. The repository's own
  settled event P-650 (Torpedo 4-1 Arlan, 12 Nov 2026, regulation) is in the data with the same score and endpoint.
- Latvia: Flashscore "Optibet Hokeja Liga" (headers "LHL" to 2016-17). The repository's own Latvia Premjerliga card
  points at lhf.lv "optibet-hokeja-liga", and its game of 5 Dec 2026 (Hockey Punks v Prizma 3-4) is in the data.
- AIHL Goodall Cup: only the "AIHL - Play Offs" stage (finals weekend), as in the first pass. Regular season skipped.
- Jastar Hokei Ligasy: not mapped. Flashscore lists only "Championship" and "Kazakhstan Cup" for Kazakhstan.
- Left out as outside the scope: Finnish U20 "Relegation" stage (481 games over 8 seasons), because clubs appear in
  it that play no other stage of the season, so it is a mixed round with lower-division clubs. The rule is in
  `normalize.py` (a stage named relegation/qualification is admitted only if all its clubs play a main stage).
- Sweden: regular season plus "PlayOff-serien" (HockeyAllsvenskan clubs only). "Kval till HockeyAllsvenskan" and the
  Kvalserien involve clubs of other leagues and are left out, as in the first pass.

## Field meanings

- `date`: Flashscore rows carry the UTC date of the unix start time (`date_basis=UTC unix=...` in `source_ref`);
  swehockey rows carry the site's local Swedish date.
- `endpoint`: `FINAL_REG`; `FINAL_INCL_OT`; `FINAL_INCL_SO` (shootout winner credited one goal); `UNKNOWN_OT` for 4
  Danish bronze-match legs that the source shows finished level (two-leg ties; score kept as given). For overtime and
  shootout rows the regulation score is in `source_ref` (`reg=a-b`) or the period list (swehockey).
- `neutral` is blank everywhere (not stated by either source). Team names are each source's own.

## Cross-checks (`crosscheck.csv`, every disagreement in `conflicts.csv`)

- Flashscore vs the official liiga.fi API rows of the first pass: Liiga 2014-15 467/467 and 2017-18 496/496
  agree on date (within 1 day), both clubs and score. 963 of 963.
- Flashscore vs stats.swehockey.se: SHL 2011-12 regular season 330/330 and playoffs 41/41; HockeyAllsvenskan
  regular seasons 2011-12 to 2014-15 1,455/1,456; post-season 51/51. 1,877 of 1,878 (99.95%). The one difference:
  27 Dec 2011 Oskarshamn v Leksand 5-2, where Flashscore has the home and away sides the other way round (same
  score). `matches.csv` carries the federation's version; no winner picked beyond that.
- stats.swehockey.se vs the first pass's Wikipedia rows: SHL 2012 playoffs 41/41; HockeyAllsvenskan post-season 2012
  and 2015 16/16.
- Flashscore vs Wikipedia, AIHL finals 2022-2025: all 19 games found, all 19 scores agree, but the home/away
  designation is the other way round in 11 of them. The finals are played at one venue, so "home" is nominal; the
  2026 rows say so in `source_ref`. Treat home/away of AIHL finals rows as unreliable.
- Denmark, Finland U20, Kazakhstan and Latvia have no second reachable source, so their rows are not cross-checked
  competition by competition (only the two repository events above, both matching). They are admitted on the measured
  accuracy of the same source and endpoint type on 2,860 games of four other competitions, and because the paths used
  are robots-allowed. `unverified.csv` is therefore header-only. If the coordinator reads the round-4 rule more
  strictly (per-competition check required), these four scopes (12,413 rows) are the ones to move.

## Completeness of filled years

- Source-side: complete for every season (events read = `allEventsCount`).
- Schedule balance: every club has the same number of regular-season games in most seasons (e.g. Denmark 2011-14
  9 clubs x 40; Kazakhstan 2013-14 10 x 54; Latvia 2012-13 8 x 28). Uneven: Denmark 2018-19 (one club 22 games,
  others 43), Finland U20 2017-18 (one club 12), a few Kazakh and Latvian seasons by 1-6 games, and 46 events with
  status code 54 were skipped. I do not know the official season sizes for these leagues, so I cannot say more.
- Short years with a known cause: Denmark, Latvia and Finland U20 2019-20 ended without (full) playoffs; all three
  2026 slices of running 2026-27 seasons end at the capture time.
- Partials: Finland U20 2017, Kazakhstan 2013, Latvia 2012 hold only the autumn (archive starts that season).
- HockeyAllsvenskan and SHL: 364 and 330 regular-season games per season on the federation pages, the full schedule.

## Checks run (`verify.py`)

No duplicate (scope, date, home, away, source_id); all dates inside the window; scores whole and non-negative;
`normalize.py` run twice gives the same `matches.csv` hash. One real second game of the same pairing on the same UTC
date (SaiPa U20 v Jyvaskyla U20, 25 Mar 2021) is kept in private `same_day_repeat_games.csv` so the key stays unique.
Spot checks from memory, all consistent: 2012 SM final decided 19 Apr 2012 Brynäs 2-0 Skellefteå; Rungsted swept
SønderjyskE in the 2019 Danish final; Melbourne Mustangs beat CBR Brave 1-0 in the 2023 AIHL final; Latvia 2019-20 has
no playoffs. I have no independent knowledge of the 2026 AIHL final (Newcastle 2-1 CBR Brave, 30 Aug 2026).

## Private files

`matches.csv`; `extra_not_in_open.csv` (1,223 rows of the same sources in scope-years that were not OPEN, e.g.
Denmark 2020, AIHL finals 2022-25); `crosscheck_only_rows.csv` (2,913); `skipped.csv`; `fs_season_completeness.csv`;
`same_day_repeat_games.csv`; `unverified.csv` (header only); `raw/` with `receipts.csv`.
