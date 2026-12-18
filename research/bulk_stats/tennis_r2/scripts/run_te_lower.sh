#!/bin/bash
# relaunch loop for the resumable TennisExplorer lower-tier crawl; stops when DONE or host stopped (exit 3)
cd "$(dirname "$0")/.."
for i in 1 2 3 4 5 6; do
  python3 -I scripts/fetch_te_lower.py >> te_lower.log 2>&1
  rc=$?
  [ $rc -eq 3 ] && { echo "host stopped" >> te_lower.log; exit 3; }
  tail -1 te_lower.log | grep -q '^DONE' && exit 0
  sleep 30
done
