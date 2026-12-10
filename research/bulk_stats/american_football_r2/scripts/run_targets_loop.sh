#!/bin/bash
# relaunch loop: reruns the Wikipedia crawler until it prints DONE (resumable via RECEIPTS.csv); stops if the host is stopped
# 10 Dec 2026: en.wikipedia.org is a stopped host (HTTP 429, tennis crawl): this Wikipedia crawler must not run again.
grep -qx "en.wikipedia.org" "$(dirname "$0")/../STOPPED_HOSTS.txt" && exit 0
cd "$(dirname "$0")"
while true; do
  while pgrep -f "targets_crawl.py" >/dev/null; do sleep 30; done
  grep -q '^DONE' crawl_targets.log && break
  grep -q 'HOST STOPPED' crawl_targets.log && break
  python3 -I targets_crawl.py >> crawl_targets.log 2>&1
  sleep 5
done
