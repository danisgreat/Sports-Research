#!/usr/bin/env python3
"""www.wafl.com.au (robots ALLOWED): 2026 League fixtures-and-results page (already saved) -> per-match pages
/match/league-<home>-v-<away>-<round>-2026 (server-rendered Nuxt payload with Champion Data player stats).
Slug pattern verified on /match/league-peel-thunder-v-claremont-grand-final-2026 (linked from the site home page) and round-1.
Only 2026 (the site's year selector is client-side; no stable per-year URL known). One connection, 2.5 s."""
import sys, os, re, gzip
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "gap_common"))
from gapfetch import Gap
ROOT = os.path.join(HERE, "..", "official_1210")
g = Gap(ROOT, delay=2.5); g.stopfile = os.path.join(ROOT, "..", "STOPPED_HOSTS.txt")
def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
def get(u):
    if u in g.f.done: return 200, gzip.open(os.path.join(ROOT, g.f.done[u])).read()
    if g.f.status.get(u) in ("404", "400"): return 404, b""
    st, b = g.get(u)
    if st is None and (b in (b"STOPPED", b"STOPPED_HOST", b"CHALLENGE") or b.startswith(b"AUDIT_")):
        print("STOP", u, b, flush=True); sys.exit(2)
    return st, b
st, b = get("https://www.wafl.com.au/fixtures-and-results")
t = b.decode("utf8", "ignore")
rows = re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)
cur, hdr, games = None, 0, []
clean = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()
for r in rows:
    ths = [clean(x) for x in re.findall(r"<th[^>]*>(.*?)</th>", r, re.S)]
    tds = [clean(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)]
    if ths and ths[0] == "Home":
        hdr += 1
        if hdr > 1: break
        continue
    if ths and (ths[0].startswith("Round") or "Final" in ths[0]): cur = ths[0]
    if len(tds) >= 7 and cur: games.append((cur, tds[0], tds[2]))
print("league games parsed", len(games), flush=True)
n = ok = 0
for rnd, h, a in games:
    u = f"https://www.wafl.com.au/match/league-{slug(h)}-v-{slug(a)}-{slug(rnd)}-2026"
    st, _ = get(u); n += 1; ok += st == 200
    if st != 200: print("not 200", st, u, flush=True)
print("DONE", n, "fetched", ok, "ok", flush=True)
