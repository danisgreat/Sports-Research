#!/bin/bash
cd "$(dirname "$0")/.."
remaining() { python3 - <<'P'
import os
d=set(open('state/done_tasks.txt').read().splitlines()) if os.path.exists('state/done_tasks.txt') else set()
n=sum(1 for l in open('state/plan.tsv') if l.strip() and not l.startswith('#') and '|'.join(l.rstrip('\n').split('\t')) not in d)
print(n)
P
}
while true; do
  [ -f state/STOPPED ] && exit
  pgrep -f "scripts/crawl.py" >/dev/null || { [ "$(remaining)" = "0" ] && exit; nohup python3 scripts/crawl.py state/plan.tsv >> state/crawl.log 2>&1 & }
  pgrep -f "scripts/extract.py" >/dev/null || nohup python3 scripts/extract.py loop >> state/extract.log 2>&1 &
  sleep 60
done
