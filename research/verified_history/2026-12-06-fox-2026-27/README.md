# NBA and NHL results, 30 November to 5 December 2026 (US dates)

Same method as [2026-12-01-fox-2026-27](../2026-12-01-fox-2026-27/) (framework change of 1 December, §3): one Fox Sports
scoreboard page per date (`https://www.foxsports.com/<nba|nhl>/scores?date=YYYY-MM-DD`, retrieved 6 December 2026 about
02:40 UTC). The access check allows Fox Sports for every reader, including scripts.

- **Score fields only.** `parse.py` reads each game chip's team names, abbreviations, printed records, scores and its
  FINAL status, and stops before the chip's status-text block, which carries betting lines. No price or line is stored.
  The raw pages are not kept here (Fox pages embed a third-party token); each extract names its page's SHA-256.
- **Record check.** A game is accepted only when both teams' printed post-game records equal their games already in the
  learning store plus one (`build.py`). Every final game passed: NBA 31, NHL 39. Live and not-yet-started games of 5
  December are skipped and logged in `CHECK_LOG.csv`.
- **Names.** NBA names are the store's full names (Fox's `la-clippers` is the store's Los Angeles Clippers); NHL names are
  the store's abbreviations (Fox's NJ, SJ, TB and LA are the store's NJD, SJS, TBL and LAK). Shootout finals keep the
  earlier convention (final score includes the shootout goal; regulation is the tie).
- **Ingested** as LEARN-v1 sequences 19 (NBA) and 20 (NHL), 0 quarantined. After it, a data pack for a game on 7 December
  reads CURRENT for both leagues, with last-10 scoring and rest days present.

Limits as before: date-only (US local date), captured after the games; for history and studies, not known-at forecasts.
