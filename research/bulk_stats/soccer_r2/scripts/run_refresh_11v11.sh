#!/bin/bash
# relaunch loop for refresh_11v11.py (resumable); stops on host block (exit 2)
cd "$(dirname "$0")/.."
for i in 1 2 3 4 5 6; do
  python3 scripts/refresh_11v11.py >> logs/refresh_11v11.log 2>&1
  rc=$?
  [ $rc -eq 2 ] && { echo "host stopped, no retry" >> logs/refresh_11v11.log; break; }
  tail -n 2 logs/refresh_11v11.log | grep -q "^DONE" && break
  sleep 30
done
