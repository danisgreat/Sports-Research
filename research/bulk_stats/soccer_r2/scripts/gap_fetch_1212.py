"""Generic gapx fetch helper (soccer gap fill 12 Dec 2026): python3 -I scripts/gap_fetch_1212.py <sub> <source_type> url [url...]
Saves raw gzip under raw/<sub>/, receipts in raw/<sub>/RECEIPTS.csv. Prints status and size. Audit per request (gapx)."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
sub, stype, urls = sys.argv[1], sys.argv[2], sys.argv[3:]
F = gapx.Fetcher("soccer_r2", sub, delay=2.2, source_type=stype)
for u in urls:
    try:
        st, body, cur = F.get(u)
        print(st, len(body), cur, flush=True)
    except (gapx.HostStopped, gapx.Refused) as e:
        print("REFUSED/STOPPED", repr(e), flush=True)
