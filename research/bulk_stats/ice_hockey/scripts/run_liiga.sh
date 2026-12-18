#!/bin/bash
# resumable Liiga refresh/download (liiga.fi/api/v2, ALLOWED); exits at DONE or when stopped (rc 2)
cd "$(dirname "$0")/.."
for i in 1 2 3 4 5; do
  python3 -I scripts/download_liiga.py >> download.log 2>&1; rc=$?
  [ $rc -eq 0 ] && break; [ $rc -eq 2 ] && break; sleep 30
done
