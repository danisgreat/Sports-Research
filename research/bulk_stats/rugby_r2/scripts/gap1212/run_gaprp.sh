#!/bin/bash
# waits for the discover run (pid given as $1) to finish, then fetches the match pages; relaunch loop (resumable via RECEIPTS)
cd /tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/rugby_r2
while [ -n "$1" ] && kill -0 "$1" 2>/dev/null; do sleep 20; done
for i in 1 2 3 4 5 6; do
  python3 -I scripts/gap1212/gaprp.py matches >> scripts/gap1212/gaprp_matches.log 2>&1
  tail -1 scripts/gap1212/gaprp_matches.log | grep -q DONE && break
  grep -q "HOST STOPPED" scripts/gap1212/gaprp_matches.log && break
  sleep 30
done
