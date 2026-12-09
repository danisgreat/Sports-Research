#!/bin/bash
# relaunch loop: reruns the (resumable) downloader until it prints DONE; exits if host stopped (exit 3)
cd "$(dirname "$0")/.."
for i in 1 2 3 4 5 6; do
  python3 -I scripts/fetch_wiki.py 2026 2025 2024 2023 2022 2021 >> wiki_fetch.log 2>&1
  rc=$?
  [ $rc -eq 3 ] && { echo "host stopped" >> wiki_fetch.log; exit 3; }
  tail -1 wiki_fetch.log | grep -q '^DONE' && exit 0
  sleep 30
done
