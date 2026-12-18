# American football (NFL) bulk stats, seasons 2021-2025 plus 2026 to date (retrieved 6 December 2026)

## Sources and audit answers (ml.source_audit, run before each host/path type; log in AUDIT_LOG.csv)
| source | host | claude_agent | script (bulk reader) | used? |
|---|---|---|---|---|
| nflverse/nfldata data/*.csv (file names from the repository's DATASETS.md) | raw.githubusercontent.com | NO_RULES_FILE | NO_RULES_FILE | yes |
| ESPN Australia /nfl/game/_/gameId, /nfl/boxscore/_/gameId | www.espn.com.au | ALLOWED | BLOCKED (robots.txt: `anthropic-ai`, GPTBot, ChatGPT-User Disallow: /) | **no** (see below) |
| NFL.com game pages | www.nfl.com | ALLOWED | ALLOWED | no: box scores are loaded client-side (only linescore and game leaders are in the HTML), and the NFL terms forbid robots/spiders that harvest information for any commercial purpose |
| www.espn.com, site.api.espn.com, sports.core.api.espn.com, footballdb.com | | RULES_UNKNOWN | RULES_UNKNOWN | no (refusal) |
| pro-football-reference, nflverse release files on github.com | | refused by owner rules | | no |

**Why no ESPN box scores:** ESPN's robots.txt disallows the `anthropic-ai` token (Anthropic's bulk/crawler token) for the whole site. Claude-User (a person-initiated single page fetch) is not named, so the
claude_agent column reads ALLOWED, but this job is a scripted bulk download of ~1,700 game pages. The repository's own audit module defines bulk downloads as the SCRIPT reader (all eight agent tokens must be
permitted; see ml/source_audit.py and ml/bulk_history.py), and for that reader ESPN is BLOCKED. ESPN was therefore not used.

## Tables (data/)
- games.csv: every game 2021 to 2026-12-05 (REG + playoffs): scores, overtime, rest days, roof, surface, temp, wind, QBs, head coaches, referee, stadium, source ids (gsis, pfr, espn, ...).
  Betting columns were dropped by name before the file was stored or read: away_moneyline, home_moneyline, spread_line, away_spread_odds, home_spread_odds, total_line, under_odds, over_odds
  (see SANITIZED.csv; RECEIPTS.csv keeps the sha256 of the original body, raw/ holds only the sanitized body).
- teams.csv (season x team), standings.csv (season x team: W/L/T, points, SoS/SoV, seed, playoff result), draft_picks.csv, draft_values.csv (pick value charts, not prices), trades.csv.
- coaches.csv: derived from games.csv head-coach columns (season, team, coach, games coached).
- Every row: competition=NFL, season, the source's game/team/player id, source_url.

## Coverage
| table | competition | season | rows | first date | last date |
|---|---|---|---:|---|---|
| games.csv | NFL | 2021 | 285 | 2021-09-09 | 2022-02-13 |
| games.csv | NFL | 2022 | 284 | 2022-09-08 | 2023-02-12 |
| games.csv | NFL | 2023 | 285 | 2023-09-07 | 2024-02-11 |
| games.csv | NFL | 2024 | 285 | 2024-09-05 | 2025-02-09 |
| games.csv | NFL | 2025 | 285 | 2025-09-04 | 2026-02-08 |
| games.csv | NFL | 2026 | 180 | 2026-09-09 | 2026-12-03 |
| standings.csv | NFL | 2021 | 32 |  |  |
| standings.csv | NFL | 2022 | 32 |  |  |
| standings.csv | NFL | 2023 | 32 |  |  |
| standings.csv | NFL | 2024 | 32 |  |  |
| standings.csv | NFL | 2025 | 32 |  |  |
| standings.csv | NFL | 2026 | 32 |  |  |
| teams.csv | NFL | 2021 | 32 |  |  |
| teams.csv | NFL | 2022 | 32 |  |  |
| teams.csv | NFL | 2023 | 32 |  |  |
| teams.csv | NFL | 2024 | 32 |  |  |
| teams.csv | NFL | 2025 | 32 |  |  |
| teams.csv | NFL | 2026 | 32 |  |  |
| draft_picks.csv | NFL | 2021 | 259 |  |  |
| draft_picks.csv | NFL | 2022 | 262 |  |  |
| draft_picks.csv | NFL | 2023 | 102 |  |  |
| draft_picks.csv | NFL | 2024 | 257 |  |  |
| trades.csv | NFL | 2021 | 280 | 2021-03-17 | 2021-11-02 |
| trades.csv | NFL | 2022 | 303 | 2022-03-08 | 2022-11-01 |
| trades.csv | NFL | 2023 | 271 | 2023-01-31 | 2023-10-31 |
| trades.csv | NFL | 2024 | 265 | 2024-03-13 | 2024-11-05 |
| trades.csv | NFL | 2025 | 317 | 2025-03-01 | 2025-11-04 |
| trades.csv | NFL | 2026 | 63 | 2026-02-26 | 2026-04-17 |
| coaches.csv | NFL | 2021 | 34 | 2021-09-09 | 2021-12-19 |
| coaches.csv | NFL | 2022 | 35 | 2022-09-08 | 2023-01-01 |
| coaches.csv | NFL | 2023 | 35 | 2023-09-07 | 2023-12-23 |
| coaches.csv | NFL | 2024 | 32 | 2024-09-05 | 2024-09-09 |
| coaches.csv | NFL | 2025 | 32 | 2025-09-04 | 2025-09-08 |
| coaches.csv | NFL | 2026 | 32 | 2026-09-09 | 2026-09-14 |

## Not covered and why
- Player and team box scores (player_game_stats, team_game_stats): no permitted bulk source. ESPN blocked for the bulk reader (above); NFL.com box scores are not in the page HTML and its terms restrict automated harvesting; pro-football-reference and nflverse releases refused; other hosts RULES_UNKNOWN.
- Rosters 2021-2026: nfldata rosters.csv ends with 2019 (data/rosters.csv is empty for 2021+). Per-season rosters now live only in nflverse GitHub releases (refused).
- draft_picks.csv: the source has 2021, 2022, 2024 complete and 2023 partial (102 picks); 2025 and 2026 drafts are not in the file.
- 2026 games after 2026-12-05 are excluded (season to date).

## Licence / terms seen
nfldata (Lee Sharpe / nflverse) publishes no licence in its README; treat as research use with attribution. NFL.com terms quoted above.

Total folder size: 2.6M.

## Extra fields (12 Dec 2026)
Checked every saved raw file (raw/nfldata/*.csv.gz, raw/probe/*): each nfldata column is already in data/*.csv, so there are no raw-only statistics to add. The betting columns of nfldata games.csv (spread, moneylines, totals lines, odds) were removed before the raw file was stored and stay out. The probe folder holds documentation / empty stubs plus one NFL.com game-center page (2025 week 1, probe of the terms) that is deliberately not tabled: the NFL terms restrict automated harvesting (see the audit answers above) and only the linescore and leaders are in its HTML. No file in data/ was changed; a copy of the earlier data/ is in `data_prev_extra_1212/`.
