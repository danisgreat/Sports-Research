# Raw result-page captures

This branch holds the saved result pages behind ONE-CHAT outcome rows. It has no code and is never merged.

- `one_chat_captures/<folder>/<file>` matches the `final_capture_path` column of
  `research/one_chat/outcomes/*/OUTCOMES.csv` on the working branch (paths are relative to `one_chat_captures/`).
- `SHA256SUMS` lists every file's SHA-256 as saved.
- Folder `2026-12-06-3` holds the re-captures and alternative sources made for the 6 December comprehensive audit.
  They are not cited by any scored outcome row. See
  `research/verification/retrospective_2026-12-06-1/RECAPTURE_EVIDENCE.csv` on the working branch.

To restore them in a fresh container, copy `one_chat_captures/` to `/home/user/one_chat_captures`.

## Files kept out of this branch

The seven Fox Sports HTML captures in `2026-12-06-3` (`RECAP_*fox*.html`) are not here. Fox's page code embeds a
third-party API token, and GitHub's push protection refuses it; the token is not ours to publish. Their text
extracts (`.txt`) are here, and `SHA256SUMS` still lists each HTML file's SHA-256 as captured. The HTML files
remain in the audit container only. None of them is cited by a scored outcome row.
