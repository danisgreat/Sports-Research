#!/bin/bash
# waits for the nrl.com and RLP downloads (started by me) to end, then rebuilds the nrlx_* and rlpx_* tables and runs the checks. Log: finish_gaps_1212.log
cd "$(dirname "$0")/.." || exit 1
while pgrep -f dl_nrl_extra_1212.py >/dev/null || pgrep -f run_nrl_extra_1212.sh >/dev/null || pgrep -f dl_rlp_gaps_1212.py >/dev/null || pgrep -f run_rlp_gaps_1212.sh >/dev/null; do sleep 60; done
{ date; python3 -I scripts/extract_nrl_extra_1212.py | tail -3; python3 -I scripts/verify_nrl_extra_1212.py | tee verify_nrl_extra_1212.log
  python3 -I scripts/extract_rlp_gaps_1212.py | tail -3; python3 -I scripts/verify_rlp_gaps_1212.py | tee verify_rlp_gaps_1212.log; date; echo finalised; } >> finish_gaps_1212.log 2>&1
