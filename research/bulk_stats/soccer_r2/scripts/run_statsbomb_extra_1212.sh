#!/bin/bash
cd "$(dirname "$0")/.."
for i in 1 2 3; do
  python3 -I scripts/dl_statsbomb_extra_1212.py >> logs/statsbomb_extra_1212.log 2>&1
  tail -3 logs/statsbomb_extra_1212.log | grep -qE "finished|STOP" && break
  sleep 30
done
