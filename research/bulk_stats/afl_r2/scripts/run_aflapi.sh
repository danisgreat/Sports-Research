#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/fetch_aflapi.py >> aflapi.log 2>&1
