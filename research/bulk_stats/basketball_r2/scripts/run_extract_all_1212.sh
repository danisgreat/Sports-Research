#!/bin/bash
# Offline re-extraction of the growing 12 Dec gap-fill tables: every 30 min while any of the five downloaders still runs, and once more after the last one exits.
# Each extractor rewrites only its own NEW tables in data/ (euroleague_*, bleague_box_games/bleague_player_box*/bleague_team_*/bleague_plays, aba_*, acb_legacy_*, lba_*).
cd "$(dirname "$0")/.." || exit 1
run_all() { for s in extract_euroleague_1212 extract_bleague_box_1212 extract_aba_1212 extract_acb_legacy_1212 extract_lba_1212; do python3 -I scripts/$s.py > logs_extract_$s.txt 2>&1; done; python3 -I scripts/verify_gap1212.py > verify_gap1212.txt 2>&1; date -u > extract_all_1212.last; }
while pgrep -f 'scripts/dl_(euroleague|bleague|aba|acb_legacy|lba)_1212' >/dev/null; do sleep 1800; run_all; done
run_all; echo done >> extract_all_1212.last
