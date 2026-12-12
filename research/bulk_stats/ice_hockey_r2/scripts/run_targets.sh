#!/bin/bash
# relaunch loop: resumable, exits when DONE or host stopped
grep -qx "en.wikipedia.org" "$(dirname "$0")/../STOPPED_HOSTS.txt" && exit 0  # stopped host (10 Dec 2026)
cd "$(dirname "$0")/.."
for i in 1 2 3 4 5; do
  python3 scripts/download_targets.py >> download_targets.log 2>&1
  tail -1 download_targets.log | grep -q -E "^(DONE|STOP)" && break
  sleep 20
done
