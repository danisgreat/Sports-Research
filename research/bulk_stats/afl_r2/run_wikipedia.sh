#!/bin/bash
# DISABLED 10 Dec 2026: en.wikipedia.org stopped (HTTP 429 on 9 Dec)
echo "DISABLED 10 Dec 2026: en.wikipedia.org stopped (HTTP 429 on 9 Dec); owner must lift before this runs" >&2; exit 3
cd "$(dirname "$0")"
for i in 1 2 3 4 5; do
  python3 -I scripts/crawl_wikipedia.py >> wikipedia.log 2>&1
  tail -1 wikipedia.log | grep -q "^DONE" && break
  grep -q STOPPED wikipedia.log && break
  sleep 60
done
