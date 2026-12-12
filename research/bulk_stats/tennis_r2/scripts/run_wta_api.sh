#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/fetch_wta_api.py >> wta_api.log 2>&1
