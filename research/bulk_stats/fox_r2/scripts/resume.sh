#!/bin/bash
# Idempotent: start the Fox watchdog if none is running. Safe to call from any startup line / cron.
D=/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/fox_r2
pgrep -f "scripts/watchdog.sh" >/dev/null || nohup "$D/scripts/watchdog.sh" >/dev/null 2>&1 &
