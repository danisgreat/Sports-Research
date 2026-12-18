#!/bin/bash
# NOT STARTED. Chain after dl_fotmob_back_1212.py has finished (never two FotMob downloaders at once).
cd "$(dirname "$0")/.." && exec python3 -I scripts/dl_fotmob_more_1212.py >> fotmob_dl_more_1212.log 2>&1
