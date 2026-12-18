#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/dl_esake_1210.py >> esake_dl_1210.log 2>&1
