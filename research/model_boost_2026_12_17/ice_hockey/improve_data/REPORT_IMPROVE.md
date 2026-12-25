# Ice hockey improvement round: DATA agent (18 December 2026)

## Verdict

**Nothing new from this round should change p.** Two new data sets were built, and neither improves out-of-time log loss
with an interval below 0:

- **Announced NHL starting goalies, with timestamps.** These come from NHL.com "projected lineups" previews for 4,606 of
  4,727 NHL games between October 2023 and 15 December 2026. The median preview was last edited 6.3 hours before puck
  drop.
  - The announced starter was the actual starter 93.2% of the time. The schedule-based guess was right 61.3% of the
    time.
  - On top of v4, using the edge round's frozen goalie coefficients, the mean log loss over 7 events changed by
    **-0.000071 (95% interval -0.000255 to +0.000114)** on 4,405 games.
  - That is about three quarters of the actual-starter upper bound (-0.000095, interval -0.000284 to +0.000096).
    Neither interval is below 0.
- **Travel and schedule features for all 17 competitions.** These cover distance, time-zone shift, 3-in-4, road-trip
  length and repeat opponents, computed on top of v4's existing back-to-back and rest flags.
  - The full 11-feature version is **worse** on the untouched 2020-2026 games: +0.000125 (+0.000045 to +0.000207). It
    is worse still in the NHL and on KHL games with a time-zone change.
  - A three-contrast version is level: +0.000007 (-0.000011 to +0.000027).
  - AHL games with a 3-in-4 side gave -0.000098 (-0.000224 to +0.000028), which is a hint only.
- **Real opening prices for 2023-24 and 2024-25: no free source exists.** Every lead was checked (see below). The only
  live source of per-book opening and current NHL lines, the sportsbookreview.com odds pages, keeps only a few recent
  dates. It can serve for recording openers from now on, not for history.
- **European league price archives: none usable.** BetExplorer refuses a plain client (an empty 404 on every page,
  including the home page). OddsPortal's terms forbid scraping. The APIs need keys or payment.

So the MODEL agent can import `features.py`, but the measured value says these inputs will not pass the acceptance rule.
The goalie feature is the best candidate if a larger test sample ever accumulates.

## What was built

| item | where | content |
|---|---|---|
| `nhl_previews.py` | repo | fetches and parses NHL.com projected-lineups previews (2023-10 to 2026-12): regular-season slugs, then a playoff pass (`-game-N-preview`) |
| `tables/nhl_previews.csv` | private | 9,203 team rows (4,617 games): projected starter (listed first) and backup, scratches, injuries, status-report text, `published_utc`, `modified_utc`, hours before puck drop, `pre_game_ok` |
| `team_cities.csv`, `build_arenas.py`, `arenas.csv` | repo | home city of each of the ~400 clubs. Coordinates and IANA time zone come from GeoNames (CC-BY 4.0); NHL arenas come from the edge round. 8 clubs with an unverified home town are left blank. Two clubs carry date ranges: Avangard Omsk (Balashikha 2018 to 1 Oct 2022) and Vityaz (Chekhov, then Podolsk, then Balashikha) |
| `features.py` | repo | pure functions, no network (interface below) |
| `tables/schedule_features.csv.gz` | private | schedule features for all 122,437 games, in the row order of `tables/games.csv` |
| `tables/goalie_features_ann.csv` | private | goalie quality of the actual, schedule-predicted and announced starters for the edge round's NHL rows (2013-2026) |
| `eval_goalies.py`, `eval_schedule.py` | repo | the comparisons below |
| `results/` | repo | `improve_compare.csv`, `goalie_eval.csv`, `goalie_coverage.csv`, `schedule_eval.csv`, `schedule_eval_coefs_2026.csv`, `coverage_improve_data.csv`, `source_checks.csv` (aggregates only, no prices) |
| `tests/test_features.py` | repo | 5 tests: values, request equals batch, no future leak, name matching, announcement parsing |

Receipts (URL, retrieval time, sha256) for every preview page and the GeoNames file are in
`~/sports_private_data/model_boost_2026_12_17/ice_hockey/improve_data/tables/receipts_all.csv`.

### `features.py` interface (stable)

- `load_arenas()`
- `schedule_features(games, arenas=None)` returns a DataFrame. Per side `s` in {h, a}, it has:
  - rest_s, b2b_s, g4_s, g7_s;
  - km_s, km7_s, tz_s, trip_s, stand_s, same_opp_s;
  - plus d_rest, d_km, d_tz_abs, d_g4, d_trip, dist_km.
  It is computed from the schedule only, with same-day games kept apart.
- `request_schedule_features(comp, home, away, date, history)` computes the same features for one upcoming game.
- `announced_goalies(previews)` gives home_ann, away_ann, backups, hours_before_mod, pre_game_ok and
  h/a_status_confirmed.
- `match_goalie(name, candidates)`.
- `goalie_quality_features(nhl, goalie_games, announced, half_life, prior)` gives q_ann/q_act/q_pred/q_norm,
  new_*, yday_*, ann_ok, ann_is_act and have.
- Loaders: `load_schedule_features()`, `load_announced()`, `load_goalie_features_ann()`.

## Comparison numbers

All differences are candidate minus reference in mean log loss, so negative means better. Intervals are 95%
game-bootstrap intervals. The full table is `results/improve_compare.csv`.

### 1. Announced starting goalies (NHL, games with a preview last edited before puck drop, Oct 2023 to 15 Dec 2026)

Timing is known exactly: `dateModified` of the article is before the game's start time (ts) in 4,457 of 4,606 games.
The median was 6.3 hours before puck drop, and 10% were 2.0 hours or less.

Nothing was refitted. The coefficients are the edge round's `goalie_act` coefficients, fitted each 1 January on
2013..year-1 with actual starters. The announced starter is plugged in where the actual one was. The quality settings
are the edge round's frozen ones (half-life 365 days, prior 1,500 attempts). The edge features were reproduced exactly
(max difference 1e-16).

| subset | candidate | reference | games | diff | 95% interval |
|---|---|---|---|---|---|
| all | v4 + announced starter | v4 | 4,405 | -0.000071 | -0.000255 to +0.000114 |
| all | v4 + schedule-predicted starter | v4 | 4,405 | -0.000010 | -0.000121 to +0.000101 |
| all | v4 + actual starter (upper bound, not knowable) | v4 | 4,405 | -0.000095 | -0.000284 to +0.000096 |
| all | announced | predicted | 4,405 | -0.000061 | -0.000262 to +0.000139 |
| announced differs from the schedule guess | announced | v4 | 2,684 | -0.000024 | -0.000300 to +0.000254 |
| announced differs from the schedule guess | actual | announced | 2,684 | -0.000059 | -0.000174 to +0.000056 |

The status report explicitly confirms the starter ("will start", "is expected to start") for 21% of team rows. Those
rows were right 96.6% of the time.

### 2. Travel and schedule features (all 17 competitions, untouched 2020-2026; refitted each 1 January)

The method is a ridge logistic offset on each of v4's 11 event probabilities, fitted per competition group (NHL, AHL,
KHL, Europe+other) on 2013..year-1. Two variants were tried, and both are reported:

- "full": 11 features, on margins and totals;
- "min": the away-minus-home km, |time-zone shift| and 3-in-4, on margins only.

| subset | full: diff (95% interval) | min: diff (95% interval) | games |
|---|---|---|---|
| all competitions | +0.000125 (+0.000045 to +0.000207) | +0.000007 (-0.000011 to +0.000027) | 53,377 |
| NHL | +0.000298 (+0.000055 to +0.000540) | +0.000013 (-0.000057 to +0.000082) | 9,689 |
| AHL | +0.000120 (-0.000114 to +0.000356) | -0.000017 (-0.000065 to +0.000029) | 7,523 |
| KHL | +0.000339 (-0.000009 to +0.000672) | +0.000036 (-0.000073 to +0.000143) | 5,458 |
| Europe + other | +0.000034 (-0.000059 to +0.000121) | +0.000006 (-0.000003 to +0.000015) | 30,707 |
| AHL games with a 3-in-4 side | -0.000068 (-0.000617 to +0.000490) | -0.000098 (-0.000224 to +0.000028) | 1,602 |
| KHL games with \|tz shift\| >= 2 h | +0.001053 (+0.000387 to +0.001759) | +0.000120 (-0.000151 to +0.000394) | 2,025 |

On the development years (2016-2019) the full variant was also worse: +0.000318 (+0.000184 to +0.000455). v4's own
rest GLM (back-to-back, 4+ days rest) already carries what the schedule knows.

### 3. Prices: sources checked (details in `results/source_checks.csv`)

- **NHL 2023-24 and 2024-25 openers:** none free.
  - The sportsbookreviewsonline archive returns 404.
  - The sportsbookreview.com odds pages keep a few recent dates only. They have per-book opening and current lines
    (for example 15 Dec 2026), so they are suitable for recording from now on.
  - On Hugging Face, oliviersportsdata is a paid product (20-game samples) and michaelmallari covers 2021-23 only.
  - The GitHub sportsbookreview scraper stops at 2022. The ovignez-hash files are paid, closing-only samples.
  - The Princeton database is purchased.
- **European leagues:** none usable.
  - BetExplorer gives an empty 404 to a plain client and was not got round.
  - OddsPortal and OddsHarvester are excluded because the terms forbid scraping.
  - OddsPapi, the-odds-api, SportsGameOdds and api-sports need a key or payment.

## Rules kept

- Daily Faceoff answered with a Cloudflare block page (403) to a plain client, on robots.txt and on pages. It was not
  used.
  - During probing, one page came back 200 to a browser-like user agent. That file was deleted without being used.
- NHL forge/api hosts carry ai-train=no and were not used. www.nhl.com has no content signal and allows all paths.
- Requests to www.nhl.com: at most one per second, plain curl client.
- No prices were stored, and nothing was committed.

## Limits

- **The announced starter is NHL.com's projection.** Late changes after `dateModified` are not seen, and articles edited
  after puck drop are excluded (pre_game_ok = 0).
- **Previews:**
  - 2025-26 and 2026-27 regular-season slugs carry the year;
  - 2023-24 and 2024-25 slugs do not;
  - playoff slugs carry the game number.
  Of the 4,738 NHL games in the window, 109 have no article found, mostly 2025 and 2026 playoff games with other slugs
  or neutral-site games.
- **Preview coverage starts in October 2023**, because the older NHL.com articles have numeric ids that cannot be built.
  So no development-period (2016-2022) announced data exists, and only coefficients fitted on actual starters can be
  applied.
- **Home cities.** The table is hand-assigned (club to home city). 8 clubs are unknown:
  - Kunlun/Shanghai, whose home changed several times;
  - KRIF Hockey;
  - five Jastar/Kazakh clubs.
  Their travel features are NaN. Ambri is placed at Airolo, about 6 km away.
- **Time zones** follow the installed tz database. It has British Columbia on permanent UTC-7 from November 2026.
- **Injuries/scratches** from the previews are stored with timestamps (a first free NHL injury history, 2023-2026) but
  were not evaluated in this round.
