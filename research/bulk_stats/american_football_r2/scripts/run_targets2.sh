#!/bin/bash
# reruns targets_crawl2.py until DONE2 (resumable); stops if host stopped
grep -qx "en.wikipedia.org" "$(dirname "$0")/../STOPPED_HOSTS.txt" && exit 0
cd "$(dirname "$0")"
until grep -q '^DONE2' crawl_targets2.log 2>/dev/null; do
  grep -q 'HOST STOPPED' crawl_targets2.log 2>/dev/null && break
  python3 -I targets_crawl2.py >> crawl_targets2.log 2>&1
  sleep 5
done
