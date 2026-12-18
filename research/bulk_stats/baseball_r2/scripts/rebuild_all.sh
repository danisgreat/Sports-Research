#!/bin/bash
# Rebuild every table from raw/ (offline; safe while downloads run). Each file is written to a .tmp name and renamed when complete.
cd "$(dirname "$0")/.."
python3 -I scripts/build_retrosheet.py
python3 -I scripts/build_wiki.py
python3 -I scripts/build_wiki_games.py
python3 -I scripts/build_statsapi.py
python3 -I scripts/build_ref.py
python3 -I scripts/build_savant.py
python3 -I scripts/crosscheck.py > /dev/null
python3 -I scripts/coverage.py > coverage_md.txt
python3 -I scripts/make_sources_tried.py
python3 -I scripts/finalize.py
python3 -I scripts/split_big.py
