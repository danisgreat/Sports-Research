"""10 Dec 2026: NBL 2026-27 to 9 Dec. Re-read www.nbl.com.au/sitemap.xml and fancrew season page 2026-27 (refetch; old copies keep their file, new copies get *_20261210 names),
then fetch every fancrew game page dated 2026-08-01..2026-12-09 not yet saved. Fantasy fields dropped by name (same sanitiser)."""
import re, sys, time, gzip
from datetime import date
sys.path.insert(0, "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2/scripts")
from fetchlib import Fetcher, HostStopped, Refused
from nbl_fancrew_sanitize import sanitize
D = "/tmp/claude-0/-home-user-Sports-Research/fc2783a6-6f1f-50b6-ade7-1ef1b67b9e8e/scratchpad/bulk_stats/basketball_r2"
F = Fetcher(D, delay=2.0)
slugs = set()
try:
    st, sm = F.get("https://www.nbl.com.au/sitemap.xml", "probe/nbl_sitemap_20261210.xml", refetch=True)
    sm = sm.decode("utf8", "replace") if sm else ""
    slugs |= set(re.findall(r"https://www\.nbl\.com\.au/matches/([a-z0-9-]+-men-\d\d-\d\d-\d{4})", sm)); print("sitemap", st, len(slugs), flush=True)
    st, body = F.get("https://www.fancrew.com.au/seasons/2026-27", "nbl_fancrew/seasons/2026-27_20261210.html", refetch=True, sanitize=sanitize)
    hs = re.findall(r'href="/games/([^"?]+-men-\d\d-\d\d-\d{4})"', body.decode("utf8", "replace")) if body else []
    slugs |= set(hs); print("season page", st, len(hs), flush=True)
    n = 0
    for sl in sorted(slugs):
        d = date(int(sl[-4:]), int(sl[-7:-5]), int(sl[-10:-8]))
        if not (date(2026, 8, 1) <= d <= date(2026, 12, 9)): continue
        n += 1
        st, b = F.get("https://www.fancrew.com.au/games/" + sl, f"nbl_fancrew/games/2026-27/{sl}.html", sanitize=sanitize)
        print(st, sl, flush=True)
except HostStopped as e: print("STOP", e); sys.exit(3)
except Refused as e: print("REFUSED", e); sys.exit(4)
print("DONE", n, flush=True)
