#!/bin/bash
cd "$(dirname "$0")/.."
for i in $(seq 1 30); do
  python3 scripts/crawl_del.py >> crawl_del.log 2>&1
  tail -1 crawl_del.log | grep -q -E "^(DONE|STOP)" && break
  sleep 30
done
