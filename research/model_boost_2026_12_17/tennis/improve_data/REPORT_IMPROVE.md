# Tennis improvement round, DATA agent (18 December 2026)

## Verdict

**Use the refreshed results. They are the largest gain available for tennis.** The test used 13,956 ITF matches played after the committed data stop (women's ITF after 3 May 2026, men's ITF after 10 June 2026). None of these matches was seen by any fitted parameter. On them, the best model's own pipeline was run twice: once with the refreshed match log and once with the committed (stale) one, which is what `best/predict_best.py` has today.

| family | fresh log loss | stale log loss | difference (95% match bootstrap) | Brier difference |
|---|---|---|---|---|
| games handicap | 0.57428 | 0.60164 | **−0.02735 (−0.03095, −0.02378)** | −0.01139 (−0.01283, −0.00992) |
| total games | 0.61063 | 0.61745 | **−0.00682 (−0.00867, −0.00504)** | −0.00282 (−0.00356, −0.00210) |

- **The acceptance test passes in scope.** Both families are better and neither is worse.
- **Outside ITF nothing changes.** No results were added below tour level other than ITF. Tour, Challenger and WTA 125 rows got only filled-in metadata (633 surfaces, some indoor flags and some exact dates), and these are off by default (see below).
- **No bet changes.** No betting rule was added or tried. The `bet` field stays as the model sets it; tennis has no passed rule.
- **The gain depends on keeping results current.** If results are refreshed weekly instead of daily, the handicap gain is −0.01735 (−0.02032, −0.01423) and the totals gain is −0.00527 (−0.00677, −0.00380). Two-thirds to three-quarters of the gain survives.

Full table, including men's and women's ITF separately and ratings-only: `results/improve_compare.csv`.

Breakdown of where the gain comes from (handicap log loss):

- **Ratings alone:** −0.0233.
- **v2 schedule/form features on the fresh log:** a further −0.0041. This is −0.0077 for men and −0.0006 (not significant) for women.
- **Men's ITF overall:** −0.0249 (−0.0295, −0.0204).
- **Women's ITF overall:** −0.0298 (−0.0353, −0.0242).

## What was done

### 1. Results brought up to date (the main gap in the requirements)

**Source.** Flashscore tournament results pages for ITF men's and women's singles. These are plain HTML pages, read from the match rows embedded in the page itself.

- `robots.txt` does not disallow these paths. Its crawl-delay of 5 s was respected.
- No feed endpoint, key, login or signed header was used.
- A 403, 429 or challenge page would have stopped the run. None happened: 1,239 requests, all HTTP 200.

**Coverage.** The crawl used the newest edition of every event base played in 2025-26, then walked down to the committed cut-off (`fetch_flashscore2.py`).

| | before | after |
|---|---|---|
| men's ITF, dense coverage to | 2026-06-10 | 2026-12-15 (rows to 2026-12-18) |
| women's ITF, dense coverage to | 2026-05-03 | 2026-12-15 (rows to 2026-12-18) |
| rows added | | 15,118 (men 7,358, women 7,760) |
| retirements / walkovers among them | | 727 / 69 |

Monthly volumes after the cut-off (`results/coverage_2026_by_month.csv`):

- **Men:** 633 to 1,577 rows a month.
- **Women:** 594 to 1,244 rows a month. This is against 1,100 to 1,670 before May.

**Gap still open.** Flashscore results pages carry main draws only, so ITF qualifying after the cut-off is missing. Some 2026 editions were also not reached: the walk stops at the first page without results.

**Checks against the committed table (`results/crosscheck_sources.csv`).** These use the 14,714 matches that appear complete in both sources:

- same winner: 99.73%
- same set scores: 99.02%
- same total games: 99.08%

**Player keys (`results/crosscheck_player_keys.csv`).** These cover 64,372 player slots:

- 63,056 matched exactly.
- 987 matched on a unique surname plus first initial.
- 1,329 were new players.

**Before the cut-off.** 2,100 Flashscore rows from before the cut-off match no committed row. They were counted but not added, because there a mismatch is more likely a name or date difference than a missing match.

**New rows enter like ESPN rows:** `date_kind MATCH`, known the day after the match. Deciders played as a 10-point match tiebreak are given status MTB, so they are left out of the fits.

### 2. Exact match dates (draw/order-of-play dates)

**Sources.**

- **Flashscore:** match days for 30,466 ITF rows.
- **TennisDB season lists:** 471 pages, robots allowed, 3 s delay.
  - These gave match dates for tour-level rows.
  - Its WTA player ids were not numeric, so the first parser read only 7,196 rows. The parser was fixed: 35,261 rows now match committed rows.

**How a TennisDB source was accepted.** A source is used, separately for main draw and qualifying, only if it reproduced ESPN's real dates on committed rows: n ≥ 100, at least 90% on the same day and at least 95% within a day.

- **Used:** the balldontlie-sourced WTA rows (97%), the unlabelled ATP rows (main draw, 93%), and Sackmann-sourced ATP main draws (96%).
- **Not used:** Sackmann-sourced qualifying (44% same day; these carry the tournament date). Sackmann WTA main draws were also not used (83% same day).

**Result.** 4,786 more tour rows have exact dates.

**Off by default.** `features.load_table(exact_dates=True)` moves exact-dated rows to `day = exact_day` and `known = +1` (+2 for TennisDB). It is off by default, so the 21-day rule is unchanged unless the model agent asks for it. It has not been scored.

### 3. Surface and indoor flags for every event

**Surface.** Rows that had no surface were filled only on safe grounds (`surface_basis`):

| basis | rows |
|---|---|
| TennisDB row | 561 |
| same event | 25 |
| same tournament name in another year | 47 |

- Women's tour qualifying went from 0.968 to 0.994 known.
- 3,604 rows are still unknown, mostly 2026 WTA 125, tour qualifying and wiki Challenger rows. For 2,409 of them, `surface_guess` holds the `../surfaces.csv` name-token lookup that predictions use for request text.
- That lookup was tested out of time (`results/surface_lookup_accuracy.csv`, lookup built from earlier years only). It is right 90-95% of the time for Challenger, tour and ITF events, and 83-89% for WTA 125. Because of that error rate it is **not** written to `surface`.
- Wikipedia's API answered with a rate-limit message. It was not retried and nothing from it is used.

**Indoor.** Known share for ITF rows went from 0.14 to 0.36 (men) and from 0.21 to 0.47 (women). Sources:

- the Flashscore event header ("hard (indoor)"; a plain surface is read as outdoor);
- the Flashscore venue key for earlier ITF editions in the same city (`results/indoor_by_name_flashscore.csv`; kept only when at least 90% of the city's editions agree);
- TennisMyLife event flags and same-name flags, as before.

A city key shared between an ITF venue and a tour or Challenger venue agrees with TennisMyLife on 63 of 75 cities. The differences are separate venues in the same city (for example Birmingham: an indoor ITF event and the grass tour event). That is why the Flashscore city key fills ITF rows only.

### 4. Retirement, injury and schedule signals (`features.py`)

**Per-player facts, from earlier matches only:**

- previous match retired, walkover given, or opponent retired;
- days since the last retirement, and retirements in the last 365 days;
- surface and indoor switches;
- consecutive weeks played;
- match minutes in the last 7 days;
- plus the event's indoor and carpet flags.

The new rows carry their RET/WO status, so these signals now reach December for ITF players. Leakage tests are in `tests/`.

**One pre-declared variant was tested once** on 2023-2026 (175,509 matches; `results/features_compare.csv`): the frozen v2 layer plus these facts, fitted on 2016-2022.

- Handicap: −0.00031 (−0.00039, −0.00022).
- Totals: +0.00002 (−0.00002, +0.00006).

The frozen coefficients are in `results/features_beta.json`, and `apply_v2_plus_new()` applies them. That test ran on the table before this session's indoor fills. The coefficients were not refitted, so the test stays touched once.

### 5. Point-by-point and serve/return statistics

**Match Charting Project** (9 files, CC BY-NC-SA 4.0, private copy):

- 100-775 charted matches a year per tour; Challenger/ITF only 0-85 a year (`results/coverage_mcp.csv`).
- That is under 1% of the table's matches, so it is not used as a feature.
- Tour-level serve/return points are already in the committed table (Sackmann) and in the stage-1 ratings.

**New ITF rows have no serve statistics**, since results pages have none. Stage 1 handles them like ESPN rows: no serve update.

## How to switch it on (other folders; not edited here)

Everything below is in this folder, and each file is under 1 MB:

- `state_2026-12-18_refreshed_live.csv.gz`: rating state with every result before 18 Dec 2026, in the format of `../state_*_live.csv.gz`.
- `recent_matches_refreshed.csv.gz`: per-player match log from 1 Aug 2026, in the format of `../edge/recent_matches.csv.gz`, plus surface, indoor, minutes and exact.
- `surface_dev_refreshed.csv.gz`: surface serve/return state at 18 Dec, in the format of `../edge/surface_dev.csv.gz`.
- `live_refreshed.json`: the snapshot entry (`date`, `file`, `ctx`, `players`, `rule`) for `params.json` → `snapshots`, and `coverage_end` for `params_v2.json`.

Steps for `best/predict_best.py`, or for the model agent's `predict_improved.py`:

1. Add the snapshot entry.
2. Point the v2 match log and surface_dev at the refreshed files.
3. Replace `coverage_end` with the strict one in `live_refreshed.json`.

To refresh later:

```
python3 -I fetch_flashscore2.py
OMP_NUM_THREADS=1 python3 -I build_table.py
OMP_NUM_THREADS=1 python3 -I export_live.py [LIVE]
```

Weekly keeps about 70% of the gain (above).

**`coverage_end()` in `features.py` is now strict by default.** It returns the last day with rows whose trailing 7 days hold at least half the group's 2025 weekly mean. Before the refresh, men's ITF showed 2026-12-09 under the old "last row" rule, because a trickle of a few rows a week continued after June. The strict rule gives 2026-06-10 there, so stale data no longer passes for fresh. `coverage_end(t, strict=False)` gives the old behaviour. The model agent imports `load_table`, `match_features`, `coverage_end`, `player_recent` and `LEVEL_GROUP`. Their names, arguments and columns are unchanged.

## Protocol notes

**The stale-vs-fresh comparison** (`compare_refresh.py`) was run three times as the crawl grew: 715, then 5,296, then 13,956 matches. It fits nothing and no choice was made from it. The weekly scenario was added before the last run.

**Scoring** is the same as `validate_best`:

- every P(margin > k) and P(total > k) with stale base p in (0.1, 0.9);
- the 2026 stage-2/3 fold (fitted on data known by 1 Jan 2026);
- the frozen v2 layer;
- 2,000 match-bootstrap resamples.

**Private files** are in `~/sports_private_data/model_boost_2026_12_17/tennis/improve_data/`:

- `table_improved.parquet`: committed rows plus extras plus 15,118 new rows.
- `row_extras.parquet`, `events.parquet`, `fs_rows.parquet`, `fs_schema_rows.parquet`, `compare_rows.parquet`, `build_receipt.json`.
- Raw pages with SHA-256 receipts in `raw/*_receipts.csv`. A summary is in `results/receipts_summary.csv`.

**For the coordinator to rule on.** `recent_matches_refreshed.csv.gz` is a per-player log of match results: opponent, day, games, retirement. It includes rows derived from Flashscore pages, as `../edge/recent_matches.csv.gz` does for the committed sources. If redistributing that log is not acceptable, keep it private and commit only the rating state, which holds derived numbers only.
