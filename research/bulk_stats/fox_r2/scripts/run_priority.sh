#!/bin/bash
# Priority plan (NBA/NHL/NFL to 9 Dec 2026). Same lock/gap as the main crawler (foxget.py), so still one request at a time.
cd "$(dirname "$0")/.."
for i in 1 2 3 4 5 6 7 8; do
  [ -f state/STOPPED ] && exit
  python3 scripts/crawl.py state/plan_priority_bbhfb_dec9.tsv >> state/crawl_priority.log 2>&1
  tail -1 state/crawl_priority.log | grep -q "PLAN DONE" && exit
  sleep 30
done
