"""Cricsheet gap check 12 Dec 2026: current all_json.zip (+ men/women splits are subsets, not fetched) and register files.
Uses gapx.Fetcher (audit per request). Resumable via RECEIPTS."""
import sys
sys.path.insert(0,"/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
f = gapx.Fetcher("cricket","cricsheet_1212",delay=2.5)
urls = ["https://cricsheet.org/downloads/all_json.zip",
        "https://cricsheet.org/downloads/recently_added_30_json.zip",
        "https://cricsheet.org/register/people.csv",
        "https://cricsheet.org/register/names.csv",
        "https://cricsheet.org/register/venues.csv" if False else "https://cricsheet.org/register/"]
for u in urls:
    try:
        st,body,cur = f.get(u); print(st,len(body),u,flush=True)
    except Exception as e:
        print("ERR",u,repr(e),flush=True)
