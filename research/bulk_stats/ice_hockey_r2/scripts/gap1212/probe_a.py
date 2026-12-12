"""Probe 12 Dec 2026: a few pages of stats.swehockey.se and nationalleague.ch via gapx (audited, receipts)."""
import sys, os
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("ice_hockey_r2", "gap1212_probe", delay=float(os.environ.get("DELAY","2.5")))
for u in sys.argv[1:]:
    try:
        st, body, cur = F.get(u)
        print(st, len(body), u, flush=True)
    except (gapx.HostStopped, gapx.Refused) as e:
        print("REFUSED", e, u, flush=True)
