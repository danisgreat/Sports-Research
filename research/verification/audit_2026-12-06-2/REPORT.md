# Settlement follow-up to the 6 December audit (run 08:15 AEDT)

The owner asked for more sources, and the browser, to settle the cards still open after the
[08:03 audit](../audit_2026-12-06-1/REPORT.md). Rule: ONE-CHAT-v3 `score --on-request`. Score inputs: intake
`research/one_chat/intake/2026-12-06-1` (44 cards, unchanged) and every `research/one_chat/outcomes/*/OUTCOMES.csv`.

## Verdict

**NOT_ASSESSABLE.**

| Measure | 08:03 audit | This run |
|---|---|---|
| Games in scored sequence | 20 | 28 |
| Held back by an unsettled earlier game | 7 | 5 |
| Mean d | −0.0118 | +0.0110 |
| 95% lower bound | −0.220 | −0.141 |
| e-value (threshold 20) | 0.778 | 1.072 |
| Calibration slope | 1.24 | 2.27 |

The cohort is not yet full, and the lower bound is still well below zero.

## Settled or re-sourced in this run

Rows are in `research/one_chat/outcomes/2026-12-06-2/OUTCOMES.csv` (34 rows). Captures are under
`/home/user/one_chat_captures/2026-12-06-2`.

| Card | Game | Result | Source of record |
|---|---|---|---|
| MINI20261205T1920A-G0001 L2 | WBBL Final, Scorchers runs after over 6 | 50 reached in 5.5 overs: OVER wins | ESPN scorecard |
| 202612019C4D7FA214524DB2-G0007 L2 | 5th T20I, Australia powerplay | 40-1 after 6 overs: UNDER wins | ESPN AU scorecard |
| -G0008 | Hammers @ Comets (AHL, 2 Dec) | Comets 2–0 | TheSportsDB, Utica Comets team page |
| -G0009 | Moose @ Griffins (AHL, 2 Dec) | Moose 4–2 (excluded anyway: sealed after start) | TheSportsDB, Grand Rapids Griffins team page |
| MINI20261206T0115A-G0001 | Djurgården v Timrå | 2–1, grades unchanged | TheSportsDB, SHL league page |
| MINI20261206T0115B-G0001 | Björklöven v Luleå | 2–1; L1, L2 HOME win, L3 UNDER 5.5 wins | TheSportsDB, SHL league page |
| MINI20261206T0330A-G0001 | Ässät v KalPa | 3–4 in regulation: L1 AWAY wins, L2 OVER 5.5 wins | liiga.fi schedule page |
| MINI20261206T0330B-G0001 | Pelicans v Jokerit | 5–2, grades unchanged | liiga.fi schedule page |

- **Independent agreement:**
  - The two Liiga results appear on both liiga.fi and TheSportsDB's Liiga page.
  - liiga.fi marks overtime games "JA" and shootouts "VL". Ässät–KalPa has neither mark.
- **Overtime does not change any grade:**
  - A 2–1 final settles every Björklöven line whether or not it went to overtime: +1.5 and +0.5 win either way, and
    the total is at most 3.
  - A two-goal margin (both AHL games) cannot come from overtime.

### Correction: search-results pages replaced

[source_routes/README.md](../../source_routes/README.md) says "Never use a search snippet alone for a grade."

The 08:03 audit settled Djurgården v Timrå from a Bing News results page, and the first draft of this file settled
the two AHL games, Pelicans, and Björklöven L1/L2 the same way. Every one of those rows now cites an opened,
permitted results page instead. None of the grades changed. No Bing page remains as a source of record.

The Djurgården rows in the committed `outcomes/2026-12-06-1` file were left as they were. The re-sourced rows in
this file give the same grades and load later, so the score uses them.

## Sources tried and not used

| Source | Why not used |
|---|---|
| shl.se game schedule | Its robots.txt answers with an HTML page, so its rules can't be read. `source-audit` gives RULES_UNKNOWN, which the protocol treats as a refusal. The page was rendered once before that check was made. It showed the same 2–1 results (Björklöven after overtime), but it is not cited for any grade. |
| eliteprospects.com | Refused (403 on robots). Not retried. |
| Club and newspaper match reports (Griffins site, Rome Sentinel, SVT, Expressen, Aftonbladet, gp.se) | Outside the session's network. A request to add five of these hosts was rejected by the environment service, and was not repeated. |
| TheSportsDB Latvian league and team pages | Allowed, but no Punks or Prizma result after March 2026. |
| TheSportsDB API | The address carries a key, so it is excluded under the free-sources rule. |

## Still unsettled

| Card | Why | Effect |
|---|---|---|
| MINI20261206T0130A-G0001, Punks v Prizma (Latvia) | No permitted page shows the result. | It is now the first unsettled game, so it holds back five settled cards: Leverkusen, Leipzig, Ässät, Pelicans and Man United. |
| MINI20261206T0737A-G0001, Capitals @ Flames (NHL) | Still being played at this run. | Will be settled from a permitted box score once it is final. |

Both are within the 14-day settlement deadline. For Punks v Prizma the owner can paste the final score, with
periods if known, under OWNER-CAPTURE-v1.

## Custody

- 99 problems were found at the run.
- 98 date from earlier sessions, whose captures are missing from this container.
- The other one was this run's uncommitted outcomes file, which this commit clears.

## Files

`SUMMARY.csv`, `SEQUENCE.csv`, `COVERAGE.csv`, `SPORT_EVIDENCE.csv`, `TABLES.csv`, and
`CUSTODY_PROBLEMS_at_run.csv` (as at the run, before this commit).
