# Baseball improvement round, DATA agent · 18 December 2026

## Verdict

**Four of the five data gaps are closed from free public sources, and the two that can be measured both improve the
out-of-time forecast of runs on development AND test years. The fifth (when an opening price was posted) has no free
historical source; a forward recorder is provided instead.**

| Gap (best/REQUIREMENTS.md) | Done | Measured value (walk-forward, out of time; deviance per team-game, negative = better) |
|---|---|---|
| Announced probable pitchers instead of actual starters (MLB) | Announced probables for every MLB game 2008-2026 (statsapi schedule; NOT back-filled: it keeps the earlier announcement), plus timestamped game-day probables (first stored feed state, median 3.1 h before first pitch) for __FEEDYEARS__ | The schedule probable differs from the actual starter in 0.5-0.9% of sides a season (1.6-2.4% in 2020-2022); the game-day probable in only 0.1-0.2%. So the leak in the earlier rounds was about 1% of starters; its accuracy effect was not measured here (it needs the rating engine re-run with `apply_probables`) |
| Day-before wind forecast (MLB) | JMA previous-day runs from Open-Meteo for 2016-2026 at 36 parks (the default blend has none before Feb 2024), projected on park bearings fitted from the data | **Wind on top of day-before temperature: dev 2018-2022 −0.0030 (−0.0050 to −0.0011), test 2023-2026 −0.0037 (−0.0059 to −0.0014).** Day-before temperature + wind: −0.0063 dev, −0.0069 test (−0.0101 to −0.0036) vs no weather, and as good as the first-pitch readings (first-pitch minus day-before: +0.0006 dev, +0.0021 test, both intervals include 0) |
| Opening-price post times | **No free source**: ESPN core odds movement history is empty for MLB (checked 2025 and 2026 events), the SBR archive and the sportsbookreview mirror carry no times | Not measurable. `record_pregame.py` captures probables and forecasts with timestamps from 2027; the owner's `Opening: ... (posted <time>)` remains the only route for prices |
| KBO 2021-2022 and CPBL 2020-2025 results | KBO 1,458 games (eng.koreabaseball.com scoreboards, line scores); CPBL 1,905 games (Flashscore pages already cached by the 17 Dec gap fill, owner override label kept) | Cross-checks: KBO 2023 dates fetched the same way agree 228/228 with the held play-by-play rows; the CPBL parser agrees 1,202/1,202 with held rows (incl. 7/7 independent Wikipedia 2020 Taiwan Series games) |
| NPB starters | npb.jp official game pages: actual starters with their lines, 2016-2026 (9,493 games, every NPB game of those seasons) (KBO/CPBL: no allowed source with starters found) | **Opposing starter's prior quality on the 17 Dec model's NPB run means (which had no starters): dev 2018-2022 −0.0156 (−0.0246 to −0.0058), test 2023-2026 −0.0197 (−0.0273 to −0.0118)**, larger than the MLB starters' +0.0100 in the best model's ablation |

What the MODEL agent can use now: `features.py` (pure functions + loaders, no network), interface stable since 15:35 UTC.

## 1. Probable pitchers (MLB)

Sources:
- `statsapi.mlb.com/api/v1/schedule?sportId=1&season=Y&hydrate=probablePitcher` for 2008-2026 (19 requests). Its
  probable is NOT back-filled to the actual starter. Tested on the games that also have a timestamped game-day state
  (below): of 4,957 games, the schedule probable equals the game-day probable for 99.2% of sides; in the 76 sides where
  they differ, the actual starter matches the game-day probable 75 times and the schedule probable once. So the
  schedule keeps an EARLIER announcement (e.g. the original probable of a postponed game), without a timestamp.
- `statsapi.mlb.com/api/v1.1/game/<pk>/feed/live?timecode=20000101_000000&fields=...`: the game's FIRST stored state
  (the API returns the earliest state for a timecode before it). It carries a timestamp (median 3.1 h before first
  pitch, game day), the probable pitchers and the pre-game weather. Fetched for __FEEDYEARS__ (one 380-byte request per
  game).
- Retrosheet ids come from the Chadwick Bureau register (MLBAM id -> Retrosheet id), so the probables use the same
  pitcher keys (`rs:...`) as games.parquet and the rating engine.

`load_probables()` / `apply_probables(G)`: `home_pre_sp`, `away_pre_sp`, `pre_sp_source` (feed0 = timestamped,
schedule = game-day without timestamp, actual = neither found: 5,205 games, nearly all 2006-2007 before the schedule
download), `pre_sp_ts_utc`, `pre_sp_lead_h`, `home_sp_changed`, `away_sp_changed`.

Share of sides where the probable is not the actual starter (`results/probables_vs_actual.csv`): schedule probable
0.5-0.9% a season (2016-2019, 2023-2026) and 1.6-2.4% in 2020-2022 (openers, seven-inning doubleheaders, COVID
rescheduling); game-day probable 0.1-0.2% (2025-2026), typically an opener or a late scratch. `pre_sp` prefers the
game-day probable where fetched, else the schedule probable. The "morning before" probable (a day earlier
than the first feed state) has no free archive (web.archive.org is not reachable from this environment; MLB's own
pages do not keep history); `record_pregame.py` starts recording it.

## 2. Weather known the day before (MLB)

- Open-Meteo Previous Runs API: `wind_speed_10m_previous_day1`, `wind_direction_10m_previous_day1`,
  `temperature_2m_previous_day1` with `models=jma_seamless`, one request per park-season (20 Mar-10 Nov), 2016-2026,
  332 requests paced at ~16 s (under the free 5,000 weighted calls per hour; one 429 at the start stopped the run and
  it was restarted later at the slower pace, never retried round). The default blend (`best_match`) has day-before wind
  only from February 2024, which is why the 18 Dec edge round found it empty in 2023. Checked that the JMA archive is
  a real forecast archive: day-before values differ from the same-day run (2016: mean absolute difference 0.87 mph,
  2023: 1.28 mph) and the two-days-before values differ more (0.98 and 1.96 mph).
- Park bearing (home plate -> centre field) per park, fitted from data only (geometry, never runs): the circular mean of
  (forecast wind's direction of travel − Retrosheet's park-relative direction at first pitch) over windy outdoor games
  2016-2022 (parks first used later, Sacramento and Steinbrenner Field, from their own seasons). 30 parks pass
  (n >= 30 games, resultant length >= 0.25; median 0.69); `results/park_bearings.csv` and `features.PARK_BEARING`.
  They match known orientations (e.g. Wrigley 35°, Fenway 50°, Guaranteed Rate 135°, Progressive 357°, Petco 18°).
- Agreement with first-pitch Retrosheet readings, outdoor games 2016-2026 (`results/weather_forecast_quality.csv`):
  temperature correlation 0.89 (MAE 4.1F), wind speed 0.67, out-minus-in component 0.60.
- The statsapi first-feed weather (game day, ~3 h before) equals the Retrosheet first-pitch temperature in 87% of games
  (MAE 0.4F): it is essentially the first-pitch reading, so it is NOT a separate earlier forecast.

**Value** (`results/data_value_deviance.csv`, `results/data_value_coefficients.csv`). Same method as edge/edge.py:
Poisson GLM on regulation runs with offset log(17 Dec model's out-of-time mean × exposure), refitted each 1 January on
2016..Y−1 (2020 not fitted), plus roof, night, umpire and bullpen terms in every variant. 24,699 MLB games with a
forecast; development 2018-2022 (10,429 games), test 2023-2026 (9,561). Deviance per team-game:

| Variant | Dev 2018-2022 | Test 2023-2026 |
|---|---:|---:|
| No weather | 2.36941 | 2.39614 |
| A: day-before temperature | 2.36604 | 2.39286 |
| **B: day-before temperature + wind (new)** | **2.36307** | **2.38919** |
| C: first-pitch temperature + wind (Retrosheet; not knowable at the opener) | 2.36368 | 2.39125 |
| D: game-day first-feed weather (2025-26 only, else B) | 2.36307 | 2.39037 |

| Difference | Dev (95% game bootstrap) | Test |
|---|---|---|
| B − A (the wind forecast) | −0.0030 (−0.0050 to −0.0011) | **−0.0037 (−0.0059 to −0.0014)** |
| B − no weather | −0.0063 (−0.0091 to −0.0037) | −0.0069 (−0.0101 to −0.0036) |
| C − B | +0.0006 (−0.0013 to +0.0026) | +0.0021 (−0.0003 to +0.0042) |

Fitted through 2025: runs +2.8% per +10F of forecast temperature (s.e. 0.25), **+6.9% per 10 mph of forecast wind
blowing out (s.e. 0.7)**, −0.9% per 10 mph in (s.e. 0.9). The first-pitch Retrosheet wind gives +4.2% (0.6): its
coarse codes (to/from CF, LF, RF) measure the same thing less precisely, which is why the day-before forecast does as
well as the first-pitch reading. For scale: starting pitchers were worth +0.0100 on test in the best model's ablation.

`load_pregame_weather()`: `temp_fc_d1`, `wind_mph_fc_d1`, `wind_out_fc_d1`, `wind_in_fc_d1`, `wind_cross_fc_d1`
(domes 72F / no wind), `fc_model`, and the game-day reading `temp_gd`, `wind_*_gd`, `roof_closed_gd`, `gd_ts_utc`.
At prediction time a request's `Weather:` line is read by `parse_weather_info()` (park-relative wind as the owner
writes it); a forecast from any weather app can be projected with `wind_components(speed, direction_from,
PARK_BEARING[site])`.

## 3. Opening-price post times

Checked and not available: ESPN core odds `.../odds/<provider>/history/0/movement` returns no items for MLB events
(2025 ESPN BET and 2026 DraftKings); the sportsbookreviewsonline workbooks and the ArnavSaraogi mirror store an
opening and a current line with no time. aussportsbetting is behind a Cloudflare challenge (not used). So
`load_opening_times()` is empty by design. Going forward: the request line `Opening: ... (posted <time>)` and
`record_pregame.py` (probables + forecast at each capture time; prices stay with the owner).

## 4. KBO 2021-2022 and CPBL 2020-2025 results

- **KBO**: `eng.koreabaseball.com/Schedule/Scoreboard.aspx?searchDate=YYYY-MM-DD` (robots.txt disallows only /Common/,
  /Help/, /Member/ and /ws/; the Korean site, which disallows everything, and the mobile site's /ws/ data calls were not
  used). One page per date: line scores (so regulation runs, innings and home half-innings batted are exact), park,
  start time, W/L/S pitchers (no starters). 2021: 720 regular + 12 post-season (incl. the 31 Oct first-place tie-break);
  2022: 710 regular + 16 post-season. Ten 2022 games (all games of 22 May and 1 Sep) show hits but no runs on the site
  and are left out. Exhibition (March) and All-Star games dropped. Cross-check: the same pages for 28 Mar-31 May 2023
  agree with the held Naver play-by-play rows in 228 of 228 games.
- **CPBL**: Flashscore results pages for 2020-2025 were already in the 17 Dec gap-fill cache
  (`audit_20261217/gap_fill/other_r4/raw/flashscore/`, fetched by a browser that never built or signed requests,
  labelled `robots_overridden_by_owner_2026-12-17`); nothing was re-fetched. Regular seasons complete every year (240,
  300, 300, 300, 360, 360) plus 4-10 play-off games; nine-inning line scores give regulation runs. Parser check against
  held rows: 1,202 of 1,202 single games agree (1,195 Flashscore 2015-2019 rows and the 7 independent Wikipedia 2020
  Taiwan Series games); doubleheaders cannot be paired on date and clubs alone and are excluded from the check.
- `load_extra_games()` returns them in games.parquet's schema (`gid` prefixes `kboeng:` and `fscpbl:`; park `t:<home>`).
  CPBL 2012-2014 and KBO 2021-2022 starters remain unavailable.

## 5. NPB starters

`npb.jp` game pages (no robots.txt; nothing disallowed), one per game, URL from the games table's official-calendar
gids: `/bis/<year>/games/s<date><no>.html` (2012-2025) and `/scores/2026/<mmdd>/<slug>/box.html` (2026). The first
pitcher listed for each club is the starter; lines give outs, batters faced, hits, walks, hit batsmen, strikeouts and
earned runs (2026 pages also runs and home runs; before 2026 home runs come from the page's home-run list).
Keys `npb:<club>:<name as printed>`; 2026 pages print some names longer, and are mapped to the unique same-club name
of earlier seasons when one is a prefix of the other. Coverage: 9,493 of 9,493 NPB games 2016-2026 (`results/coverage_asia_starters.csv`); 2012-2015 not fetched (the
pages exist; ~3,500 more requests if wanted). These are ACTUAL starters: NPB announces its 予告先発 the day before and
changes are rare, but no timestamped archive of the announcements was found, so the same small leak as MLB's actual
starters applies.

**Value** (`results/npb_starter_value_deviance.csv`, `results/npb_starter_value_coefficients.csv`). Walk-forward
Poisson GLM on NPB final runs with offset log(17 Dec model's out-of-time NPB mean × exposure); the features are the
OPPOSING starter's prior quality from his starts on EARLIER dates only (older seasons weighted 0.6 per season, shrunk
to the league with 180 outs / 6 starts): earned runs per 27 outs (`sp_ra`), FIP-type (13 HR + 3 (BB+HBP) − 2 K) per 27
outs (`sp_fip`), and outs per start (`sp_len`, how much of the game the bullpen pitches), all relative to the previous
season's league. Refitted each season on all earlier seasons from 2016; development 2018-2022 (4,230 games), test
2023-2026 (3,505). Deviance per team-game:

| Variant | Dev 2018-2022 | Test 2023-2026 |
|---|---:|---:|
| 17 Dec model (no NPB starters) | 2.29297 | 2.23569 |
| S0: level recalibration only | 2.29309 | 2.23571 |
| S1: + starter ERA-type | 2.28724 | 2.22872 |
| S2: + starter ERA- and FIP-type | 2.28071 | 2.22144 |
| **S3: + starter length** | **2.27752** | **2.21599** |

| Difference vs S0 | Dev (95% game bootstrap) | Test |
|---|---|---|
| S1 | −0.0059 (−0.0113 to −0.0004) | −0.0070 (−0.0122 to −0.0020) |
| S2 | −0.0124 (−0.0197 to −0.0050) | −0.0143 (−0.0208 to −0.0077) |
| S3 | −0.0156 (−0.0246 to −0.0058) | **−0.0197 (−0.0273 to −0.0118)** |

Fitted through 2025 (S3): +1.35% opponent runs per +1.0 FIP-type run per 9 innings above league (s.e. 0.17), −3.9% per
extra out the starter usually records (s.e. 0.4). For the request side: NPB's `Starting pitchers:` line would need
the names in npb.jp's printed form (or a name table); `load_asia_starter_lines()` gives the lines to build a rating
the same way as the MLB/KBO line-based starter rating.

## Files

| File | Contents |
|---|---|
| `features.py` | the MODEL agent's interface: portable helpers + table loaders (see its docstring) |
| `fetch_improve.py` | downloads with receipts (schedules, feeds, chadwick, wind, kbo, npb) |
| `build_improve.py` | private tables: probables, probables_clean, asia, asia_sp, coverage |
| `evaluate_data.py` | weather table + bearings, value tests (`value`, `npb`), probables summary |
| `record_pregame.py` | forward recorder of timestamped probables and forecasts (from 2027) |
| `tests/test_features.py` | 4 tests of the portable helpers and loaders (pass) |
| `results/` | coverage_*.csv, asia_crosscheck.csv, park_bearings.csv, weather_forecast_quality.csv, data_value_*.csv, npb_starter_value_*.csv, probables_vs_actual.csv (aggregates only; no per-game rows, no prices) |

Private (`~/sports_private_data/model_boost_2026_12_17/baseball/improve_data/`): `probables.parquet`,
`probables_clean.parquet`, `weather_pregame.parquet`, `extra_games.parquet`, `asia_starters.parquet`,
`asia_starter_lines.parquet`, `asia_crosscheck.csv`, and `raw/<source>/` with `receipts.csv` (URL, status, bytes,
SHA-256, UTC) for every request.

Notes: Retrosheet data are used under its notice ("The information used here was obtained free of charge from and is
copyrighted by Retrosheet..."). Nothing was committed.
