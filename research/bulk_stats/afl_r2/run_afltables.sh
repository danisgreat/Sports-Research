#!/bin/bash
cd "$(dirname "$0")"
for i in 1 2 3 4 5; do
  python3 -I scripts/crawl_afltables.py >> afltables.log 2>&1
  tail -1 afltables.log | grep -q "^DONE" && break
  grep -q STOPPED afltables.log && break
  sleep 60
done
