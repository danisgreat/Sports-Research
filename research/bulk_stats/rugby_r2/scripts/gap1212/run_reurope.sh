#!/bin/bash
# relaunch loop: resumable (RECEIPTS); stops when the script prints DONE or the host is stopped
cd /tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/rugby_r2
for i in 1 2 3 4 5; do
  python3 -I scripts/gap1212/dl_rugbyeurope_1212.py >> scripts/gap1212/dl_rugbyeurope_1212.log 2>&1
  tail -1 scripts/gap1212/dl_rugbyeurope_1212.log | grep -q DONE && break
  grep -q "STOPPED HOST" scripts/gap1212/dl_rugbyeurope_1212.log && break
  sleep 30
done
