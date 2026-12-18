#!/bin/bash
# relaunch loop: exits when script prints DONE or host stopped (exit 3/4)
cd /tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e
D=scratchpad/bulk_stats/basketball_r2
for i in 1 2 3 4 5; do
  python3 -I $D/scripts/sdv_download2.py >> $D/sdv_download2.log 2>&1; rc=$?
  [ $rc -eq 0 ] && break; [ $rc -eq 3 -o $rc -eq 4 ] && break; sleep 30
done
