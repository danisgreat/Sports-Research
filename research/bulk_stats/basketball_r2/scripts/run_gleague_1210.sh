#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/dl_gleague_1210.py >> gleague_dl_1210.log 2>&1
