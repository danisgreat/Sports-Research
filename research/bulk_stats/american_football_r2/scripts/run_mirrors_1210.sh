#!/bin/bash
# relaunch loop for dl_mirrors_1210.py (idempotent; resumable). First pass of a boot re-reads mutable files (REFRESH=1) once.
cd "$(dirname "$0")"
for i in $(seq 1 15); do
  REFRESH=$([ $i -eq 1 ] && echo 1 || echo 0) python3 -I dl_mirrors_1210.py >> dl_mirrors_1210.log 2>&1; rc=$?
  [ $rc -eq 0 ] && break; [ $rc -eq 3 ] && break; sleep 30
done
