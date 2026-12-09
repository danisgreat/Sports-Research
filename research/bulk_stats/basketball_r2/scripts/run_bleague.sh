#!/bin/bash
D=/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2
cd /home/user/Sports-Research
for i in $(seq 1 20); do
  python3 -I $D/scripts/bleague_crawl.py >> $D/bleague_crawl.log 2>&1; rc=$?
  [ $rc -eq 0 ] && break; [ $rc -eq 3 -o $rc -eq 4 ] && break; sleep 30
done
