# Rugby league: improvement round, DATA agent (18 December 2026)

## Verdict

Two new data sets pass the best model's own gate on the score model (at least 0.001 lower log loss on development
years and not worse on test years). Neither adds anything to the Betfair price.

* **Super League final-17 team lists (new)** pass the gate on handicap/margin.
  * Source: 2,087 RLP match pages, 2016-2026.
  * Margin log loss, development 2018-2022: **-0.0329 (-0.0458 to -0.0196)**.
  * Test 2023-2026: **-0.0048 (-0.0160 to +0.0067)**.
  * The gain is there in every year from 2018 to 2025. In 2026 it is +0.003, an interval that includes 0.
  * For NRL the same features remain worth nothing (test -0.0011, interval -0.0083 to +0.0057), which matches the
    best agent's earlier result.
  * NRLW has no development years. On test it shows -0.0128 (-0.0299 to +0.0054).
* **Weather at kick-off from NOAA ISD station observations (new, 2014-2025, timing documented)** passes the gate on
  totals for NRL and Super League.
  * "Rain during the game" (`game_wet`):
    * NRL: development -0.0031, test -0.0044 (-0.0105 to +0.0018).
    * Super League: development -0.0055, test **-0.0164 (-0.0259 to -0.0066)**.
  * "Rain in the 24 h before kick-off" (`pre_wet`) is known before kick-off:
    * NRL: development -0.0009, just short of the gate, and test **-0.0052 (-0.0097 to -0.0009)**.
    * Super League: development -0.0020, test -0.0051.
  * On the same NRL 2022-2026 games, ISD did at least as well as the NRL.com weather field that the best model uses:
    * Development: ISD `pre_wet` -0.0061 and `game_wet` -0.0051, against -0.0019 for NRL.com.
    * Test: all three are about 0.
* **Against the Betfair price (NRL+NRLW), nothing passes.**
  * Weather `pre_wet` against the 1-minute total price, test: -0.0045 (-0.0127 to +0.0038).
  * Final-17 `d_out` against the 1-minute handicap price, test: -0.0012 (-0.0045 to +0.0021).
  * So p (market-anchored) should stay as it is. Only p_model can use these features.
* **NRL.com team-list articles 2012-2026 were parsed. Treat every one as possibly updated.**
  * 1,434 articles, matched to 2,424 games.
  * Their 1-17 equals the final 17 in 86-94% of NRL games (2020-2026) and 74-94% (2014-2018). So they are
    effectively late or final lists, not the Tuesday state.
  * No value is claimed for them as Tuesday information.
* **NRLW team lists 2018-2026** now come from three sources: RLP final 17, the NRL.com match centre and NRL.com
  articles.
  * They cover all 295 games.
  * The match-centre 17 agrees with RLP in 72-100% of team lists. The differences are mostly name changes.
* **Super League prices: no free source that may be used was found.** For the reasons, see the last section.

The MODEL agent decides whether to use these features. They change no committed model by themselves. They are not
used for any betting rule.

## Comparison numbers (results/data_compare.csv)

Log-loss differences are "with feature" minus "best score model". A negative number is better. The 95% intervals
come from a game-day bootstrap. The coefficients are walk-forward: those for year Y are fitted on earlier years only.
The harness is the best agent's `validate_best._walk/_eval`, which is read and never modified.

| Data | Pool, family | Development | Test | Gate |
|---|---|---|---|---|
| Final 17, all five features | SL margin | 2018-22 (757): -0.0329 (-0.0458, -0.0196) | 2023-26 (691): -0.0048 (-0.0160, +0.0067) | **pass** |
| Final 17, regulars out (`d_out`) | SL margin | -0.0250 (-0.0362, -0.0132) | -0.0030 (-0.0117, +0.0063) | **pass** |
| Final 17, continuity (`d_cont`) | SL margin | -0.0175 (-0.0278, -0.0073) | -0.0039 (-0.0112, +0.0033) | **pass** |
| Final 17, all five features | NRL margin | 2017-22 (1174): -0.0005 (-0.0076, +0.0065) | 2023-26 (849): -0.0011 (-0.0083, +0.0057) | fail |
| Final 17, all five features | NRLW margin | none (too few games) | 2024-26 (187): -0.0128 (-0.0299, +0.0054) | no development |
| ISD `game_wet` (observed) | NRL total | 2016-21 (986): -0.0031 (-0.0080, +0.0018) | 2022-25 (792): -0.0044 (-0.0105, +0.0018) | **pass** |
| ISD `pre_wet` (before kick-off) | NRL total | -0.0009 (-0.0056, +0.0041) | -0.0052 (-0.0097, -0.0009) | fail (development -0.0009) |
| ISD `pre_wet` + `game_wet` | NRL total | -0.0028 (-0.0082, +0.0028) | -0.0049 (-0.0114, +0.0012) | **pass** |
| ISD `game_wet` | SL total | 2016-21 (843): -0.0055 (-0.0136, +0.0027) | 2022-25 (463): -0.0164 (-0.0259, -0.0066) | **pass** |
| ISD `pre_wet` | SL total | -0.0020 (-0.0118, +0.0079) | -0.0051 (-0.0133, +0.0035) | **pass** |
| ISD rain mm, wind, temperature | NRL total | -0.0025 (-0.0061, +0.0010) | -0.0000 (-0.0050, +0.0050) | **pass**, but no test gain |
| ISD `pre_wet` + `game_wet` | NRLW total | none | 2024-25 (93): -0.0241 (-0.0511, -0.0037) | no development |
| NRL.com rain or wet ground (best's input), same games | NRL total | 2022-23 (338): -0.0019 | 2024-26 (380): -0.0005 | as in best |
| ISD `pre_wet`, same games | NRL total | -0.0061 (-0.0124, +0.0002) | -0.0004 (-0.0096, +0.0083) | |
| ISD `pre_wet` against the Betfair 60/1-min total price | NRL+NRLW | -0.0004 / -0.0022 (in-sample) | -0.0028 (-0.0072, +0.0016) / -0.0045 (-0.0127, +0.0038) | fail (development) |
| NRL.com wet against the Betfair 60/1-min total price | NRL+NRLW | -0.0007 / -0.0003 | -0.0098 (-0.0175, -0.0021) / -0.0040 | as in best |
| Final 17 `d_out` against the Betfair 60/1-min handicap price | NRL+NRLW | -0.0005 / -0.0006 | -0.0014 / -0.0012 (intervals include 0) | fail |

The walk-forward coefficients as of 2025 are:
* Totals, NRL: -3.3 points for `pre_wet` and -4.9 for `game_wet`.
* Totals, Super League: -4.4 for `pre_wet` and -6.9 for `game_wet`.
* Margin, Super League, per unit of each feature:
  * about -0.5 points for each regular out (a spine regular counts double);
  * -1.0 for each spine regular out (on top of that);
  * +0.4 to +1.1 for each new spine player (2023-2026 fits);
  * +7 to +9 for `d_exp` (2023-2026 fits);
  * +10 to +12 for `d_cont`.

How to read these signs:
* The `d_` features are home minus away. `d_exp` is the difference in mean earlier games divided by 50. `d_cont`
  is the difference in players kept from the previous game divided by 17.
* The positive coefficient on new spine players is a conditional effect next to the other four features. It is not
  a benefit of having new spine players.

## What was built (all from free public sources; raw data private, with receipts)

| Table (private folder `~/sports_private_data/model_boost_2026_12_17/rugby_league/improve_data/`) | Rows | Source |
|---|---:|---|
| `rlp_players_private.csv` / `rlp_pages_private.csv`: final 17 (players, jersey numbers, positions), referee, local kick-off | 5,061 games: NRL 2,629, SL 2,087 (2016-26), NRLW 295, Origin 39, women's Origin 11 | rugbyleagueproject.org match pages. The NRL pages are read from the best agent's cache; 2,432 new pages were fetched. |
| `tl_articles_private.csv`, `tl_players_private.csv`, `tl_named_private.csv`, `tl_games_private.csv`: NRL.com team-list, late-mail and squad-announcement articles | 1,434 articles; 2,424 games matched; 2,245 compared with the final 17 | NRL.com topic index (`/news/topic/team-lists/?page=N`) plus NRL.com's sitemap (named in its robots.txt) for the years the index misses |
| `nrlcom_mc_private.csv`, `nrlcom_mc_players_private.csv`: NRLW match centre (team lists with positions, officials, weather and ground fields) | 295 NRLW games 2018-2026 | NRL.com draw and match-centre data (same paths as best/nrlcom.py) |
| `nrlw_teamlists_private.csv`: NRLW lists from all three sources | 590 team lists | as above |
| `kickoffs_private.csv`: UTC kick-off per game | 5,503 games | NRL.com startTime (NRL 2021-26, NRLW). Otherwise the RLP local time plus the venue time zone (agrees with NRL.com within 15 minutes in 94-100% of games). For 444 Super League games with no page, an assumed time by weekday, flagged. |
| `weather_games_private.csv`: rain before and during the game, temperature and wind at kick-off | 4,234 games with a wet/dry flag during the game, 2014-2025 | NOAA ISD through the NCEI access data service (stations in `isd_stations.csv`; nearest long-record station first, within 50 km). The flag combines precipitation (AA1/AA2), manual present weather (MW1) and, from about 2021, automated present weather (AW1). |
| `nrlcom_weather_private.csv`: NRL.com rain or wet ground (timing undocumented) | 1,418 games | best agent's NRL.com file plus this round's NRLW match centre |

Committed in this folder:
* The code.
* `venues.csv`: coordinates and time zones of 112 grounds.
* `isd_stations.csv`.
* `results/`:
  * `coverage.csv`: counts by pool and season.
  * `data_compare.csv`.
  * `teamlist_vs_final.csv`.
  * `nrlw_teamlists.csv`.
  * `kickoff_check.csv`.
  * `weather_agreement.csv`.
  * `receipts_summary.csv`: 5,630 requests (www.nrl.com 2,084, rugbyleagueproject.org 2,432, ncei.noaa.gov 1,037,
    bulk.meteostat.net 77). 5,629 returned 200, and none was refused.
* No price, odds or player name is committed.

## For the MODEL agent: `features.py` (pure functions, no network)

The keys are RLP `match_id` values, the same as `model.load_table()`.

* `weather_table()` returns `WEATHER_COLS` plus `nrlcom_wet`.
* `lineup_table()` returns final-17 features computed walk-forward from earlier games only:
  * per side: `out_reg`, `out_spine`, `new_spine`, `exp17`, `cont17`, `n_hist`;
  * home-minus-away: `d_out`, `d_spine`, `d_new_spine`, `d_exp`, `d_cont`;
  * use only rows with `n_hist >= 3` on both sides.
* `teamlist_table()` gives the NRL.com article list against the final 17. Every row is possibly updated.
* `game_features()` joins all of the above.
* `AVAILABLE` says when each column is known relative to kick-off.
* Live helpers that turn a request into features:
  * `info_weather(text)`: the Weather line becomes `game_wet`, `pre_wet`, `ko_temp` and `ko_wspd`.
  * `recent_final17(team_key, date)`, `lineup_from_names(history, names)` and `experience_from_names(names, date)`:
    a request's Lineups line becomes `out_reg`, `cont17` and `exp17` (spine terms are not available from names
    alone).
* `tests/test_features.py` checks the interface.

Things to watch:
1. No station weather exists for 2026. ISD and Meteostat both end in late 2025 or early 2026 as of December 2026.
   `nrlcom_wet` covers NRL and NRLW in 2026, but its timing is undocumented.
2. `game_wet` is observed during the game. At prediction time it stands in for a same-day forecast, so its measured
   value is an upper bound. `pre_wet` is genuinely known before kick-off.
3. Final 17s are known about an hour before kick-off. A request made before then has only the named squad.
4. 444 Super League games (mostly 2014-15) have assumed kick-off times. Those times are within 60 minutes of the true
   time in 76% of games where a page exists.

## Sources tried and not used

* **Open-Meteo, NASA POWER and the NOAA global-hourly file path.** Their robots files disallow AI agents
  (`BLOCKED_FOR_AI`), so they were not used. The NCEI access-services path is allowed and is what was used.
* **Meteostat bulk.** It is allowed, but its files carry precipitation only from mid-2022 and condition codes only
  from 2019. It was tried first and replaced by ISD, its upstream; the code is in `weather.py` and its output is kept
  separately.
* **Super League prices.**
  * Betfair's free data hub covers Australian and New Zealand markets only.
  * aussportsbetting is behind a bot check (403, from the earlier round).
  * oddsportal's archive is disallowed by robots and served encoded.
  * GitHub "datasets" are oddsportal scrapes, which would be copies of a blocked site.
  * OddsPapi needs an account key.
  * Nothing was fetched from any of these.
* **NRL.com team-list history.**
  * The topic index and the sitemap have holes: few NRL articles for 2017 and 2019 (sitemap months 2018/03-08 and
    2019/04-08 are missing), and no Tuesday version history at all.
  * The widget's "Last updated" time is after kick-off on the pages checked, and 2016-2018 "updated" articles carry
    "Final team:" notes.
  * The Tuesday state therefore cannot be recovered. Start recording it every Tuesday, as REQUIREMENTS.md says.

## Re-running

```
python teamlists_nrlcom.py fetch; python teamlists_nrlcom.py fetch_extra; python teamlists_nrlcom.py parse
python rlp_lineups.py fetch NRLW,W_ORIGIN,ORIGIN 2014 2026; python rlp_lineups.py fetch SL 2016 2026; python rlp_lineups.py parse
python nrlcom_mc.py fetch 161 2018 2026; python nrlcom_mc.py parse
python kickoffs.py; python isd.py plan; python isd.py fetch; python isd.py fetch 2025 2019 2019; python isd.py build
python tl_join.py; python nrlw_lists.py; PYTHONDONTWRITEBYTECODE=1 python evaluate.py; python coverage.py
```
Everything is cached, so a re-run fetches nothing new. Use at most 2 processes, OMP_NUM_THREADS=1. Nothing was
committed.
