# Book-lines test set

**Current version through 15 December 2026 AEDT.** [Correction report](CORRECTIONS.md) covers the rebuilt exam, schedule crosswalk, testing and limitations. There are 3,559 rows across 716 cards, of which 778 rows are synthetic. [HELD_OUT.csv](HELD_OUT.csv) preserves 104 additional rows outside the verified window. The counts and results originally published on 17 December are retained below for reproducibility.

[BOOK_LINES.csv](BOOK_LINES.csv) holds one row for each supplied side of every logged card whose result is known. These are the lines the owner supplied in his requests, which come from sportsbooks. No price, odds or closing line is read or stored.

**This is the final exam for the model boost. Never fit, tune or select a model on it.** For each row, give p(side wins | decided) using only data from before the game.

## Rebuild

```
python research/model_boost_2026_12_17/book_lines/build.py        # offline, from committed files only
python research/model_boost_2026_12_17/book_lines/match.py --fetch  # optional: refresh MATCHES.csv (network + private gap-fill)
```

`build.py` writes BOOK_LINES.csv, [EXCLUDED.csv](EXCLUDED.csv) [DUPLICATES.csv](DUPLICATES.csv) and [HELD_OUT.csv](HELD_OUT.csv). It reads:

- [AHL_SCHEDULE.csv](AHL_SCHEDULE.csv) plus the reviewed early and late schedules linked in the correction report,

- the OneChat intake cards and outcomes (`research/one_chat/intake/*/CARDS.csv`, `PICKS.csv`, `outcomes/*/OUTCOMES.csv`);
- the archived owner requests (`archive/settled_minis_*/*/requests/*/EVENT.csv`, `CONTRACTS.csv`);
- the 16 December ZIP register (`research/audit_2026_12_16/logs/`);
- the numbered register P-001 to P-716, every logged view, through `research/audit_2026_12_16/actual/history/lines.csv`, with `research/data/GAME_PREDICTION_RANK_LOG.csv` for observed values, `actual/history_forecasts.csv` (the audit's own side parser and provider dates) and the "Scheduled start" lines in `prediction logs/`;
- [MATCHES.csv](MATCHES.csv), which holds the result-source matches written by match.py.

match.py takes candidate games from the 17 December gap-fill table, the MLB Stats API, NPB's official monthly schedules and ESPN scoreboards. Cards are matched within the reference date minus 4 days to plus 1 day. A match is accepted only when exactly one candidate's final score reproduces every logged full-game grade on the card.

- 157 of the 334 cards tried were matched (`accepted=1`).
- For another 20 cards, several games in a series reproduced the grades. There the earliest is kept as `accepted=2`. Its date is a lower bound and no score from it is used.
- KBO results could not be fetched. The site's robots file disallows everything and mykbostats returned 403, so nothing was attempted further.

## Columns

The requested columns are:

- `card_id`, `source_file`, `sport`, `competition`;
- `date`: the local game date;
- `home`, `away`, `neutral`: neutral is 1/0, and blank when unknown;
- `family`: one of HANDICAP, WINNER, TOTAL, PERIOD, TEAM_TOTAL, CORNERS;
- `subject`: the batting or scoring team for TEAM_TOTAL and for cricket PERIOD;
- `side`: one of HOME, AWAY, OVER, UNDER;
- `line`: signed as it applies to the side, and blank for WINNER;
- `period`, `endpoint`: as in `ml/one_chat_ops.ENDPOINTS` / `contracts_for`;
- `result`: one of WIN, LOSS, PUSH, VOID;
- `observed_value`: the count for totals, or the home margin for HANDICAP/WINNER;
- `card_p`: the card's stated probability for that side;
- `rank`.

The extra columns are:

- `side_team`: the team the side names;
- `standard`: 1 when the contract is in the owner's current format for that sport (see below);
- `contract`: the logged text;
- `date_basis`, `identity_basis`, `result_basis`;
- `synthetic_side`: 1 for the complement of a logged side;
- `cohort`: the register cohort;
- `source_ref`: the file and line number;
- `game_key`;
- `duplicates`: other card ids carrying the same line;
- `notes`: the register view and row id, any conflicts, and observed text.

## Historical counts before corrections

There are 3,666 rows from 741 cards and 738 games. All of them are 2026 games, from 29 July to 16 December.

| sport | CORNERS | HANDICAP | PERIOD | TEAM_TOTAL | TOTAL | WINNER | ALL |
|---|---|---|---|---|---|---|---|
| American Football | 0 | 42 | 0 | 0 | 44 | 2 | 88 |
| Australian Rules | 0 | 63 | 0 | 0 | 58 | 0 | 121 |
| Baseball | 0 | 362 | 0 | 36 | 412 | 118 | 928 |
| Basketball | 0 | 310 | 8 | 14 | 346 | 32 | 710 |
| Cricket | 0 | 0 | 144 | 158 | 0 | 5 | 307 |
| Ice Hockey | 0 | 64 | 0 | 14 | 122 | 84 | 284 |
| Rugby League | 0 | 42 | 0 | 0 | 44 | 1 | 87 |
| Rugby Union | 0 | 6 | 0 | 0 | 8 | 0 | 14 |
| Soccer | 160 | 16 | 272 | 116 | 330 | 17 | 911 |
| Tennis | 0 | 90 | 0 | 0 | 104 | 22 | 216 |
| ALL | 160 | 995 | 424 | 338 | 1468 | 281 | 3666 |

| sport | cards | rows | standard format | complement sides | with observed value | with card p |
|---|---|---|---|---|---|---|
| American Football | 20 | 88 | 86 | 6 | 42 | 28 |
| Australian Rules | 27 | 121 | 121 | 22 | 20 | 14 |
| Baseball | 184 | 928 | 892 | 211 | 166 | 282 |
| Basketball | 155 | 710 | 688 | 96 | 236 | 344 |
| Cricket | 68 | 307 | 186 | 56 | 19 | 90 |
| Ice Hockey | 56 | 284 | 270 | 49 | 56 | 172 |
| Rugby League | 19 | 87 | 86 | 10 | 4 | 24 |
| Rugby Union | 3 | 14 | 14 | 2 | 0 | 4 |
| Soccer | 157 | 911 | 762 | 301 | 166 | 271 |
| Tennis | 52 | 216 | 216 | 28 | 2 | 68 |
| ALL | 741 | 3666 | 3321 | 781 | 711 | 1297 |

**By year.** All 3,666 rows are from 2026: July 38, August 1,017, September 1,385, October 632, November 368, December 226. The logged cards start on 29 July 2026, so the set has no earlier years.

**Results.** WIN 1,839, LOSS 1,806, PUSH 12, VOID 9.

**Sources.** The numbered register gives 3,344 rows. The OneChat cards give 192. The ZIP register gives 130: 52 from the first export and 78 from the supplement.

## Historical date basis and usage notes

`date_basis` says how far the date can be trusted:

| date_basis | rows | meaning |
|---|---|---|
| AUDIT_LOCAL_DATE | 1,390 | provider-joined local date from the 16 Dec audit (not used for tennis) |
| MATCHED_* | 859 | result source matched by score (MATCHES.csv) |
| LOG_SCHEDULED_START | 255 | card's own "Scheduled start", converted to venue-local; agreed with 124/124 verified dates |
| REQUEST_SCHEDULED_START | 60 | owner request time converted to venue-local |
| REGISTER_SETTLEMENT_ORDER / REGISTER_GAP_PROVIDER | 154 | dates recorded in the register's settlement imports |
| MATCHED_*_SERIES_EARLIEST | 90 | the earliest of several same-series games that fit: a lower bound |
| REPORTING_DATE_UPPER_BOUND | 854 | the card's reporting date. On verified cards the game was that day 63% of the time, otherwise 1 to 4 days earlier (tennis up to 16). Use data only up to date − 4 days, or match on teams |
| NEIGHBOUR_CARD_REPORTING_DATE | 4 | P-320, which has no date; the date of the card next to it is used |

Other rules for using the file:

- **Side names.** Home/away follow the provider where `identity_basis` is AUDIT_*, MATCHED_*, ZIP_*, ONECHAT_* or ARCHIVED_REQUEST_EVENT. TITLE_@ takes the second-named team as home. TITLE_VS takes the first-named team as home, which may not be the real home side (neutral venues are not flagged). `side_team` always names the team the side refers to.
- **Standard format.** `standard=1` means the owner's current format: full game, or the soccer first half, total goals and total corners, or cricket first-innings 20/50-over totals and runs at over 5 or 6.
- **Non-standard rows.** `standard=0` covers rows such as:
  - non-cricket team totals;
  - soccer handicaps and 90-minute winners;
  - hockey regulation totals;
  - basketball first halves;
  - The Hundred 25- and 100-ball lines;
  - Test and second innings;
  - cricket match winners.

  Score only what your model's endpoint matches.
- **Complement sides.** `synthetic_side=1` rows (781) are the other side of a logged line. The result is flipped, and pushes and voids are carried over. No complement is made for winner lines in sports that can draw or tie (soccer, cricket, rugby, AFL, NFL, and KBO/NPB/CPBL baseball) or for soccer handicaps. When you count independent bets, use one side per line.
- **Batting first.** `subject=BATTING_FIRST` (cricket, 46 rows) means the card named no team: the line is the first innings of the match, whichever team batted.
- **Hockey ±0.5.** Hockey lines supplied as ±0.5 or ML are stored as WINNER, including OT/SO.

## Historical deduplication and checks

[DUPLICATES.csv](DUPLICATES.csv) lists 513 dropped copies. 508 of them carry the same result as the row that was kept. The order of preference is OneChat card, then ZIP register, then register cohort (rank log, analyst, legacy, research-only).

- **Linked copies.** Register cards tagged with an owner request (P-686 to P-716) are merged with their OneChat card.
- **Within one card.** Repeated views of the same card (for example the six parallel chats under P-662) collapse to one row per line and side.
- **Across cards.** Two different cards are merged only when both dates are firm and the results agree. Otherwise both are kept and the notes say so. Same-teams series games, such as P-296 and P-317, stay separate.
- **The five disagreements.** All five are register rows for P-705 and P-709, where the register graded the match's first innings and the owner's request named a team. The OneChat grade on the owner's wording was kept.

Every row was checked against the observed value or the matched final score. None of the 711 rows with an observed value disagrees with its logged grade, which also confirms the side parsing on those rows.

## Excluded (EXCLUDED.csv, 216 logged rows)

| reason | rows |
|---|---|
| prop, double chance, draw, BTTS-type or other non-family markets | 81 |
| team corners / most corners | 31 |
| result not known in the register (UNRESOLVED 27, UNATTAINABLE 12) | 39 |
| tennis sets markets | 13 |
| non-standard period totals (quarters, first five innings, sets, 10/15 overs) | 12 |
| families PLAYER / BTTS / OTHER | 25 |
| ZIP supplement: Tubello–Teichmann date conflict and India–Sri Lanka "Strikers" (unresolved) | 8 |
| team named in the line not identifiable against the card's teams | 5 |
| no sport/competition (reserved slots) | 2 |

Not included at all:

- Archived requests with no card and no result in the repository: 20261118…-G0004 and G0007, MINI202611257E4F4FBD-G0001 and G0010, and MINI20261129T0949A-G0002.
- Cycle-attempt test cards.

## Limits

The cards come from the owner's choices of games and are not a random sample of betting markets. Many rows sit in the same game (a handicap and a total, or both sides of a line). Rows on one game are not independent.

- **Uneven quality.** Older register rows were parsed from free text. Titles with "vs" leave the home side uncertain, and 854 rows have only an upper-bound date.
- **Cohorts.** The research-only and legacy cohorts are kept, because they are still owner-supplied lines. Filter on `cohort` if you want only the rank-log and OneChat lines.
