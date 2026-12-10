"""Polite fetcher: per-host gap, raw gz + RECEIPTS.csv. Stops a host for good on 403/429.
A `scrub` callable may remove named odds/betting elements before the raw body is stored."""
import csv, gzip, hashlib, os, re, sys, time, urllib.request, urllib.error, urllib.parse
from datetime import datetime, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REC = os.path.join(ROOT, "RECEIPTS.csv")
STOPPED = os.path.join(ROOT, "STOPPED_HOSTS.txt")
UA = "Mozilla/5.0 (research data download)"
_last = {}
DELAY = {"theahl.com": 10.0, "en.wikipedia.org": 2.0}
class Stop(Exception): pass
SHARED_STOPPED = os.path.join(os.path.dirname(ROOT), "STOPPED_HOSTS.txt")  # bulk_stats/STOPPED_HOSTS.txt, shared by all agents (host-level stops: never retry)
def stopped():
    out = set()
    for p in (STOPPED, SHARED_STOPPED):
        if os.path.exists(p):
            for line in open(p):
                if line.strip(): out.add(line.split()[0])
    return out
def done_urls():
    if not os.path.exists(REC): return {}
    with open(REC) as f: return {r["url"]: r for r in csv.DictReader(f) if r["http_status"] == "200"}
def raw_name(url):
    n = re.sub(r"[^A-Za-z0-9._-]+", "_", url.split("://", 1)[1])[:180]
    return os.path.join("raw", n + ".gz")
def get(url, delay=None, accept="*/*", scrub=None):
    host = urllib.parse.urlsplit(url).hostname
    if host in stopped(): raise Stop(f"host stopped: {host}")
    if "foxsports.com" in host: raise Stop("foxsports reserved")
    d = delay if delay is not None else DELAY.get(host, 1.2)
    wait = _last.get(host, 0) + d - time.time()
    if wait > 0: time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=90) as r: status, body = r.status, r.read()
            break
        except urllib.error.HTTPError as e: status, body = e.code, e.read() or b""; break
        except Exception as e:
            if attempt == 3: raise
            time.sleep(5 * (attempt + 1))
    _last[host] = time.time()
    sha = hashlib.sha256(body).hexdigest(); n = len(body)
    if scrub: body = scrub(body)
    rp = raw_name(url)
    _tmp = os.path.join(ROOT, rp) + ".tmp"
    with gzip.open(_tmp, "wb") as f: f.write(body)
    os.replace(_tmp, os.path.join(ROOT, rp))
    new = not os.path.exists(REC)
    with open(REC, "a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["url", "retrieved_at", "http_status", "bytes", "sha256", "raw_path"])
        w.writerow([url, datetime.now(timezone.utc).isoformat(timespec="seconds"), status, n, sha, rp])
    if status in (403, 429):
        with open(STOPPED, "a") as f: f.write(host + "\n")
        raise Stop(f"{status} on {url}")
    return status, body
def cached(url):
    rp = os.path.join(ROOT, raw_name(url))
    if url in done_urls() and os.path.exists(rp):
        with gzip.open(rp) as f: return f.read()
    return None
if __name__ == "__main__":
    s, b = get(sys.argv[1]); print(s, len(b))
