#!/bin/bash
# Resume every baseball downloader of the 12 Dec 2026 gap fill (all resumable; skip what raw/<sub>/RECEIPTS.csv already holds).
# Each run script loops up to 100-200 times and stops on rc 0 (finished) or rc 2 (disk < 3.5 GB or host stopped).
B=/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/baseball_r2
cd $B
for s in milb npb_farm gsa savant_extra ncaa big6 cuba kbo_players; do
  pgrep -f "run_${s}_1212.sh" >/dev/null || setsid nohup bash scripts/run_${s}_1212.sh >/dev/null 2>&1 &
done
# offline extractors, rerun after downloads:
#  python3 -I scripts/extract_milb_1212.py [--pitches]; extract_npb_farm_1212.py; extract_npb_season_1212.py; extract_npb_pa_1212.py
#  extract_gsa_1212.py; extract_kbo_1212.py; extract_big6_1212.py; extract_ncaa_1212.py; extract_cuba_1212.py; extract_savant_extra_1212.py
