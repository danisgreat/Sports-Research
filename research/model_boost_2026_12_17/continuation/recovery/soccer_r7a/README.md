# Argentina Primera C Reserves recovery

The replacement for soccer_r7a contains **43 completed fixtures** in the original 13-column schema. It covers the archived 25 August fixture and the 1 October through 19 November 2026 window. All fall before the 15 December AEDT cutoff. No older season or complete season is claimed.

The previous [round seven notes](../../../../audit_2026_12_17/gap_fill/soccer_r7a/NOTES.md) report 42 retained fixtures, with 15 appearing in two parallel feeds. The earlier raw pagination export is unavailable. The five rows surviving in the partial recovery match on date, participants and both scores. The replacement cannot establish exact overlap with the remaining historical rows. Keep it as a separately versioned recovery and replace the five-row partial file when combining sources. Appending both would duplicate those fixtures.

## Evidence

- The [SportyTV tournament](https://sporty.com/football/league/campeonato-de-reserva-de-primera-division-c/sr:simple_tournament:75195/results) and [public daily pages](https://sporty.com/football/matches/2026-10-14) contain fixture records embedded in the HTML. We read 51 date pages through 20 November to cover adjacent display dates. The league name must match the tournament exactly. Each date is derived from the UTC fixture timestamp. The page label can differ from the fixture day.
- The [original normalizer](../../../../audit_2026_12_17/gap_fill/soccer_r7a/normalize.py) supplies the club mapping and HTML reader. We found 92 unique event identifiers. Retain only finished events with numeric full-time scores, deduplicate parallel listings and hold any same-day competing fixtures. The two [original conflicts](../../../../audit_2026_12_17/gap_fill/soccer_r7a/conflicts.csv) remain excluded. Nineteen accepted games have two matching SportyTV feeds. Those feeds share a publisher.
- [Oleball](https://oleball.com/team/leones-de-rosario-reserve) provides a separate comparison. Its broader league label alone cannot establish competition membership. Eleven match pages agreed on UTC date, both teams and both scores. They corroborate existing rows only. Shared upstream feeds remain possible.
- [Calcio Argentino](https://www.calcioargentino.it/2026/10/22/il-barracas-asfalta-il-paraguayo-per-20-0-e-successo-davvero-nel-torneo-reserva/) separately reports the unusual Barracas result that round seven flagged. [Conclusión](https://www.conclusion.com.ar/deportes/leones-enfrenta-a-lujan-en-la-final-del-torneo-de-reserva-de-la-primera-c/11/2026/) identifies the finalists and reports a semifinal nonappearance. No walkover score was inferred.

## Rebuild

Run inside this folder. Python needs the repository environment and Beautiful Soup. Every HTTP request uses ml.source_access. The script reads public HTML only. It does not use the pagination API or any browser automation.

```sh
python recover.py --fetch
python recover.py
python -m pytest -q test_recover.py
```

The first command fills missing private captures. The second works offline using existing captures. The private folder is `~/sports_private_data/claude_20261218/round8/soccer_r7a/`. It holds hashed HTML, receipts.csv, matches.csv, crosscheck.csv and conflicts.csv. All captured bytes are checked against the receipts. The script stops before replacing the match file if the reviewed output changes. The tests also verify the five earlier rows when available.

Reviewed matches.csv SHA-256 is `4da82d3927f68347ae7b5d519dc2765481f88c256227aec37151d68ce46e75ee`.
