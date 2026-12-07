"""Shared helpers: resumable polite get (skips URLs already in RECEIPTS with status 200), sources log."""
import csv, gzip, os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch
ROOT = fetch.ROOT
_done = None
def done():
    global _done
    if _done is None:
        _done = set(fetch.done_urls().keys())
    return _done
def have(url):
    return url in done() and os.path.exists(os.path.join(ROOT, fetch.raw_name(url)))
def read_raw(url):
    with gzip.open(os.path.join(ROOT, fetch.raw_name(url))) as f: return f.read()
def fetch_url(url, delay=None, scrub=None, accept="*/*"):
    """returns (status, body) ; reads from raw if present. Raises fetch.Stop on host stop."""
    if have(url): return 200, read_raw(url)
    s, b = fetch.get(url, delay=delay, accept=accept, scrub=scrub)
    if s == 200: done().add(url)
    return s, b
def log(name, msg):
    with open(os.path.join(ROOT, name), "a") as f: f.write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + " " + msg + "\n")
def commit(tmp, final):
    """atomic publish: tmp file fully written and closed -> final name"""
    os.replace(tmp, final)
def gz_commit(src, final_gz):
    """gzip src to final_gz via a temporary name, verify the stream reads to the end, then rename; remove src"""
    tmp = final_gz + ".tmp"
    with open(src, "rb") as a, gzip.open(tmp, "wb", compresslevel=6) as b:
        while True:
            c = a.read(1 << 20)
            if not c: break
            b.write(c)
    with gzip.open(tmp) as f:
        while f.read(1 << 20): pass
    os.replace(tmp, final_gz); os.remove(src)
    import glob
    for stale in glob.glob(final_gz[:-len(".csv.gz")] + "_part*.csv.gz"): os.remove(stale)
