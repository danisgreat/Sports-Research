#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/dl_cfl_1210.py >> cfl_dl_1210.log 2>&1
