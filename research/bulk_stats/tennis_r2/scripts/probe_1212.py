"""Probe helper (12 Dec 2026): fetch URLs given as args through gapx.Fetcher (audit per request, polite, stop on 403/429), save raw under raw/probe_1212, print status/size/head."""
import sys
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("tennis_r2", "probe_1212", delay=2.2)
n = int(sys.argv[1]) if sys.argv[1].isdigit() else 600
for u in sys.argv[2:] if sys.argv[1].isdigit() else sys.argv[1:]:
    try:
        st, b, cur = F.get(u)
        print(st, len(b), cur)
        print(b[:n].decode("utf-8", "replace").replace("\n", " "))
    except (gapx.HostStopped, gapx.Refused) as e:
        print("REFUSED/STOPPED", repr(e), u)
    print("-----")
