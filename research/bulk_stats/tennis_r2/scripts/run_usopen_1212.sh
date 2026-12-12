#!/bin/bash
cd /tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/tennis_r2
for i in 1 2 3; do python3 -I scripts/dl_usopen_matches_1212.py >> usopen_1212.log 2>&1; tail -1 usopen_1212.log | grep -q "finished" && ! tail -3 usopen_1212.log | grep -q STOP && break; tail -3 usopen_1212.log | grep -q STOP && break; sleep 30; done
