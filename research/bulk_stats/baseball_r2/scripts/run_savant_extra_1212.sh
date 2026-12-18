#!/bin/bash
cd /tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2
for i in $(seq 1 100); do
  python3 -I scripts/dl_savant_extra_1212.py >> savant_extra_dl_1212.out 2>&1
  rc=$?; echo "$(date -u +%FT%TZ) run $i rc=$rc" >> savant_extra_dl_1212.log
  if [ $rc -eq 0 ] || [ $rc -eq 2 ]; then break; fi
  sleep 30
done
