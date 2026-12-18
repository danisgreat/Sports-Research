#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/dl_npb_1210.py >> npb_dl_1210.log 2>&1
