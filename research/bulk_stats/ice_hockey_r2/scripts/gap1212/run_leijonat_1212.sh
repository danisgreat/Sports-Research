#!/bin/bash
cd "$(dirname "$0")/../.." || exit 1
for i in $(seq 1 30); do
  python3 -I scripts/gap1212/dl_leijonat_1212.py >> leijonat_1212.log 2>&1; rc=$?
  tail -1 leijonat_1212.log | grep -q "ALL DONE" && break
  [ $rc -eq 3 ] && break
  sleep 30
done
