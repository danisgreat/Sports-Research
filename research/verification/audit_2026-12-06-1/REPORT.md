# On-request audit, 6 December 2026 (run 08:03 AEDT)

The owner asked for the audit at 07:59 AEDT on 6 December 2026, ahead of the scheduled 10:00 run.
Rule: ONE-CHAT-v3 `score --on-request` (AUDIT-ANYTIME-v1). Score inputs: intake
`research/one_chat/intake/2026-12-06-1` (from seals, 44 cards) and every
`research/one_chat/outcomes/*/OUTCOMES.csv`. The cards to count were not chosen by their results.

## Verdict

**NOT_ASSESSABLE.**

The scored sequence is the same 20 games as on 5 December:

| Measure | Value |
|---|---|
| Mean d | −0.0118 |
| 95% lower bound | −0.220 |
| e-value | 0.778 (threshold 20) |
| Cohort | 20 games, not yet full |

Seven later games are held back by an unsettled earlier game, so nothing settled in this run enters
the scored sequence yet.

## Settled in this run

32 line-sides on 8 cards. They are in `research/one_chat/outcomes/2026-12-06-1/OUTCOMES.csv`, and the
captures are under `/home/user/one_chat_captures/2026-12-06-1`.

| Card | Game | Result | Source |
|---|---|---|---|
| MINI20261205T1920A-G0001 | WBBL Final, Sixers v Scorchers | Scorchers 9-123 (20 overs): L1 UNDER 163.5 wins | cricket.com.au match report |
| MINI20261206T0115A-G0001 | Djurgården v Timrå (SHL) | 2–1 home win (OT or not doesn't change any line) | Bing News, two separate reports |
| MINI20261206T0130B-G0001 | Augsburg v Köln | 2–0, HT 0–0, 9 corners (commentary count) | Futbol24 match page |
| MINI20261206T0130C-G0001 | Leverkusen v Gladbach | 3–1, HT 0–1 | Futbol24 |
| MINI20261206T0130D-G0001 | RB Leipzig v Mainz | 1–3, HT 1–1 | Futbol24 |
| MINI20261206T0130E-G0001 | Freiburg v Hoffenheim | 1–1, HT 1–1 | Futbol24 |
| MINI20261206T0130F-G0001 | Union Berlin v Hamburg | 1–2, HT 1–1 | Futbol24 |
| MINI20261206T0335A-G0001 | Man United v Coventry | 3–1, HT 3–0 (kick-off delayed by a fan protest) | Futbol24 |

StatMuse full-time scores agree with Futbol24 for Augsburg (2–0) and Man United (3–1).

**Descriptive only, not part of the scored sequence:**
- On the 15 priced lines settled here, the favoured side won 11 times.
- The mean Brier score was 0.183, against 0.25 for a coin flip.
- Three of the four misses were Over picks in low-scoring games (Augsburg 2–0 on both lines, and
  Freiburg 1–1 on the total). The fourth was Timrå on the winner line.
- Augsburg v Köln is excluded from scoring as a whole card, because its corners line was UNPRICED.

## Still unsettled, and why

| Card / line | Why |
|---|---|
| WBBL Final L2 (Scorchers runs after over 6) | The report gives 0-24 after 2 overs and 5-60 later, but not the score after 6 overs. The scorecard comes from apiv2.cricket.com.au, which was refused earlier, so it was not retried. |
| 5th T20I L2, card 202612019C4D7FA214524DB2-G0007 (Australia runs after 6 overs) | Same reason: not in the report, and the scorecard feed was refused. |
| Hammers @ Comets, -G0008; Moose @ Griffins, -G0009 (AHL, 2 Dec) | theahl.com now answers 403, which counts as a refusal and was not worked round. The keyed hockeytech feed was refused earlier. |
| Björklöven v Luleå, Punks v Prizma, Ässät v KalPa, Pelicans v Jokerit | The league sites are outside the network. The Wikipedia tables were not yet updated past 3 Dec (SHL), 29 Nov (Latvia) and 4 Dec (Liiga). Bing News snippets mixed this game with older articles, so they were not used. Björklöven is reported as the winner, but without a score. |
| Capitals @ Flames (NHL) | Still being played at the time of the run. |

All of these are within the 14-day settlement deadline. If no permitted page is found, the owner can
paste the results under OWNER-CAPTURE-v1.

## Process review

- **Requests and cards:**
  - 64 registered requests: 44 sealed cards (32 sealed before the start by server time) and 19
    dispositions.
  - One request has no card: MINI20261205T1930A-G0001, 36ers v JackJumpers.
  - AUTO-DISPOSE-v1 lists that request for a NO_FORECAST disposition. It is not published, pending
    the owner's go-ahead.
- **Priced share:**
  - 92 of 142 supplied lines were priced (0.648).
  - Tonight, one corners line was UNPRICED. The owner dropped the corners line from three later
    Bundesliga requests before registration, so those cards stay countable.
- **MISSING facts:**
  - Overall, 1,054 of 1,658 FACTS rows (64%) are MISSING.
  - Tonight's 12 cards were 85% MISSING (452 of 534). Most requests came 2 to 20 minutes before the
    start, so only the standings tables were read: goalies, line-ups and absences were all UNMEASURED.
- **Timing:**
  - Eleven of tonight's 12 cards were sealed before the listed start with NONE_FOUND. The twelfth,
    Man United v Coventry, used a Bing News "line-ups are in" result as its not-started page.
  - The owner's push approval for Man United v Coventry reached the session about 1 h 50 min after it
    was asked.
- **Custody:**
  - 105 problems were found at the run, all from before this run: captures from earlier sessions are
    missing from this container.
  - The other problems were this run's uncommitted intake and outcome files, which this commit clears.
  - None concerns tonight's cards.
- **Calibration** (from the scored 20 games): intercept −0.82, slope 1.24.

## Files

`SUMMARY.csv`, `SEQUENCE.csv`, `COVERAGE.csv`, `SPORT_EVIDENCE.csv`, `TABLES.csv`, and
`CUSTODY_PROBLEMS_at_run.csv` (as at the run, before this commit).
