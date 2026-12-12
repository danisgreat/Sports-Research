#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/dl_fotmob_back_1212.py >> fotmob_dl_back_1212.log 2>&1
