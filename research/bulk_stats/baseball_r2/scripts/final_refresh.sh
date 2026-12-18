#!/bin/bash
# waits for dl_statsapi.py (pid given) to finish, then rebuilds every table and regenerates coverage/readme. Status in REBUILD_STATUS.txt
cd "$(dirname "$0")/.."
PID=$1
echo "$(date -u +%FT%TZ) waiting for dl_statsapi.py pid $PID" > REBUILD_STATUS.txt
while kill -0 "$PID" 2>/dev/null; do sleep 10; done
echo "$(date -u +%FT%TZ) downloader finished; rebuild_all.sh running (data/ is being rewritten; do not package until DONE)" >> REBUILD_STATUS.txt
bash scripts/rebuild_all.sh > rebuild4.out 2>&1
python3 -I scripts/feed_gaps.py > audit/feed_gaps_stdout.txt 2>&1
python3 -I scripts/make_coverage_targets.py >> rebuild4.out 2>&1
python3 -I scripts/make_readme.py >> rebuild4.out 2>&1
echo "$(date -u +%FT%TZ) DONE: tables rebuilt from all feeds in raw/, COVERAGE_TARGETS.csv and README.md refreshed" >> REBUILD_STATUS.txt
