#!/bin/bash
cd "$(dirname "$0")/.." && exec python3 -I scripts/fetch_wafl.py >> wafl.log 2>&1
