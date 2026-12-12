#!/bin/bash
# resumable NHL mirror download (workaround); exits at DONE or when the host is stopped
cd "$(dirname "$0")/.."
for i in $(seq 1 10); do
  python3 -I scripts/dl_nhl_mirror.py >> dl_nhl_mirror.log 2>&1; rc=$?
  [ $rc -eq 0 ] && break; [ $rc -eq 3 ] && break; sleep 30
done
