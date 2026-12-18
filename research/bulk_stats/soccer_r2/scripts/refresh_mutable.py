"""Refresh the MUTABLE soccer sources (current-season files) to the 2026-12-09 cutoff. Resumable per URL via RECEIPTS_refresh.csv.
New raw copies are written under a dated name (old raw kept); fetchlib RECEIPTS get a new latest row so parsers read the newest copy.
Sources: raw.githubusercontent.com (openfootball current-season files, martj42/international_results, xgabora workaround mirror, retry of earlier 404 names),
en.wikipedia.org current-season /wiki/ pages. 2 s spacing; stops on 403/429. Usage: refresh_mutable.py"""
import csv, os, re, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, Refused, HostStopped
import tgt_mirror_lib as ML
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BULK = os.path.dirname(D)
STAMP = "20261210"
F = Fetcher(D, delay=2.0)
LOG = os.path.join(D, "data", "refresh_log_20261210.csv")
done_log = set()
if os.path.exists(LOG):
    done_log = {r["url"] for r in csv.DictReader(open(LOG, encoding="utf-8"))}
def logrow(url, status, old_sha, new_sha, raw):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new: w.writerow(["url", "http_status", "changed", "old_sha256", "new_sha256", "raw_path"])
        w.writerow([url, status, "yes" if old_sha != new_sha else "no", old_sha, new_sha, raw])
def refresh(url, san=None):
    if url in done_log: return
    if "en.wikipedia.org" in url:  # host stopped (coordinator 2026-12-10): never request
        return
    old = F.done.get(url, {}).get("sha256", "")
    name = "refresh/" + re.sub(r"[^A-Za-z0-9._-]+", "_", url.split("//", 1)[1])[:180] + "_" + STAMP
    try:
        st, body = F.get(url, name, refetch=True, sanitize=san)
    except HostStopped as e:
        print("STOPPED", e, flush=True); sys.exit(2)
    except Refused as e:
        print("REFUSED", e, flush=True); return
    except Exception as e:
        print("ERR", type(e).__name__, url, flush=True); return
    r = F.done[url]
    logrow(url, st, old, r["sha256"], r["raw_path"]); done_log.add(url)
    print(st, "changed" if old != r["sha256"] else "same", url[:110], flush=True)
urls = []
for d in (D, os.path.join(BULK, "soccer")):
    p = os.path.join(d, "RECEIPTS.csv")
    for r in csv.DictReader(open(p, encoding="utf-8")):
        u = r["url"]
        if "raw.githubusercontent.com" in u and ("/openfootball/" in u) and re.search(r"2026-27|/2026/|2026_|2026--|/2026-27", u) and u not in urls:
            urls.append(u)
        if "raw.githubusercontent.com/martj42/" in u and u not in urls: urls.append(u)
        if "en.wikipedia.org" in u:
            t = urllib.parse.unquote(u)
            if re.search(r"2026–27|2026_Campeonato|2026_Major|2026_MLS|2026_Copa_Lib", t) and u not in urls: urls.append(u)
# Wikipedia 2025-26 pages (final tables) are unchanged; skipped. New candidate names for files absent earlier:
OF = "https://raw.githubusercontent.com/openfootball"
for u in [f"{OF}/champions-league/master/2026-27/cl.txt", f"{OF}/champions-league/master/2026-27/el.txt", f"{OF}/champions-league/master/2025-26/el.txt"]:
    if u not in urls: urls.append(u)
print("urls", len(urls), flush=True)
for u in urls: refresh(u)
# xgabora workaround mirror (football-data.co.uk original; whitelisted raw columns; odds dropped by name)
XG = "https://raw.githubusercontent.com/xgabora/Club-Football-Match-Data/main/data/Matches.csv"
refresh(XG, san=ML.whitelist(ML.XG_KEEP))
print("DONE", flush=True)
