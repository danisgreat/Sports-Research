#!/bin/bash
# resumable launcher: relaunch crawler until ALL DONE; exit code 3 (host stopped) ends the loop for good
cd "$(dirname "$0")"
for i in $(seq 1 50); do
  node scripts/crawl_futbol24.js >> futbol24.log 2>&1; rc=$?
  [ $rc -eq 3 ] && echo "stopped host rc=3" >> futbol24.log && exit 3
  tail -1 futbol24.log | grep -q 'ALL DONE' && exit 0
  sleep 30
done
