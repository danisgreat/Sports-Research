# Audit · minis MINI202611257E4F4FBD, MINI20261129FROS7B21, MINI20261129T0949A · 13 cards · P-704 to P-716

Written for the owner and prompt 6. Framework of the cards: MDS-2026.11.23-v29.4, ONE-CHAT-v3. Audited under AUDIT-v1, TIMING-v3, SRC-ALT-v3, DEEPLOSS-v1 and FREEZE-v1.

## 1. Inventory and custody

- **Three minis, 16 registered requests.** 7E4F4FBD: 10 requests, 7 sealed cards, 1 check-only card, 2 without a card. FROS7B21: 2 requests, 1 sealed, 1 card the chat could not publish. T0949A: 4 requests, 3 sealed, 1 never submitted.
- **The supplied files were incomplete.** The pasted 7E4F4FBD log stops at G0008, but GitHub has a sealed G0009 card and a G0010 registration; a later copy in Downloads has G0009. The T0949A file is a summary export with rounded percentages and no card bytes, not a mini-log-10 file. Its G0002 (Pacers @ Bulls) can therefore not be imported: no centre, method or inputs survive. GitHub is the authority for every sealed card; all copies are archived.
- **Sealed bytes equal drops.** All 11 sealed copies on `forecast-seals` are byte-identical to their `card-drops` files.
- **Canonical assignment:** 13 events, **P-704 to P-716**, in scheduled-start UTC order.

## 2. Timing and Track P

- **No game qualifies yet:** first play is unverified on all 11 sealed cards. StatMuse, Fox Sports and NHL.com (state `OFF`) give no wall-clock start; nba.com is blocked for scripts.
- Eight cards were sealed before the scheduled start, by margins from 20 s (P-710) to 6m36s (P-713). P-711 was sealed 23h55m early because the request carried the wrong date.
- Three were sealed after the scheduled start: P-707 (6m03s), P-708 (9m44s) and P-715 (1m05s). They count only with a permitted capture showing play began after the seal.
- **Not-started pages:** P-708 used `nba.com/games`, which is blocked for the ChatGPT reader, and P-712 used a Eurosport page with unknown rules ([CITED_URL_ACCESS_AUDIT_CHATGPT.csv](CITED_URL_ACCESS_AUDIT_CHATGPT.csv)). Three cards cite nba.com game pages; P-708 also cites an NBA UAT page with unknown rules.

## 3. Source access and market firewall

- **Settlement sources:** all 34 captured URLs are `ALLOWED` or `NO_RULES_FILE` for scripts ([SOURCE_ACCESS_AUDIT.csv](SOURCE_ACCESS_AUDIT.csv)). StatMuse supplied the first lineage for every NBA and NHL game; StatMuse has no college basketball pages, so Fox Sports and the clubs settled the NCAAB games.
- **Market firewall:** no price, odds or tip appears in any ONECHAT_V1 block. Several cards record that search results or preview pages showed market fields that were not used. P-710's card notes a market section showed opposite handicap signs; that observation was not used in the forecast. Fox Sports pages read at settlement carry price fields; only score fields were read, and none are recorded anywhere.

## 4. Results and findings

- **54 rows:** 26 WIN, 26 LOSS, **2 UNRESOLVED**. Rank 1 **5W / 7L** (1 unresolved); Rank 2 **7W / 6L**. Both top-two rows won on 2 of 13 cards. Mean card Brier 0.263 (`d = −0.013`). Thirteen games prove nothing either way.
- **Finding 1: unsized availability decided the worst losses.** P-716 (76ers +13.5 at 0.644) priced Philadelphia at full strength without Brown, Embiid and James, on a back-to-back. The card's own stress cases flipped the pick at −5 to −10 points, and Houston won by 38. P-711 (Knicks −3.5) was sealed a day early. Four Knicks listed doubtful or questionable were ruled out before tip; the chat's own later addendum shows it. P-715 (Thunder −12.5) carried "extensive absences" with no list and no size. This is the registered `UNMEASURED_AVAILABILITY_PRICED` pattern, now 7 reviews on 5 games in its routed group; P-711's root cause, a stale report, is recorded as `LATE_INFORMATION`. It conflicts with the standing owner rule that research moves the forecast its way, sized.
- **Finding 2: no-direction ranks.** 10 graded top-two rows had p within 0.05 of 0.5: 6W / 4L. Rows with p at least 0.05 from 0.5: 6W / 9L. In this batch the coin-flip rows did better than the rows with a lean, so the data do not support simply dropping no-direction rows; 25 rows say nothing either way. `NO_DIRECTION_RANKED` reaches 3 reviews and is routed to prompt 8. The registered ranker is frozen (FREEZE-v1), so any change to it is the owner's decision (see the v29.5 release notes).
- **Finding 3: own sensitivity ignored.** P-705, P-709, P-715 and P-716 each printed a sensitivity under which the lean flipped, and the row was still ranked in the top two. All four lost.
- **Finding 4: wrong reference population.** P-709's powerplay centre took 30% from an all-T20I prior (associates included) for Australia; without it the row has no direction. P-710's NCAAB total fell back to a FIBA-40 family prior.
- **Finding 5: back-to-back totals.** P-714 (both NHL teams on a back-to-back, Over 5.5 ranked first) and the summary-only Pacers game (Indiana on a back-to-back, Over 230.5 at 61%) both lost the Over. `BACK_TO_BACK_FATIGUE_TOTAL_OVER` now has 2 registered reviews.
- **What worked:** both original-kit NBA cards with robust inputs on the side, P-713 (Nets +6.5) and P-707 (Colorado), won both ranked rows. P-710's card flagged the suspected sign inversion in the owner's line instead of silently changing the registered contract.

## 5. Deep loss reviews

13 reviews, `DLR-2026-11-29-001` to `013`: 6 VARIANCE, 3 MIXED, 4 ERROR (P-709, P-711, P-715, P-716), plus joint sections for P-704 and P-708. `ml deep-loss check`: register valid.
