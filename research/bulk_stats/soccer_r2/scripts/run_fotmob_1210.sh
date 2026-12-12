#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/dl_fotmob_1210.py >> fotmob_dl_1210.log 2>&1
