# Automated snapshot pipeline (no LLM, no usage cost)

`pipeline.sh ROUND [WAIT_EXCLUDE_REGEX]` waits for the downloaders, runs every folder's `extract_*1212*.py`, rebuilds the player-by-year tables (manifest inside the script), packages, runs the price/secret/size scan, a column-name scan, the full test suite, then (only if `<scratchpad>/pipeline_run/PUSH_OK_<ROUND>` exists) appends notes and commits and pushes in chunks of at most 350 MB with retries. Any failed check stops it before the commit. Logs and status: `<scratchpad>/pipeline_run/logs` and `.../state/<ROUND>.status` (not committed).

Round 1 (short downloads only): `pipeline.sh round1 'fotmob|milb|euroleague|leijonat'`; round 2 (everything): `pipeline.sh round2`.
Add a player-by-year builder for a new source by creating `player_year/<sport>/scripts/auto_build.sh`; it runs automatically.
Restart after a container restart: `resume_all.sh` starts the downloaders; start the pipeline again (idempotent, locked).
