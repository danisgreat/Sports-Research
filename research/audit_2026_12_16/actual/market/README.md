# Price evidence and retrospective comparisons

The [849-reference index](records.csv) contains **zero verified bookmaker closes**. A missing comparison says only that this review could not establish one. References include repeats, drafts and unused identifiers. This folder is for post-event checking only. Nothing goes into training, a forecast, a formal benchmark file or settlement.

## What was observed

The [inventory](inventory.csv) identifies 399 text files or archive members by hash. The scan covers the reference source files, 11 combined logs, five unique delivered ZIPs, intake and draft files, settled minis and two historical benchmark ledgers. The numeric and price-term search produces candidates, including false positives from model percentages and hypothetical decimal returns. It cannot rule out every unlabelled number, image or inaccessible external link.

[Historical notes](historical.csv) distinguish eight logged bookmaker contexts from seven approximations or ranges. P-035 cites a different total. P-071 has two match winner quotes and a qualitative selection, with no issued numeric probability or fully verified retirement rules. Three-way prices, a single side, a different threshold and a bare handicap are insufficient to reconstruct a two-sided price pair.

For the 16 US basketball and NHL fixtures, [source records](sources.csv) identify ScoresAndOdds event detail pages found through dated scoreboards. Away and home labels and both final scores had to agree with the prior score checks. Captures took place **after play**. The private extraction contains 2,080 observed price rows. It separates two sources of evidence.

- The historical movement feed has 1,434 dated observations before scheduled starts. Quote timestamps are from the page. The feed names neither an individual bookmaker nor the operator's official open or close. Spreads and totals generally show only one side at a timestamp. Missing opposite prices were left blank.
- Comparison tables have 646 named-book observations without quote timestamps. The [paired table](paired.csv) has 145 complete same-book pairs matching 27 supplied markets, across 16 fixtures. These are untimed examples. They cannot establish pregame availability. Listed prices were never mixed across books, lines or times.

Only exact supplied labels are paired. A spread requires opposite signed thresholds. Totals require an over and under at one threshold. A mixed spread and moneyline request remains separate. A half-point spread was not automatically replaced by a winner market. The normalised probabilities divide each observed implied probability by the sum of the two. Operator-specific rules remain unverified.

## Four NHL games

The [diagnostic](diagnostic.csv) compares one home-side probability per game to the first and last available pre-schedule movement records, retaining the same four NHL moneylines in each view. Mean squared errors were 0.271498 for the archive's reported probabilities, 0.277384 for the earliest feed observations and 0.278600 for the latest. These are four retrospectively identified games with incomplete custody. Some movements may postdate an original forecast. They provide no prospective advantage, closing-line or return evidence.

## Reproduction

Run `python -m research.audit_2026_12_16.actual.market.build` and then `python -m research.audit_2026_12_16.actual.market.screen`. The first command uses cached event captures and retrieves missing pages only through the repository source checks. The second screens stored text and computes the descriptive comparison. Raw quotes, source bodies and screened text remain private in `~/sports_private_data/audit_20261216/actual/market`. The private prices.csv records fixture, family, side, line, American price, book, timing, timestamp, source and mapped outcome ID. The earlier scoreboard files remain in the sibling one_chat_captures directory. No closing benchmark should be imported from this report.
