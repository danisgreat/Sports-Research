#!/bin/bash
# waits for run_cfl_back_1212.sh to finish (same host, one connection), then adds fieldGoals/kickoffReturns/puntReturns lists + their players
cd "$(dirname "$0")/.." || exit 1
while pgrep -f dl_cfl_back_1212.py >/dev/null || pgrep -f run_cfl_back_1212.sh >/dev/null; do sleep 30; done
for i in 1 2 3 4 5; do
  python3 -I scripts/dl_cfl_back2_1212.py >> cfl_back2_dl_1212.log 2>&1
  tail -1 cfl_back2_dl_1212.log | grep -q finished && break
  sleep 20
done
