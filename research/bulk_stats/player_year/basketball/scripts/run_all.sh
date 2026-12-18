#!/bin/bash
# Rebuild everything for basketball player-year tables. Offline. Run from anywhere:  bash scripts/run_all.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
SOURCES="gleague acb esake nbl espn_nba espn_wnba espn_mbb ncaa_mbb fox_nba"
for s in $SOURCES; do python3 -I "$HERE/build_player_year.py" $s; done
rm -f "$HERE/../verify/points_vs_team_totals_by_competition_year.csv"
for s in $SOURCES; do python3 -I "$HERE/check_team_totals.py" $s > /dev/null; done      # one process per source (memory)
python3 -I "$HERE/check_esake_fouls.py" > /dev/null
python3 -I "$HERE/build_coverage.py"
for s in $SOURCES; do python3 -I "$HERE/verify_player_year.py" $s > /dev/null; done
cat "$HERE"/../verify/verify_*.log > "$HERE/../verify/ALL_verify.log"
cat "$HERE"/../verify/team_totals_*.log > "$HERE/../verify/ALL_team_totals.log"
