#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/dl_chl_1210.py >> chl_dl_1210.log 2>&1
