"""12 Dec 2026: Olympic ice hockey 2022 and 2026 (men, women) match results + rosters from olympedia.org (robots ALLOWED, Crawl-delay 10 s respected;
source_type=original for the Olympic results as compiled by Olympedia, OlyMADMen). Event pages hold group tables, every match with date/time and result, play-off matches and the rosters."""
import sys, os, re
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/gap_common")
import gapx
F = gapx.Fetcher("ice_hockey_r2", "olympedia_1212", delay=10.5)
def log(*a): print(*a, flush=True)
try:
    ids = ["19020200", "19020240", "15000700"]
    st, b, _ = F.get("https://www.olympedia.org/results/15000700")
    t = b.decode("utf8", "replace")
    m = re.search(r'<select name="id" id="same_games_select".*?</select>', t, re.S)
    if m: ids += re.findall(r'<option value="(\d+)">Ice Hockey, Women', m.group(0))
    log("ids", ids)
    for i in dict.fromkeys(ids):
        st, b, _ = F.get(f"https://www.olympedia.org/results/{i}"); log(i, st, len(b))
    for ed in (62, "62/sports/IHO"):
        pass
except (gapx.HostStopped, gapx.Refused) as e:
    log("STOP", e); sys.exit(3)
log("ALL DONE")
