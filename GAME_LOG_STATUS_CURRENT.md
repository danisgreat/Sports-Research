<!-- BEGIN CURRENT RESEARCH QUEUE -->
# Current canonical research queue

**Generated current queue (STATE-v1, 2026-11-08).** The live values (next canonical ID, the active mini and its open cards, frozen league-day events without a settlement, ledger and store counts) are generated from the records in [CURRENT_STATE](CURRENT_STATE.md) by `python -m ml state`, and a test keeps them current. The rest of this file is the preserved status history and the canonical register; where its dated text differs from the generated block, the generated block is current.

**Next canonical ID: P-717.** Every requested event is retained, regardless of calibration: first as a local working card in the authorised mini, then canonically through verified prompt-4 retention import (which may precede prompt-3 settlement under RETAIN-v1). No card is written to the active combined log directly. *(Clarified 2026-10-12, audit R10: the earlier wording "go directly to the active combined log" described retention, not a bypass of local staging.)* Canonical IDs identify retained cards; performance certification and live/late timing are separate labels.
Active Combined Log: `prediction logs/PREDICTION_LOG_COMBINED_11.md`.
Freeze: none (custody is the git history of `main`, CURRENT_RULES §9). The last control manifest is `archive/controls/CONTROL_MANIFEST_2026-10-09-3.md`. Current authority: CURRENT_STATE.md, METHOD.md and CURRENT_RULES.md.


## Current settlement and canonical import · 29 November 2026 (P-704 to P-716)

Chat minis `MINI202611257E4F4FBD`, `MINI20261129FROS7B21` and `MINI20261129T0949A` (pulled from `origin/forecast-seals` and `origin/card-drops`, with the owner-supplied running logs) settled, audited, archived byte-exact at [archive/settled_minis_2026-11-29/](archive/settled_minis_2026-11-29/README.md), and imported into [Part 11](prediction%20logs/PREDICTION_LOG_COMBINED_11.md) as **P-704 to P-716** (13 events, 54 contract rows: 26 WIN, 26 LOSS, 2 UNRESOLVED on P-705 L2). Not imported: 7E4F4FBD G0001 and G0010 (NO_FORECAST) and T0949A G0002 (no card bytes; retained pending the original card). Highest canonical ID **P-716**; next **P-717**; reserved **P-518–P-522** unchanged. 13 deep loss reviews (`DLR-2026-11-29-001`–`013`). [Settlement](research/verification/mini_import_P-704_P-716_2026-11-29-1/SETTLEMENT.md), [Audit](research/verification/mini_import_P-704_P-716_2026-11-29-1/AUDIT_REPORT.md), [Import report](research/verification/mini_import_P-704_P-716_2026-11-29-1/CANONICAL_IMPORT_REPORT.md).

## Previous settlement and canonical import · 23 November 2026 (P-697 to P-703)

GitHub mini `20261120-495CEEB69E9540938CF6A7DAA7B546B4` (pulled from `origin/forecast-seals` and `origin/card-drops`) settled, audited, archived byte-exact at [archive/settled_minis_2026-11-22/20261120-495CEEB69E9540938CF6A7DAA7B546B4/](archive/settled_minis_2026-11-22/20261120-495CEEB69E9540938CF6A7DAA7B546B4/README.md), and imported into [Part 11](prediction%20logs/PREDICTION_LOG_COMBINED_11.md) as **P-697 to P-703** (7 distinct events, 30 contract rows, 0 UNRESOLVED; every key in the mini has an ID). Highest canonical ID **P-703**; next **P-704**; reserved **P-518–P-522** unchanged. 9 deep loss reviews (`DLR-2026-11-22-011`–`019`) appended to `research/deep_loss/DEEP_LOSS_REGISTER.csv`. [Settlement](research/verification/mini_import_P-697_P-703_2026-11-22-2/SETTLEMENT.md), [Audit](research/verification/mini_import_P-697_P-703_2026-11-22-2/AUDIT_REPORT.md), [Import report](research/verification/mini_import_P-697_P-703_2026-11-22-2/CANONICAL_IMPORT_REPORT.md).

## Previous settlement and canonical import · 22 November 2026 (P-686 to P-696)

GitHub mini `20261118DA6D9F6251746B979F5895FA` (pulled from `origin/forecast-seals` and `origin/card-drops`) settled, audited, archived byte-exact at [archive/settled_minis_2026-11-22/20261118DA6D9F6251746B979F5895FA/](archive/settled_minis_2026-11-22/20261118DA6D9F6251746B979F5895FA/README.md), and imported into [Part 11](prediction%20logs/PREDICTION_LOG_COMBINED_11.md) as **P-686 to P-696** (11 distinct events, 46 contract rows, 0 UNRESOLVED; non-card keys `G0004` superseded draft and `G0007` no-card request consume 0 IDs). Highest canonical ID **P-696**; next **P-697**; reserved **P-518–P-522** unchanged. 10 deep loss reviews (`DLR-2026-11-22-001`–`010`) appended to `research/deep_loss/DEEP_LOSS_REGISTER.csv`. [Settlement](research/verification/mini_import_P-686_P-696_2026-11-22-1/SETTLEMENT.md), [Audit](research/verification/mini_import_P-686_P-696_2026-11-22-1/AUDIT_REPORT.md), [Import report](research/verification/mini_import_P-686_P-696_2026-11-22-1/CANONICAL_IMPORT_REPORT.md).


## Current historical sweep and terminal dispositions ·9 November 2026

The [full sweep](research/verification/historical_gap_resolution_2026-11-09-1/REPORT.md) and [empty current sporting-settlement queue](research/verification/historical_gap_resolution_2026-11-09-1/OPEN_ITEMS.csv) supersede earlier P126/P418 open-item instructions. P126 ranks 2/4 and P537 rank 4 are UNATTAINABLE, terminal non-sporting closures. P418 is CLOSED_NO_RECOVERED_ISSUED_CONTRACT / NO_SCORED_TRIAL, preserving contradictory old issuance summaries. P523 rank 5 is CLOSED_UNDEFINED_PROPOSITION / NO_SCORED_TRIAL. No missing field becomes a sporting void. P126 winner/Over 2.5 retain conditional historical WIN labels. [Exact five dispositions](research/verification/historical_gap_resolution_2026-11-09-1/SOURCE_EXHAUSTION_CLOSURES.csv).

54 missing labels recovered; 72 distinct legacy view rows replace lossy aggregates; four P157 no-action labels and all diagnostic rows stay excluded from scored summaries. Reserved P518–P522, issue-time/lineage/operator limits and absent ML-ready features remain disclosed historical limitations, not invented eligible forecasts. The nine permanently closed contracts below are unchanged. Highest P638 / next P639; no new ID.

## Current permanent closure ·9November2026

The owner permanently closed P003R3, P100R4, P102R4, P104R4, P121R4, P123R4, P341R3 and P630R1/R6 as UNATTAINABLE / COMPLETELY_RESOLVED / DO_NOT_RETRY. These nine rows are no longer unresolved, retryable or scorable. [Exact registry](research/historical_resolution/PERMANENT_CLOSURES.csv), [dated closure](research/verification/historical_closure_2026-11-09-1/OWNER_CLOSURE.md), [earlier two-item queue, now closed above](research/verification/historical_closure_2026-11-09-1/OPEN_ITEMS.csv). HighestP638 / nextP639 unchanged. This supersedes earlier open-corner snapshots; original log bytes and other grades remain unchanged.

## Current historical repair ·9November2026

HighestP638 / nextP639. [Historical report](research/verification/historical_resolution_2026-11-09-1/REPORT.md) and [all160 prior queue rows reconciled](research/verification/historical_resolution_2026-11-09-1/BACKLOG_RECONCILIATION.csv) supersede the earlier queue snapshot for the named keys only. P272 retains Osaka–Siniakova; its later Geelong–Carlton original is P638, not a Fremantle fixture. Shifted raw138–160 aliases bind chronologically to existingcanonical139–161; no duplicate outcome or new ID for a copy. P370/P415 are same-event administrative references, not distinct trials.

P596SaryarkaML andP598Huima−8.5 are LOSS under validated revision2. Missing contracts and per-row source/grade changes are in [ROW_REVISIONS](research/historical_resolution/ROW_REVISIONS.csv), with R1–R12 and triggered deep-loss reviews appended to Part9. Original Part1–8 bytes unchanged. Non-scorable/no-action rows remain such, never invented wins/losses. [Current unresolved sporting/identity items](research/verification/historical_resolution_2026-11-09-1/UNRESOLVED_SPORTING_ITEMS.csv) and [provenance/independence limits](research/verification/historical_resolution_2026-11-09-1/CERTIFICATION_LIMITS.csv) are authoritative for this repair. Other original probabilities and issue strata remain literal.

## Earlier settlement/import snapshot ·9November2026 R3

P623–P637 are now retained in Part9; P584's sporting result is terminal. Two frozen NBA bundles have settlement feedback. See [R3 implementation](research/verification/framework_change_2026-11-09-3/IMPLEMENTATION.md), [readback](research/verification/framework_change_2026-11-09-3/CANONICAL_READBACK.csv) and [honest unresolved queue](research/verification/framework_change_2026-11-09-3/UNRESOLVED_POST_IMPORT.csv). Historical statuses below are dated snapshots, superseded only where a named revision says so. Active mini20261109R3NEXT, zero newcards, nextlocalG0001. P518–522 still reserved.

## Combined Log rollover — 2026-10-17T02:17:38+11:00

Active destination: [Part 8](prediction%20logs/PREDICTION_LOG_COMBINED_8.md); Part 7 closed after 2,078,770 bytes / 51 originals P-550–P-600. Highest P-600 / next P-601 and reserved P-518–P-522 unchanged; zero IDs consumed. Pending P-584, terminal evidence and execution/learning repair queues continue at their exact existing dispositions. [Rollover custody, both queues and readback](research/verification/combined_rollover_2026-10-17/README.md). This dated navigation update supersedes earlier active-part snapshots only; no forecast, settlement, training or model change.


| ID | Event | Tracking alias | Status |
|---|---|---|---|
| **P-523** | Oriente Petrolero vs The Strongest — retained October 1 card | `TMP-20261001-BOLCOPA-OPE-STR` | HISTORICAL_RESEARCH_IMPORT |
| **P-524** | KT Wiz @ Kia Tigers — retained October 1 card | `TMP-20261001-KBO-KT-KIA` | HISTORICAL_UNCALIBRATED_RESEARCH_IMPORT |
| **P-525** | Chunichi Dragons @ Hiroshima Toyo Carp — Game 25 | `TMP-20261001-NPB-CHU-HIR-G25` | IMPORT_WITH_DATED_UNCALIBRATED_QUALITATIVE_ANALYSIS |
| **P-526** | Hanwha Eagles @ Samsung Lions — October 1, 2026 | `TMP-20261001-KBO-HAN-SAM` | LIVE_OBSERVED_UNCALIBRATED_QUALITATIVE |
| **P-527** | Hapoel Tel Aviv vs Real Madrid — October 1, 2026 | `TMP-20261002-EUR-HTA-RMA` | HISTORICAL_UNCALIBRATED_RESEARCH_IMPORT |
| **P-528** | Grand Rapids Griffins @ Cleveland Monsters — October 2, 2026 | `LOCAL-P528-GR-CLE-20261002` | HISTORICAL_UNCALIBRATED_RESEARCH_IMPORT |
| **P-529** | Philadelphia Flyers @ New Jersey Devils — October 1, 2026 | `TMP-20261002-NHL-PHI-NJD` | HISTORICAL_RESEARCH_IMPORT_LIVE_CLAIM_IN_LATER_SUMMARY |
| **P-530** | Philadelphia Phillies @ Atlanta Braves — NL Wild Card Game 3 | `TMP-20261002-MLB-PHI-ATL-G3` | HISTORICAL_LATE_UNCALIBRATED_RESEARCH_IMPORT |
| **P-531** | Indiana Fever @ Las Vegas Aces — First Round Game 3 | `TMP-20261002-WNBA-IND-LVA-G3` | HISTORICAL_LATE_UNCALIBRATED_RESEARCH_IMPORT |
| **P-532** | Tasmania JackJumpers vs Melbourne United (NBL27, Round 3) | `TMP-20261001-NBL-TAS-MEL` | HISTORICAL_INTAKE_NO_FORECAST_ISSUED |
| **P-533** | KIA Tigers @ LG Twins (KBO League 2026, Regular Season) | `TMP-20261003-KBO-KIA-LG` | HISTORICAL_UNCALIBRATED_RESEARCH_IMPORT |
| **P-534** | Sydney Roosters vs Newcastle Knights (NRL 2026, Grand Final) | `TMP-20261004-NRL-SYD-NEW-GF` | HISTORICAL_UNCALIBRATED_RESEARCH_IMPORT |
| **P-535** | Panathinaikos AKTOR vs Vikos Falcons (Greek Basket League 2026-27, Round 1) | `TMP-20261004-GBL-PAO-VIK` | HISTORICAL_UNCALIBRATED_RESEARCH_IMPORT |
| **P-536** | FC Bayern München vs EWE Baskets Oldenburg (easyCredit BBL 2026-27, Round 4) | `TMP-20261004-BBL-BAY-OLD` | HISTORICAL_UNCALIBRATED_RESEARCH_IMPORT |
| **P-537** | Kyrgyzstan vs Lebanon (International Friendly, FIFA Window) | `TMP-20261004-INT-KGZ-LBN` | HISTORICAL_UNCALIBRATED_RESEARCH_IMPORT |
| **P-538** | NHL — Florida Panthers @ Los Angeles Kings | `LOCAL-20261007-P-538` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-539** | TENNIS / ATP MASTERS 1000 SHANGHAI — Aleksandar Kovacevic vs Matteo Berrettini | `LOCAL-20261007-P-539` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-540** | TENNIS / ATP MASTERS 1000 SHANGHAI — Adrian Mannarino vs Nikoloz Basilashvili | `LOCAL-20261007-P-540` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-541** | TENNIS / ATP MASTERS 1000 SHANGHAI — Mattia Bellucci vs Yi Zhou | `LOCAL-20261007-P-541` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-542** | BASKETBALL / AUSTRALIA NBL — Adelaide 36ers vs Melbourne United | `LOCAL-20261007-P-542` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-543** | BASEBALL / JAPAN NPB — Hiroshima Toyo Carp @ Hanshin Tigers | `LOCAL-20261007-P-543` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-544** | BASEBALL / KOREA KBO — Doosan Bears @ LG Twins | `LOCAL-20261007-P-544` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-545** | BASEBALL / KOREA KBO — Hanwha Eagles @ Kiwoom Heroes | `LOCAL-20261007-P-545` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-546** | Samsung Lions @ KT Wiz — KBO — 2026-10-07 | `LOCAL-20261007-P-546` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-547** | NC Dinos @ SSG Landers — KBO — 2026-10-07 | `LOCAL-20261007-P-547` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-548** | Busan KCC Egis vs Daegu Korea Gas Corporation Pegasus — Korea KBL — 2026-10-07 | `LOCAL-20261007-P-548` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-549** | Foshan Nanshi vs Guangxi Hengchen — China League One — 2026-10-07 | `LOCAL-20261007-P-549` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-550** | ICE HOCKEY / NHL — Edmonton Oilers @ Anaheim Ducks — 2026-10-07 (Anaheim) | `LOCAL-20261008-P-550-NHL-EDM-ANA` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-551** | TENNIS / ATP MASTERS 1000 SHANGHAI — Adolfo Daniel Vallejo vs Valentin Royer — 2026-10-08 | `LOCAL-20261008-P-551-ATP-SHANGHAI-VALLEJO-ROYER` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-552** | BASKETBALL / AUSTRALIA NBL27 — Cairns Taipans vs Brisbane Bullets — 2026-10-08 | `LOCAL-20261008-P-552-NBL-CNS-BRI` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-553** | Kobe Storks vs Chiba Jets — B.PREMIER — 2026-10-08 | `LOCAL-20261008-P-553-BP-KOB-CHJ` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-554** | Nagasaki Velca vs Shinshu Brave Warriors — B.PREMIER — 2026-10-08 | `LOCAL-20261008-P-554-BP-NAG-SHI` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-555** | TENNIS / ATP SHANGHAI MASTERS — Vít Kopřiva vs Zizou Bergs — 2026-10-08 | `LOCAL-20261008-P-555-ATP-SHA-KOP-BER` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-556** | TENNIS / ATP SHANGHAI MASTERS — Cameron Norrie vs Dalibor Svrčina — 2026-10-08 | `LOCAL-20261008-P-556-ATP-SHA-NOR-SVR` | HISTORICAL_IMPORT_UNCALIBRATED_ORIGINAL_STATE_PRESERVED |
| **P-557** | BASEBALL / KBO — KIA Tigers @ NC Dinos — 2026-10-09 | `LOCAL-20261009-P-557-KBO-KIA-NC` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-09 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-558** | BASEBALL / KBO — LG Twins @ Lotte Giants — 2026-10-09 | `LOCAL-20261009-P-558-KBO-LG-LOTTE` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-09 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-559** | BASEBALL / KBO — Samsung Lions @ SSG Landers — 2026-10-09 | `LOCAL-20261009-P-559-KBO-SAMSUNG-SSG` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-09 · TOP2_SPLIT · RANK1_UNSTABLE |
| **P-560** | BASKETBALL / NBL — Illawarra Hawks vs Tasmania JackJumpers — 2026-10-09 | `LOCAL-20261009-P-560-NBL-ILL-TAS` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-09 · TOP2_SPLIT · RANK1_UNSTABLE |
| **P-561** | SOCCER / Chinese Super League — Qingdao Hainiu vs Beijing Guoan — 2026-10-09 | `LOCAL-20261009-P-561-CSL-QHA-BGU` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-10 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-562** | ICE HOCKEY / Czech Tipsport Extraliga — HC Oceláři Třinec vs Mountfield HK — 2026-10-09 | `LOCAL-20261009-P-562-TELH-TRI-MHK` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-10 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-563** | BASKETBALL / Finland Korisliiga — KTP Basket Kotka vs Tampereen Pyrintö — 2026-10-09 | `LOCAL-20261009-P-563-KOR-KTP-PYR` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-10 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-564** | BASEBALL / KBO — NC Dinos @ Hanwha Eagles — 2026-10-10 | `LOCAL-20261010-P-564-KBO-NC-HAN` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_SPLIT · RANK1_UNSTABLE |
| **P-565** | BASKETBALL / NBL — South East Melbourne Phoenix vs Melbourne United — 2026-10-10 | `LOCAL-20261010-P-565-NBL-MEL-SEM` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-566** | BASKETBALL / NBL — Perth Wildcats vs New Zealand Breakers — 2026-10-10 | `LOCAL-20261010-P-566-NBL-NZL-PER` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-567** | Soccer / Germany Bundesliga — FC Augsburg vs FC Bayern Munich — 2026-10-10 | `LOCAL-20261010-P-567-BUNDESLIGA-FCA-FCB` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-568** | Basketball / German easyCredit BBL — NINERS Chemnitz vs FC Bayern Munich — 2026-10-10 | `LOCAL-20261010-P-568-BBL-CHE-FCB` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-569** | Soccer / Netherlands Eredivisie — Go Ahead Eagles vs Sparta Rotterdam — 2026-10-10 | `LOCAL-20261010-P-569-EREDIVISIE-GAE-SPA` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-570** | Ice hockey / Finland Liiga — HIFK vs KalPa — 2026-10-10 | `LOCAL-20261010-P-570-LIIGA-HIFK-KALPA` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_SPLIT · RANK1_UNSTABLE |
| **P-571** | Ice Hockey / NHL — Minnesota Wild @ Florida Panthers — 2026-10-10 | `LOCAL-20261010-P-571-NHL-MIN-FLA` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_SPLIT · RANK1_UNSTABLE |
| **P-572** | Baseball / Korea KBO — KT Wiz @ Samsung Lions — 2026-10-11 | `LOCAL-20261011-P-572-KBO-KT-SAM` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-573** | Baseball / Korea KBO — Lotte Giants @ KIA Tigers — 2026-10-11 | `LOCAL-20261011-P-573-KBO-LOT-KIA` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-574** | BASKETBALL / JAPAN B.LEAGUE PREMIER — SeaHorses Mikawa @ Kyoto Hannaryz — 2026-10-11 | `LOCAL-20261011-P-574-BPREMIER-MIK-KYO` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-575** | BASKETBALL / AUSTRALIA NBL — Cairns Taipans @ Illawarra Hawks — 2026-10-11 | `LOCAL-20261011-P-575-NBL-CNS-ILL` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_ALL_WON · RANK1_UNSTABLE |
| **P-576** | BASKETBALL / JAPAN B.LEAGUE PREMIER — Sendai 89ers @ Tokyo Sunrockers — 2026-10-11 | `LOCAL-20261011-P-576-BPREMIER-SEN-TOK` | IMPORTED_UNCALIBRATED · FINAL_SETTLED_2026-10-11 · TOP2_SPLIT · RANK1_UNSTABLE |
| **P-577** | TENNIS / ATP Shanghai Masters — Alexander Bublik vs Brandon Nakashima — 2026-10-11 | `LOCAL-20261011-P-577-ATP-SHA-BUB-NAK` | IMPORTED_UNCALIBRATED · SETTLED_SPORTING revision-1 2026-10-13 / TOP2_SPLIT / OPERATOR_UNKNOWN / NOT_CERTIFIED · RANK1_UNSTABLE |
| **P-578** | BASKETBALL / NBA Preseason — Dallas Mavericks @ Houston Rockets — 2026-10-11 | `LOCAL-20261011-P-578-NBAPRE-DAL-HOU` | IMPORTED_UNCALIBRATED · SETTLED_SPORTING revision-1 2026-10-13 / TOP2_ALL_WON / OPERATOR_UNKNOWN / NOT_CERTIFIED · RANK1_UNSTABLE |
| **P-579** | BASKETBALL / Liga ACB — La Laguna Tenerife @ UCAM Murcia — 2026-10-11 | `LOCAL-20261011-P-579-ACB-LLT-UCM` | IMPORTED_UNCALIBRATED · SETTLED_SPORTING revision-1 2026-10-13 / TOP2_ALL_WON / OPERATOR_UNKNOWN / NOT_CERTIFIED · RANK1_UNSTABLE |
| **P-580** | Ice hockey / Czech Tipsport Extraliga · Motor České Budějovice vs Bílí Tygři Liberec · 2026-10-11 (venue date) | `CZE-ELH:2026-27:179863:2026-10-11` | IMPORTED_UNCALIBRATED / SETTLED_SPORTING / TOP2_ALL_WON / RANK1_UNSTABLE / LATE_START_UNVERIFIED / revision-1 / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| **P-581** | SOCCER / Denmark 3F Superliga 2026–27 · Brøndby IF vs Lyngby BK · 2026-10-11 | `DEN-SUPERLIGA:2026-27:DBU-556151:2026-10-11` | IMPORTED_UNCALIBRATED / SETTLED_SPORTING / TOP2_SPLIT / RANK1_UNSTABLE / LATE_START_UNVERIFIED / revision-1 / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| **P-582** | SOCCER / English Premier League 2026–27 · Liverpool FC vs Manchester City · 2026-10-11 (venue date) | `EPL:2026-27:ESPN-401879264:2026-10-11` | IMPORTED_UNCALIBRATED / SETTLED_SPORTING / TOP2_ALL_WON / RANK1_UNSTABLE / BUFFERED_ACTUAL_START_NOT_VERIFIED / revision-1 / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| **P-583** | BASEBALL / Korea KBO 2026 regular season · KT Wiz @ Samsung Lions · 2026-10-12 | `KBO:2026:REGULAR:20261012KTSS0` | IMPORTED_UNCALIBRATED / NO_FORECAST_WITH_TERMINAL_RESULT / SOURCE_CONFLICT_OPEN / LATE_START / revision-1 / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| **P-584** | Soccer / Mexico Liga Premier Serie A (Group 2, Round 7) · Dragones de Oaxaca vs Guerreros del Pacífico · 2026-10-12 Oaxaca / 2026-10-13 Melbourne | `MEX-LIGA-PREMIER-SERIE-A:2026-27:R7:DRAGONES-OAXACA-GUERREROS-PACIFICO:2026-10-12` | IMPORTED_UNCALIBRATED / PENDING_EVENT / DIAGNOSTIC_ONLY_NOT_PRIMARY / LATE_START_UNVERIFIED / revision-1 / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| **P-585** | Tennis / ATP Shanghai - Arthur Gea vs Jakub Mensik - 2026-10-13 venue date | `ATP-SHANGHAI:2026:R16:ARTHUR-GEA:JAKUB-MENSIK:2026-10-13` | IMPORTED_UNCALIBRATED / SETTLED_SPORTING revision-1 / ALL_LOST / SUPPLIED_FIRST_V1 / SCHEDULED_LEAD_LE_5_ACTUAL_START_NOT_VERIFIED / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| **P-586** | Basketball / EuroCup - Bahcesehir Koleji Istanbul vs Kids&Us Manresa - 2026-10-13 venue date | `EUROCUP:2026-27:RS-R3:U2026-GAME47:BKS-MAN:2026-10-13` | IMPORTED_UNCALIBRATED / SETTLED_SPORTING revision-1 / SPLIT / SUPPLIED_FIRST_V1 / LATE_START_UNVERIFIED / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| **P-587** | Ice hockey / NHL - Calgary Flames @ Anaheim Ducks - 2026-10-13 venue date | `NHL:2026-27:REGULAR:2026020103:CGY@ANA:2026-10-13` | IMPORTED_UNCALIBRATED / SETTLED_SPORTING revision-1 / SPLIT / SUPPLIED_FIRST_V1 / LATE_START_UNVERIFIED / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| **P-588** | Basketball / NBA preseason - Golden State Warriors @ Los Angeles Lakers - 2026-10-13 venue date | `NBA:2026-27:PRESEASON:0012600048:GSW@LAL:2026-10-13` | IMPORTED_UNCALIBRATED / SETTLED_SPORTING revision-1 / ALL_WON / SUPPLIED_FIRST_V1 / LATE_START_UNVERIFIED / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| **P-589** | Ice hockey / NHL - Boston Bruins @ San Jose Sharks - 2026-10-13 venue date | `NHL:2026-27:REG:2026020105:BOS@SJS:2026-10-13` | IMPORTED_UNCALIBRATED / SETTLED_SPORTING revision-1 / SPLIT / SUPPLIED_FIRST_V1 / LATE_START_UNVERIFIED / OPERATOR_UNKNOWN / NOT_CERTIFIED |

Highest canonical research ID: **P-589**. Active Combined Log: `prediction logs/PREDICTION_LOG_COMBINED_7.md`.

**Historical queue snapshot (October 12): superseded by the October 13 current queues below; its capture-breach history is retained.**

**Open queue — executable follow-ups (R38; dated 2026-10-12 about 14:40 AEDT).** Added by framework change 2026-10-12-1. This session did not retrieve any terminal record, so none of these events has been settled here. Each row names who acts next, where and by when.

| ID | Queue | Responsible actor | Next source + exact field | Capture due (from the card) | Final-time basis | Last attempt | Scheduled automation |
|---|---|---|---|---|---|---|---|
| P-577 | PENDING_EVENT | Next prompt-3 settlement run (user-initiated session) | ATP Tour official results / Shanghai official scores: per-set games, completed sets, winner, any retirement | 2026-10-12T19:30+11:00 (card estimate): **due time passed without capture (breach recorded at the 22:15 AEDT recheck; not a reason to VOID)** | UNKNOWN (start was an estimate) | None since import on 2026-10-11 | NO |
| P-578 | PENDING_EVENT | Next prompt-3 settlement run | NBA official game 0012600016 box score / Game Book: final, quarters, OT flag, starters, DNPs; ESPN summary fallback | 2026-10-12T21:00+11:00: **due time passed without capture (breach recorded at the 22:15 AEDT recheck; not a reason to VOID)** | UNKNOWN | None since import | NO |
| P-579 | PENDING_EVENT | Next prompt-3 settlement run | acb.com exact-match box score: final, quarters, OT, starters, minutes; FIBA LiveStats fallback | 2026-10-12T09:30+11:00: **due time passed without capture (breach recorded, not a reason to VOID)** | UNKNOWN | None since import | NO |
**Queue recheck 2026-10-12 about 22:15 AEDT (framework change 2026-10-12-1, phase D).** All three capture due times have now passed. This session retrieved no terminal record and settled nothing; the next step for P-577 to P-579 is still a user-initiated prompt-3 settlement run, from the sources named above. No automation is scheduled. The archive repairs of this phase (NBL 2025, KBO 2025, NPB 2025) change no card, grade or P-ID.
Archived mini references: `archive/mini_logs/originals_2026-10-05/PREDICTION_MINI_RUNNING_LOG_P523_ONWARD.md`, `archive/mini_logs/originals_2026-10-05/PREDICTION_MINI_RUNNING_LOG_P527_ONWARD_UPDATED_4.md`.
Unresolved carryover P-523–P-537: `research/verification/closure_2026-10-05/carryover.md`. Eleven diagnostic settlements and twelve-part retrospectives are retained in Part 6; formal certification remains unresolved.

**Current settlement register:** `research/verification/final_settlement_2026-10-09/REPORT.md`.
72 event records are final-settled (0 sporting settlements open). No record is performance-certified; operator and source gaps remain literal. Earlier carryover registers stay in `research/verification/` and in git history.
Local working files are the authority. GitHub main is their publication destination; fetch comparisons do not replace local authoritative files.

P-518–P-522 remain reserved. Mini logs are reference/fallback copies. Verify the next ID by hand: it equals the highest imported ID + 1 (VERIFICATION_PROTOCOL §3).


## Current import queues — 2026-10-13

Current next ID P-585, highest P-584; 99 terminal research records / 1 pending in the tracked settlement/import inventory. Source mini is CLOSED_IMPORTED by a new receipt; original ACTIVE footer stays historical and unchanged.

| ID / scope | Queue | Responsible actor | Next source + exact field | Due with timezone | Final-time basis | Last attempt | Automation |
|---|---|---|---|---|---|---|---|
| P-584 | PENDING_EVENT | Next user-invoked settlement run | Dragones official calendar / Liga Premier match sheet FT, HT, corners, final state; BeSoccer 2027176995 fallback | 2026-10-14T12:00:00+11:00 PROPOSED_MANUAL | UNKNOWN | Source package 2026-10-13T15:15+11:00, no terminal | NOT_SCHEDULED |
| P-583 | TERMINAL_UNRESOLVED_EVIDENCE | Next settlement correction review | KT 20261012KTSS0 detailed line score; compare KT/ Yonhap reported 4–2 vs detailed cache 4–1 | 2026-10-14T12:00:00+11:00 PROPOSED_MANUAL | UNKNOWN | Same source package; conflict retained | NOT_SCHEDULED |
| P-581 | TERMINAL_UNRESOLVED_EVIDENCE_DIAGNOSTIC | Next evidence review | DBU/Opta field-owner corners 8/4 corroboration | 2026-10-14T12:00:00+11:00 PROPOSED_MANUAL | UNKNOWN | Same source package, secondary total 12 | NOT_SCHEDULED |
| P-582 | TERMINAL_UNRESOLVED_DEFINITION_DIAGNOSTIC | Next evidence review | PL wonCorners 5/6 and frozen operator field/action; TNTsports secondary | 2026-10-14T12:00:00+11:00 PROPOSED_MANUAL | UNKNOWN | Same source package, secondary total 11 | NOT_SCHEDULED |
| P-577–P-584 (8 IDs) | OPERATOR_UNKNOWN | User / next review if applicable | Exact written operator action/void/abandonment terms by contract | USER_SUPPLIED if applicable | N/A | No terms supplied | NOT_SCHEDULED |
| P-577–P-583 (7 terminal IDs) | FINAL_TIME_SLA_NOT_VERIFIED | Next evidence review | Actual full-time timestamps and original capture receipts, if recoverable | At next review; no claimed SLA PASS | UNKNOWN | Source package did not preserve verified final wall-clock | NOT_SCHEDULED |

Counts: 1 pending event; 3 terminal field-specific evidence tasks; 1 operator group over 8 IDs; final-time evidence unknown over 7 terminal records. Source-companion completeness is a separate 4-document custody limitation. Carryover original-core comparison resolved for P-577–P-579; no duplicate originals imported. Full routes, dispositions and receipts: [research/verification/mini_import_P-577_P-584_2026-10-13-1/UNRESOLVED_POST_IMPORT.md](research/verification/mini_import_P-577_P-584_2026-10-13-1/UNRESOLVED_POST_IMPORT.md). No sporting source was fetched by this import and nothing is performance-certified. Earlier historical settlement registers/queues remain retained above and below.

<!-- END CURRENT RESEARCH QUEUE -->

## Historical status snapshots — superseded for current queue
**Current freeze receipt:** CONTROL_MANIFEST_2026-10-01-1.md; normalized-CRLF SHA-256 b5ab1804012de12455e8b199c63ac4e9cb42d051f000665a3550328001bb72f1. Method MDS-2026.10.01-v7.0 / CR-2026.10.01-I1. [Current rules](RULES_REFERENCE.md#part-a-current_rules) and [implementation evidence](IMPLEMENTATION_2026-10-01.md) govern new work.

## Current queue and qualification - 2026-10-01

P-518/P-522 have existing dated learning-only settlement appends in Part 6. P-519/P-520/P-521 retain open reconciliation requirements. All five IDs remain reserved and performance-ineligible; none becomes prospective through repair. P-523 is the next unconsumed new issued ID and Part 6 is the sole canonical destination. Parts 1-5 remain frozen. Empty mini-log headers and model-only shadows consume no ID.

All four registered EPL/NBL model versions remain SHADOW_ONLY. No model is LIVE_QUALIFIED, no canonical prospective issue exists, and no adjustment pilot is frozen. Current collector independence remains UNKNOWN pending actual audits. October model comparisons use opened development data; official-source diagnostic grades are not certified prospective settlements.

The status snapshots below are historical. Their old current-freeze lines and all-five-unsettled descriptions do not override this dated correction. Historical one-row-per-ID entries remain unchanged for index custody.

---

**Current freeze receipt (copy onto every new card):** `CONTROL_MANIFEST_2026-09-29-3.md`, normalized-CRLF SHA-256 `d23995fd00020cb3a90dea4adf96c215b49b2e25fb535460e032c7b160e4b3d7`. Method MDS-2026.09.29-v6.0, control revision CR-2026.09.29-P1 (2026-09-29(c)). **New cards take P-523 onward, sequential in issue order, appended in Part 6 after the end marker** until the user directs a new part. P-518–P-522 stay reserved under reconciliation; use a TMP ID only for an actual collision or unresolved event identity. The p-ranked pipeline rules and lane gates are in `PIPELINE_IMPLEMENTATION_2026-09-29.md`. Freeze each card's core before the start (`CURRENT_RULES.md` §B). Previous receipt: `CONTROL_MANIFEST_2026-09-29-2.md` (`a1727278…9d90e6`), kept by cards frozen under it.

## Current queue correction — 2026-09-28

**2026-09-28(g) storage correction.** The only current files in `prediction logs/` are combined Parts 1 to 6. [Part 5](prediction%20logs/PREDICTION_LOG_COMBINED_5.md) remains canonical through P-517; [Part 6](prediction%20logs/PREDICTION_LOG_COMBINED_6.md) is the active working destination. Its P-518 to P-522 original-source block is unchanged and quarantined. Earlier references to separate running logs or to Part 5 as a new-card destination are superseded. By explicit user instruction, the next new prediction ID is P-523 in Part 6, then sequential IDs in issue order; P-518 to P-522 remain separately under audit.

**Part 5 is canonical through P-517. The next new prediction ID is P-523 by explicit user instruction.** The original P-518 onward source embedded in Part 6 claims P-518–P-522 were issued; all five numbers are reserved against reuse, but the records are not imported or fully reconciled. Keep that embedded source block byte-for-byte intact while reconciling. Official-source spot checks now confirm the P-519 AFLW final under issued event 8942, the P-520 KBO score/date from its official scoreboard, and the P-521/P-522 ACB finals under issued IDs 105378/105380; P-518's one-lineage MLB receipt confirms 7–1 but contradicts several process fields. These partial result checks do not certify full settlement, independent lineage, issue-time baselines or performance eligibility. See [reconciliation and source readback](P518_P522_RECONCILIATION.md). Continue new predictions from P-523 in Part 6; do not treat the earlier five records as certified until their discrepancies, exact contracts and custody are reconciled.

## Historical queue snapshot — 2026-09-24 (superseded for current queue state)

Part 4 is **CLOSED at P-481**. Part 5 (PREDICTION_LOG_COMBINED_5.md) is active and reconciled through **P-517**. P-510–P-515 were imported and settled in §"2026-09-25(f)"; **P-516 = `TMP-20260923-NPB-CHU-DB-G25`** and **P-517 = `TMP-20260923-NBL-CNS-TAS`** were assigned in §"2026-09-26(a)". **Next canonical ID: P-518.** Event P-509 was settled 2026-09-24(g) (PER 98–97 ADL). The active mini log is `Mini logs (to be sent to actual log later)/Mini Prediction Log - P-516 onward - 2026-09-25/PREDICTION_MINI_RUNNING_LOG_P516_ONWARD.md`, with no events (its folder name predates the ID assignment; new cards start at P-518). The P-510–P-515 mini log is archived at `archive/mini_logs/Mini Prediction Log - P-510 to P-515 SETTLED - 2026-09-25/`. **2026-09-24(f) verification audit (~23:55 AEST):** all 17 finals of the §"2026-09-24(e)" import (TMP-G25, P-493–P-508) re-verified against field-owner and structured feeds. **P-496 R2/R3 grades corrected** (Vasa +0.5 W; Marek −0.5 L). 13 of the 17 register rows had misstated the issued ranks and lines; they are now rewritten from the issued cards. The §(e) process record is `PROCESS_RECORD_UNVERIFIED`, and six single-game rules were withdrawn or demoted. P-509 is still LIVE and was not settled (operator instruction). Full record: Part 5 §"2026-09-24(f)". **2026-09-23(c) consolidated import (~21:50 AEST):** P-489 (22 Sep game 24) and P-491 are FINAL/SETTLED. P-493, P-494 (live-issued WTA view) and TMP-20260923-NPB-CHU-DB-G25 were LIVE and are carried unsettled in the P-495-onward mini log. **P-487 = Dallas Wings @ Phoenix Mercury** (card body recovered and fully settled, §"2026-09-23(d)"); the NBL card stays TMP-20260923-NBL-CNS-TAS (settled). Full records: Part 5 §"2026-09-23(c)".

## Current queue correction — 2026-09-17(c)

Historical 2026-09-17 snapshot (superseded by the 2026-09-21 rollover above): Part 4 was the queue authority at P-452; the historical open-handle counts remain evidence, not the current next-ID state. TMP-AUDIT-20260912-03 and -04 are reopened for P-255-C05/P-256-C05 as UNRESOLVED_PERIOD. The two older bounded WIN labels and handle retirements are superseded. No historical forecast was changed. [Correction and receipts](PREDICTION_LOG_COMBINED_4.md).

# Current complete game-log register — updated 2026-09-24(f)

**LEARNING_ONLY / NOT PERFORMANCE_ELIGIBLE.** The ID register spans 517 numbered slots (P-001–P-517), including reserved/unused P-372 and P-490; this is not a prediction count. P-487 has been canonical (Dallas @ Phoenix) since 2026-09-23(d). **P-516 = `TMP-20260923-NPB-CHU-DB-G25` and P-517 = `TMP-20260923-NBL-CNS-TAS`** (assigned 2026-09-26(a)). Next canonical ID: **P-518**, controlled by PREDICTION_LOG_COMBINED_5.md *(superseded 2026-09-28: P-518–P-522 reserved under reconciliation; next new ID **P-523** in Part 6 — see the rows after P-517 below)*. Open: none. No temporary ID awaits reconciliation.

**2026-09-17 update:** `P-424`–`P-437` imported from an external mini log, settled and audited ([Part 4 §"2026-09-17"](PREDICTION_LOG_COMBINED_4.md)). **12 cards scored** (52 graded rows, 36 W / 16 L, mean Brier 0.1892 — every row independently recomputed), **2 administratively closed** (`P-424`, `P-428`: correct start-crossing fail-closes, no forecast issued). Rank #1 10 W / 2 L; at least one of the top two won on 11 of 12; both won on 8 of 12. One row open: `P-430-C05` (`TMP-OPEN-20260917-01`). All five ACLE finals and both ETPL scorecards were independently verified at ESPN; the four KBO finals could not be (lane degraded). Canonical IDs now `P-001`–`P-437`; **next ID `P-438`**. New cross-sport rules `G-L17`–`G-L20` (`RULES_GENERAL.md` §16.12).

**2026-09-16 update:** No new card was issued (next ID still **P-424**; no event is live). **P-406 is now FINAL / SETTLED:** its six-over rows settled at the ESPN cricket API matchnote `Powerplay 1: Overs 0.1 - 6.0 (Mandatory - 68 runs, 2 wickets)` for the Edinburgh innings — C01 Over 50.5 WIN, C04 Under 50.5 LOSS; `TMP-OPEN-20260914-06` retired. **P-418 re-classified** from identity conflict to `RESULT_NOT_RECOVERED`: the "2026-09-15" BBS report cited earlier is dated 2026-07-17, and RSSSF lists Round 15 "[Sep 14] Drukpa – RTC" (unscored; page updated 11 Sep). A later external settlement variant of log C (`…P407_P423_FULL_RETROSPECTIVE_2026-09-15.md`, SHA-256 `f0c77cf8…`) was found in Downloads and reconciled; its conflicting handle numbers are recorded as retired aliases below. **Primary queue: 22 handles** (Part 3 custody 13 — the 2026-09-15(c) figure "13" should have read 14 — plus Part 2's 9). **Documentary audits: 5 → 3.** Four of the five parked corner rows were re-probed successfully (P-251, P-255, P-256, P-265); P-255 and P-256 settled at the UEFA field owner with a period-scope bound and their handles retired. Full records: [Part 4 Appendix A](PREDICTION_LOG_COMBINED_4.md). Evidence: [combined log 3 §"2026-09-16"](PREDICTION_LOG_COMBINED_3.md).

**2026-09-15 update:** P-364 is FINAL (England won by 8 wickets, 12 Sep; ESPNcricinfo full scorecard via r.jina.ai, corroborated by Wikipedia) and its winner label is settled — `TMP-OPEN-20260911-03` retired. **No live event remains.** The primary queue is now **13**: one identity conflict and twelve corner fields. No new mini log was supplied or found on 2026-09-15 (local tree and Google Drive searched), so no new canonical or temporary IDs were created. [combined log §"2026-09-15"](PREDICTION_LOG_COMBINED_3.md).

*(Historical, 2026-09-12:)* The fourteen result/derivative follow-ups include one live event (P-364), one identity conflict and twelve other corner fields. Five additional historical documentary-audit tasks were exposed during mini-log recovery. Four operator-only exceptions remain research settled. Historical grades are carried unless the dated evidence explicitly says they were independently rechecked; a final label alone does not mean every original input or retrospective source was revalidated.

[Detailed current audit](archive/audit_documents_implemented_2026-09-25/COMPREHENSIVE_SETTLEMENT_AUDIT_2026-09-12.md) | Recent queue evidence (`audit_2026-09-12/recent_queue_evidence.md`, not present in this repository) | Historical queue evidence (`audit_2026-09-12/historical_queue_evidence.md`, not present in this repository) | Recovered historical tables and retrospectives (`audit_2026-09-12/recovered_historical_retrospectives.md`, not present in this repository)

## Historical canonical-record category snapshot — superseded for totals by the 2026-09-21 rollover

| Category | Records |
|---|---:|
| SETTLED | 383 |
| TERMINAL FIELD GAP | 1 |
| ADMINISTRATIVE / NO SCORED TRIAL | 19 |
| OPEN RESULT OR FIELD | 22 |
| RESEARCH SETTLED | 4 |
| INHERITED CLOSED / AUDIT GAP | 5 |
| ALIAS | 1 |
| CENSORED TARGETS | 1 |
| RESERVED / UNUSED | 1 |
| Total | 437 |

This category table was computed before the P-452–P-481 rollover and is retained as historical evidence; use the 2026-09-21 header for the current total of 481 canonical IDs. Counts describe record custody, not performance, independent events or the number of contracts. OPEN RESULT OR FIELD includes the 14 primary follow-ups. INHERITED CLOSED / AUDIT GAP preserves prior closure while explicitly qualifying evidence completeness.

## Every canonical record from the first

| ID | Event | Current status | Evidence / remaining requirement |
|---|---|---|---|
| P-001 | Welsh Fire Women v Trent Rockets Women, The Hundred Women's 11th Match (carried over from legacy V6-022) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-002 | Philadelphia Phillies @ Miami Marlins (MLB regular season) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-003 | FC København v Polissya Zhytomyr (UEFA Conference League, Q2, 2nd leg) | FINAL / CLOSED; old corner terminal unsettleable | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-004 | MI London (Men) v London Spirit (Men), The Hundred Men's Competition 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-005 | Texas Rangers @ Tampa Bay Rays (MLB regular season) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-006 | Southern Brave (Men) v Birmingham Phoenix (Men), The Hundred Men's Competition 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-007 | Manchester Super Giants (Men) v Trent Rockets (Men), The Hundred Men's Competition 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-008 | New York Yankees @ Chicago Cubs, MLB regular season | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-009 | Indiana Fever @ Portland Fire, WNBA regular season — FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-010 | Carlton v Brisbane Lions, AFL Round 21 — FORECAST (locked 2026-08-01T08:56:26Z / 18:56:26 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-011 | Arizona Diamondbacks @ Cleveland Guardians — PREGAME CARD | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-012 | Welsh Fire Women v Southern Brave Women, The Hundred Women's Competition 2026, Match 19 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-013 | Welsh Fire Men v Southern Brave Men, The Hundred Men's Competition 2026, Match 19 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-014 | San Diego Padres (Michael King) at Arizona Diamondbacks (Brandon Pfaadt) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-015 | Sri Lanka Women vs Pakistan Women, 3rd T20I | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-016 | Kiwoom Heroes at Lotte Giants, KBO regular season | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-017 | Sunrisers Leeds Women v London Spirit Women, The Hundred 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-018 | Sunrisers Leeds Men vs London Spirit Men, The Hundred 2026 Match 20 (2026-08-04) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-019 | Manchester Super Giants Women v Welsh Fire Women, The Hundred Women's Competition 2026, Match 21 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-020 | Trent Rockets Women v Birmingham Phoenix Women, The Hundred Women's Competition 2026, Match 22 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-021 | Los Angeles Angels (Reid Detmers) at Baltimore Orioles (Trevor Rogers), MLB | ADMINISTRATIVE / NO SCORED TRIAL | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-022 | Los Angeles Angels (Ryan Johnson) at Baltimore Orioles (Brandon Young), MLB | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-023 | Benfica v Heart of Midlothian, UEFA Europa League qualifying | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-024 | Toronto Tempo @ Portland Fire, WNBA regular season - LIVE FORECAST (appended 2026-08-07 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-025 | Brisbane Lions v Hawthorn, AFL Round 22 - LIVE FORECAST (appended 2026-08-07 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-026 | Birmingham Phoenix Women v Sunrisers Leeds Women, The Hundred 2026 - START-CROSSED/PRE-DELIVERY FORECAST (appended 2026-08-08 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-027 | Melbourne v Fremantle, AFL Round 22 - LIVE FORECAST (appended 2026-08-08 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-028 | West Coast v Collingwood, AFL Round 22 - LIVE FORECAST (appended 2026-08-09 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-029 | St Kilda v Carlton, AFL Round 22 - PREGAME FORECAST (appended 2026-08-09 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-030 | Sunrisers Leeds Women v Welsh Fire Women, The Hundred 2026 Match 27 - PREGAME FORECAST (appended 2026-08-09 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-031 | Manchester City v Atletico Madrid, 2026 Coupang Play Series - LIVE FORECAST (appended 2026-08-09 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-032 | London Spirit Women v Birmingham Phoenix Women, The Hundred 2026 Match 28 - START-CROSSED/PRE-DELIVERY FORECAST (appended 2026-08-09 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-033 | Cincinnati Reds at Washington Nationals - PREGAME FORECAST (appended 2026-08-10 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-034 | Baltimore Orioles at Minnesota Twins - PREGAME FORECAST (appended 2026-08-11 AEST) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-035 | Atlanta Dream @ Connecticut Sun, WNBA regular season - LIVE FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-036 | Philadelphia Phillies at Minnesota Twins — MLB Field of Dreams | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-037 | Jamaica Kingsmen vs Guyana Amazon Warriors — CPL | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-038 | Australia vs Bangladesh — 1st Test | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-039 | Manly-Warringah Sea Eagles vs Dolphins — NRL | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-040 | Fremantle vs Adelaide Crows — AFL | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-041 | Wolverhampton Wanderers v Blackburn Rovers, EFL Championship Round 1 — PREGAME FORECAST (appended 2026-08-15T02:07:19+10:00) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-042 | Manchester Super Giants Men v Sunrisers Leeds Men, The Hundred Eliminator — LIVE FORECAST (appended 2026-08-15T03:01:20+10:00) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-043 | St. Louis Cardinals at Chicago Cubs, MLB — PREGAME FORECAST (appended 2026-08-15T04:16:53+10:00) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-044 | Richmond v Collingwood, AFLW — PREGAME FORECAST (appended 2026-08-15T16:58:00+10:00) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-045 | Hawthorn v Collingwood, AFL — PREGAME FORECAST (appended 2026-08-15T19:35:00+10:00) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-046 | Chelsea v Real Sociedad, soccer — PREGAME FORECAST (appended 2026-08-15T22:49:00+10:00) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-047 | Bayern Munich v RB Leipzig, soccer — PREGAME FORECAST (appended 2026-08-15T22:59:00+10:00) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-048 | Essendon v Sydney Swans, AFL Round 23 — ZERO-SCORE LIVE-START FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-049 | Doosan Bears at KIA Tigers, KBO regular season — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-050 | Trent Rockets Women v Sunrisers Leeds Women, The Hundred 2026 Final — LIVE ORIGINAL-LINE ASSESSMENT | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-051 | FC Basel v FC Barcelona, senior men's club friendly — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-052 | Athletics at Kansas City Royals, MLB regular season — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-053 | Yomiuri Giants at Yokohama DeNA BayStars, NPB Central League — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-054 | Kiwoom Heroes at Lotte Giants, KBO — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-055 | Detroit Tigers at Pittsburgh Pirates, MLB — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-056 | Arizona Diamondbacks at Boston Red Sox, MLB — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-057 | Minnesota Lynx @ Golden State Valkyries, WNBA — LATE ADMINISTRATIVE IMPORT OF ISSUED CHAT FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-058 | St Kilda v Gold Coast SUNS, AFL Round 24 — ZERO-SCORE WARMUP / ORIGINAL-LINE FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-059 | St. Louis Cardinals (Michael McGreevy) at Cincinnati Reds (Brady Singer), MLB — ZERO-SCORE WARMUP / ORIGINAL-LINE FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-060 | New York Yankees (Gerrit Cole) at Baltimore Orioles (Kyle Bradish), MLB — INCLEMENT-WEATHER START DELAY / ORIGINAL-LINE FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-061 | Hokkaido Nippon-Ham Fighters at Chiba Lotte Marines | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-062 | West Coast Eagles v Hawthorn (late import) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-063 | Newcastle United v Liverpool (late import) | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-064 | Texas Rangers (Kumar Rocker) at Chicago White Sox (José Urquidy), MLB — PRE-FIRST-PITCH FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-065 | Golden State Valkyries at Minnesota Lynx, WNBA regular season — PRE-TIP FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-066 | Atlanta Dream at Los Angeles Sparks, WNBA regular season — PRE-TIP FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-067 | Doosan Bears at KT Wiz, KBO regular season — PRE-FIRST-PITCH FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-068 | Hanwha Eagles at SSG Landers, KBO regular season — PRE-FIRST-PITCH FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-069 | Lotte Giants at KIA Tigers, KBO regular season — PRE-FIRST-PITCH FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-070 | Central Ballester Reserves vs El Porvenir Reserves — START PASSED / LIVE STATE NOT VERIFIED | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-071 | Alejandro Juan Mano vs Alejandro Turriziani Alvarez, ITF M25 Oviedo — DELAYED / NOT STARTED FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-072 | Jelle Sels vs Stijn Paardekooper — DELAYED / NOT STARTED FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-073 | Tobol Kostanay vs Kaisar Kyzylorda — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-074 | Maccabi Herzliya U19 vs Hapoel Rishon LeZion U19 — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-075 | OKS vs Middelfart — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-076 | FK Horní Ředice vs FK Dukla Praha — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-077 | Vincent Weaver vs Aryan Jit Singh — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-078 | SK Brann (W) vs FK Austria Wien (W) — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-079 | Abha vs Al Khaleej Saihat — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-080 | Al Taawoun Buraidah vs Al Fayha — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-081 | Independiente del Valle vs Deportes Tolima — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-082 | CF Monterrey vs Chicago Fire FC — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-083 | Cleveland Guardians at Los Angeles Angels, MLB regular season — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-084 | Washington Mystics at Phoenix Mercury, WNBA regular season — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-085 | Lobos Puebla vs Fuerza Regia, LNBP regular season — LIVE START-CROSSING FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-086 | Club León vs Real Salt Lake — Leagues Cup quarterfinal — START PASSED / LIVE STATE NOT VERIFIED | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-087 | India vs Sri Lanka, 2nd Test, Day 4 — PRE-START DAY-4 LIVE-STATE RESEARCH CARD | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-088 | Howlers Sporting Singtam vs Sikkim Boys Football Club — SFA A Division S-League — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-089 | Hanshin Tigers @ Chunichi Dragons — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-090 | Hokkaido Nippon-Ham Fighters @ Saitama Seibu Lions — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-091 | Tohoku Rakuten Golden Eagles @ Orix Buffaloes — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-092 | Doosan Bears @ KT Wiz — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-093 | NC Dinos @ LG Twins, KBO regular season — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-094 | Yorkshire Women vs Surrey Women, Metro Bank One Day Cup Women — TOSS COMPLETE / PRE-FIRST-BALL FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-095 | TSG Hawks @ Fubon Guardians, CPBL regular season — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-096 | Rakuten Monkeys @ CTBC Brothers, CPBL regular season — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-097 | Wei-Chuan Dragons @ Uni-President 7-ELEVEn Lions, CPBL regular season — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-098 | Vietnam vs Thailand, ASEAN Hyundai Cup 2026 Final Leg 2 — PRE-KICKOFF-DATA VIEW | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-099 | Rotterdam Dockers vs Amsterdam Flames, European T20 Premier League 2026 — TOSS COMPLETE / PRE-FIRST-BALL VIEW | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-100 | Apollon Limassol Women vs FH Hafnarfjordur Women, UEFA Women's Europa Cup 2026/27 — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-101 | Germany Women vs Türkiye Women, international friendly — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-102 | VfL Wolfsburg Women vs Inter Women, UEFA Women's Champions League 2026/27 — PREGAME FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-103 | Tampa Bay Rays at Detroit Tigers | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-104 | Ajax Women vs Real Madrid Women — UEFA Women's Champions League third qualifying round, first leg — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-105 | Al Ahli Saudi FC vs Auckland FC — FIFA Intercontinental Cup 2026, African-Asian-Pacific Cup Playoff — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-106 | Newcastle United vs West Bromwich Albion — Carabao Cup Second Round — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-107 | Bradford City vs Burnley — Carabao Cup Round 2 — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-108 | Tottenham Hotspur vs Charlton Athletic — Carabao Cup Round 2 — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-109 | Chicago Cubs @ Arizona Diamondbacks — MLB regular season — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-110 | Kei Nishikori vs Michael Antonius — US Open Men's Qualifying Q2 — DELAYED / NOT STARTED | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-111 | Boston Red Sox @ Miami Marlins — MLB regular season — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-112 | Minnesota Twins @ Athletics — MLB regular season — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-113 | Club América vs Columbus Crew — Leagues Cup 2026 Quarterfinal | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-114 | India vs Sri Lanka, 2nd Test, Day 5 — PRE-DAY-5 LIVE-STATE FORECAST | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-115 | Belfast Wolves vs Dublin Guardians, European T20 Premier League 2026 — START-CROSSED / NOT STARTED | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-116 | Brisbane Broncos vs Melbourne Storm — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-117 | ISI Dangkor Senchey FC vs Life FC Sihanoukville — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-118 | Sandro Kopp vs Martin Krumich — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-119 | Noah Karma vs Alessandro Hunziker — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-120 | Guinea vs South Sudan — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-121 | Sardarapat FC vs FC Syunik — Armenian Cup | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-122 | Bahrain vs Oman — PREGAME | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-123 | BuxDU vs Metallurg Bekabad — SCHEDULE-CONFLICT / NO VERIFIED LIVE SCORE | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-124 | Chase Ferguson vs Fumin Jiang — M15 Maanshan 8 Quarterfinal | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-125 | Canberra Brave vs Sydney Bears — 2026 AIHL Goodall Cup Preliminary Final | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-126 | Sikkim Aakraman FC vs Sikkim Boys Club — SFA A Division S-League | IDENTITY/STATE UNRESOLVED; secondary 3-0 candidate, no authenticated reconciliation | Current time-only/postponed surfaces do not reconcile the older claimed 1–0. Need exact SFA event/reschedule identity, final, half and corner owner.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-127 | Iran vs New Zealand — FIBA Basketball World Cup 2027 Asian Qualifiers | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-128 | Auckland vs Bay of Plenty — Hilux NPC Round 5 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-129 | Manly Warringah Sea Eagles vs St George Illawarra Dragons — NRL Round 26 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-130 | Beitar Haifa Yakov vs Hapoel Bnei Arrara Ara — Israel State Cup 2026/27 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-131 | Penrith Panthers vs Canterbury-Bankstown Bulldogs — NRL Round 26 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-132 | RC Vannes Sevens vs LOU Rugby Sevens — In Extenso SuperSevens, Pau | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-133 | Arthur Géa vs Nishesh Basavareddy — US Open 2026 Men's Qualifying Final | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-134 | Cape Verde vs Guinea — FIBA Basketball World Cup 2027 African Qualifiers | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-135 | Unión de Santa Fe vs Sarmiento — Torneo Clausura 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-136 | James Duckworth vs Arthur Fery — ATP Winston-Salem Open 2026 Semifinal | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-137 | Los Angeles Dodgers (Tarik Skubal) @ Detroit Tigers (Drew Anderson) — MLB | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-138 | Miami Marlins (Eury Pérez) @ Washington Nationals (Jackson Kent) — MLB | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-139 | Falcons @ Dolphins preseason | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-140 | Astros @ Mets | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-141 | Red Sox @ Yankees | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-142 | Rockies @ Braves | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-143 | Giants @ Jets preseason | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-144 | Buccaneers @ Jaguars preseason | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-145 | Rangers @ Brewers | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-146 | Sun @ Fever | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-147 | Gotham v Portland | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-148 | Toluca Femenil v León Femenil | FINAL / PARTIAL; corner field pending | Prior Toluca 2 corners remains provisional; operator/provider ownership missing. Fresh corner fetch failed.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-149 | Colorado Rapids 2 v Ventura County | FINAL / PARTIAL; corner field pending | Ventura O3.5 remains provisional. Official club narrative has no full corner count.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-150 | Montreal @ Winnipeg, CFL | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-151 | Boca Juniors v Lanús | FINAL / SETTLED — Boca 1-0 Lanús (90+3'); Boca 11 corners, Lanús 3; Boca Over 4.5 corners WIN | 2026-09-06 audit: corners confirmed from `SRC-ESPN-SITE-API-SOCCER` (`arg.1`/`401841527`), exactly reproducing the previously specialist-only 11–3. No longer provisional; outcome unchanged; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-152 | Atlante v León | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-153 | Necaxa v Cruz Azul | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-154 | Vikings @ Broncos preseason | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-155 | Phillies @ Angels | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-156 | Orioles @ Athletics | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-157 | Sacramento @ Reno | ADMINISTRATIVE / NO SCORED TRIAL | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-158 | Tempo @ Aces | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-159 | Mystics @ Sparks | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-160 | Diamondbacks @ Giants | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-161 | Sultanes @ Toros | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-162 | Te v Ferguson | FINAL / SETTLED — ITF field-owner confirmation recovered | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-163 | Adelaide v West Coast AFLW | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-164 | Lotte @ Nippon-Ham, live | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-165 | Tohoku Rakuten Golden Eagles @ Saitama Seibu Lions — NPB Pacific League | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-166 | Melbourne Mustangs vs Canberra Brave — AIHL Goodall Cup Semifinal | FINAL / RESEARCH SETTLED; operator definition unknown | Canberra 5–4 OT, regulation 4–4. Obtain actual operator/market wording; ordinary game result cannot establish ticket terms.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-167 | Kiwoom Heroes @ Doosan Bears — KBO | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-168 | LG Twins @ Lotte Giants — KBO | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-169 | Melbourne vs Carlton — AFL Wildcard Final | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-170 | North Queensland Cowboys vs Wests Tigers — NRL | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-171 | Glasgow Cosmic vs Dublin Guardians — European T20 Premier League | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-172 | Liverpool vs Nottingham Forest — English Premier League | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-173 | Chengdu Rongcheng vs Liaoning Tieren (Ironman) — Chinese Super League | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-174 | Henan vs Chongqing Tonglianglong — Chinese Super League | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-175 | South Africa vs Zimbabwe — Namibia T20I Tri-Series | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-176 | Amiens SC vs FC Versailles — France Ligue 3 | FINAL / PARTIAL; corner field pending | Prior complete timeline sums 8; field ownership and operator definition not supplied.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-177 | SC Aubagne Air Bel vs Bourg-en-Bresse Péronnas — France Ligue 3 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-178 | AS Cannes vs Le Puy-en-Velay — France Ligue 3 | FINAL / PARTIAL; corner field pending (provisional LOSS at inherited 16) | Cannes 2–0 confirmed. Unverified GioScore 8–8 is not accepted; need trusted complete corner endpoint.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-179 | Thionville Lusitanos vs Paris 13 Atletico — France Ligue 3 | FINAL / PARTIAL; corner field pending | 8–1 corners reappears on specialist; not a new independent field owner.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-180 | 1. FC Köln vs TSG Hoffenheim — Germany Bundesliga | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-181 | Coventry City vs Hull City — English Premier League | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-182 | Excelsior Rotterdam vs Sparta Rotterdam — Netherlands Eredivisie | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-183 | Levante UD vs Real Betis — La Liga | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-184 | North Carolina vs TCU — NCAA Football | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-185 | Robert Morris @ Wagner — NCAA FCS / NEC | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-186 | Los Angeles Dodgers @ Detroit Tigers — MLB | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-187 | Trinbago Knight Riders vs Jamaica Kingsmen — Republic Bank CPL 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-188 | Boston Red Sox @ New York Yankees — MLB | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-189 | Alabama A&M Bulldogs vs Howard Bison — Cricket MEAC/SWAC Challenge | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-190 | New Zealand Warriors (W) vs St George Illawarra Dragons (W) — NRLW Round 9 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-191 | Walyalup (Fremantle W) vs Carlton W — AFLW Round 3 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-192 | SSG Landers @ KIA Tigers — KBO | ADMINISTRATIVE / NO SCORED TRIAL | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-193 | Essendon (W) vs Richmond (W) — AFLW Round 3 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-194 | FC St. Pauli vs 1. FC Kaiserslautern — Germany 2. Bundesliga | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-195 | KAA Gent vs Club Brugge — Belgium First Division A | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-196 | Egypt vs Congo DR — FIBA Basketball World Cup 2027 African Qualifiers | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-197 | Feyenoord vs ADO Den Haag — Netherlands Eredivisie | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-198 | Poland vs Germany — FIBA Basketball World Cup 2027 European Qualifiers | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-199 | Frederikshavn White Hawks vs Sønderjyske — Danish Metal Ligaen | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-200 | Herning Blue Fox vs Rungsted Seier Capital — Danish Metal Ligaen | FINAL / RESEARCH SETTLED; operator definition unknown | Herning 4–3 OT versus 3–3 regulation; supplied 6.5 total changes side. Need actual contract terms.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-201 | SC Freiburg vs Werder Bremen — Germany Bundesliga | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-202 | Randers FC vs AGF Aarhus — Denmark 3F Superliga | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-203 | RC Deportivo de A Coruña vs Valencia CF — LaLiga | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-204 | Boston Red Sox @ New York Yankees — MLB | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-205 | Chicago White Sox @ Minnesota Twins — MLB | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-206 | Los Angeles Dodgers @ Detroit Tigers — MLB | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-207 | Cagliari vs Inter Milan — Italy Serie A | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-208 | Lazio vs Genoa — Italy Serie A | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-209 | Corinthians vs Santos — Brazil Série A | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-210 | Flamengo vs Botafogo — Brazil Série A | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-211 | Jaime Faria vs Jenson Brooksby — US Open Men's Singles R1 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-212 | McCartney Kessler vs Ekaterina Alexandrova — US Open Women R1 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-213 | Toby Samuel vs Tomas Machac — US Open Men's Singles R1 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-214 | Baltimore Orioles @ Athletics — MLB | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-215 | Japan vs Qatar — FIBA Basketball World Cup 2027 Asian Qualifiers | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-216 | Namibia vs Zimbabwe — Namibia T20I Tri-Series 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-217 | Trinbago Knight Riders vs Guyana Amazon Warriors — CPL | FINAL / RESEARCH SETTLED; operator definition unknown | Revised completed 16-over innings convention: C01 Over 174.5 WIN, C02 Under LOSS; six-over grades retained; OPERATOR_ACTION UNKNOWN_DEFINITION. See current retrospective.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-218 | Ann Li vs Antonia Ruzic — US Open Women 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-219 | New York Mets (Robert Stock) @ Tampa Bay Rays (Ian Seymour) — MLB 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-220 | San Diego Padres (Michael King) @ Cincinnati Reds (Brady Singer) — MLB 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-221 | Miami Marlins (Ryan Gusto) @ Washington Nationals (Will Dion) — MLB 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-222 | Seattle Mariners (George Kirby) @ Boston Red Sox (Payton Tolle) — MLB 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-223 | New York Yankees at Los Angeles Angels | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-224 | Philadelphia Phillies (Aaron Nola) @ Arizona Diamondbacks (Brandon Pfaadt) — MLB 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-225 | Chun-Hsin Tseng vs Tianhui Zhang — ATP Challenger Zhangjiagang 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-226 | Hanshin Tigers @ Tokyo Yakult Swallows — NPB 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-227 | Hiroshima Toyo Carp @ Chunichi Dragons — NPB 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-228 | Orix Buffaloes @ Tohoku Rakuten Golden Eagles — NPB 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-229 | Hanwha Eagles @ KT Wiz — KBO 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-230 | KIA Tigers @ NC Dinos — KBO 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-231 | LG Twins @ Doosan Bears — KBO 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-232 | Lotte Giants @ Samsung Lions — KBO 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-233 | Beijing Guoan vs Lanzhou Longyuan Athletic — China FA Cup 2026 (quarterfinal, corrected) | FINAL / PARTIAL; corner field pending | New original reports confirm Beijing 3–1, half 1–0. Corner 13 inherited specialist-only.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-234 | Dalian Yingbo vs Shanghai Shenhua — China FA Cup 2026 (quarterfinal, corrected) | FINAL / PARTIAL; corner field pending | New original reports confirm Dalian 1–0, half 0–0. Corner 10 inherited specialist-only.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-235 | Shandong Taishan vs Shanghai Port — China FA Cup 2026 (quarterfinal, corrected) | FINAL / PARTIAL; corner field pending | New original reports confirm Shandong 0–3 Port, half 0–2. Corner 14 inherited specialist-only.; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-236 | England Women vs Ireland Women — 1st ODI, 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-237 | Zimbabwe vs South Africa — Namibia T20I Tri-Series 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-238 | Glasgow Cosmic vs Rotterdam Dockers — European T20 Premier League 2026 | FINAL / SETTLED | Inherited September 2 full canonical index; later controlling snapshots applied; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-239 | Athletics @ Texas Rangers | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-240 | Chicago White Sox @ Houston Astros | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-241 | Zachary Svajda vs Daniel Altmaier | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-242 | Fabian Marozsan vs Michael Zheng | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-243 | Magda Linette vs Francesca Jones | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-244 | Baltimore Orioles @ Colorado Rockies | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-245 | Alexander Zverev vs Lorenzo Sonego | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-246 | New York Yankees @ Los Angeles Angels | ADMINISTRATIVE / NO SCORED TRIAL | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-247 | Philadelphia Phillies @ Arizona Diamondbacks | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-248 | St. Louis Cardinals @ Los Angeles Dodgers | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-249 | Hanwha Eagles @ KT Wiz | ADMINISTRATIVE / NO SCORED TRIAL | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-250 | Yunnan Yukun vs Chongqing Tonglianglong | INHERITED CLOSED; corner row still unsettleable — no keyless China FA Cup route (re-probed 2026-09-16), see TMP-AUDIT queue | Issued card/available retrospective restored to Part 1; missing P267 settlement artifact not recreated; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-251 | Sassuolo vs Frosinone | INHERITED CLOSED; corner row reproduced 2026-09-16 at ESPN `ita.coppa_italia` (6+5 = 11, threshold-invariant research WIN); Lega Serie A record still unreached — see TMP-AUDIT queue and [Part 4 Appendix A](PREDICTION_LOG_COMBINED_4.md) | Issued card/available retrospective restored to Part 1; missing P267 settlement artifact not recreated; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-252 | Belfast Wolves vs Edinburgh Castle Rockers | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-253 | El Gounah vs Al Mokawloon Al Arab | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-254 | Jan Choinski vs Botic Van de Zandschulp | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-255 | Inter Women vs VfL Wolfsburg Women | Other rows retain recorded status; C05 UNRESOLVED_PERIOD, TMP-AUDIT-20260912-03 reopened 2026-09-17(c) | Whole-match 24 corners does not prove regulation Over 8.5; original custody Part 1, evidence/correction Part 4 Appendix A |
| P-256 | Paris Saint-Germain Women vs Eintracht Frankfurt Women | Other rows retain recorded status; C05 UNRESOLVED_PERIOD, TMP-AUDIT-20260912-04 reopened 2026-09-17(c) | Whole-match 15 corners does not prove regulation Over 8.5; original custody Part 1, evidence/correction Part 4 Appendix A |
| P-257 | San Diego Padres @ Cincinnati Reds | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-258 | Atlanta Braves @ Washington Nationals | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-259 | New York Mets @ Tampa Bay Rays | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-260 | San Francisco Giants @ Pittsburgh Pirates | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-261 | Toronto Blue Jays @ Cleveland Guardians | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-262 | Trinbago Knight Riders vs Antigua & Barbuda Falcons | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-263 | Jaime Faria vs Carlos Alcaraz | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-264 | Chicago White Sox @ Houston Astros | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-265 | Toluca vs Club León | INHERITED CLOSED; corner row reproduced 2026-09-16 at ESPN `concacaf.leagues.cup` (4+5 = 9 — research WIN at exactly the threshold, provider-sensitive); see TMP-AUDIT queue and [Part 4 Appendix A](PREDICTION_LOG_COMBINED_4.md) | Issued card/available retrospective restored to Part 1; missing P267 settlement artifact not recreated; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-266 | New York Yankees @ Los Angeles Angels | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-267 | Lanlana Tararudee vs Linda Noskova | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; retrospective source recovery: audit_2026-09-12/recovered_historical_retrospectives.md; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-268 | Hanwha Eagles @ KT Wiz | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-269 | KIA Tigers @ NC Dinos — cancelled before first pitch | ADMINISTRATIVE / NO SCORED TRIAL | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-270 | Canterbury-Bankstown Bulldogs vs Brisbane Broncos | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-271 | Fremantle vs Hawthorn — AFL first qualifying final | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED.md) |
| P-272 | Naomi Osaka vs Katerina Siniakova | ADMINISTRATIVE / NO SCORED TRIAL | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-273 | Palermo vs Mantova | FINAL / SETTLED — Palermo 5-2 Mantova (HT 2-0); Palermo 3 corners, Mantova 2; Palermo Over 4.5 corners LOSS | 2026-09-06 audit: corners confirmed from `SRC-ESPN-SITE-API-SOCCER` (`ita.coppa_italia`/`401911809`). No longer provisional; outcome unchanged; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-274 | San Francisco Giants @ Pittsburgh Pirates | FINAL / RESEARCH SETTLED; operator definition unknown | Standard-action score grades remain settled. A Jared Jones-listed contract may have different action; no such ticket/terms supplied. Preserve conditional review, not automatic VOID.; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-275 | Alexander Zverev vs Quentin Halys | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-276 | UAlbany @ Buffalo | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-277 | Athletics @ Seattle Mariners | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-278 | St. Louis Cardinals @ Los Angeles Dodgers | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-279 | Mineros de Zacatecas vs Abejas de León | FINAL / SETTLED (inherited) | September 4 controlling snapshots / stored component; not re-researched as a new pending event; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-280 | South Sydney Rabbitohs vs Sydney Roosters | FINAL / SETTLED — Rabbitohs 50–20 Roosters | New September 5 source-backed audit; ordinary completed endpoint; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-281 | Rakuten Monkeys @ Fubon Guardians | FINAL / SETTLED — Rakuten 0–13 Fubon | New September 5 source-backed audit; ordinary completed endpoint; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-282 | TSG Hawks @ Uni-Lions | FINAL / SETTLED — TSG 0–11 Uni | New September 5 source-backed audit; ordinary completed endpoint; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-283 | Namibia vs South Africa — tri-series match 6 | FINAL / SETTLED — South Africa 228/4; Namibia 217/3 (20 overs each) | New September 5 source-backed audit; ordinary completed endpoint; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-284 | USA vs China — Women’s World Cup | FINAL / SETTLED — USA 94–61 China | New September 5 source-backed audit; ordinary completed endpoint; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-285 | Korea vs Nigeria — Women’s World Cup | FINAL / SETTLED — Korea 99–81 Nigeria | New September 5 source-backed audit; ordinary completed endpoint; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-286 | Glasgow Cosmic vs Belfast Wolves — Match 13 | FINAL / SETTLED — Belfast 146/3; Glasgow 120/8 (12 overs each) | New September 5 source-backed audit; ordinary completed endpoint; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-287 | Alexander Bublik vs Tommy Paul — US Open R3 | FINAL / SETTLED — Paul won 6–4, 3–6, 6–7(4), 6–1, 6–3 | New September 5 source-backed audit; ordinary completed endpoint; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-288 | Athletics @ Seattle Mariners — September 4 local | FINAL / SETTLED — Athletics 7–6 Mariners; Mariners -1.5 LOSS | 2026-09-05(b) audit; confirmed final matches first-check in-progress score, no change; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-289 | Western Bulldogs vs Sydney Swans — Round 4 | FINAL / SETTLED — Bulldogs 60–33 Sydney (9.6–5.3) | New September 5 source-backed audit; ordinary completed endpoint; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-290 | FC Juárez vs Pachuca — Liga MX | FINAL / SETTLED — Pachuca 2–0 | Full slate W/L/W/W/L; fresh ESPN corners Pachuca 3, Juárez 1 settles rank 4 most corners as research WIN.; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-291 | Ben Shelton vs Denis Shapovalov — US Open R3 | FINAL / SETTLED — Shelton d. Shapovalov 7-6(3), 6-7(5), 6-3, 6-4 (25–20 games); Shapovalov +5.5 games WIN | 2026-09-05(b) audit; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-292 | Euro-Yroke/St Kilda vs North Melbourne — AFLW | FINAL / SETTLED — North Melbourne 14.15 (99) d. St Kilda 1.1 (7); Under 89.5 LOSS | 2026-09-05(b) audit; AFL official match report verbatim quote; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-293 | Yartapuulti/Port Adelaide vs Gold Coast — AFLW | FINAL / SETTLED — Gold Coast 2.5 (17) d. Port Adelaide 1.8 (14); Gold Coast +13.5 WIN | 2026-09-05(b) audit; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-294 | Newcastle Knights (W) vs Canterbury-Bankstown Bulldogs (W) — NRLW Round 10 | FINAL / SETTLED — Newcastle 56–22 Canterbury; Under 48.5 LOSS, Knights -15.5 WIN | 2026-09-05(b) audit; ABC NRLW Score Centre verbatim quote; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-295 | North Queensland Cowboys vs Canberra Raiders — NRL Round 27 | FINAL / SETTLED — Raiders 50–30 Cowboys (major upset, Coby Black debut record); Under 56.5 LOSS, Cowboys -5.5 LOSS | 2026-09-05(b) audit; deep retrospective, L-075 adopted; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-296 | Doosan Bears @ SSG Landers — KBO | FINAL / SETTLED — SSG 3–2 Doosan; Under 10.5 WIN, SSG +1.5 WIN | 2026-09-05(b) audit; clean top-two win; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-297 | Hanwha Eagles @ Lotte Giants — KBO | FINAL / SETTLED — Hanwha 11–6 Lotte; Hanwha ML WIN, Under 11.0 LOSS | 2026-09-05(b) audit; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-298 | Brisbane Lions (W) vs GWS GIANTS (W) — AFLW Round 4 | FINAL / SETTLED — Brisbane 7.13 (55) d. GWS 3.6 (24); GWS +29.5 LOSS, Under 95.5 WIN | 2026-09-05(b) audit; L-077 adopted; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-299 | Mali (W) vs Spain (W) — FIBA Women's World Cup Group A | FINAL / SETTLED — Mali 82–73 Spain (major upset); Spain -25.5 LOSS, Under 144.5 LOSS | 2026-09-05(b) audit; deep retrospective, L-076 adopted; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-300 | Rotterdam Dockers vs Edinburgh Castle Rockers — ETPL Match 14 | FINAL / SETTLED — ECR 148 (19.3 ov) d. Rotterdam 93 (18 ov) by 55 runs; ECR powerplay 28/3; PP Over 50.5 LOSS, PP Under 50.5 WIN, 20-ov Under 168.5 WIN | 2026-09-06 audit closed the powerplay evidence gap from `SRC-ESPN-SITE-API-CRICKET`; cross-checked against ESPNcricinfo fall of wickets. Deep Rank-#1-loss retrospective recorded (L-083, bimodal phase totals); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-301 | Cronulla Sharks vs Melbourne Storm — NRL Round 27 | FINAL / SETTLED — Melbourne 24–20 Cronulla (last-second try); Storm -8.5 LOSS, Under 52.5 WIN | 2026-09-05(b) audit; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-302 | Newcastle United vs AFC Bournemouth — EPL Matchweek 3 | FINAL / SETTLED — 2-2; Bournemouth 3 corners, Newcastle 4; BOU Over 2.5 corners WIN, 1H Over 0.5 WIN, FT Over 2.5 WIN | 2026-09-06 audit closed the corners evidence gap from `SRC-ESPN-SITE-API-SOCCER` (`eng.1`/`401879286`, `wonCorners`). This settlement falsified L-073's stated premise; see L-081; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-303 | Nigeria (W) vs Hungary (W) — FIBA Women's World Cup Group B | FINAL / SETTLED — Nigeria 81–53 Hungary; Nigeria +25.5 WIN, Under 145.5 WIN | 2026-09-05(b) audit; clean top-two win; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-304 | Slavia Praha vs Zbrojovka Brno — Chance Liga | FINAL / SETTLED — 4–0, HT 1–0 | Full five-rank slate recovered from preserved mini: W/W/W/L/L. Official Slavia corners 5. Prior archival-omission claim withdrawn.; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-305 | Dublin Guardians vs Amsterdam Flames — ETPL | FINAL / SETTLED — Amsterdam 169/7 vs Dublin 160/8 | Full FOUR-rank slate recovered: W/L/W/L. PP 60/1; batting-first condition met. Prior archival-omission claim withdrawn.; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-306 | Manchester City v Coventry | FINAL / SETTLED | City 1–0 Coventry; W/L/L/W/L; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-306); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-307 | India Women v Pakistan Women | ADMINISTRATIVE / NO SCORED TRIAL | ADMINISTRATIVE / NO FORECAST ISSUED; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-307); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-308 | Francisco Cerundolo v Taylor Fritz | FINAL / SETTLED | Cerundolo 3–2 Fritz, games 25–23; W/W/L/L; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-308); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-309 | Gardner-Webb v Wofford | FINAL / SETTLED | Wofford 17–13 Gardner-Webb; W/L/W/L; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-309); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-310 | Luciano Darderi v Dane Sweeny | FINAL / SETTLED | Darderi 3–0 Sweeny, games 18–10; L/L/W/W; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-310); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-311 | Barbados Women v Trinbago Knight Riders Women | FINAL / SETTLED | TKR Women 155 beat Barbados 134, PP 71/1; L/L/W/W; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-311); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-312 | Detroit Tigers v Cleveland Guardians | FINAL / SETTLED | Detroit 6–0 Cleveland; W/L/W/L; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-312); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-313 | Cincinnati Reds v Milwaukee Brewers | FINAL / SETTLED | Cincinnati 5–3 Milwaukee; L/L/W/W; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-313); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-314 | Los Angeles Angels v Pittsburgh Pirates | FINAL / SETTLED | Angels 6–1 Pittsburgh; W/L/W/L/W/L; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-314); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-315 | Melbourne v West Coast (AFLW) | FINAL / SETTLED | Melbourne 81–44 West Coast; L/L/W/W; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-315); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-316 | Doosan Bears v SSG Landers (superseded card) | CANONICAL ALIAS OF P-317; no separate trial | SUPERSEDED / ARCHIVAL ONLY, same event as P-317; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-316); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-317 | Doosan Bears v SSG Landers | FINAL / SETTLED | Doosan 16–9 SSG; L/L/W/W; [Full retrospective](archive/mini_logs/PREDICTION_MINI_LOG_SETTLEMENT_2026-09-06.md#p-317); [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-318 | Henan vs Chengdu Rongcheng — CSL R26 | FINAL / SETTLED | Henan 0–0 Chengdu; L/L/L/W/W; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-319 | Yunnan Yukun vs Liaoning Tieren — CSL R26 | FINAL / SETTLED (`START-CROSSED / LIVE 0-0`) | Yunnan 5–0; W/W/W/L/L; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-320 | Tianjin Jinmen Tigers vs Zhejiang — CSL R26 | FINAL / SETTLED | Tianjin 2–1; W/L/W/L/L; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-321 | Sønderjyske vs AC Horsens — Denmark Superliga R7 | FINAL / SETTLED | Sønderjyske 2–5; W/L/W/L/L; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-322 | South Africa vs Zimbabwe — Namibia T20I Tri-Series Final | FINAL / SETTLED (`START-CROSSED / TOSS-CONDITIONAL`) | SA 205/5 bt Zimbabwe 157; W/W/L/L; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-323 | Everton vs Manchester United — EPL MW3 | FINAL / SETTLED (`EPL PRIMARY_SCORED`) | Everton 2–2; L/L/W/L/W; Brier 0.3749; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-324 | Valencia vs Barcelona — LaLiga MD4 | ADMINISTRATIVE / NO SCORED TRIAL | Valencia 0–5 Barcelona; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-325 | Bangladesh W vs Sri Lanka W — Women's Asia Cup M10 | FINAL / SETTLED | BAN 114/8; SL won by 4 wkts; W/W/L/L; Brier 0.1332; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-326 | Western Carolina @ Campbell — NCAA FCS | ADMINISTRATIVE / NO SCORED TRIAL | Campbell 28–19; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-327 | Angers SCO vs Rennes — Ligue 1 | FINAL / SETTLED (best card of cohort) | Angers 1–2; W/W/W/L/L; Brier 0.1149; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-328 | Arsenal vs Chelsea — EPL MW3 | FINAL / SETTLED (`EPL PRIMARY_SCORED`) | Arsenal 2–1; W/W/W/L/L; Brier 0.1582; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-329 | Bologna vs Sassuolo — Serie A MD3 | FINAL / SETTLED | Bologna 2–2; W/L/W/L/W; Brier 0.2460; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-330 | Puerto Rico W vs Belgium W — FIBA W WC | ADMINISTRATIVE / NO SCORED TRIAL | Puerto Rico 64–76; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-331 | Milwaukee Brewers @ Cincinnati Reds — MLB | FINAL / SETTLED (`MLB PRIMARY_SCORED`) | Cincinnati 12–8; W/W/L/L; Brier 0.1893; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-332 | Deportivo Alavés vs CA Osasuna — LaLiga MD4 | FINAL / SETTLED | Alavés 5–2; L/L/W/L/W; Brier 0.2876; [canonical log](PREDICTION_LOG_COMBINED_2.md) |
| P-333 | Pakistan W vs Hong Kong W — Women's T20 Asia Cup Gp A | ADMINISTRATIVE / NO SCORED TRIAL | Pakistan 143/8 bt Hong Kong 71 by 72 runs; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-334 | Germany W vs Mali W — FIBA W World Cup Gp A | ADMINISTRATIVE / NO SCORED TRIAL | Germany 83–58 Mali; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-335 | Washington Nationals @ San Diego Padres — MLB | FINAL / SETTLED (`MLB PRIMARY_SCORED`) | SD 3–2 WSH; W/L/L/W; winner W; Brier 0.2541; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-336 | Carabobo FC vs Estudiantes de Mérida — Venezuela Clausura J8 | FINAL / SETTLED — top 3 rows all won | Carabobo 1–0 (HT 1–0); W/W/W/L/L; winner W; Brier 0.1751; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-337 | Barracas Central vs Argentinos Juniors — Argentina Clausura F8 | FINAL / SETTLED — deep retro (R2+R3 lost, winner wrong) | 0–0 (HT 0–0); W/L/L/W/L; winner L (draw); Brier 0.2603; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-338 | Iva Jovic vs Coco Gauff — US Open Women's R16 | FINAL / SETTLED — best card of cohort, top 2 won | Gauff 6–1, 6–4; W/W/L/L; winner W; Brier 0.2163; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-339 | Doosan Bears @ Hanwha Eagles — KBO | FINAL / SETTLED — deep Rank-#1 retro | Hanwha 6–1; L/L/W/W; winner W; Brier 0.3368; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-340 | Incheon United vs Bucheon FC 1995 — K League 1 R28 | FINAL / SETTLED — top 2 rows both won | Incheon 2–1 (HT 1–1); W/W/L/W/L; winner W; Brier 0.2155; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-341 | BUL FC vs Ntugasaze FC — Uganda Premier League R3 | FINAL / PARTIAL; corner field pending | BUL 4–1 (HT 2–1); W/L/—/W/L; winner W; 4-row Brier 0.2443; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-342 | MŠK Novohrad Lučenec vs KFC Komárno — Slovnaft Cup R3 | FINAL / PARTIAL; corner field pending | Komárno 2–0 (HT 0–0); L/L/—/W/W; winner W; 4-row Brier 0.3880; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-343 | Bangladesh W vs UAE W — Women's T20 Asia Cup Gp B | ADMINISTRATIVE / NO SCORED TRIAL | Bangladesh 103/7 bt UAE 69/9 by 34 runs; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-344 | Hungary W vs Japan W — FIBA W World Cup Qual. to QF | FINAL / SETTLED — deep Rank-#1 retro; mini-log's stated 0.2834 corrected | Hungary 84–63 (total 147); L/W/L/W; winner W; Brier 0.3334; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-345 | Club Brugge v Aston Villa — UCL MD1 | FINAL / SETTLED (corner row settled at UEFA this pass) — deep Rank-#1 retro | R1 L, R2 W, R3 W, R4 W, R5 L; winner L; Brier 0.2466; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-346 | AEK Athens v LASK — UCL MD1 | FINAL / SETTLED — all five rows won | W W W W W; winner W; Brier 0.0816; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-347 | Rangers @ Mariners (`MLB PRIMARY_SCORED`) | FINAL / SETTLED | W L W L; winner W; Brier 0.2374; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-348 | Blue Jays @ Athletics (`MLB PRIMARY_SCORED`) | FINAL / SETTLED | W L L L; winner W; Brier 0.2803; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-349 | Cardinals @ Giants (`MLB PRIMARY_SCORED`) | FINAL / SETTLED — all four rows won | W W W W; winner L; Brier 0.1440; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-350 | Shelton v Alcaraz — US Open men's QF | FINAL / SETTLED — deep Rank-#1 retro | L W W W; winner = R1; Brier 0.2574; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-351 | Reds @ Dodgers (`MLB PRIMARY_SCORED`) | FINAL / SETTLED — top two won | W W L L; winner W; Brier 0.2460; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-352 | Namibia v South Africa — 1st ODI | FINAL / SETTLED — deep Rank-#1 retro | L W W W; winner W; Brier 0.2158; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-353 | Dragons @ Giants — NPB, 9 Sep | FINAL / SETTLED | W L W L; winner L; Brier 0.2549; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-354 | Carp @ Tigers — NPB | FINAL / SETTLED | W L L W; winner L; Brier 0.2968; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-355 | Sydney FC v Melbourne Victory — Australia Cup SF | FINAL / SETTLED (corner row settled at FotMob this pass) — top two won | W W L W W; winner L; Brier 0.1531; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-356 | KT @ Samsung — KBO | FINAL / SETTLED — deep Rank-#1 retro | L W W W; winner L; Brier 0.2418; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-357 | Dublin Guardians v Belfast Wolves — ETPL M18 | FINAL / SETTLED — deep Rank-#1 retro | L L W W; winner L; Brier 0.3377; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-358 | Puerto Rico W v China W — FIBA WWC (mini-log alias `TMP-CANON-20260911-01`, retired) | FINAL / SETTLED — deep Rank-#1 retro | L W L W; winner W; Brier 0.2973; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-359 | Jordan v Chinese Taipei — Asian Games | FINAL / SETTLED | W L W L; winner L; Brier 0.2467; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-360 | South Korea v Saudi Arabia — Asian Games | FINAL / SETTLED | W L W L; winner W; Brier 0.2409; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-361 | Dragons @ Giants — NPB, 10 Sep | FINAL / SETTLED | W L W L; winner W; Brier 0.2493; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-362 | Eagles @ Landers — KBO | FINAL / SETTLED | W L W L; winner W; Brier 0.2450; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-363 | Roosters W v Bulldogs W — NRLW R11 | FINAL / SETTLED — top two won | W W L L; winner W; Brier 0.1773; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-364 | England v Pakistan — 3rd Test (Day-2 card) | FINAL / SETTLED (2026-09-15) — England won by 8 wickets on Day 4 (12 Sep); winner label settled | L L W W; winner **W**; Brier 0.3429 (4 ranked rows; winner label not a Brier row); [canonical log](PREDICTION_LOG_COMBINED_3.md) §"2026-09-15"; [combined log §"2026-09-15"](PREDICTION_LOG_COMBINED_3.md) |
| P-365 | Uni-Lions @ CTBC Brothers — CPBL | FINAL / SETTLED — deep Rank-#1 retro | L W L W; winner W; Brier 0.2768; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-366 | Rotterdam v Glasgow — ETPL M19 | FINAL / CLOSED; C02/C03 terminal censored, other rows settled | W C C L; winner W; Brier 0.1936 (2 rows); [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-367 | China W v France W — FIBA WWC QF | FINAL / SETTLED — top two won | W W L L; winner W; Brier 0.2071; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-368 | Al Jazira v Al Nasr — UAE Pro League | FINAL / PARTIAL; corner field pending | W P L W L; winner L (draw); Brier 0.1917 (4 rows); [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-369 | Dubai United v Shabab Al Ahli — UAE Pro League | FINAL / PARTIAL; corner field pending | P L L W W; winner L (draw); Brier 0.3909 (4 rows); [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-370 | Jamaica Empress W v TKR W — WCPL | ADMINISTRATIVE / NO SCORED TRIAL | none issued; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-371 | Belgium W v Germany W — FIBA WWC QF | FINAL / SETTLED — deep Rank-#1 retro | L L W W; winner L; Brier 0.3145; [canonical log](PREDICTION_LOG_COMBINED_3.md) |
| P-372 | — | RESERVED / UNUSED — no record was ever issued under this ID (both external sessions started at P-373 / P-390 / P-407) | none |
| P-373 | Tampa Bay Rays @ Atlanta Braves — MLB — 2026-09-10 (Atlanta local) | FINAL / SETTLED | L W L W |
| P-374 | Fenerbahçe vs Roma — UEFA Champions League — 2026-09-10 | FINAL / SETTLED — canonical record for Fenerbahçe v Roma; absorbs TMP-SETTLED-20260911-01 | W W W L L |
| P-375 | Coco Gauff vs Elena Rybakina — US Open Women — Semifinal | FINAL / SETTLED | W W L L |
| P-376 | San Francisco 49ers vs Los Angeles Rams — NFL Week 1 — Melbourne | FINAL / SETTLED | W L W L |
| P-377 | Xelajú MC vs Cobán Imperial — Guatemala Liga Nacional Apertura 2026 | FINAL / PARTIAL — C02 corners provisional (TMP-OPEN-20260912-01) | L P L W W |
| P-378 | Philippines vs Bahrain — 2026 Aichi-Nagoya Asian Games Men's Basketball | FINAL / SETTLED | L L W W |
| P-379 | Namibia vs South Africa — 2nd ODI — South Africa tour of Namibia 2026 | FINAL / SETTLED | W W L L |
| P-380 | Wests Tigers (W) vs Canberra Raiders (W) — NRLW Round 11, 2026 | FINAL / SETTLED | W W L L |
| P-381 | Chiba Lotte Marines @ Fukuoka SoftBank Hawks — NPB Pacific League | FINAL / SETTLED | W W L L |
| P-382 | Saitama Seibu Lions @ Orix Buffaloes — NPB Pacific League | FINAL / SETTLED | L W W L |
| P-383 | Yokohama DeNA BayStars @ Hiroshima Toyo Carp — NPB Central League | FINAL / SETTLED | L L W W |
| P-384 | Kiwoom Heroes @ Samsung Lions — KBO League | FINAL / SETTLED | W W L L |
| P-385 | KT Wiz @ Lotte Giants — KBO League | FINAL / SETTLED | W L W L |
| P-386 | South Sydney Rabbitohs vs Newcastle Knights — NRL Finals Week 1 Elimination Final | FINAL / SETTLED | W L W L |
| P-387 | Kyoto Sanga F.C. vs Kashiwa Reysol — J1 League | FINAL / SETTLED | W L L W L |
| P-388 | Fremantle Dockers vs Geelong Cats — AFL First Semi-Final | FINAL / SETTLED | L L W W |
| P-389 | Dublin Guardians vs Edinburgh Castle Rockers — ETPL 2026 Match 21 | ADMINISTRATIVE / NO FORECAST (toss gate withheld correctly) | none issued |
| P-390 | Cincinnati Reds @ Milwaukee Brewers — MLB | FINAL / SETTLED | W L W L |
| P-391 | Cleveland Guardians @ Minnesota Twins — MLB | FINAL / SETTLED | L W L W |
| P-392 | Chicago White Sox @ St. Louis Cardinals — MLB | FINAL / SETTLED | W W L L |
| P-393 | Seattle Mariners @ Athletics — MLB | FINAL / SETTLED | L W L W |
| P-394 | Parramatta Eels Women vs North Queensland Cowboys Women — NRLW | FINAL / SETTLED | W W L L |
| P-395 | Belfast Wolves vs Rotterdam Dockers — European T20 Premier League | FINAL / SETTLED | W W L L |
| P-396 | Brisbane Lions vs Adelaide Crows — AFL Semi Final | FINAL / SETTLED | L L W W |
| P-397 | Cronulla-Sutherland Sharks vs North Queensland Cowboys — NRL Elimination Final | FINAL / SETTLED | L L W W |
| P-398 | Racing Santander vs Deportivo Alavés — La Liga | FINAL / SETTLED | W W L W L |
| P-399 | Genoa vs Frosinone — Serie A | FINAL / PARTIAL — C02 corners provisional (TMP-OPEN-20260914-01) | W P W L L |
| P-400 | Trinbago Knight Riders Women vs Guyana Amazon Warriors Women — WCPL | FINAL / SETTLED | W W L L |
| P-401 | IFK Göteborg vs Halmstads BK — Allsvenskan | FINAL / PARTIAL — C01, C03 corners provisional (TMP-OPEN-20260914-02/-03) | P W P L W |
| P-402 | Tottenham Hotspur vs Everton — Premier League | FINAL / SETTLED (2026-09-15: corners settled at Premier League official record; TMP-OPEN-20260914-04/-05 retired) | W W W L L |
| P-403 | Colorado Rockies @ Detroit Tigers — MLB | FINAL / SETTLED | L W L W |
| P-404 | Seattle Mariners (Bryan Woo) @ Athletics (Gage Jump) — MLB | FINAL / SETTLED | L L W W |
| P-405 | Chunichi Dragons @ Hanshin Tigers — NPB | FINAL / SETTLED | W W L L |
| P-406 | Edinburgh Castle Rockers vs Amsterdam Flames — ETPL Match 24 | FINAL / SETTLED (2026-09-16: six-over rows settled at ESPN cricket API event 1547895 — Edinburgh 68/2 after 6.0; TMP-OPEN-20260914-06 retired) | W L W L |
| P-407 | Club Brugge vs Royal Antwerp FC — Belgium Jupiler Pro League | FINAL / PARTIAL — C01 corners provisional (TMP-OPEN-20260915-01) | P W W L W |
| P-408 | Coventry City vs Brighton & Hove Albion — English Premier League | FINAL / SETTLED | L W W W W |
| P-409 | Lille OSC vs ESTAC Troyes — French Ligue 1 | FINAL / PARTIAL — C02 corners provisional (TMP-OPEN-20260915-02) | W P W W W |
| P-410 | RB Leipzig vs Hamburger SV — German Bundesliga | FINAL / PARTIAL — C05 corners provisional (TMP-OPEN-20260915-03) | W W W W P |
| P-411 | Spain (W) vs Germany (W) — FIBA Women's Basketball World Cup 2026, 3rd Place | FINAL / SETTLED | L W L W |
| P-412 | Atlanta Falcons @ Pittsburgh Steelers — NFL Regular Season Week 1 | FINAL / SETTLED | L W L W |
| P-413 | Baltimore Ravens @ Indianapolis Colts — NFL Regular Season Week 1 | FINAL / SETTLED | L L W W |
| P-414 | Buffalo Bills @ Houston Texans — NFL Regular Season Week 1 | FINAL / SETTLED | L L W W |
| P-415 | LA Angels @ Washington Nationals — MLB | ADMINISTRATIVE / NOT ISSUED (interrupted) | none issued |
| P-416 | New York Mets @ New York Yankees — MLB | FINAL / SETTLED | W L W L |
| P-417 | Chunichi Dragons @ Hanshin Tigers — NPB Central League | FINAL / SETTLED | W L W L |
| P-418 | Drukpa FC vs Royal Thimphu College (RTC) FC — Bhutan Premier League | OPEN — RESULT NOT RECOVERED (2026-09-16 re-classification): fixture listed by RSSSF Round 15 [Sep 14], unscored, page updated 11 Sep; the earlier "no Drukpa–RTC match" evidence was a BBS report dated 2026-07-17 (TMP-OPEN-20260915-04) | 5 rows issued; none graded |
| P-419 | Djurgårdens IF vs GAIS — Sweden Allsvenskan | FINAL / PARTIAL — C05 corners provisional (TMP-OPEN-20260915-05) | W W W W P |
| P-420 | Atlanta Braves @ Chicago Cubs — MLB | FINAL / SETTLED | L W L W |
| P-421 | New York Yankees @ Minnesota Twins — MLB | FINAL / SETTLED | W W L L |
| P-422 | Denver Broncos @ Kansas City Chiefs — NFL Regular Season Week 1 | FINAL / SETTLED | L W L W |
| P-423 | San Diego Padres @ Colorado Rockies — MLB | FINAL / SETTLED | L W W L |
| P-424 | Amsterdam Flames vs Dublin Guardians — ETPL 2026 Match 26 | ADMINISTRATIVE / NO SCORED TRIAL — start-crossing fail-close; no forecast issued | none issued; final Amsterdam 214/5 bt Dublin 155/9, PP 48/2 |
| P-425 | Daejeon Hana Citizen vs Kyoto Sanga — AFC Champions League Elite MD1 | FINAL / SETTLED | W L W L W; winner W; Brier 0.2416 |
| P-426 | Gamba Osaka vs Cong An Ha Noi — AFC Champions League Elite MD1 | FINAL / SETTLED | W L L L L; winner W; Brier 0.3816 |
| P-427 | Biotekno Körfez Basket vs Kolossos H Hotels — BCL Qualification Round | FINAL / SETTLED — deep Rank-#1 retro (top two both lost) | L L W W; winner L; Brier 0.3542 |
| P-428 | Edinburgh Castle Rockers vs Rotterdam Dockers — ETPL Match 27 | ADMINISTRATIVE / NO SCORED TRIAL — start-crossing fail-close; no forecast issued | none issued; final Rotterdam 181/6 bt Edinburgh 176/5, PP 54/2 |
| P-429 | Afghanistan vs India — 2nd T20I, Delhi | FINAL / SETTLED — top two both won; both XIs confirmed | W W W L; winner W; Brier 0.1635 |
| P-430 | Al Ain FC vs Al Nassr — AFC Champions League Elite MD1 | FINAL / PARTIAL — C05 corners unresolved (TMP-OPEN-20260917-01); deep Rank-#1 retro | L W W L P; winner L; 4-row Brier 0.3459 |
| P-431 | England vs Sri Lanka — 1st T20I, Southampton | FINAL / SETTLED — top two both won | W W L L; winner W; Brier 0.1925 |
| P-432 | KT Wiz @ Hanwha Eagles — KBO | FINAL / SETTLED — game ended 4–4 (terminal tie); winner label did not realise | W W L L; winner tie; Brier 0.1525 |
| P-433 | LG Twins @ NC Dinos — KBO | FINAL / SETTLED | W W L W; winner W; Brier 0.2017 |
| P-434 | Samsung Lions @ Doosan Bears — KBO | FINAL / SETTLED — all four ranked rows won | W W W W; winner L; Brier 0.0809 |
| P-435 | SSG Landers @ Lotte Giants — KBO | FINAL / SETTLED — all four ranked rows won | W W W W; winner W; Brier 0.0629 |
| P-436 | Jeonbuk Hyundai Motors vs Kashiwa Reysol — AFC Champions League Elite MD1 | FINAL / SETTLED — all five ranked rows won | W W W W W; winner L; Brier 0.0579 |
| P-437 | Port FC vs Vissel Kobe — AFC Champions League Elite MD1 | FINAL / SETTLED — all five ranked rows won | W W W W W; winner W; Brier 0.0439 |
| P-438 | Al-Wahda Abu Dhabi vs Kuwait SC — AFC Champions League Two Group A | FINAL / SETTLED — **Rank #1 LOSS; both top two lost**; deep Rank-#1 retro (diagnosis corrected from the mini log's) | L L L W L; winner W; Brier 0.5053 |
| P-439 | Al Khaldiya vs Nasaf Qarshi — AFC Champions League Two Group A | FINAL / SETTLED — all five ranked rows won (0–0) | W W W W W; winner L (draw); Brier 0.0378 |
| P-440 | Ararat-Armenia vs Sparta Praha — UEFA Europa League MD1 | FINAL / SETTLED — phase Under won, 90-minute Under lost on the same card | W W W L W; winner W; Brier 0.1590 |
| P-441 | Omonia Nicosia vs Celta Vigo — UEFA Europa League MD1 | FINAL / SETTLED — **all five ranked rows won; best card in Part 4** | W W W W W; winner L; Brier 0.0112 |
| P-442 | Chicago White Sox @ Cleveland Guardians — MLB | FINAL / SETTLED — **Rank #1 LOSS**; deep retro (middle-relief branch) | L W L W; winner W; Brier 0.3131 |
| P-443 | San Francisco Giants @ St. Louis Cardinals — MLB | FINAL / SETTLED — 10 innings; **regulation 4–4, exactly the push at L=8** | W W L L; winner L; Brier 0.1958 |
| P-444 | New York Yankees @ Minnesota Twins — MLB | FINAL / SETTLED — 13 innings; **Rank #1 LOSS; both top two lost**; deep retro (margin identity + extras) | L L W W; winner L; Brier 0.2967 |
| P-445 | Barbados Tridents vs Jamaica Kingsmen — CPL 2026 Eliminator | **FINAL / CONDITION NOT MET — all four ranked rows NO ACTION** (Jamaica bowled first; batting-first targets never activated). Process success; excluded from every cohort rate | — — — —; winner L; no Brier |
| P-446 | Atlanta Braves @ Chicago Cubs — MLB | FINAL / SETTLED | W L W L; winner W; Brier 0.2373 |
| P-447 | Boston Red Sox @ Texas Rangers — MLB | FINAL / SETTLED | W L W L; winner W; Brier 0.1903 |
| P-448 | Kansas City Royals @ Houston Astros — MLB | FINAL / SETTLED — both top two won | W W L L; winner L; Brier 0.1587 |
| P-449 | San Diego Padres @ Colorado Rockies — MLB | FINAL / SETTLED | W L L W; winner W; Brier 0.2513 |
| P-450 | Miami Marlins @ Arizona Diamondbacks — MLB | FINAL / SETTLED — both top two won | W W L L; winner L; Brier 0.1910 |
| P-451 | Dorados de Chihuahua vs El Calor de Cancún — LNBP Jornada 20 | **FINAL / BLOCKED AT ISSUE — `BK-P1 = FAIL`, no forecast issued, NOT GRADED.** Final recovered 2026-09-17(b): **Dorados 97–86** (rendered `lnbp.mx/Dorados/team_results.html`) | —; no winner issued; no Brier |

| P-452 | Cricket / Afghanistan vs India T20I Series 2026 — Afghanistan vs India, 3rd T20I | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-453 | Baseball / MLB — Milwaukee Brewers @ Pittsburgh Pirates | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-454 | Soccer / Denmark DBU Pokalen (Betano Pokalen) — Vejle Boldklub vs Brøndby IF | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-455 | Baseball / MLB — Los Angeles Dodgers @ Cincinnati Reds | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-456 | Soccer / Spain LaLiga — Real Betis vs Getafe CF | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-457 | Cricket / Zimbabwe v Australia ODIs 2026 — Zimbabwe vs Australia, 2nd ODI | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-458 | Baseball / NPB Central League — Chunichi Dragons @ Yomiuri Giants | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-459 | AFL / 2026 Toyota AFL Finals Series — Sydney Swans vs Fremantle Dockers, Preliminary Final | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-460 | Baseball / Taiwan CPBL — Rakuten Monkeys @ Fubon Guardians | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-461 | Tennis / WTA 125 Valencia — Clara Burel vs Guiomar Maristany Zuleta De Reales, Quarterfinal | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-462 | Soccer / Chinese Super League — Zhejiang FC vs Wuhan Three Towns | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-463 | Baseball / MLB — Chicago Cubs @ Cincinnati Reds | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-464 | Baseball / MLB — Milwaukee Brewers @ Baltimore Orioles | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-465 | Basketball / WNBA — Indiana Fever @ Toronto Tempo | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-466 | Soccer / Argentina Torneo Clausura — Racing Club vs Sarmiento | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-467 | Baseball / MLB — Toronto Blue Jays @ Texas Rangers | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-468 | Basketball / WNBA — Portland Fire @ Golden State Valkyries | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-469 | Australian Rules Football / AFL Finals — Hawthorn vs Brisbane Lions | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-470 | Baseball / NPB — Saitama Seibu Lions @ Chiba Lotte Marines | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-471 | Basketball / Australia NBL — Melbourne United vs Adelaide 36ers | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-472 | American Football / NCAA FBS — Coastal Carolina @ Delaware | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-473 | Soccer / English Premier League — Nottingham Forest vs Coventry City | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-474 | MLB — Athletics @ Cleveland Guardians | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-475 | WNBA — Chicago Sky @ Atlanta Dream | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-476 | MLB — Minnesota Twins @ Los Angeles Angels | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-477 | Australia NBL — Sydney Kings vs Cairns Taipans | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-478 | Soccer / Sweden Allsvenskan — Djurgårdens IF vs IF Elfsborg | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-479 | Cricket / European T20 Premier League Final — Edinburgh Castle Rockers vs Belfast Wolves | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-480 | Soccer / Denmark Superligaen — Viborg FF vs FC Nordsjælland | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |
| P-481 | Soccer / Spain La Liga — Villarreal vs Levante | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: `PREDICTION_LOG_COMBINED_4.md` 2026-09-21 rollover import; original mini-log reasoning, source register and retrospective preserved there |

| P-482 | Cricket / CPL 2026 Final — Antigua & Barbuda Falcons vs Jamaica Kingsmen | FINAL / SETTLED / RETROSPECTIVE COMPLETE | Canonical source: PREDICTION_LOG_COMBINED_5.md; full card and review in the P-482-P-493 predecessor mini log |
| P-483 | Tennis / WTA 250 Korea Open (Seoul) R32 — Katie Volynets vs Elvina Kalieva | FINAL / SETTLED / RETROSPECTIVE COMPLETE (ENHANCED) | Canonical source: PREDICTION_LOG_COMBINED_5.md; full card and review in the P-482-P-493 predecessor mini log |
| P-484 | WNBA — Atlanta Dream @ New York Liberty | FINAL / SETTLED | Retained as actual P-484 in collision with later Padres claim; full card and review in `archive/mini_logs/originals_2026-09-23/PREDICTION_MINI_RUNNING_LOG_MERGED_P482_ONWARD_DOCUMENTS_COPY_2026-09-23.md` (Part 5 custody row) **Imported verbatim to Part 5 §"2026-09-25(a)"**, with the final re-verified 2026-09-25 (G-L13). |
| P-485 | NFL — New York Giants @ Los Angeles Rams | FINAL / SETTLED; START_CROSSED / PREGAME STATUS UNVERIFIED | Full card and review in `archive/mini_logs/originals_2026-09-23/PREDICTION_MINI_RUNNING_LOG_MERGED_P482_ONWARD_DOCUMENTS_COPY_2026-09-23.md` (Part 5 custody row; full import pending) **Imported verbatim to Part 5 §"2026-09-25(a)"**, with the final re-verified 2026-09-25 (G-L13). |
| P-486 | MLB — Minnesota Twins @ San Francisco Giants | FINAL / SETTLED | Full card and review in `archive/mini_logs/originals_2026-09-23/PREDICTION_MINI_RUNNING_LOG_MERGED_P482_ONWARD_DOCUMENTS_COPY_2026-09-23.md` (Part 5 custody row; full import pending) **Imported verbatim to Part 5 §"2026-09-25(a)"**, with the final re-verified 2026-09-25 (G-L13). |
| P-487 | WNBA — Dallas Wings @ Phoenix Mercury (22 Sep 2026, 12:00 AEST) | FINAL / SETTLED 2026-09-23(d); pre-tip freeze ~12:01 AEST v actual tip 12:07:42 AEST | PHX 87–86. Rank-1 Mercury +5.5 W; Over 174.5 L (`TOP_OU_REVIEW`); Under W; Dallas −5.5 L; winner L. Card body recovered from the operator; promoted from TMP-20260922-WNBA-DAL-PHX. Part 5 §"2026-09-23(d)" |
| P-488 | WTA Singapore — Vivian Wolff vs Oleksandra Oliynykova | FINAL / SETTLED | Full card and review in `archive/mini_logs/originals_2026-09-23/PREDICTION_MINI_RUNNING_LOG_MERGED_P482_ONWARD_DOCUMENTS_COPY_2026-09-23.md` (Part 5 custody row; full import pending) **Imported verbatim to Part 5 §"2026-09-25(a)"**, with the final re-verified 2026-09-25 (G-L13). |
| P-489 | NPB — Chunichi Dragons @ Yokohama DeNA BayStars — **22 Sep 2026, game 24** (Azuma v Muller) | FINAL / SETTLED 2026-09-23; START_CROSSED (outside pregame metrics) | DeNA 7–3. Rank-1 Under 6.5 L (`TOP_OU_REVIEW`); DeNA ML W; +1.5 L; winner W. The former "same-event R1" is a different game → TMP-20260923-NPB-CHU-DB-G25. Part 5 §"2026-09-23(c)" |
| P-490 | RESERVED / UNUSED — retired provisional Padres alias | No event maps to this slot; do not reuse |
| P-491 | NPB — Orix Buffaloes @ Chiba Lotte Marines | FINAL / SETTLED 2026-09-23; PREGAME (clean) | Orix 1–0. Rank-1 Orix +1.5 W; Under 7.0 W; Marines ML L; winner L (toss-up). Part 5 §"2026-09-23(c)" |
| P-492 | MLB — San Diego Padres @ Los Angeles Dodgers | FINAL / SETTLED; START_CROSSED / PREGAME STATUS UNVERIFIED | Source claim P-484 and prior provisional P-490 are aliases; full card and review in `archive/mini_logs/originals_2026-09-23/PREDICTION_MINI_RUNNING_LOG_MERGED_P482_ONWARD_DOCUMENTS_COPY_2026-09-23.md` **Imported verbatim to Part 5 §"2026-09-25(a)"**, with the final re-verified 2026-09-25 (G-L13). |
| P-493 | KBO — KIA Tigers @ Doosan Bears (23 Sep) | FINAL / SETTLED; verified 2026-09-24(f) | Doosan 3–2 (walk-off 9th; KBO scoreboard). R1 Doosan +1.5 **W**; R2 Over 7.5 **L** (5; `TOP_OU_REVIEW`); R3 KIA ML L; R4 Under 7.5 W; winner KIA **L**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-494 | WTA 500 Singapore — Mirra Andreeva vs Aliaksandra Sasnovich | FINAL / SETTLED; **LIVE-ISSUED (outside pregame metrics)**; verified 2026-09-24(f) | Andreeva 6–2 6–2 (WTA LS008; ESPN 184095). R1 Under 18.5 **W**; R2 Sasnovich +6.5 **L**; R3 Andreeva −6.5 W; R4 Over 18.5 L; winner Andreeva **W**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-495 | WTA 125 Tolentino — Jessica Pieri vs Leyre Romero Gormaz | FINAL / SETTLED; **Rank-1 failure review** (§(f) E.1); verified 2026-09-24(f) | Pieri 3–6 6–4 6–1 (ESPN 183890). R1 Romero Gormaz −5.5 **L**; R2 Under 19.5 **L** (26; `TOP_OU_REVIEW`); R3 Over 19.5 W; R4 Pieri +5.5 W; winner Romero Gormaz **L**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-496 | ITF M25 Falun — Iiro Vasa vs Wojciech Marek | FINAL / SETTLED; **R2/R3 grades CORRECTED 2026-09-24(f)** | Marek 2–6 6–3 7–6(3); games 15–15 (ITF draws page `M-ITF-SWE-2026-004`; TennisExplorer 3331086). R1 Over 22.5 **W** (30); R2 Vasa +0.5 **W** (was recorded L); R3 Marek −0.5 **L** (was recorded W); R4 Under L; winner Vasa **L**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-497 | LKL — BC Neptūnas vs BC Juventus | FINAL / SETTLED; verified 2026-09-24(f) | Neptūnas 99–84 (18:16, 31:20, 28:20, 22:28; BasketNews 126417). R1 Neptūnas −3.5 **W**; R2 Over 175.5 **W** (183); R3 Under L; R4 Utena +3.5 L; winner Neptūnas **W**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-498 | LKL — BC Šiauliai vs BC Lietkabelis | FINAL / SETTLED; verified 2026-09-24(f) | Šiauliai 86–77 (26:20, 16:25, 22:20, 22:12; BasketNews 126416). R1 Under 171.5 **W** (163); R2 Lietkabelis +3.5 **L**; R3 Šiauliai −3.5 W; R4 Over L; winner Šiauliai **W**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-499 | EuroLeague Women Qualifiers — Flammes Carolo vs KP Brno | FINAL / SETTLED; **Rank-1 failure review** (§(f) E.2); verified 2026-09-24(f) | Carolo 101–81 (FIBA 136152-FCB-KPB). R1 Under 149.5 **L** (182; `TOP_OU_REVIEW`); R2 Brno +26.5 **W**; R3 Carolo −26.5 L; R4 Over W; winner Carolo **W**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-500 | MLB — Washington Nationals @ Detroit Tigers | FINAL / SETTLED; verified 2026-09-24(f) | WSH 4–2 (statsapi 824223). R1 WSH +1.5 **W**; R2 DET ML **L**; R3 Over 7.5 L (6; `TOP_OU_REVIEW`); R4 Under W; winner DET **L**. R1/R2 are a `COVERING_PAIR`. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-501 | MLB — Toronto Blue Jays @ Baltimore Orioles (DH G1) | FINAL / SETTLED; **Rank-1 failure review** (§(f) E.3); verified 2026-09-24(f) | BAL 4–2 (statsapi 824785). R1 Over 7.5 **L** (6; `TOP_OU_REVIEW`); R2 BAL ML **W**; R3 TOR +1.5 L; R4 Under W; winner BAL **W**. The card lineups were stale: BAL 2/9 and TOR 3/9 of the named players started. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-502 | MLB — Chicago White Sox @ Kansas City Royals | FINAL / SETTLED; verified 2026-09-24(f) | KC 5–4 (statsapi 824060). R1 CWS +1.5 **W**; R2 KC +1.5 **W**; R3 Over 8.5 W (9); R4 Under L; winner CWS **L**. R1/R2 are a `COVERING_PAIR`: the "dual run-line" success is mechanical. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-503 | NHL pre-season — Minnesota Wild @ Dallas Stars | FINAL / SETTLED; verified 2026-09-24(f) | DAL 2–0 (NHL 2026010034). R1 DAL ML **W**; R2 Under 5.5 **W**; R3 MIN +1.5 L; R4 Over L; winner DAL **W**. The "confirmed" goalie Oettinger did not play; Poirier played 59:29. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-504 | WNBA — Atlanta Dream @ New York Liberty (23 Sep ET; a different game from P-484) | FINAL / SETTLED; verified 2026-09-24(f) | ATL 83–65 (ESPN 401857213). R1 ATL −4.5 **W**; R2 Under 173.5 **W** (148); R3 Over L; R4 NY +4.5 L; winner ATL **W**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-505 | El Salvador LMB (Clausura R1) — Salvadoreños vs Cojute | FINAL / SETTLED; verified 2026-09-24(f) | 77–71 (xscores 2992343). R1 Under 154.5 **W** (148); R2 Salvadoreños −2.5 **W**; R3 Cojute +2.5 L; R4 Over L; winner Salvadoreños **W**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-506 | MLB — Houston Astros @ Seattle Mariners | FINAL / SETTLED; verified 2026-09-24(f) | SEA 6–5 F/10 (4–4 after 9; statsapi 823086). R1 HOU +1.5 **W**; R2 SEA +1.5 **W**; R3 Under 7.5 L (`TOP_OU_REVIEW`; 8 runs after 9); R4 Over W; winner HOU **L**. R1/R2 are a `COVERING_PAIR`. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-507 | KBO — NC Dinos @ KT Wiz | FINAL / SETTLED; verified 2026-09-24(f) | KT 3–2 (KBO scoreboard; W Daniel, S Kim Jeong-woon). R1 KT ML **W**; R2 Under 9.5 **W** (5); R3 NC +1.5 W; R4 Over L; winner KT **W**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-508 | NBL — SE Melbourne Phoenix vs Melbourne United | FINAL / SETTLED; verified 2026-09-24(f) | MEL 86–61 (ESPN 401875267; PNX 4/41 from three). R1 Under 194.5 **W** (147); R2 Phoenix +2.5 **L**; R3 United −2.5 W; R4 Over L; winner United **W**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| P-509 | NBL — Perth Wildcats vs Adelaide 36ers (RAC Arena, 21:30 AEST 24 Sep; Round 2) | **FINAL / SETTLED 2026-09-24(g)**; **Rank-1 failure review + `TOP_OU_REVIEW`** | PER 98–97 ADL (30-18-22-28 v 20-28-29-20; NBL feed `complete`, ESPN `STATUS_FINAL`, Flashscore `AB÷3`). R1 Under 184.5 **L** (195); R2 36ers −1.5 **L**; R3 Wildcats +1.5 W; R4 Over 184.5 W; winner Adelaide **L**. The card's printed shared-failure state F4 (0.1944) occurred. `C-LINEUP-DIFF`: PER 5/5, ADL 3/5; no S-1 Rev 2 receipt. Card and review: Part 5 §"2026-09-24(g)". |
| P-510 | MLB — St. Louis Cardinals @ Pittsburgh Pirates | FINAL / SETTLED; verified 2026-09-25(e) | STL 1 @ PIT 2 (F/9). R1 Cardinals +1.5 **W**; R2 Over 6.5 **L** (3 runs; `TOP_OU_REVIEW`); R3 Pirates ML W; R4 Under 6.5 W; winner PIT **W**. R1 + R3 `COVERING_PAIR`. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Process record `PROCESS_RECORD_UNVERIFIED` except the feed receipts. Card: Part 5 §"2026-09-25(f)" Appendix F. |
| P-511 | MLB — Los Angeles Angels @ Seattle Mariners | FINAL / SETTLED; verified 2026-09-25(e) | LAA 6 @ SEA 4 (F/9). R1 Mariners ML **L**; R2 Angels +1.5 **W**; R3 Over 7.0 W (10); R4 Under 7.0 L; winner SEA **L**. Rank-1 failure review. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Process record `PROCESS_RECORD_UNVERIFIED` except the feed receipts. Card: Part 5 §"2026-09-25(f)" Appendix F. |
| P-512 | KBO — Hanwha Eagles @ NC Dinos | FINAL / SETTLED; verified 2026-09-25(e) | HWE 7 @ NC 8 (F/9). R1 Dinos ML **W**; R2 Eagles +1.5 **W**; R3 Under 8.5 L (15); R4 Over 8.5 W; winner NC **W**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Process record `PROCESS_RECORD_UNVERIFIED` except the feed receipts. Card: Part 5 §"2026-09-25(f)" Appendix F. |
| P-513 | NPB — Hanshin Tigers @ Yokohama DeNA BayStars | FINAL / SETTLED; verified 2026-09-25(e) | HAN 1 @ DeNA 2 (F/9). R1 Under 7.5 **W** (3); R2 BayStars +1.5 **W**; R3 Tigers ML L; R4 Over 7.5 L; winner HAN **L**. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Process record `PROCESS_RECORD_UNVERIFIED` except the feed receipts. Card: Part 5 §"2026-09-25(f)" Appendix F. |
| P-514 | NBL — Illawarra Hawks @ Brisbane Bullets | FINAL / SETTLED; verified 2026-09-25(e) | ILL 95 @ BRI 103 (18-24-24-29 v 25-25-23-30). R1 Under 188.5 **L** (198); R2 Hawks +1.5 **L**; R3 Bullets −1.5 W; R4 Over 188.5 W; winner ILL **L**. `LINEUP_CLAIM_FALSE` (ILL 3/5, BRI 4/5). Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Process record `PROCESS_RECORD_UNVERIFIED` except the feed receipts. Card: Part 5 §"2026-09-25(f)" Appendix F. |
| P-515 | NRL — Sydney Roosters @ Dolphins (Preliminary Final) | FINAL / SETTLED; verified 2026-09-25(e) | SYD 36 @ DOL 20 (HT 16–6). R1 Under 45.5 **L** (56); R2 Dolphins −2.5 **L**; R3 Roosters +2.5 W; R4 Over 45.5 W; winner DOL **L**. **Score corrected** from 36–14. Summary copied from the issued Field 4 table (`C-SUMMARY-FROM-CARD`). Process record `PROCESS_RECORD_UNVERIFIED` except the feed receipts. Card: Part 5 §"2026-09-25(f)" Appendix F. |
| P-516 | NPB — Chunichi Dragons @ Yokohama DeNA BayStars — 23 Sep 2026, game 25 (alias `TMP-20260923-NPB-CHU-DB-G25`) | FINAL / SETTLED; verified 2026-09-24(f); canonical ID assigned 2026-09-26(a) | DeNA 4–3 F/12 (3–3 after 9). R1 Chunichi +1.5 **W**; R2 DeNA ML **W**; R3 Under 7.5 **W** (7); R4 Over 7.5 L; winner DeNA **W**. R1/R2 are a `COVERING_PAIR`. Frozen 2026-09-23 18:59:17 AEST. Card: Part 5 Appendix Z; settlement §"2026-09-24(e)"/(f); assignment §"2026-09-26(a)". |
| P-517 | NBL — Cairns Taipans vs Tasmania JackJumpers — 23 Sep 2026 (alias `TMP-20260923-NBL-CNS-TAS`; formerly claimed P-487) | FINAL / SETTLED 2026-09-23; canonical ID assigned 2026-09-26(a) | CNS 93–87. R1 JackJumpers +2.5 **L**; R2 Under 186.5 **W** (contract ambiguity recorded); R3 Over 186.5 L; R4 Taipans −2.5 W; winner **L**. Issue time untimestamped (bounded by the 19:30 AEST tip). Card and settlement: Part 5 §"2026-09-23(c)"; assignment §"2026-09-26(a)". |
| P-518–P-522 | Five claimed issues (MLB NYM @ WSH; AFLW GC v STK; KBO HWH @ LOT; ACB BRE v JOV; ACB LLT v CAZ) | RESERVED — under reconciliation; formally excluded from performance, not imported | Original source bytes quarantined in [Part 6](prediction%20logs/PREDICTION_LOG_COMBINED_6.md); checks and formal exclusion in [reconciliation](P518_P522_RECONCILIATION.md). |
| P-523 → | Next new prediction ID (user instruction, 2026-09-28) | OPEN — append in Part 6 after the end marker, sequential in issue order until the user directs a new part | Add one row here per new card. |

## Noncanonical records and retired identity aliases

| ID | Event | Status / mapping |
|---|---|---|
| TMP-20260923-NBL-CNS-TAS | Cairns Taipans vs Tasmania JackJumpers (NBL, 23 Sep; formerly claimed P-487) | **RETIRED alias of canonical P-517** (assigned 2026-09-26(a)). **FINAL / SETTLED 2026-09-23** — CNS 93–87; Rank-1 JackJumpers +2.5 L; Under 186.5 W (contract ambiguity "18.5" recorded); winner L. P-487 now belongs to the earlier WNBA card; this card takes the next free canonical ID at reconciliation. Part 5 §"2026-09-23(c)". |
| TMP-20260922-WNBA-DAL-PHX | Dallas Wings @ Phoenix Mercury (WNBA, 22 Sep) | **RETIRED alias of canonical P-487** (promoted 2026-09-23(d) after the card body was recovered). The partial settlement in §"2026-09-23(c)" is superseded by the full settlement in §"2026-09-23(d)". |
| TMP-20260923-NPB-CHU-DB-G25 | Chunichi Dragons @ Yokohama DeNA BayStars — 23 Sep 2026, game 25 (formerly appended to P-489 as "R1") | **RETIRED alias of canonical P-516** (assigned 2026-09-26(a)). **FINAL / SETTLED; verified 2026-09-24(f)** — DeNA 4–3 **F/12** (3–3 after 9; NPB box). R1 Chunichi +1.5 **W**; R2 DeNA ML **W**; R3 Under 7.5 **W** (7); R4 Over 7.5 L; winner DeNA **W**. R1/R2 are a `COVERING_PAIR`. (An earlier summary of "DeNA +1.5 W; Under 7.0 PUSH" was wrong.) Card: Part 5 Appendix Z. Settlement: §"2026-09-24(e)", audited in §"2026-09-24(f)". |
| TMP-20260923-WTA-SGP-ANDREEVA-SASNOVICH | Mirra Andreeva vs Aliaksandra Sasnovich, WTA Singapore | RETIRED alias of canonical P-494 live view; card now held in the P-495-onward mini log; original source archived byte-exact; no retrospective. |
| LOCAL-GEELONG-20260904 | Geelong v Fremantle (AFL); inherited final Geelong 107-74 | Research-settled local record; never overwrite canonical P-272 Osaka-Siniakova |
| TMP-SETTLED-20260911-01 | Fenerbahce v Roma; unsupplied external P-358 no-forecast record | **RETIRED 2026-09-15(b) — merged into canonical P-374** (the genuine pregame forecast for the same event; final 1-1 re-verified at ESPN 401915444). Not scored twice. `TMP-RECON-20260912-01` retired with it |
| TMP-CANON-20260911-01 | Puerto Rico Women v China Women | RETIRED alias of canonical P-358; not another game |
| C′ `TMP-OPEN-20260915-01` | P-407-C01 (external log C′ numbering) | Same row as canonical `TMP-OPEN-20260915-01`; no separate handle (2026-09-16) |
| C′ `TMP-OPEN-20260915-02` | P-408-C01 Brighton team corners O3.5 | RETIRED alias — canonical row already settled LOSS at the Premier League record (2026-09-15(b)); no handle |
| C′ `TMP-OPEN-20260915-03` | P-409-C02 Troyes team corners O2.5 | RETIRED alias of canonical `TMP-OPEN-20260915-02` |
| C′ `TMP-OPEN-20260915-04` | P-410-C05 Leipzig team corners O4.5 | RETIRED alias of canonical `TMP-OPEN-20260915-03` |
| C′ `TMP-OPEN-20260915-05` | P-418 whole card | RETIRED alias of canonical `TMP-OPEN-20260915-04` |
| C′ `TMP-OPEN-20260915-06` | P-419-C05 total corners O7.5 | RETIRED alias of canonical `TMP-OPEN-20260915-05` |

## Primary result/derivative follow-up queue - 23 (2026-09-17(b))

**Opened and retired within the same pass, 2026-09-17(b):** `TMP-OPEN-20260917-02` — `P-451` LNBP **Jornada 20** final. The external mini log recorded `RESULT_NOT_RELIABLY_RECOVERED` and correctly warned against reusing the Jornada 19 91–89. Recovered from the field owner by escalating to the rendering rung: `lnbp.mx/Dorados/team_results.html` returns HTTP 200 with a JavaScript-only shell to a text fetch, and the per-Jornada finals when rendered — **Dorados 97, El Calor 86**. No forecast was issued on that card (`BK-P1 = FAIL`), so nothing is graded; the handle is closed as a result-recovery item only. Count unchanged at 23.

**Added 2026-09-17 (Part 4 custody):**

| Handle | Parent | Remaining item | Current disposition / next trigger |
|---|---|---|---|
| `TMP-OPEN-20260917-01` | `P-430-C05` | Al Ain team corners Over 3.5 | **Research LOSS, not booked.** The card pre-registered the AFC official match-stat record, which publishes no corner field. ESPN `soccer/afc.champions` (2 Al Ain, 10 Al Nassr) and two secondary displays agree, but ESPN was not pre-registered (§16.10(j)). Retry: an AFC field-owning statistics record, or an explicitly reconciled approved provider |

**Retired 2026-09-16:** `TMP-OPEN-20260914-06` (`P-406-C01/C04`, Edinburgh score after 6.0 overs) — settled at `SRC-ESPN-SITE-API-CRICKET` (`cricket/1547871/summary?event=1547895`, matchnote 767111 in the Edinburgh innings section): **68/2** → C01 Over 50.5 **WIN** (Brier 0.1296), C04 Under 50.5 **LOSS** (0.1296). **Retry pass 2026-09-16 on every Part-3 corner handle:** official records probed — bundesliga.com stats (raw text = zero placeholders; direct HTTP 403), allsvenskan.se match page (JS/cookie wall), plus.ligue1.com live page (empty), proleague.be 2026-27 match slug (404), Lega Serie A 2026-27 page (not found); none settles a row. Part-2 handles were not re-researched this pass.

**Retired 2026-09-15(b):** `TMP-OPEN-20260914-04`/`-05` (P-402 corners — WIN at the Premier League official record, 5+6 = 11, Tottenham 5) and `TMP-SETTLED-20260911-01` / `TMP-RECON-20260912-01` (merged into P-374).

**Retired 2026-09-15:** `TMP-OPEN-20260911-03` (`P-364` potential winner, England) — **WIN**: England 453 & 130/2 bt Pakistan 133 & 449 by 8 wickets, Edgbaston, 9–12 Sep 2026 (Day 4). Evidence and retrospective: [combined log §"2026-09-15"](PREDICTION_LOG_COMBINED_3.md).

| Handle | Parent | Remaining item | Current disposition / next trigger |
|---|---|---|---|
| `TMP-OPEN-20260915-04` | `P-418` whole card | Drukpa v RTC — result | `RESULT_NOT_RECOVERED` (re-classified 2026-09-16). RSSSF `bhutan2026.html` (last updated 11 Sep 2026) lists Round 15 "[Sep 14] Drukpa – RTC" unscored. The BBS report previously cited as "2026-09-15" is `bbs.bt/244289`, published **2026-07-17** (end of first round) — not evidence about 14 Sep. BFF's RTC 1–1 Drukpa report is the 13 Jun first-round meeting. Kickoff-time conflict (12:00 v 13:00 UTC) remains. Retry: RSSSF update, BFF match report or BBS second-round report dated on/after 14 Sep |
| `TMP-OPEN-20260915-01` | `P-407-C01` | Club Brugge team corners O4.5 | PROVISIONAL WIN (ESPN 9); Pro League record not reached — 2026-09-16: 2026-27 proleague.be match slug 404 |
| `TMP-OPEN-20260915-02` | `P-409-C02` | Troyes team corners O2.5 | PROVISIONAL WIN (ESPN 5); LFP record not reached — 2026-09-16: plus.ligue1.com `live/306887` raw text empty (JS) |
| `TMP-OPEN-20260915-03` | `P-410-C05` | RB Leipzig team corners O4.5 | PROVISIONAL WIN (ESPN 8; Guardian/StatMuse/SoccerNews 7 per external log C′ — provider split, both clear 4.5); DFL record not reached — 2026-09-16: bundesliga.com stats raw text is zero placeholders, direct 403; a WebFetch summary's "7–7" is not on the page and is excluded (`G-L13`) |
| `TMP-OPEN-20260915-05` | `P-419-C05` | Total corners O7.5 | PROVISIONAL LOSS (ESPN 2+2 = 4); Allsvenskan record not reached — 2026-09-16: allsvenskan.se page JS/cookie wall. Match disrupted: three red cards (59', 86', 90+10') |
| `TMP-OPEN-20260914-01` | `P-399-C02` | Combined corners O8.5 | PROVISIONAL WIN (ESPN 17 = 8+9; secondaries agree; 2026-09-16 Sky Sport Italia tabellino also 8–9); Serie A record not reached |
| `TMP-OPEN-20260914-02` | `P-401-C01` | Combined corners O8.5 | PROVISIONAL WIN (ESPN 17); Allsvenskan record not reached (2026-09-16: allsvenskan.se JS only) |
| `TMP-OPEN-20260914-03` | `P-401-C03` | IFK team corners O4.5 | PROVISIONAL WIN (ESPN 8) |
| `TMP-OPEN-20260912-01` | `P-377-C02` | Combined corners O8.5 | PROVISIONAL LOSS (secondary 7); ESPN `gua.1` exposes no statistics |
| `TMP-OPEN-20260911-01` | `P-368-C02` | Over 7.5 total corners | `PROVISIONAL RESEARCH WIN` (9; multiple secondary displays; independence unverified; no frozen provider). **2026-09-15:** ESPN has no UAE Pro League route (`uae.1`, `are.1`, `uae.pro_league`, `uae.league` all HTTP 400) |
| `TMP-OPEN-20260911-02` | `P-369-C01` | Under 10.5 total corners | `PROVISIONAL RESEARCH LOSS` (11; multiple secondary displays; independence unverified; no frozen provider). Same ESPN non-coverage finding |
| `TMP-OPEN-20260909-01` | `P-341-C03` | Over 7.5 total corners | `UNSETTLEABLE` to its frozen standard; ESPN `uga.1` still stale — **re-probed 2026-09-15 06:06 UTC: season 2025 ("2025-26"), 0 events on 2026-09-08, newest events 2026-05-23** |
| `TMP-OPEN-20260909-02` | `P-342-C03` | Over 8.5 total corners | `PROVISIONAL RESEARCH WIN` (16) |
| `TMP-OPEN-20260909-03` | `P-126` (appendix A) | corners + event identity | `IDENTITY_STATE_CONFLICT — UNRESOLVED` |
| `TMP-OPEN-20260909-04` | `P-148-C02` (B) | Toluca team corners | `PROVISIONAL LOSS` |
| `TMP-OPEN-20260909-05` | `P-149-C02` (C) | Ventura team corners | `PROVISIONAL WIN` |
| `TMP-OPEN-20260909-06` | `P-176-C05` (E) | Amiens/Versailles U10.5 corners | `PROVISIONAL WIN` (5–3 = 8) |
| `TMP-OPEN-20260909-07` | `P-178-C05` (F) | Cannes/Le Puy U10.5 corners | `PROVISIONAL LOSS` (8–8 = 16) |
| `TMP-OPEN-20260909-08` | `P-179-C05` (G) | Thionville/Paris 13 U10.5 corners | `PROVISIONAL WIN` (8–1 = 9) |
| `TMP-OPEN-20260909-09` | `P-233` (J) | Beijing/Lanzhou O8.5 corners | `PROVISIONAL WIN` (13) |
| `TMP-OPEN-20260909-10` | `P-234-C03` (K) | Dalian/Shenhua O8.5 corners | `PROVISIONAL WIN` (10; disrupted match) |
| `TMP-OPEN-20260909-11` | `P-235` (L) | Shandong/Shanghai Port O8.5 corners | `PROVISIONAL WIN` (14) |

Recheck live/identity first, then move on. Settle only the completed frozen field; append evidence, the why-right/why-wrong retrospective and rule disposition before retiring its handle. Never add these handles as forecast rows.

## Historical documentary/period follow-ups - 5 (2026-09-17(c))

These concern inherited settled records whose later corner adjudication could not be reproduced. They are separate from the primary open items and must not disappear under a generic settled label. **Four of the five were re-probed successfully on 2026-09-16** — full records in [`PREDICTION_LOG_COMBINED_4.md` Appendix A](PREDICTION_LOG_COMBINED_4.md).

**Reopened 2026-09-17(c):** the two earlier period-bound retirements are withdrawn; no valid lower bound on regulation corners was recovered.

| Handle | Parent | Requirement / current disposition (2026-09-17(c)) |
|---|---|---|
| TMP-AUDIT-20260912-01 | P-250-C05 | **No route.** ESPN `chn.fa`, `chn.cup`, `chn.fa_cup`, `chn.super_cup`, `chn.2` all HTTP 400 on 2026-09-16. Requirement unchanged: a China FA Cup field-owner or data-partner corner record |
| TMP-AUDIT-20260912-02 | P-251-C05 | **Reproducible now:** ESPN `ita.coppa_italia` event 401911806 gives Sassuolo 6 + Frosinone 5 = **11** — research WIN, threshold-invariant across every recovered count (10, 11, 11). Still open only for the Lega Serie A record, because ESPN was not pre-registered on the card (§16.10(j)) |
| TMP-AUDIT-20260912-05 | P-265-C05 | **Reproducible now:** ESPN `concacaf.leagues.cup` event 401914297 gives Toluca 4 + León 5 = **9** — research WIN **at exactly the threshold**, so provider-sensitive. Still open for a Leagues Cup official record |
| TMP-AUDIT-20260912-03 | P-255-C05 | UNRESOLVED_PERIOD; require regulation corner split or a sourced upper bound excluding 16+ extra-period corners from the whole-match 24. Prior WIN withdrawn. |
| TMP-AUDIT-20260912-04 | P-256-C05 | UNRESOLVED_PERIOD; require regulation corner split or a sourced upper bound excluding 7+ extra-period corners from the whole-match 15. Prior WIN withdrawn. |

## Legacy task aliases and operator-only records

| Legacy handle | Current custody |
|---|---|
| T-001 | TMP-OPEN-20260909-03 |
| T-002 | TMP-OPEN-20260909-04 |
| T-003 | TMP-OPEN-20260909-05 |
| T-004 | P-166 research settled; operator-only |
| T-005 | TMP-OPEN-20260909-06 |
| T-006 | TMP-OPEN-20260909-07 |
| T-007 | TMP-OPEN-20260909-08 |
| T-008 | P-200 research settled; operator-only |
| T-009 | P-217 research settled; operator-only |
| T-010 | TMP-OPEN-20260909-09 |
| T-011 | TMP-OPEN-20260909-10 |
| T-012 | TMP-OPEN-20260909-11 |
| T-013 | P-274 research settled; operator-only |

TMP-OPEN-20260910-01/-02/-03 are retired: P-345-C03, P-346-C05 and P-355-C05 were settled in the prior September 11 import at their frozen field owners. P-366-C02/C03 are terminal censored. The four operator-only rows require an actual ticket/definition if operator settlement is later requested; no sporting-result search can reconstruct those terms.

Latest live-state reference: [Cricbuzz](https://www.cricbuzz.com/live-cricket-scores/129596/pak-vs-eng-3rd-test-pakistan-tour-of-england-2026), checked 2026-09-11 23:43 UTC. Stumps is not final. **Superseded 2026-09-15 06:06 UTC:** [ESPNcricinfo full scorecard](https://www.espncricinfo.com/series/pakistan-tour-in-england-2026-1496563/england-vs-pakistan-3rd-test-1496584/full-scorecard) (opened via r.jina.ai; direct route HTTP 403) reads "England won by 8 wickets … day 4 - England 2nd innings 130/2 (24.2 ov) - end of match". No event in any queue is live.


<!-- SETTLEMENT-AUDIT-20261001 -->
## Current all-log audit disposition — October1,2026

This dated append supersedes older queue summaries only for the dispositions listed here. No original row is rewritten. Historical label FINAL/SETTLED is not recertification. P518–P522 remain reserved; canonicalP523 remains unconsumed despite a manual mini-log claim. Certified new settlements0; complete ranked-row diagnosticcards8,rows34; new operatorVOID0. Full523identity inventory and116card/claimA–F reviews: `research/verification/settlement_2026-10-01/REPORT.md`.

| Reviewed identity (not a new canonical row) | Current disposition | Remaining evidence |
|---|---|---|
| `P-003` | TERMINAL_UNSETTLEABLE | A closed historical corner cannot be recovered to its frozen standard. Preserve the terminal unsettleable disposition; no zero corners, no loss and no ongoing retry invented. |
| `P-012` | UNRESOLVED_CONTRACT_RANK_MERGE | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-013` | UNRESOLVED_CONTRACT_RANK_MERGE | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-014` | UNRESOLVED_CONTRACT_RANK_MERGE | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-018` | UNRESOLVED_CONTRACT_RANK_MERGE | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-021` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-026` | DOCUMENTARY_ATTRIBUTION_REVIEW | Recovered source explicitlylabelsBirminghamPhoenixWomen107/9versusSunrisers111/1and BPWcontractsW/W/W/L. Existing ROWS_MAY_BE_MISATTRIBUTED warning is not proof of a different event. Preserve claim and source mapping; certify only with original issue/endpoint receipts. |
| `P-035` | UNRESOLVED_CONTRACT_RANK_MERGE | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-036` | UNRESOLVED_CONTRACT_RANK_MERGE | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-040` | UNRESOLVED_CONTRACT_RANK_MERGE | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-060` | UNRESOLVED_CONTRACT_RANK_MERGE | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-100` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-102` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-104` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-105` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-112` | DOCUMENTARY_SUMMARY_CORRECTION | Retained row table Athletics7–4Twins givesW/L/L/W(Athletics+1.5,Under10.5,TwinsML,Over10.5); treat conflicting summary as superseded only where that literal table supports it. No new probabilities or prospective credit. |
| `P-117` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-121` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-123` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-126` | UNRESOLVED_IDENTITY | Current secondary schedule still has an unscored Aug 28 row. Prior 1–0 versus secondary 3–0 and Aug 28/29 conflict remain; SFA exact-event final and corners required. Sofa route now 403. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-136` | UNRESOLVED_OPERATOR | Recovered original continuation says Arthur Fery advanced after James Duckworth retired. All four total/game-handicap contracts froze UNKNOWN_DEFINITION retirement rules. Parent FINAL/SETTLED is incomplete at contract level. Require original ticket/operator retirement/action terms; no arbitrary VOID or numeric Brier. |
| `P-148` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | Toluca official report supports 1–0 but is not an aggregate-corner record. Prior Toluca 2 / ordering 2–6 versus 6–2 is unresolved; provisional LOSS only. Raw local P-147 maps to canonical P-148. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-149` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | Club-origin release supports Ventura 3–2, but has no aggregate corners; its syndicated copy is not an independent lineage. Prior research WIN remains provisional. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-162` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-166` | UNRESOLVED_OPERATOR | Regulation 4–4, final 5–4 after overtime, inherited sporting grades retained. Ticket/definition specifying overtime treatment NOT_RETRIEVED; no sporting-result search can reconstruct it. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-171` | UNRESOLVED_CONTRACT_RANK_MERGE | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-176` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | Secondary final 3–0 and corner commentary do not prove a complete aggregate. Prior 8 = 5+3 research WIN retained; FFF exact match-stat sheet required. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-178` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | L’Équipe exact-event route 403, FFF 403. Prior 16 = 8+8 research LOSS retained; no new official aggregate. Competition is Ligue 3, not silently relabelled National 2. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-179` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | Exact-event secondary route 403 and FFF 403. Prior 9 = 8+1 research WIN retained. The two penalty goals in the 1–1 result are not a shootout. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-192` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-200` | UNRESOLVED_OPERATOR | Regulation 3–3 and final 4–3 OT change the endpoint of total 6.5. Sporting facts retained; actual ticket/house definition missing. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-215` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-216` | DOCUMENTARY_RANK_CUSTODY_RECOVERED | Recovered dated contract-level source gives Zimbabwe195/6after20and64/1after6; explicit ranks1Under165.5L,2Over47.5W,3Under47.5L,4Over165.5W. This recovers documentary order only; native field-owner phase/time and original core receipts remain unauthenticated. |
| `P-217` | UNRESOLVED_OPERATOR | Inherited 16-over 185/5 versus 172/7, Guyana by 9 runs DLS. Total 174.5 research O WIN/U LOSS; six completed overs 31/2 versus mandatory powerplay 4.5 overs 24/2 are different contracts. Ticket/action definition missing. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-218` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-219` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-220` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-221` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-222` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-223` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-224` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-225` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-226` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-227` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-228` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-229` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-230` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-231` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-232` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-233` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | CFA landing page is not a match sheet; original Xinhua report supplies terminal corroboration only. Prior 13-corner research WIN retained; quarterfinal, not Round of 16. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-234` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | Titan exact route retrieval miss; original Xinhua says Dalian 1–0, no corner aggregate. Prior 10-corner WIN provisional; keeper red-card disruption must not be mistaken for a pregame input. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-235` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | CFA landing page lacks target statistics. Xinhua terminal report supports Port 3–0; prior 14-corner WIN is provisional, not revalidated. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-236` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-237` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-238` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-246` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-249` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-250` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | China FA Cup field-owner/data-partner aggregate still missing. No inferred grade; historical ESPN noncoverage does not establish that the match was cancelled. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-251` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | ESPN 401911806 final after penalties, 1–1, corners 6+5=11: research WIN. Lega / reconciled issued provider still required; no substitution of the unregistered feed. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-255` | UNRESOLVED_PERIOD | UEFA 2049369 FINISHED: regulation 2–0, whole match 3–1, penalties 5–4. Whole-match corners 12+12=24 include extra time. No 90-minute split or defensible bound; old bounded WIN stays withdrawn. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-256` | UNRESOLVED_PERIOD | UEFA 2049367 FINISHED: regulation 1–1, whole match 5–1. Whole-match corners 11+4=15 include extra time. No regulation split or justified bound; old bounded WIN stays withdrawn. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-265` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | ESPN 401914297 final 2–0, corners 4+5=9: research WIN at the first winning integer. Leagues Cup exact field-owner aggregate required; particularly sensitive to one-corner definition changes. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-269` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-272` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-274` | UNRESOLVED_OPERATOR | Inherited Pirates 5–2, actual starter Bachar versus listed Jared Jones. Actual ticket / listed-pitcher action or void terms missing; no invented operator settlement. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-290` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-307` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-316` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-318` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-319` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-320` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-321` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-324` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-326` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-327` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-329` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-330` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-332` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-333` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-334` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-341` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | ESPN uga.1 still returns season 2025 / 2025–26 with zero events for Sep 8. UNSETTLEABLE to frozen standard retained; empty/stale response is not proof of cancellation or zero corners. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-342` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | Slovak owner route not recovered as a target statistics record. Prior 16-corner research WIN retained; require exact Slovnaft Cup owner record. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-343` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-366` | TERMINAL_CENSORED | C02/C03 innings targets were terminal censored by completion conditions. Retainnoaction/censoring; lowerphase rows retainW/L. Censoring is not a loss and is excluded from numeric scoring. |
| `P-368` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | UAE fixture shell reached, no target aggregate verified. Prior 9-corner research WIN; no frozen provider and secondary independence unverified. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-369` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | UAE shell reached, no exact target aggregate. Prior 11-corner research LOSS retained; missing frozen provider remains a distinct gate. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-370` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-372` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-377` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | League landing route returns a tiny shell, not a match-stat record. Prior secondary 7 research LOSS retained; ESPN historical summary lacks aggregate statistics. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-389` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-399` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | ESPN 401874991 final 1–1, corners 8+9=17: research WIN. Lega exact field-owner record still missing; do not treat its landing-page redirect as success. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-401` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | ESPN 401874088 final 2–1, Sep 12 15:30 UTC, corners 8+9=17: research WIN. Sep 13 search missed the event; flag date correction, retain original card. Allsvenskan owner route not recovered. &#124; Same owner gap, ESPN IFK 8: research WIN. This is one event with two open derivative handles, not two independent trials. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-407` | DIAGNOSTIC_ALL_RANKED_ROWS_COMPLETE | League/Opta plus Robbie Maes original Voetbalkrant report establish two identifiable terminal collections; a third independently collected final, certified actual-start field and frozen forecast source/core remain required. ESPN/league Opta is not a third. |
| `P-409` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | ESPN 401876462 final Lille 2–0, Troyes corners 5: research WIN. LFP live/306887 empty to HTTP and rendered UI (video error, no aggregate); owner still missing. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-410` | DIAGNOSTIC_ALL_RANKED_ROWS_COMPLETE | DFL collection and HSV original report are identifiable; a third independently collected final and certified actual start are missing. Pre-cutoff XI, bench, coach and distribution receipts remain unverified. |
| `P-415` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-418` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | RSSSF updated Sep 25 now reports Sep 14 Drukpa 1–3 RTC. This is progress from its unscored prior row, not official settlement. BFF current page is stale; 12:00/13:00 UTC conflict remains. June 13 1–1 and July 17 BBS report are wrong events. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-419` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | ESPN 401873992 final 2–0, corners 2+2=4: research LOSS. Three red cards recorded at 59, 86 and 90+10. Allsvenskan field-owner aggregate not reached; no retroactive coefficient from the disruption. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-424` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-428` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-430` | UNRESOLVED_TARGET_FIELD_OR_PROVIDER | ESPN 401912656 final Al Ain 4–0, corners 2–10: research LOSS. Frozen AFC owner record does not supply corners; ESPN not pre-registered. Need AFC field or explicit approved-provider reconciliation; no automatic fallback booking. A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-445` | CONDITION_NOT_MET_NO_ACTION | Jamaica bowled first, so batting-first activation never occurred. All four conditional rows areNOACTION, not four unresolved finals or losses. Conditional probabilities cannot be scored unconditionally. |
| `P-451` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-484` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-485` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-486` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-488` | DOCUMENTARY_CUSTODY_RECOVERED_CARRY_PRIOR_GRADES | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-490` | ADMINISTRATIVE_NO_DISTINCT_ISSUED_TRIAL | A certified issue core and issue-time source receipts are not recovered. Actual-start semantics and three independently audited agreeing terminal collections are not certified. Historical eligibility remains false. |
| `P-492` | UNRESOLVED_RANK_CUSTODY | AliasesP484/P490refer to Padres@Dodgers canonicalP492, not new trials. Retained resultLAD7–0does not by itself resolve pitcher-out contracts; ranks and first-five endpoints must come from the preserved issue table, not the finalscore. |
| `P-496` | PRIOR_CORRECTION_CARRIED | Marek2–6,6–3,7–6(3), games15–15,total30. Retain prior correction Vasa+0.5WIN andMarek−0.5LOSS; match winner and total-game margin are different endpoints. Do not reintroduce oldL/W. |
| `P-518` | DIAGNOSTIC_ALL_RANKED_ROWS_COMPLETE | The official feed reconfirms the final, but independent terminal quorum, actual start and canonical issue transaction are absent. Original LIVE_ISSUED status stays excluded. |
| `P-519` | DIAGNOSTIC_ALL_RANKED_ROWS_COMPLETE | Champion Data plus AAP original report are identifiable collections. Kimber is a distinct authored report, but independent collection of terminal facts versus the shared AFL stats feed remains unverified; do not promote it automatically as a third. Freeze 07:08:21Z follows scheduled 07:05Z; LIVE_ISSUED stays. Actual start, certified issue core and baseline lineage remain absent. |
| `P-520` | DIAGNOSTIC_ALL_RANKED_ROWS_COMPLETE | Sports2i/KBO field-owner plus Kim Eun-jin/Khan original report and Newsis original reporting agree on6–2. Event-specific reporting supports three distinct terminal narratives, but formal registry independence stays UNKNOWN and actual-start evidence is absent. Missing canonical issue/source/baseline receipts forbid certification. Freeze07:58:28Z precedes scheduled08:00Z but this does not establish actual start. |
| `P-521` | DIAGNOSTIC_ALL_RANKED_ROWS_COMPLETE | ACB native final plus EFE and original El Progreso terminal narratives agree; independently collected source status remains UNKNOWN in live registries. No actual-start field or canonical issue receipts; original LIVE_ISSUED remains excluded. ACB card-derived baseline rates are diagnostic, not approved population baselines. |
| `P-522` | DIAGNOSTIC_ALL_RANKED_ROWS_COMPLETE | Official ACB exact final is reconfirmed. Independent terminal quorum, actual-start semantics and canonical issue receipts remain missing; LIVE_ISSUED and missing approved baseline remain permanent exclusions. |
| `CLAIMED_P-523` | DIAGNOSTIC_GOAL_ROWS_COMPLETE_CORNER_UNISSUED | MANUAL_CLAIM, not canonical. No FBF-native ID/field-owner final, certified actual-start field, third audited independent terminal collection, issue transaction, admitted Bolivia model or frozen universe. Freeze00:31:30Z follows scheduled00:30Z by90seconds; pregame cannot be certified. ClaimedP524next-IDtext is superseded; canonical next remainsP523. Corners? remainsUNRESOLVED_LINE and unissued. |

All35 inherited handles remain explicit certification/operator tasks; add retirement/operatorP136. The manual corner line is unissued. Source-line pointer recoveries are documentary closure only. Score/comparator eligibility remains false for every historical/manual record and shadow. Canonical settlement revisions0; separate diagnostic chain head `41d2cf98f8722e1dea7926ed200166b58a7d45970297bf6005853838928e2a39`. Full raw-body/score/core readback receipt is linked in the report.

<!-- SETTLEMENT-READBACK-CORRECTION-20261001 -->
## Final readback correction — KBO native-ID custody

The earlier October 1 statement that KBO game ID `20260927HHLT0` was bound by retained request metadata is superseded. Readback of the actual retained `GetKboGameList` response (SHA `5f0a6c5e5345456410fcbc723872f67c673463b7446516ba35cfccdcd7b7c277`, retrieved 2026-09-30T08:35:42.562149+00:00) shows an HTML error page, with no returned game ID. The review route is also a shell; its query parameter is a candidate, not owner-confirmed identity. Require a returned field-owner game ID and certified actual-start evidence before closing those gaps. The official September 27 Sajik scoreboard still supports Hanwha 6–2 Lotte and the diagnostic L/W/L/W threshold grades; probabilities, ranks and scores are unchanged.

Correction revision: `HLR-20261001-P-520-NATIVE-ID-CORRECTION`. The original 116 review revisions remain unchanged; the separate learning chain now contains 117 revisions for 116 unique reviewed identities. No canonical settlement revision or prospective admission is created. The latest chain head is `b27ee8e0cf4f2ee8b62a62f5fe1261b2f46958b333b1a05d88af1ecfe7fa4fe1`.

The ledger also appends `CORR-20261001-P-520-native-id-comment-readback`, superseding the earlier comment's identity implication. Total historical ledger field revisions are now 50 across the same seven IDs. Diagnostic grades and scores are unchanged.


<!-- SETTLEMENT-FINAL-VERIFICATION-20261001 -->
## October 1 final verification receipt

Current selected receipt: `CONTROL_MANIFEST_2026-10-01-2.md`; normalized CRLF SHA-256 `9c8f8f1d3250abb7105031db8a0be7e97c8b762145cfbc52593baa1eb923617b`. The earlier receipt remains preserved. All 317 listed files match. The original Part 6 source block, original forecast cores, historical base ledger, model builds and five frozen shadows remain unchanged; canonical next ID remains P-523.

The complete research test suite passed: 107 tests in 64.39 seconds. Custody, source-body, score, historical pointer and append-prefix checks passed. The archive validation also passed; its separate pre-existing receipt gap is one unavailable raw body out of 1,615 receipts and remains disclosed.

Final audit counts: 523 inventoried identities; 116 detailed historical/manual reviews; 34 diagnostic rows on eight cards/claims; 50 historical ledger field corrections across seven IDs; 117 separate learning revisions. Newly certified full settlements: zero; new operator voids: zero; canonical transactions: zero. Forty reviewed identities retain specific row/identity/operator/rank/period/provider blockers, and the diagnostic cards retain certification gaps. These are learning results, not admitted predictive performance.

Full mechanical readback: [FINAL_CHECKS.json](C:/Users/danie/Desktop/Sports Research/research/verification/settlement_2026-10-01/FINAL_CHECKS.json). Per-card evidence requirements and A–F reviews remain in the audit report.


## October 2 local-mini diagnostic addendum — combined-log reference

User-requested append at 2026-10-02T05:00:57.524535+00:00: [Part 6](prediction%20logs/PREDICTION_LOG_COMBINED_6.md) now retains the local mini forecast exhibit and four twelve-part sporting diagnostic retrospectives. Source labels P-527–P-531 remain local reservations, not assigned canonical IDs. Zero certified settlements; all formal rows remain unresolved, with P-528 unplayed at the original observation and P-531 secondary-only provisional. No renumbering or new issuance occurs. **Next canonical ID remains P-527.** Original ledger and existing cards are unchanged. [Audit and verification](archive/verification_2026-10/mini_settlement_2026-10-02/REPORT.md); pre-existing full-suite/custody/freeze/archive failures remain disclosed.

<!-- BEGIN CURRENT RESEARCH SETTLEMENT STATUS 2026-10-05 -->
## Current research settlement status — October 5

This dated table supersedes earlier UNSETTLED/unplayed pointers for these imported research records, while preserving their original classifications. Full source variants, all row grades and eleven twelve-part retrospectives are in Part 6. Canonical IDs were allocated only for unique historical events; settlement creates no new ID. Next available ID: **P-538**.

| Canonical ID | Sporting endpoint | Current status | Formal/performance status |
|---|---|---|---|
| **P-527** | Home-away 102-98; total 200 | DIAGNOSTICALLY_SETTLED_NOT_CERTIFIED | UNRESOLVED operator/quorum; NOT PERFORMANCE_ELIGIBLE |
| **P-528** | Home-away 2-5; total 7 | DIAGNOSTICALLY_SETTLED_NOT_CERTIFIED | UNRESOLVED operator/quorum; NOT PERFORMANCE_ELIGIBLE |
| **P-529** | Home-away 3-2; total 5 | DIAGNOSTICALLY_SETTLED_NOT_CERTIFIED | UNRESOLVED operator/quorum; NOT PERFORMANCE_ELIGIBLE |
| **P-530** | Home-away 6-2; total 8 | DIAGNOSTICALLY_SETTLED_NOT_CERTIFIED | UNRESOLVED operator/quorum; NOT PERFORMANCE_ELIGIBLE |
| **P-531** | Home-away 94-83; total 177 | DIAGNOSTICALLY_SETTLED_NOT_CERTIFIED | UNRESOLVED operator/quorum; NOT PERFORMANCE_ELIGIBLE |
| **P-532** | Home-away 84-82; total 166 | DIAGNOSTICALLY_SETTLED_NOT_CERTIFIED | UNRESOLVED operator/quorum; NOT PERFORMANCE_ELIGIBLE |
| **P-533** | Home-away 4-5; total 9 | DIAGNOSTICALLY_SETTLED_NOT_CERTIFIED | UNRESOLVED operator/quorum; NOT PERFORMANCE_ELIGIBLE |
| **P-534** | Home-away 19-18; total 37 | DIAGNOSTICALLY_SETTLED_NOT_CERTIFIED | UNRESOLVED operator/quorum; NOT PERFORMANCE_ELIGIBLE |
| **P-535** | Home-away 103-74; total 177 | DIAGNOSTICALLY_SETTLED_NOT_CERTIFIED | UNRESOLVED operator/quorum; NOT PERFORMANCE_ELIGIBLE |
| **P-536** | Home-away 113-60; total 173 | DIAGNOSTICALLY_SETTLED_NOT_CERTIFIED | UNRESOLVED operator/quorum; NOT PERFORMANCE_ELIGIBLE |
| **P-537** | Home-away 3-1; total 4 | PARTIALLY_DIAGNOSTICALLY_SETTLED_PERIOD_AND_PROVIDER_OPEN | UNRESOLVED operator/quorum; NOT PERFORMANCE_ELIGIBLE |

Carryover: **P-537** first-half O/U 0.5 UNRESOLVED_PERIOD (2-0 detailed reports versus 0-0 ESPN split); corners Over 9.5 UNRESOLVED_PROVIDER_FIELD. All eleven retain UNKNOWN_DEFINITION and no three audited independent terminal lineages. Missing/unadmitted actual start remains distinct from scheduled time. NBL and later EuroLeague/NHL NO_FORECAST rows remain abstentions; MLB/WNBA late timing is unchanged. No certified settlements, live eligible forecasts or performance scores were created.

Audit: `research/verification/reconciliation_2026-10-05/REPORT.md`; hash-chained research diagnostic revisions are separate from the immutable canonical allocation ledger. Current full-check failures are disclosed in the audit, not hidden by new manifests.
<!-- END CURRENT RESEARCH SETTLEMENT STATUS 2026-10-05 -->

<!-- BEGIN CURRENT IMPLEMENTATION READBACK 2026-10-05-I2 -->
## October 5 implementation readback ? current verification scope

Canonical P-523?P-537 remain unchanged; next at this readback is P-538. Both complete mini archives and all 15 unresolved carryovers remain retained; the redundant closed working pointer was removed after full original-body/archive hash verification. Eleven diagnostic reviews/132 retrospective sections remain separate from certified settlement. All eleven suggestions are [PROPOSED_NOT_TESTED](research/improvement_register.json), with no model or forecast change.

Local source inventory verifies 78/78 receipt bodies. A tracked-body export verifies 36/78 and fails 42 local-only quarantined bodies. Full custody remains strict and CI runs all verification steps after failures, including freeze. This updates the failure scope described in the earlier closure; it does not claim a green remote workflow. Current control CR-2026.10.05-I3 selects CONTROL_MANIFEST_2026-10-05-3.md.

[Implementation, cleanup and final checks](archive/verification_2026-10/implementation_2026-10-05/REPORT.md). The original historical status snapshots above remain unchanged.
<!-- END CURRENT IMPLEMENTATION READBACK 2026-10-05-I2 -->


## Current import queues - 2026-10-14

Current highest P-589 / next P-590; 105 tracked research records, 104 terminal and 1 pending P-584. This section supersedes dated allocation/queue snapshots, preserving original grades. Five new events retain their declared SUPPLIED_FIRST_V1 policy; original top two 5W/5L, separate from P_ORDER_V2. P-584 secondary 5-1 lead remains owner-unverified and pending; P-583 owner 4-2 and P-582 club corners 5/6 remain correction leads, no revision-2; P-581 corners 8/4 remain unresolved.

[Complete current queue](research/verification/mini_import_P-585_P-589_2026-10-14-1/UNRESOLVED_POST_IMPORT.md): 1 pending event, 3 terminal field tasks, 13 operator-unknown events, 12 terminal final-time/SLA gaps, 5 documentary custody gaps across packages. Proposed manual due 2026-10-15T18:00:00+11:00; no automation. [Import custody/readback report](research/verification/mini_import_P-585_P-589_2026-10-14-1/CANONICAL_IMPORT_REPORT.md). Historical source ACTIVE/pending footer unchanged; separate CLOSED_IMPORTED receipt covers the supplied snapshot only, with no issuer handover or new mini. Importer fetched no sporting source; nothing is certified.


## Current retention update - 2026-10-16T01:29:27+11:00
This dated current update supersedes old allocation/queue snapshots only. Highest canonical P-596 / next P-597. Research retention does not require an ML/RL model, calibration, baseline or execution receipt. P-590-P-596 retained under identical local/canonical IDs; each is PENDING_SETTLEMENT / OUTCOME_NOT_REVIEWED, not a newly verified live-event state. Tracked research inventory 112 = 104 prior terminal + legacy pending P-584 + 7 awaiting outcome review. No new grades, proper scores, model forecasts or prospective claims. [Import and source readback](research/verification/framework_change_2026-10-16-1/CANONICAL_IMPORT_REPORT.md).

| ID | Retained event | Current review status | Future learning |
|---|---|---|---|
| P-590 | India vs West Indies - 4th T20I | PENDING_SETTLEMENT / OUTCOME_NOT_REVIEWED | PENDING_SETTLEMENT; targets after source review |
| P-591 | Siauliai vs U-BT Cluj-Napoca - EuroCup | PENDING_SETTLEMENT / OUTCOME_NOT_REVIEWED | PENDING_SETTLEMENT; targets after source review |
| P-592 | Casademont Zaragoza Women vs Basket Landes Women | PENDING_SETTLEMENT / OUTCOME_NOT_REVIEWED | PENDING_SETTLEMENT; targets after source review |
| P-593 | Real Salt Lake vs San Jose Earthquakes | PENDING_SETTLEMENT / OUTCOME_NOT_REVIEWED | PENDING_SETTLEMENT; targets after source review |
| P-594 | Seoul Samsung Thunders vs Changwon LG Sakers | PENDING_SETTLEMENT / OUTCOME_NOT_REVIEWED | PENDING_SETTLEMENT; targets after source review |
| P-595 | Tamara Zidansek vs Joelle Lilly Sophie Steur | PENDING_SETTLEMENT / OUTCOME_NOT_REVIEWED | PENDING_SETTLEMENT; targets after source review |
| P-596 | Arlan Kokshetau vs HC Saryarka - Pro Hokei Ligasy game 92 | PENDING_SETTLEMENT / OUTCOME_NOT_REVIEWED | PENDING_SETTLEMENT; targets after source review |


## Current legacy settlement import — 2026-10-16T15:18:45+11:00

Highest canonical **P-600**; next **P-601**; active Combined Log remains Part 7. Inventory **116 retained research records = 115 terminal sporting-result reviews + 1 legacy pending P-584** (104 prior terminal + eleven P-590-P-600 result reviews). Four originals P-597-P-600 added; seven existing originals P-590-P-596 skipped; one P-590 reconciliation addendum and eleven revision-1 settlements retained. [Complete import/readback](research/verification/mini_import_P-590_P-600_2026-10-16-1/CANONICAL_IMPORT_REPORT.md).

The supplied package reports **23 conditional sporting WIN / 21 LOSS / 2 UNRESOLVED** across 46 dependent supplied-contract rows; all eleven events still lack complete operator-action terms and exact final-at/SLA evidence. P-596 Saryarka ML and P-598 Huima −8.5 ML remain UNKNOWN_DEFINITION. These grades retain original rules and analyst roles; no current online-history/lineup compliance, fitted primary model, certified performance or pregame availability is backfilled. Model primary/baseline paired scores remain NOT_COMPUTABLE for this cohort; 37 descriptive analyst rows remain NOT_PRIMARY. Prior score cohorts retain their original figures. Raw carryover: 17 items, 2 closed by canonical-core/owner-result capture, 15 open; older P-581-P-584 and prior operator/time/custody queues remain. No automation scheduled.

| ID | Effective revision | Current status |
|---|---|---|
| P-590 | P-590-SETTLEMENT-R1-20261016; parent ORIGINAL_CARD | TERMINAL_SPORTING_REVIEW / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| P-591 | P-591-SETTLEMENT-R1-20261016; parent ORIGINAL_CARD | TERMINAL_SPORTING_REVIEW / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| P-592 | P-592-SETTLEMENT-R1-20261016; parent ORIGINAL_CARD | TERMINAL_SPORTING_REVIEW / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| P-593 | P-593-SETTLEMENT-R1-20261016; parent ORIGINAL_CARD | TERMINAL_SPORTING_REVIEW / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| P-594 | P-594-SETTLEMENT-R1-20261016; parent ORIGINAL_CARD | TERMINAL_SPORTING_REVIEW / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| P-595 | P-595-SETTLEMENT-R1-20261016; parent ORIGINAL_CARD | TERMINAL_SPORTING_REVIEW / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| P-596 | P-596-SETTLEMENT-R1-20261016; parent ORIGINAL_CARD | TERMINAL_SPORTING_REVIEW / OPERATOR_UNKNOWN / NOT_CERTIFIED / ONE_DEFINITION_UNRESOLVED |
| P-597 | P-597-SETTLEMENT-R1-20261016; parent ORIGINAL_CARD | TERMINAL_SPORTING_REVIEW / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| P-598 | P-598-SETTLEMENT-R1-20261016; parent ORIGINAL_CARD | TERMINAL_SPORTING_REVIEW / OPERATOR_UNKNOWN / NOT_CERTIFIED / ONE_DEFINITION_UNRESOLVED |
| P-599 | P-599-SETTLEMENT-R1-20261016; parent ORIGINAL_CARD | TERMINAL_SPORTING_REVIEW / OPERATOR_UNKNOWN / NOT_CERTIFIED |
| P-600 | P-600-SETTLEMENT-R1-20261016; parent ORIGINAL_CARD | TERMINAL_SPORTING_REVIEW / OPERATOR_UNKNOWN / NOT_CERTIFIED |

## Current canonical import — 2026-10-21T01:07:13+11:00

Highest canonical **P-622**; next **P-623**; reserved P-518–P-522 unchanged; active Combined Log Part 8. Twenty-two new events P-601–P-622 imported from five frozen local minis in declared order (79B3 → MELILL01 → Q7N4 → K9V4 → X7Q4); the empty mini 2026101710538263F6ED consumed none; LOCAL-20261018MELILL01-G0004 is held for an intake marker defect (no ID). Inventory **138 retained research records = 137 terminal sporting-result reviews + 1 legacy pending P-584**. Research-only P-601–P-611: 25W/25L/2 unresolved analyst rows, NOT_PRIMARY. ANALYST_PRIMARY_V1 P-612–P-622: primary ranks 1–2 **11W/10L/1 push**, mean Brier 0.204 (n=21), uncalibrated; no pre-start issue verified; P-612–P-618 are NOT_ISSUED drafts reported in their own cohort. Open: P-604 corners, P-616 operator OT definition, P-620 Test result (winner call only), operator terms and final times. [Import report, custody and readback](research/verification/mini_import_P-601_P-622_2026-10-21-1/CANONICAL_IMPORT_REPORT.md); [queue](research/verification/mini_import_P-601_P-622_2026-10-21-1/UNRESOLVED_POST_IMPORT.md).

| ID | Effective revision | Current status |
|---|---|---|
| P-601 | R1 (2026-10-21-settlement-revision-1) | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / OPERATOR_UNKNOWN |
| P-602 | R1 | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / OPERATOR_UNKNOWN |
| P-603 | R1; corner keys R2 (parent R1) | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / CORNERS_SINGLE_SOURCE |
| P-604 | R1; corner keys R2 (parent R1) | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / TWO_CORNER_ROWS_UNRESOLVED |
| P-605 | R1 | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / OPERATOR_UNKNOWN |
| P-606 | R1 | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / OPERATOR_UNKNOWN |
| P-607 | R1 | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / OPERATOR_UNKNOWN |
| P-608 | R1 | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / OPERATOR_UNKNOWN |
| P-609 | R1 | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / OPERATOR_UNKNOWN |
| P-610 | R2 (parent R1, was PENDING_EVENT) | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / OPERATOR_UNKNOWN |
| P-611 | R2 (parent R1, was PENDING_EVENT) | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / OPERATOR_UNKNOWN |
| P-612 | R1 | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / NOT_ISSUED_DRAFT / OPERATOR_UNKNOWN |
| P-613 | R1 | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / NOT_ISSUED_DRAFT / OPERATOR_UNKNOWN |
| P-614 | R1 | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / NOT_ISSUED_DRAFT / OPERATOR_LABEL_UNVERIFIED |
| P-615 | R1 | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / NOT_ISSUED_DRAFT / OPERATOR_UNKNOWN |
| P-616 | R1 | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / NOT_ISSUED_DRAFT / OT_DEFINITION_GRADE_CHANGING |
| P-617 | R1 | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / NOT_ISSUED_DRAFT / OPERATOR_UNKNOWN |
| P-618 | R1 | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / NOT_ISSUED_DRAFT / OPERATOR_UNKNOWN |
| P-619 | R1 | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / OPERATOR_UNKNOWN |
| P-620 | R1 | TERMINAL_SPORTING_REVIEW (contracts) / ANALYST_PRIMARY_V1 / TEST_RESULT_PENDING_FOR_WINNER_CALL |
| P-621 | R1 | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / OPERATOR_UNKNOWN |
| P-622 | R1 | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / OPERATOR_UNKNOWN |


## Combined Log rollover — 2026-10-21T02:30:23+11:00

Active destination: [Part 9](prediction%20logs/PREDICTION_LOG_COMBINED_9.md); Part 8 closed with 851,514 pre-closure raw bytes and 22 originals P-601–P-622, on the owner's explicit request (default thresholds not reached). Highest P-622 / next P-623 and reserved P-518–P-522 are unchanged; zero IDs consumed. Pending P-584, P-620's winner-call/learning fields, terminal evidence/definition/custody and independent execution/learning queues continue without closure or clock reset. [Rollover receipt and byte verification](research/verification/combined_rollover_2026-10-21-1/README.md). Earlier dated openings/import summaries retain their historical routing.

## Settlement revisions import — 2026-11-07T20:53:07+11:00

Settlement revisions for P-604, P-606 and P-620, owner-invoked prompts 3 and 4 (P-2026.10.22-v24.0), appended to active [Part 9](prediction%20logs/PREDICTION_LOG_COMBINED_9.md) as revisions to closed-part originals; zero IDs consumed (highest P-622, next P-623, reserved P-518–P-522 unchanged). **P-604** corners 8–5 = 13 (two aggregators, evidence C): Over 10.5 WIN, Under 10.5 LOSS. **P-606** score 116–98 replaces 117–98, grades unchanged. **P-620** South Africa won by an innings and 31 runs (425/9 dec v 99 and 295): the qualitative Australia call was wrong, contract grades unchanged, innings evidence E → B. Research-only P-601–P-611 rows now 26W/26L/0 unresolved; ANALYST_PRIMARY_V1 P-612–P-622 unchanged (primary 11W/10L/1P, Brier 0.2041). The owner drop `MINI LOGS TO BE SETTLED/` was byte-identical to the 21 October import inputs and is archived unchanged at [archive/owner_drop_settled_2026-11-07-1/](archive/owner_drop_settled_2026-11-07-1/README.md). Open: U-603 (P-616 overtime definition, grade-changing, owner), operator terms, the held MELILL01-G0004 card, corroboration and final times ([queue](research/verification/settlement_import_2026-11-07-1/UNRESOLVED_POST_IMPORT.md)). [Import report](research/verification/settlement_import_2026-11-07-1/CANONICAL_IMPORT_REPORT.md).

| ID | Effective revision | Current status |
|---|---|---|
| P-604 | R1; corner keys R3 (parent R2) | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / CORNERS_EVIDENCE_C |
| P-606 | R2 (parent R1, score repair) | TERMINAL_SPORTING_REVIEW / RESEARCH_ONLY_NOT_PRIMARY / OPERATOR_UNKNOWN |
| P-620 | R2 (parent R1) | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / OPERATOR_UNKNOWN |

All other P-601–P-622 rows keep the statuses in the 2026-10-21 table above.

## BK-OT-1 settlement import — 2026-11-07T21:15:50+11:00

P-616 (TNT v Converge, 114–112 OT, regulation 106–106) revision-2, appended to Part 9: its endpoint is now `FROZEN_FRAMEWORK_CONVENTION` under BK-OT-1, so U-603 is closed. Grades unchanged (Under 221.5 LOSS, TNT +2.0 PUSH, Converge −2.0 PUSH, Over 221.5 WIN); the four rows join the headline view. The other basketball events were already graded on the final score. Zero IDs consumed (highest P-622, next P-623). No grade-changing item remains open in P-601–P-622. [Import report](research/verification/settlement_import_2026-11-07-2/CANONICAL_IMPORT_REPORT.md); [queue](research/verification/settlement_import_2026-11-07-2/UNRESOLVED_POST_IMPORT.md).

| ID | Effective revision | Current status |
|---|---|---|
| P-616 | R2 (parent R1, BK-OT-1) | TERMINAL_SPORTING_REVIEW / ANALYST_PRIMARY_V1 / NOT_ISSUED_DRAFT / ENDPOINT_FROZEN_FRAMEWORK_CONVENTION |

| **P-623** | Oklahoma City Thunder @ San Antonio Spurs · 2026-10-20 | `LOCAL-20261021OKCSASR01-G0001` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-623_P-628_2026-11-09-1 |

| **P-624** | Facundo Díaz Acosta v Nikoloz Basilashvili · Almaty R16 · 2026-10-21 | `LOCAL-20261022F6K3OJNO-G0001` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-623_P-628_2026-11-09-1 |

| **P-625** | Potkozarje v Drina Zvornik · round 12 · 2026-10-21 | `LOCAL-20261022F6K3OJNO-G0002` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-623_P-628_2026-11-09-1 |

| **P-626** | Atlanta Hawks @ Orlando Magic · 2026-10-21 | `LOCAL-20261022F6K3OJNO-G0003` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-623_P-628_2026-11-09-1 |

| **P-627** | Milwaukee Bucks @ Washington Wizards · 2026-10-21 | `LOCAL-20261022F6K3OJNO-G0004` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-623_P-628_2026-11-09-1 |

| **P-628** | Hamilton Hammers @ Toronto Marlies · 2026-10-21 | `LOCAL-20261022F6K3OJNO-G0005` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-623_P-628_2026-11-09-1 |

| **P-629** | Beibarys Atyrau v Qulager | `LOCAL-20261016A691119714D1-G0001` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-629_P-636_2026-11-09-1 |

| **P-630** | FK Be1 v FC Neptunas | `LOCAL-20261016A691119714D1-G0002` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-629_P-636_2026-11-09-1 |

| **P-631** | USM Blida v CSC Djasr Kasentina | `LOCAL-20261016A691119714D1-G0003` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-629_P-636_2026-11-09-1 |

| **P-632** | HC Olomouc v Karlovy Vary | `LOCAL-20261016A691119714D1-G0004` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-629_P-636_2026-11-09-1 |

| **P-633** | Boca Juniors v Talleres | `LOCAL-20261016A691119714D1-G0005` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-629_P-636_2026-11-09-1 |

| **P-634** | Tampa Bay Rays at Cleveland Guardians, native849817 / ALCS Game5 | `LOCAL-20261016A691119714D1-G0006` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-629_P-636_2026-11-09-1 |

| **P-635** | Utah Jazz at Phoenix Suns, preseason | `LOCAL-20261016A691119714D1-G0007` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-629_P-636_2026-11-09-1 |

| **P-636** | LG Twins at KIA Tigers | `LOCAL-20261016A691119714D1-G0008` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-629_P-636_2026-11-09-1 |

| **P-637** | Beijing Guoan v Qingdao West Coast,18October2026 | `LOCAL-20261018MELILL01-G0004` | TERMINAL_SPORTING_REVIEW; original issue/cohort retained; see mini_import_P-637_2026-11-09-1 |

| **P-639** | Polona Hercog v Varvara Lepchenko · 2026-11-09 | `R3NEXT-B/DRAFT-001` (+2 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-640** | Perth Lynx (W) v Bendigo Spirit (W) · 2026-11-10 | `R3NEXT-A/Perth_Lynx_Bendigo_Spirit_2026_READ_ONLY_RESEARCH_DRAFT.md` (+2 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-641** | Ulsan Hyundai Mobis Phoebus v Goyang Sono Skygunners · 2026-11-10 | `R3NEXT-A/Mobis_Phoebus_Goyang_Skygunners_KBL_2026_Read_Only_Research_Draft.md` (+2 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-642** | Colorado Avalanche @ Toronto Maple Leafs · 2026-11-10 ET | `R3NEXT-A/Colorado_Avalanche_Toronto_Maple_Leafs_2026_Read_Only_Research_Draft.md` (+2 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-643** | Creighton Bluejays @ Kansas State Wildcats · 2026-11-10 CT | `R3NEXT-A/Creighton_Kansas_State_NCAAB_2026_READ_ONLY_RESEARCH_DRAFT.md` (+2 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-644** | Colorado Eagles @ Abbotsford Canucks · 2026-11-10 PT | `R3NEXT-A/Colorado_Eagles_Abbotsford_Canucks_AHL_2026_READ_ONLY_RESEARCH_DRAFT.md` (+2 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-645** | Akita Northern Happinets v Ibaraki Robots · 2026-11-11 | `R3NEXT-A/Akita_Ibaraki_BPremier_2026_v24.15_READ_ONLY_RESEARCH_DRAFT.md` (+2 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-646** | Hiroshima Dragonflies v Sendai 89ers · 2026-11-11 | `R3NEXT-A/Hiroshima_Dragonflies_Sendai_89ers_BPremier_2026_v24.15_READ_ONLY_RESEARCH_DRAFT.md` (+2 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-647** | Urawa Red Diamonds v Cerezo Osaka · 2026-11-11 | `R3NEXT-A/Urawa_Reds_Cerezo_Osaka_LevainCup_2026_v24.15_RESEARCH_DRAFT.md` (+4 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-648** | Tasmania Jewels (W) v Southside Melbourne Flyers (W) · 2026-11-12 | `R3NEXT-A/Tasmania_Jewels_Southside_Flyers_WNBL_2026_v24.16_READ_ONLY_RESEARCH_DRAFT.md` (+2 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-649** | Dalibor Svrčina v Otto Virtanen · 2026-11-12 | `LOCAL-20261112EE4AFA68-G0001` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-650** | Torpedo Ust-Kamenogorsk v Arlan Kokshetau · 2026-11-12 | `LOCAL-20261112EE4AFA68-G0002` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-651** | Thiago Agustín Tirante v Aleksandr Shevchenko · 2026-11-12 | `LOCAL-20261112EE4AFA68-G0003` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-652** | Geelong Venom (W) v Perth Lynx (W) · 2026-11-13 | `LOCAL-20261112EE4AFA68-G0004` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-653** | Wonju DB Promy v Suwon KT Sonicboom · 2026-11-13 | `LOCAL-20261112EE4AFA68-G0005` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-654** | Kawasaki Brave Thunders v Saga Ballooners · 2026-11-13 | `LOCAL-20261112EE4AFA68-G0006` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-655** | BANES Motor České Budějovice U20 v Bílí Tygři Liberec U20 · 2026-11-13 | `LOCAL-20261112EE4AFA68-G0007` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-656** | Zsombor Piros v Daniel Altmaier · 2026-11-13 | `LOCAL-20261112EE4AFA68-G0008` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-657** | Alejandro Tabilo v Thiago Agustín Tirante · 2026-11-13 | `LOCAL-20261112EE4AFA68-G0009` (+4 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-658** | Bryant Bulldogs @ Rutgers Scarlet Knights · 2026-11-13 ET | `LOCAL-20261112EE4AFA68-G0010` (+2 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

| **P-659** | New York Knicks @ Indiana Pacers · 2026-11-13 ET | `LOCAL-20261112EE4AFA68-G0011` (+1 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-639_P-659_2026-11-14-1 |

## Owner-drop import and Part 9→10 rollover — 14 November 2026

P-639–P-659 (one per game, chronological) imported to Part 9 with every parallel chat record as an addendum; Part 9 closed, [Part 10](prediction%20logs/PREDICTION_LOG_COMBINED_10.md) active. Highest P-659 / next P-660. Open: P-647 corners UNRESOLVED; P-657–P-659 D3C239297F records MISSING_ORIGINAL. [Import report](research/verification/mini_import_P-639_P-659_2026-11-14-1/CANONICAL_IMPORT_REPORT.md).

| **P-660** | Chicago State Cougars @ San Diego Toreros · 2026-11-13 PT | `LOCAL-20261114B4496A3F-G0001` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-661** | Hobart Hurricanes Women v Brisbane Heat Women · 2026-11-14 | `LOCAL-20261114B4496A3F-G0002` (+4 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-662** | Perth Scorchers Women v Adelaide Strikers Women · 2026-11-14 | `LOCAL-20261114B4496A3F-G0003` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-663** | Jonas Forejtek v Marvin Moeller · 2026-11-14 | `LOCAL-20261114B4496A3F-G0005` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-664** | Tappara U20 v HPK U20 · 2026-11-14 | `LOCAL-20261114B4496A3F-G0004` (+5 parallel) | RESULT_UNVERIFIED (all rows UNRESOLVED); chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-665** | Mountfield HK U20 v HC RT TORAX Poruba 2011 U20 · 2026-11-14 | `LOCAL-20261114B4496A3F-G0006` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-666** | Alytaus Patriotai v Mažeikių M Basket · 2026-11-14 | `LOCAL-20261114B4496A3F-G0007` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-667** | Vimmerby HC v Nybro Vikings IF · 2026-11-14 | `LOCAL-20261114B4496A3F-G0008` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-668** | IF Malmö Redhawks v Växjö Lakers HC · 2026-11-14 | `LOCAL-20261114B4496A3F-G0009` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-669** | AEK Athens v Doxa Lefkadas ELABET · 2026-11-14 | `LOCAL-20261114B4496A3F-G0010` (+5 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-670** | Norway v Wales · 2026-11-14 | `LOCAL-20261115CHAT48A8D395742B-G0001` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-671** | Georgia Tech @ Clemson · 2026-11-14 ET | `LOCAL-20261115CHAT48A8D395742B-G0002` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-672** | Alabama @ Vanderbilt · 2026-11-14 CT | `LOCAL-20261115CHAT48A8D395742B-G0003` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-673** | Laval Rocket @ Rochester Americans · 2026-11-14 ET | `LOCAL-20261115CHAT48A8D395742B-G0004` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-674** | Dallas Mavericks @ Cleveland Cavaliers · 2026-11-14 ET | `LOCAL-20261115CHAT48A8D395742B-G0005` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-675** | Buffalo Sabres @ Dallas Stars · 2026-11-14 CT | `LOCAL-20261115CHAT48A8D395742B-G0006` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-676** | Brooklyn Nets @ Memphis Grizzlies · 2026-11-14 CT | `LOCAL-20261115CHAT48A8D395742B-G0007` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-677** | Chicago Bulls @ Minnesota Timberwolves · 2026-11-14 CT | `LOCAL-20261115CHAT48A8D395742B-G0008` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-678** | Australia v England · 2026-11-15 | `LOCAL-20261115CHAT48A8D395742B-G0009` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-679** | Brisbane Bullets v Tasmania JackJumpers · 2026-11-15 | `LOCAL-20261115CHAT48A8D395742B-G0011` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-680** | Niigata Albirex BB v Gifu Swoops · 2026-11-15 | `LOCAL-20261115CHAT48A8D395742B-G0010` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-681** | Changwon LG Sakers v Suwon KT Sonicboom · 2026-11-15 | `LOCAL-20261115CHAT48A8D395742B-G0012` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-682** | Busan KCC Egis v Daegu KOGAS Pegasus · 2026-11-15 | `LOCAL-20261115CHAT48A8D395742B-G0013` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-683** | Kashiwa Reysol v Kawasaki Frontale · 2026-11-15 | `LOCAL-20261115CHAT48A8D395742B-G0014` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-684** | Australia v New Zealand · 2026-11-15 | `LOCAL-20261115CHAT48A8D395742B-G0015` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |

| **P-685** | Dubai Basketball v Spartak Office Shoes Subotica · 2026-11-15 | `LOCAL-20261115CHAT48A8D395742B-G0016` (+0 parallel) | TERMINAL_SPORTING_REVIEW; chat-local NOT_ISSUED; see mini_import_P-660_P-685_2026-11-15-1 |
