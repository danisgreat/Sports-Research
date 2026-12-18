#!/bin/bash
cd "$(dirname "$0")/.."
for i in $(seq 1 30); do
  python3 scripts/crawl_shl.py >> crawl_shl.log 2>&1
  tail -1 crawl_shl.log | grep -q -E "^(DONE|STOP)" && break
  sleep 30
done
