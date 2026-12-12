#!/bin/bash
# relaunch loop: reruns until the script prints "finished" (resumable from RECEIPTS)
cd "$(dirname "$0")/.." || exit 1
for i in 1 2 3 4 5; do
  python3 -I scripts/dl_acb_legacy_1212.py >> acb_legacy_dl_1212.log 2>&1
  tail -1 acb_legacy_dl_1212.log | grep -q finished && break
  sleep 30
done
