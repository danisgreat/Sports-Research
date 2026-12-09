#!/bin/bash
# relaunch loop: reruns a downloader (resumable via RECEIPTS) until it prints DONE; stops on a host block (exit 2)
cd "$(dirname "$0")/.."
name=$1
for i in 1 2 3 4 5 6; do
  python3 scripts/$name.py >> logs/$name.log 2>&1
  rc=$?
  if [ $rc -eq 2 ]; then echo "host stopped, no retry" >> logs/$name.log; break; fi
  if tail -n 3 logs/$name.log | grep -q "^DONE"; then break; fi
  sleep 30
done
