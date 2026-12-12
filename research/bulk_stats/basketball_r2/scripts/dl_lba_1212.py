"""Lega Basket Serie A (www.legabasket.it, robots ALLOWED): /game/<id>/x is a server-rendered Next.js page; its __NEXT_DATA__ JSON carries the match header
(quarter scores, coaches, venue, referees) and the full box score (props.pageProps.game.scores.ht / vt rows, team row, totals).
Only the __NEXT_DATA__ JSON is saved (transform); the receipt keeps the sha256/bytes of the whole page. Scans ids 22400..25900 (2020-21 .. Dec 2026), newest first.
Resumable via RECEIPTS. 2.2 s between requests."""
import sys, os, re
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
def transform(body):
    m = re.search(rb'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
    return m.group(1) if m else b"MISS"
F = gapx.Fetcher("basketball_r2", "lba_1212", delay=2.2, transform=transform)
def log(*a): print(*a, flush=True)
lo, hi = int(sys.argv[1]) if len(sys.argv) > 1 else 22400, int(sys.argv[2]) if len(sys.argv) > 2 else 25900
n = 0
try:
    for i in range(hi, lo - 1, -1):
        st, body, _ = F.get(f"https://www.legabasket.it/game/{i}/x"); n += 1
        if i % 100 == 0: log("at", i, st)
except gapx.HostStopped as e: log("HOST STOPPED", e)
except gapx.Refused as e: log("REFUSED", e)
log("finished")
