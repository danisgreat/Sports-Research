#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/dl_kbo_eng_1210.py >> kbo_eng_dl_1210.log 2>&1
