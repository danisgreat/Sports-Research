"""NBL 2026-27 games to 5 Dec 2026: slugs from the www.nbl.com.au sitemap (already fetched), pages from www.fancrew.com.au."""
import gzip, re, sys, time
from datetime import date
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2/scripts")
from fetchlib import Fetcher, HostStopped, Refused
from nbl_fancrew_sanitize import sanitize
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2"
F = Fetcher(D, delay=2.0)
sm = gzip.open(D + "/raw/probe/nbl_sitemap.xml.gz").read().decode()
slugs = sorted(set(re.findall(r"https://www\.nbl\.com\.au/matches/([a-z0-9-]+-men-\d\d-\d\d-\d{4})", sm)))
n = 0
for sl in slugs:
    d = date(int(sl[-4:]), int(sl[-7:-5]), int(sl[-10:-8]))
    if not (date(2026, 8, 1) <= d <= date(2026, 12, 5)): continue
    n += 1
    try:
        st, body = F.get("https://www.fancrew.com.au/games/" + sl, f"nbl_fancrew/games/2026-27/{sl}.html", sanitize=sanitize)
        print(st, sl, flush=True)
    except HostStopped as e:
        print("STOP", e); break
    except Exception as e:
        print("ERR", type(e).__name__, e, sl, flush=True)
print("DONE", n, flush=True)
