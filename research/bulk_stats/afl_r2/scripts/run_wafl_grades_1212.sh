#!/bin/bash
cd "$(dirname "$0")/.." || exit 1
for i in 1 2 3 4 5; do
  python3 -I scripts/dl_wafl_grades_1212.py >> wafl_grades_dl_1212.log 2>&1
  tail -1 wafl_grades_dl_1212.log | grep -q -E "finished|STOP" && break
  sleep 20
done
