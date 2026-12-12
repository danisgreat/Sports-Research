#!/bin/sh
# Rebuild every soccer player-year table, then the combined coverage / check tables (offline; reads only the extracted tables).
set -e
cd "$(dirname "$0")"
for s in build_fotmob build_fox build_futbol24 build_pl_sdp build_statsbomb build_11v11 build_small; do
  echo "== $s"; python3 -I $s.py
done
python3 -I combine.py
python3 -I verify.py
