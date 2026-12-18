"""Championship 2026: results.html (umbrella) lists matches that the results-league.html listing used in the first crawl omitted.
Fetch their match pages (raw) and append them to the light index data/_match_index.csv. Resumable (RECEIPTS.csv)."""
import sys, os, re, csv, gzip
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from politefetch import Fetcher, HostStopped
from crawl_rlp import parse_listing
BASE = "https://www.rugbyleagueproject.org"
f = Fetcher(ROOT, delay=2.0)
idx = os.path.join(ROOT, "data", "_match_index.csv")
have = {r["match_id"] for r in csv.DictReader(open(idx))}
try:
    st, body, final = f.get(BASE + "/seasons/championship-2026/results.html")
    ids = [m for m, _ in parse_listing(body.decode("utf-8", "replace"))]
    new = [i for i in ids if i not in have]
    print("umbrella", len(ids), "new", len(new), flush=True)
    for n, mid in enumerate(new, 1):
        st, b, _ = f.get(f"{BASE}/matches/{mid}")
        print(mid, st, flush=True)
        if st == 200:
            with open(idx, "a", newline="") as fh:
                csv.writer(fh).writerow(["Championship", 2026, 3335, mid, "", BASE + "/seasons/championship-2026/results.html"])
    print("DONE", flush=True)
except HostStopped as e:
    print("HOST STOPPED", e, flush=True)
