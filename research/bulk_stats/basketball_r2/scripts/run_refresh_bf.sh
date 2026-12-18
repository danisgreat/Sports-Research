#!/bin/bash
# one-off refresh of B.League (Dec 2026 days) and FIBA events pages to 9 Dec 2026; exits at DONE / host stopped
D=/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2
cd /home/user/Sports-Research
for i in 1 2 3 4 5; do
  python3 -I $D/scripts/refresh_bleague_fiba.py >> $D/refresh_bf_20261210.log 2>&1; rc=$?
  [ $rc -eq 0 ] && break; [ $rc -eq 3 -o $rc -eq 4 ] && break; sleep 30
done
