#!/bin/bash
cd "$(dirname "$0")/../.." || exit 1
for i in $(seq 1 20); do
  python3 -I scripts/gap1212/dl_olympedia_matches_1212.py >> olympedia_1212.log 2>&1; rc=$?
  tail -1 olympedia_1212.log | grep -q "ALL DONE" && break
  [ $rc -eq 3 ] && break
  sleep 30
done
