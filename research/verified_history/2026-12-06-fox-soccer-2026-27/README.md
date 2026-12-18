# Bundesliga, Premier League, La Liga and Serie A results, 21 September to 5 December 2026

The soccer history (`research/bulk_history/soccer/MATCHES.csv`, openfootball) ends on 20 September 2026 and upstream has
not been updated since, so every soccer data pack was STALE. This folder adds the rest of the 2026-27 season so far.

- **Source:** one Fox Sports league scoreboard per date (`https://www.foxsports.com/soccer/<league>/scores?date=…`),
  1 August to 5 December 2026, 635 pages, all HTTP 200 (`fetch_soccer.py`; the access check allows Fox Sports for every
  reader, scripts included). Score fields only: `parse.py` stops before each chip's status-text block, which carries
  betting lines. Raw pages are not kept here (Fox pages embed a third-party token); each extract names its page's SHA-256.
- **Completeness:** each team's printed season record (W-L-D) advances by exactly one with every game from its first
  match, in all four leagues (`soccer_build.py`): no game is missing. Chips from other dates or leagues on a page (a header
  carousel) are ignored; postponed games are left out.
- **Home side and names:** Fox's top row is the home side, and Fox's abbreviations map one to one onto openfootball's
  names (`NAME_MAP.json`, `soccer_map.py`): all 205 games both sources hold for 2026-27 up to 20 September match exactly on
  date, home, away and score. No game on or before 20 September is ingested, so nothing is counted twice.
- **Ingested** as LEARN-v1 sequence 21: 318 games (Premier League 87, Serie A 84, La Liga 77, Bundesliga 70), competition
  names and the `REGULATION` endpoint exactly as in MATCHES.csv, so the data pack reads both together. 0 quarantined.
- **Not covered:** Ligue 1 (Fox has no Ligue 1 scoreboard pages); other leagues.

Limits: date-only (US Eastern date), captured after the games; for history and studies, not known-at forecasts.
