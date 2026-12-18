#!/bin/bash
# relaunch loop: exits when the python script prints 'finished' or a STOP line
cd "$(dirname "$0")/.." || exit 1
for i in 1 2 3 4 5; do
  python3 -I scripts/dl_cfl_back_1212.py >> cfl_back_dl_1212.log 2>&1
  tail -1 cfl_back_dl_1212.log | grep -q finished && break
  sleep 20
done
