# Settlement revision-2 · 1 December 2026 · P-705

Prompt 3 (P-2026.12.01-v29.6), LOCAL_WORKING_TREE, under the owner order of 1 December 2026 to settle the open cricket row by cycling through sources. It settles the 2 rows left UNRESOLVED by the P-704 to P-716 import (queue item `U-704-1`).

**Sources the owner named, and why they were not opened.** On 1 December 2026, `ml source-audit` gave:
- `www.cricbuzz.com`: `BLOCKED_FOR_AI`. Its rules disallow ClaudeBot, Claude-User, Claude-SearchBot, GPTBot, ChatGPT-User and the other AI agents.
- `www.espncricinfo.com`: `RULES_UNKNOWN`. Its robots.txt returns HTTP 403.

Under SRC-ALT-v3 neither is reached another way. Permitted sources were cycled instead (SRC-CYCLE-v1).

<!-- BEGIN SETTLEMENT REVISION P-705 revision-2 -->
### P-705 · Melbourne Renegades Women v Brisbane Heat Women · 2026-11-25 · WBBL|12 Match 33 (CA:40653) · revision-2

Original: `prediction logs/PREDICTION_LOG_COMBINED_11.md`, P-705; prior revision revision-1 (L2 rows UNRESOLVED). Effective 2026-12-01T03:45:00+11:00. Rows revised: 2 (1 WIN, 1 LOSS); evidence class B. Every original card, rank, probability and earlier grade is unchanged.

**Verified outcome.** Brisbane Heat Women after six completed overs: **34/2**.
- Cricket World's ball-by-ball commentary prints "End of over 6 (5 runs) … Brisbane Heat Women 34/2".
- Its end-of-over lines give 6, 2, 5, 8, 8 and 5 runs for overs 1 to 6. The sum check is 6+2+5+8+8+5 = 34, and all 20 overs sum to 137, the scorecard total.
- The wickets it shows (1 after over 2, 2 after over 4) agree with the Cricket Australia scorecard data captured at the import: 1-7 at 1.2 and 2-21 at 3.6.
- The commentary's 47/2 after over 7 and 52/3 in over 8 agree with CA's 3-52 at 7.4.
- The Heat's first Powerplay is listed as 21/2 (overs 1 to 4; WBBL's Powerplay is four overs). It is not the registered quantity.

**Sources and captures.** Every page was audited `ALLOWED` or `NO_RULES_FILE` and fetched through `ml.source_access`:
1. Cricket World match report (search result): https://www.cricketworld.com/wbbl-2026-melbourne-renegades-snatch-dramatic-three-wicket-victory-over-brisbane-heat/114516.htm
   - Capture `G0003_7E4F_cricketworld_report.html`, SHA-256 `066da6a557496175d6cdacba8add55c2b629a2effd85890795dde5af35bf1459`.
   - It gives "50 in 7.1 overs" and links the scorecard.
2. Cricket World scorecard, linked from 1: https://www.cricketworld.com/cricket/melbourne-renegades-women-vs-brisbane-heat-women/match/scorecard/98558
   - Capture `G0003_7E4F_cw_scorecard.html`, SHA-256 `6a9342ddf8dc2b60156d576f7e5a857ffa7a9a483a754760fda15ec624c35f2d`.
   - It gives the match notes, Powerplay-1 21/2 and links the commentary.
3. Cricket World ball-by-ball commentary, linked from 2: https://www.cricketworld.com/cricket/melbourne-renegades-women-vs-brisbane-heat-women/match/commentary/98558
   - Capture `G0003_7E4F_cw_commentary.html`, SHA-256 `73efcac57edbeff17481967d810f76e0184c09d078f53b2f60112af29a4280c0`.
4. Cross-check: the Cricket Australia scorecard data captured at the import (`G0003_7E4F_ca_api_scorecard.json.txt`): fall of wickets and the 137/8 total.

Tried with no six-over figure:
- cricket.com.au match report and two further cricket.com.au articles (Molineux; Dottin timed out);
- sportsguff (no batting card);
- a web search of the clubs' sites and cricket.com.au.

Captures are under `one_chat_captures/2026-11-29-1/`; every attempt is in its `ATTEMPTS.csv`.

**Settlement arithmetic.** Heat 6-over Under 44.5: **WIN** (34 < 44.5). Heat 6-over Over 44.5: **LOSS**.

**Effect on the card.** P-705 is now fully settled. Rank 1 (Under 44.5, p = 0.601775) WIN; rank 2 (20-over Over 156.5) LOSS, as in revision-1. Card-mean Brier over all four rows: (0.355413 × 2 + 0.158583 × 2) / 4 = 0.2570.

**Deep loss review.** None required. Rank 1 won; the top total (20-over Over 156.5) was already reviewed as `DLR-2026-11-29-003`.
<!-- END SETTLEMENT REVISION P-705 revision-2 -->
