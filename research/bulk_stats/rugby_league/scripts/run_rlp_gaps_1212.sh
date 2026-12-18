#!/bin/bash
cd "$(dirname "$0")/.." || exit 1
for i in 1 2 3 4 5 6; do
  python3 -I scripts/dl_rlp_gaps_1212.py >> rlp_gaps_dl_1212.log 2>&1
  tail -1 rlp_gaps_dl_1212.log | grep -q -E "finished|STOP" && break
  sleep 20
done
