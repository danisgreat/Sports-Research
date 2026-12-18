#!/bin/bash
# second process of the swehockey download: Events + LineUps pages only (host stats.swehockey.se); the main script (run_swehockey_1212.sh) is busy with the PlayerSummary PDFs on another host.
cd "$(dirname "$0")/../.." || exit 1
for i in $(seq 1 30); do
  SWE_PHASE=3 python3 -I scripts/gap1212/dl_swehockey_1212.py >> swehockey_p3_1212.log 2>&1; rc=$?
  tail -1 swehockey_p3_1212.log | grep -q "ALL DONE" && break
  [ $rc -eq 3 ] && break
  sleep 30
done
