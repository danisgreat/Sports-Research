#!/bin/bash
# resumable launcher: relaunch crawler until ALL DONE; exit code 3 (host stopped) ends the loop for good
cd "$(dirname "$0")"
for i in $(seq 1 50); do
  node scripts/crawl_ahl.js >> ahl.log 2>&1; rc=$?
  [ $rc -eq 3 ] && echo "stopped host rc=3" >> ahl.log && exit 3
  tail -1 ahl.log | grep -q 'ALL DONE' && exit 0
  sleep 30
done
