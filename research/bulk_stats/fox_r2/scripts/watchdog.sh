#!/bin/bash
cd "$(dirname "$0")/.."
while true; do
  [ -f state/STOPPED ] && exit
  pgrep -f "scripts/crawl.py" >/dev/null || { grep -q "PLAN DONE" <(tail -1 state/crawl.log) && exit; nohup python3 scripts/crawl.py state/plan.tsv >> state/crawl.log 2>&1 & }
  pgrep -f "scripts/extract.py" >/dev/null || nohup python3 scripts/extract.py loop >> state/extract.log 2>&1 &
  sleep 60
done
