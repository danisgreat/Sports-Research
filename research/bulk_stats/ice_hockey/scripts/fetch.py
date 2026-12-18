"""Polite fetcher: one request per call, >=1 s gap, raw gz + RECEIPTS.csv. Stops on 403/429."""
import csv, gzip, hashlib, os, re, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REC = os.path.join(ROOT, "RECEIPTS.csv")
UA = "Mozilla/5.0 (research data download)"
_last = [0.0]
class Stop(Exception): pass
def done_urls():
    if not os.path.exists(REC): return {}
    with open(REC) as f: return {r["url"]: r for r in csv.DictReader(f) if r["http_status"] == "200"}
def raw_name(url):
    n = re.sub(r"[^A-Za-z0-9._-]+", "_", url.split("://", 1)[1])[:180]
    return os.path.join("raw", n + ".gz")
def get(url, delay=1.2):
    wait = _last[0] + delay - time.time()
    if wait > 0: time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=45) as r: status, body = r.status, r.read()
    except urllib.error.HTTPError as e: status, body = e.code, e.read() or b""
    _last[0] = time.time()
    rp = raw_name(url)
    with gzip.open(os.path.join(ROOT, rp), "wb") as f: f.write(body)
    new = not os.path.exists(REC)
    with open(REC, "a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["url", "retrieved_at", "http_status", "bytes", "sha256", "raw_path"])
        w.writerow([url, datetime.now(timezone.utc).isoformat(timespec="seconds"), status, len(body), hashlib.sha256(body).hexdigest(), rp])
    if status in (403, 429): raise Stop(f"{status} on {url}")
    return status, body
if __name__ == "__main__":
    s, b = get(sys.argv[1]); print(s, len(b)); print(b[:1500].decode("utf-8", "replace"))
