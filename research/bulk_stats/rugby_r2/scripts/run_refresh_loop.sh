#!/bin/bash
# sequential (one connection to www.rugbypass.com): union refresh then r2 refresh; relaunch up to 3 times if not DONE
B=/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats
for root in rugby_union rugby_r2; do
  for i in 1 2 3; do
    python3 $B/rugby_r2/scripts/refresh_current.py $root >> $B/rugby_r2/scripts/refresh_$root.log 2>&1
    tail -1 $B/rugby_r2/scripts/refresh_$root.log | grep -q "DONE\|HOST STOPPED" && break
    sleep 30
  done
done
