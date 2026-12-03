# v30.0 implementation: the improvements from the audit of 3 December 2026

**MDS-2026.12.03-v30.0 · CR-2026.12.03-R1 · P-2026.12.03-v30.0 · SEL-2026.12.03-v6 · SCV-2026.12.01-v22 (unchanged).**
Owner order of 3 December 2026: "implement all of the improvements". Source: [the audit](../audit_2026-12-03-1/AUDIT_REPORT.md)
(§8 lists the changes). This page says, for every recommendation, what was built, what was built differently and why, and what
was not built and why. Three recommendations conflict with standing owner rules, so they were not built; the conflict is stated
here rather than resolved silently.

## What was built

| Audit item | What v30.0 does | Where |
|---|---|---|
| 7. The repository computes the centre | `one-chat prepare` builds a **data pack** for every game from the repository's history and freezes the **repository reference** (TEAM-CENTRE-v2 through SR-KIT-v30.0) into CONTRACTS.csv as `baseline_p`, with recipe, history date and team sample in `baseline_id`. `register-requests` publishes DATA_PACK.csv beside the request, so cards can cite it. No reference where a name cannot be matched exactly or a side has fewer than five earlier games | [ml/data_pack.py](../../../ml/data_pack.py), [ml/one_chat_ops.py](../../../ml/one_chat_ops.py) |
| 8. Fix the centre | TEAM-CENTRE-v2: the additive form with a ten-game shrink for points sports (walk-forward on 2,783 NBA games: Brier 0.2134, margin slope 1.05, totals bias −0.10, against 0.2211 and slope 1.76 for v1's average form); goal and run sports keep v1's average form; the league average is the current season's once it holds 150 games | `centre_v2` in ml/data_pack.py |
| 11. A daily data pack | Season, last-5/10/20 scoring for and against, games, rest days, back-to-back, league average, the reference centre and every line's reference probability, in CHAT_PACKET.md and DATA_PACK.csv. A pack older than three days is marked STALE | ml/data_pack.py |
| 2. Shrink before ranking | RANK-v6 calibrates each favoured side: q = 0.5 + 0.74 (p − 0.5), or q = a + 0.40 (p − a) on a line with 30 settled rows and win rate a. Both factors are least-squares estimates from settled results (SE 0.23 and 0.36) | [ml/rank_v6.py](../../../ml/rank_v6.py), [RANK_V6_TABLES.csv](../../one_chat/RANK_V6_TABLES.csv) |
| 3. Rank less | A 0.58 floor on q; no pick is a valid card; one pick per driver (margin, score, corners); a line with an unmeasured absence is never ranked | ml/rank_v6.py |
| 5. Stop ranking where the record is worst | A record-based rule rather than a named list: a sport, or sport and family, whose top-two picks won under half on 25 or more is suspended. It suspends American football (15 of 42), rugby league (18 of 40), Australian rules handicaps (12 of 25) and totals (15 of 33). Tennis totals (24 of 47) are not below half and stay | RANK_V6_TABLES.csv `SUSPENDED` |
| 12. Fix the kit shapes, with accuracy tests | SR-KIT-v30.0: ice-hockey regulation ties weighted to the measured share (NHL 0.208 against 0.167 from independent Poisson; weight 1.3119 on 1,741 finals) and NFL margins of 3 and 7 set to their measured 14.2% and 8.3% (816 games). A row without the new columns prices exactly as v24.15. The v24.15 kit is kept byte for byte in `ml/kit/legacy/`, and `kit verify` re-runs each receipt with the kit it names. Tests compare the kit with the learning store | [ml/kit/sr_kit.py](../../../ml/kit/sr_kit.py), [kit/v30.0](../../external/kit/v30.0/), [ml/tests/test_v30_0.py](../../../ml/tests/test_v30_0.py) |
| 13. One page for the chat | [Brief v30.0](../../external/ONE_CHAT_BRIEF_v30.0.md): 2,177 words against 3,331, forecasting steps first, then the block, then the format checks the drop linter already enforces | research/external |
| 15. A real freeze | FREEZE-v2: no statistical, selection, kit or card-format change until 100 RANK-v6 picks have settled; proposals run as shadows | CORE §8, [amendment](../../external/EVALUATION_PLAN_v29.0_AMENDMENT_2026-12-03.md) |
| 6, 16. Measure the goal | `audit-metrics` runs after every import (prompt 4) and adds RANK_V6_REPLAY.csv; `one-chat score` already reports the card-minus-reference Brier difference, which now has a frozen reference to read. The registered statistic is unchanged | [ml/audit_metrics.py](../../../ml/audit_metrics.py), prompt 4 |
| 18. Close hypotheses | Six v30.0 hypotheses registered with one stop rule (100 RANK-v6 picks or 26 weeks); H-NODIR and H-AVAIL-CHAT marked superseded | [HYPOTHESIS_REGISTER](../../../HYPOTHESIS_REGISTER.md) |
| Sources (§5) | RotoWire removed from the permitted pregame lists and moved to the rejections (it is a fantasy site, prohibited by SOURCES §1.4); the r.jina.ai proxy rows marked NOT PERMITTED (SRC-ALT-v3 never works round a refusal); Open-Meteo's API replaced by MET Norway in the checklists (it refused every AI reader); StatMuse moved from first source to one permitted provider. New upload lists `PREGAME_SOURCES_<SPORT>_v30.0.csv` | SOURCES.md, RESEARCH_PROTOCOL.md, research/source_routes, research/external/sources |

In-sample replay on the record (an upper bound, because the constants were estimated on it): RANK-v6's row rules keep 216 of the
490 historical top-two picks with a stated probability, which won 69.0% (62.5% to 74.8%) at a mean calibrated chance of 0.660;
the 244 below the floor won 52.0% and the 30 in suspended cells 33.3%.

## Review fixes before release (Codex review of PR #21)

- **The hockey reference counted the deciding goal twice.** The NHL history holds final scores, which include the overtime or
  shootout goal, and the kit's hockey engine adds that goal again. The hockey centre is now built from regulation scores. Walked
  forward over 334 NHL games, the reference gives Over 5.5 0.543 against 0.557 observed and Over 6.5 0.438 against 0.440 (before
  the fix: 0.568 against 0.539 and 0.463 against 0.438). Fixed before any request used the reference, so nothing frozen changes.
- **The retired five-lane loader** compared a pinned v24.15 kit with the current kit. It now verifies a v24.15 pin against the
  byte-identical copy in `ml/kit/legacy/`. No retained event was affected.

## Built differently from the audit, and why

- **The shrink factor.** The audit suggested about 0.4, read from the slope of rows stated below 0.65. That subset is selected on
  p, which biases the slope down. The registered factor for lines without an anchor is the least-squares estimate on every
  favoured row of the supplied-line era: 0.74. The anchored-line factor (0.40) is estimated separately.
- **A large gap from the line (audit 4) became a large gap from the repository reference.** UNSUPPORTED_DEPARTURE compares the
  card with the frozen sporting-data reference, not with the supplied line.
- **Earlier requests (audit 1) became depth, not time.** THIN_RESEARCH keeps a card without its decisive facts out of the
  picks, and the data pack supplies most of those facts before research begins. Research is never cut short.
- **The capped judgement move (audit 9)** is enforced in ranking (a line moved more than 0.06 from the reference without a
  MEASURED basis is not ranked), not by refusing the card: research still moves the forecast its way.

## Not built, and why

| Audit item | Why not |
|---|---|
| D1. Record the price of each line and the closing price | Standing owner rule (4 November 2026): forecasts never refer to bookmakers, odds, lines or prediction markets, including a closing-line evaluation |
| D2 (b). The supplied line as the prior; a warning when the centre is far from the line | Same rule. The framework stays market-blind (option a); the reference is built from results only |
| 1. Send requests three to six hours earlier | Standing owner rule (30 October and 15 November 2026): research is never rushed, there is no pre-start cutoff, and earlier request times are not to be proposed. Replaced by the depth rule above |
| D3. Rank only named competitions | Standing owner rule: one model per sport, never gated to a named competition. The reference exists wherever the history does; ranking is gated by sport-level record and research depth instead |
| 10. A player-value table | The repository holds no player-level minutes or impact data (the learning store's availability rows carry statuses only). Not invented. Until it exists, an UNMEASURED absence keeps a line out of the picks |
| 8 (part). Rest and back-to-back in the centre | The repository's own study found no out-of-sample gain for NBA back-to-backs (Brier 0.2043 against 0.2037, PARAMETERS); rest is given to the chat as a fact instead |
| 11 (part). Owner-run scripts fetching official feeds | Changing who counts as a reader under SRC-ALT-v3 is an owner decision about access rules; the store is refreshed by the existing LEARN-v1 ingest. A pack built from stale history is marked STALE |
| 12 (part). Soccer rho, first-half share, baseball starter, AFL travel, NCAAB row | Soccer rho moved held-out Brier by −0.0001 (measured null); the starter and travel enter through the chat's sized research; no NCAAB or AFL history is held to fit a row |
| 17. Prune unused code and move the archive out | 49 modules outside the one-chat path are still CLI commands with tests, and the archive holds the immutable evidence that hashed reports and links point to. Deleting either needs a decision per module; the contradicting source rows and the superseded brief were retired instead |
| Access lists expired 17 and 22 November | Not refreshed in bulk: SRC-CYCLE-v2 asks each site live at the moment of use, so an expired list cannot open a refused site |

## Unchanged

The registered statistic and all its constants, every sealed card and rank (each card keeps the ranker of its request time),
the custody rules, ML-SEP-v1 (the reference is arithmetic on public results, not a fitted or promoted model), the card format
and every historical record.

## Tests

`ml/tests/test_v30_0.py` (14 tests): the legacy kit's identity and receipts, v30.0 receipts, unchanged pricing where the new
columns are empty, the hockey tie share against the learning store, NFL key margins, parameter files refused across versions,
exact name resolution, no same-day or later games in a pack, stated reasons instead of guesses, the two centre forms, the pinned
RANK-v6 table, the ranker cut-over date, calibration, the floor, one pick per driver, and the four exclusions.
`ml/tests/test_audit_metrics.py` covers the descriptive tables.
