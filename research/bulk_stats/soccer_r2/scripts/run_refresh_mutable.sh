#!/bin/bash
cd "$(dirname "$0")/.."
for i in 1 2 3 4 5 6; do
  python3 scripts/refresh_mutable.py >> logs/refresh_mutable.log 2>&1
  rc=$?
  [ $rc -eq 2 ] && { echo "host stopped, no retry" >> logs/refresh_mutable.log; break; }
  tail -n 2 logs/refresh_mutable.log | grep -q "^DONE" && break
  sleep 30
done
