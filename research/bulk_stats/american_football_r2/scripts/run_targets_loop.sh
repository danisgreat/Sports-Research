#!/bin/bash
# relaunch loop: reruns the Wikipedia crawler until it prints DONE (resumable via RECEIPTS.csv); stops if the host is stopped
cd "$(dirname "$0")"
while true; do
  while pgrep -f "targets_crawl.py" >/dev/null; do sleep 30; done
  grep -q '^DONE' crawl_targets.log && break
  grep -q 'HOST STOPPED' crawl_targets.log && break
  python3 -I targets_crawl.py >> crawl_targets.log 2>&1
  sleep 5
done
