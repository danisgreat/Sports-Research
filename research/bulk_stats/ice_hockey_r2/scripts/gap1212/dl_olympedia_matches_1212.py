"""12 Dec 2026: per-match pages of the Olympic ice hockey events 2022 / 2026 (men, women) on olympedia.org (links '/results/<id>' labelled 'Match #n' on the four event
pages already fetched by dl_olympedia_1212.py). Each match page carries the line-ups with per-player goals, assists, PIM, +/-, saves, shots, time played, the goals list,
referees. robots Crawl-delay 10 s respected (10.5 s). Resumable via RECEIPTS."""
import sys, os, re, gzip
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("ice_hockey_r2", "olympedia_1212", delay=10.5)
def log(*a): print(*a, flush=True)
try:
    ev = ["19020200", "19020240", "15000700", "15000740"]
    ids = []
    for e in ev:
        st, b, _ = F.get(f"https://www.olympedia.org/results/{e}")
        t = b.decode("utf8", "replace")
        ids += re.findall(r'<a href="/results/(\d+)">Match [^<]+</a>', t)
    ids = list(dict.fromkeys(ids)); log("matches", len(ids))
    for n, i in enumerate(ids, 1):
        st, b, _ = F.get(f"https://www.olympedia.org/results/{i}")
        if n % 10 == 0: log(n, i, st)
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", e); sys.exit(3)
log("ALL DONE")
