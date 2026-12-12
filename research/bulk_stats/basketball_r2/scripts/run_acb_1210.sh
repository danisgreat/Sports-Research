#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/dl_acb_1210.py >> acb_dl_1210.log 2>&1
