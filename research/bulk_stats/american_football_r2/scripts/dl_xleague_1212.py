"""X League (Japan) official site www.xleague.jp: /score list -> /score/<ulid> game pages (scoring plays JSON embedded in the page). robots ALLOWED (gapx audit). original. 12 Dec 2026."""
import sys, re, time
B = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats"
sys.path.insert(0, B + "/gap_common")
import gapx
F = gapx.Fetcher("american_football_r2", "xleague_1212", delay=2.2)
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
try:
    st, b, _ = F.get("https://www.xleague.jp/score"); t = b.decode("utf-8", "replace")
    ids = list(dict.fromkeys(re.findall(r'href="/score/([0-9A-Z]{26})"', t)))
    log("list", st, len(ids), "games")
    # year selectors?
    log("selectors", sorted(set(re.findall(r'href="(/score\?[^"]+)"', t)))[:10])
    for i, g in enumerate(ids):
        st, bb, _ = F.get(f"https://www.xleague.jp/score/{g}")
        if i % 20 == 0: log(i, st)
    log("finished")
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", repr(e))
