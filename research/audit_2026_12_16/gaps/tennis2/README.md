# Tennis gap recheck

The private tennis2 folder under sports_private_data/audit_20261216/gaps contains 110 accepted M25 matches, 110 sets.csv records and 220 player rows. Each player row includes participant and opponent IDs, games, sets and result. The home and away columns use an arbitrary deterministic order derived from match ID. Game totals are not the match winner label. Use sets won for that label.

The initial daily order-of-play view mixed concurrent draws at Oldenzaal. The final build rejected 30 concurrent results, including Du Pree versus Zeltina. Every retained match ID must appear in a tournament-specific 31-match men's M25 draw. Set scores must agree with the same draw after removing superscript tie-break points. Scores must be legal completed best-of-three sets. The private players.csv links each record to the order of play and the draw. Days with incomplete set evidence are not backfilled by inference.

| Card | Men's draw | Match ID | Result in winner order |
|---|---|---|---|
| P-071 | [Oviedo](https://en.tennistemple.com/competitions/oviedo-2026/38457/draw) | 9478765 | Juan Mano 6–4 6–4 |
| P-072 | [Oldenzaal](https://en.tennistemple.com/competitions/oldenzaal-2026/42946/draw) | 9478897 | Sels 6–3 6–7 7–6 |
| P-119 | [Lausanne](https://en.tennistemple.com/competitions/lausanne-2026/48772/draw) | 9479027 | Karma 6–3 5–7 6–2 |
| P-496 | [Falun](https://en.tennistemple.com/competitions/falun-2026/35439/draw) | 9482477 | Marek 2–6 6–3 7–6 |

P-124 and P-162 remain M15 evidence in the original log. A week-of-tournament date does not establish either match date. No Tennis Abstract rows enter these files. P-077 remains a 2–0 Weaver result from the Clemson log. No independent, admitted set-by-set game breakdown was recovered for it.

Run `python capture.py` in this folder to collect missing admitted TennisTemple pages. Then run `python build.py` offline. Each page is retained with source URL, final URL, SHA-256 and retrieval time. Coverage is limited to four 2026 tournaments.
