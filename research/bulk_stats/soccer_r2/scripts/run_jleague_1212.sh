#!/bin/bash
# relaunch loop: resumable (RECEIPTS); stops when "finished" is in the log tail or host stopped
cd "$(dirname "$0")/.."
for i in 1 2 3 4 5; do
  python3 -I scripts/dl_jleague_1212.py >> logs/jleague_1212.log 2>&1
  tail -3 logs/jleague_1212.log | grep -qE "finished|STOP" && break
  sleep 30
done
