#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/fetch_superleague.py >> superleague.log 2>&1
