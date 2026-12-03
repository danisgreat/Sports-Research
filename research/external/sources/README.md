# Permitted pregame sources for research chats, by sport (v30.0)

**v30.0 (3 December 2026):** upload `PREGAME_SOURCES_<SPORT>_v30.0.csv`. Each is its v24.15 file without three kinds of row that contradicted the rules: RotoWire (a fantasy site, prohibited by SOURCES §1.4), the r.jina.ai proxy (SRC-ALT-v3 never works round a refusal) and the Open-Meteo API (it refused every AI reader on the 10 November 2026 access list; use MET Norway). The v24.15 files are kept unchanged below.

## v24.15

Each `PREGAME_SOURCES_<SPORT>_v24.15.csv` holds the rows of [PREGAME_SOURCES.csv](../../source_routes/PREGAME_SOURCES.csv) for that sport, plus the shared weather and news rows, that a ChatGPT research chat may open, judged by ChatGPT-User's own rules (SRC-ALT-v3, checked 11 November 2026). Two columns are added:

- `chatgpt_status`: ALLOWED, NO_RULES_FILE, or CHECK_PATH (the host blocks some paths for ChatGPT-User; the chat checks the page's path against `chatgpt_blocked_paths` and the host's robots.txt before opening it).
- `chatgpt_blocked_paths`: the Disallow paths that apply to ChatGPT-User on that host.

Hosts blocked at the root for ChatGPT-User, or with unreadable rules, are left out; they are in [CHATGPT_DO_NOT_OPEN_v24.15.csv](../access/CHATGPT_DO_NOT_OPEN_v24.15.csv). Read each source at its `when_to_check` time. `prices_on_page` YES_BLOCK means the page also shows prices: take only the statistic.

Regenerate with `python -m ml source-audit --sport-slices <folder> --reader-access <READER_ACCESS file> --version <version>`.


Source snapshot identity is independent of method identity. Initial v24.15 copies preserve their original observation times and expiry; they are not a new audit. CURRENT_ACCESS.csv and the active event access amendments govern actual retrieval permission.
