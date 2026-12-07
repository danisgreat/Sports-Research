# cricket_rugby sampling tiers (links only)

- Rounds 1-8: stratified, prioritised queue (data/queue_cr_open.csv); see COVERAGE_cricket_rugby.csv for per-competition counts.
- Round 9 tier (qids 301-335): after the queue emptied, take every competition that still has not_attempted games, order competitions by number of not_attempted games (most first), and take 5 games per competition spread evenly across the remaining games in date order (interior points of the date-sorted list, so one competition is not sampled only from its first weeks). Round 9 covers the 7 largest: Championship (RL), NRL, Super League, NSW Cup, Queensland Cup, Syed Mushtaq Ali Trophy, Pro D2. Next rounds repeat for the next competitions in the same order (Hilux NPC, Super Rugby Pacific, NRLW, Challenge Cup, Top 14, Major Clubs T20, County Championship, ...).
- Major League Rugby (qids 297-300) were left over from the earlier queue; Top 14 (qid 120) is searched last.
- 30% stop rule: per competition, after the first 50 games searched, stop if the hit rate is below 30%.

- Round 9 result: tier qids 301-335 and MLR 297-300 searched; Top 14 qid 120 searched last (no report found).
- Round 10 queue (qids 336+): same definition applied to the next competitions by remaining not_attempted count (Hilux NPC, Challenge Cup RL, Super Rugby Pacific, NRLW, Major Clubs T20, County Championship, Major Clubs Limited Over), then one Top 14 game last. Competitions already sampled (Championship, NRL, Super League, NSW Cup, Queensland Cup, SMAT, Pro D2, MLR) come back in later rounds.
