#!/usr/bin/env python3
"""Second-pass capture (agent soccer_leagues_r2). Re-runnable; caches every response in the private raw/ folder.
Hosts used: site.api.espn.com, www.rsssf.org, en.wikipedia.org. Plain User-Agent, <= 2 requests/second per host.
Usage: python3 capture.py meta | espn | rsssf | wiki | all
URL lists for rsssf/wiki are read from capture_urls.csv (source_id,key,url)."""
import csv, gzip, hashlib, os, sys, time, urllib.request, urllib.error, datetime

UA = "sports-research-gapfill/1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_leagues_r2")
RAW = os.path.join(PRIV, "raw")
RECEIPTS = os.path.join(RAW, "receipts.csv")
MIN_GAP = 0.55
_last = {}

ESPN_CODES = ["swe.1", "den.1", "arg.1", "bel.1", "bra.1", "chn.1", "eng.2", "ned.1", "gua.1", "ind.1", "jpn.1",
              "esp.1", "mex.1", "mex.w.1", "fra.1", "usa.1", "usa.nwsl", "ksa.1", "ita.1", "ven.1", "ger.2"]
YEARS = range(2011, 2027)


def fetch(url, dest, host):
    """Return (status, path). Cached files are never fetched again."""
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return "cached", dest
    if os.path.exists(dest + ".err"):
        return "cached_err", dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    wait = MIN_GAP - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
        body = b""
    except Exception as e:  # network error: record, do not retry in a loop
        code = "ERR:" + type(e).__name__
        body = b""
    _last[host] = time.time()
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    new = not os.path.exists(RECEIPTS)
    with open(RECEIPTS, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["url", "file", "http_status", "bytes", "sha256", "retrieved_utc"])
        w.writerow([url, os.path.relpath(dest, RAW), code, len(body), hashlib.sha256(body).hexdigest() if body else "", now])
    if code == 200 and body:
        with open(dest, "wb") as f:
            f.write(body)
        return "200", dest
    open(dest + ".err", "w").write(str(code))
    if code in (403, 429):
        print("REFUSED", code, url, "-> stopping use of", host, file=sys.stderr)
        raise SystemExit(2)
    return str(code), dest


def espn():
    for code in ESPN_CODES:
        for y in YEARS:
            url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={y}&limit=1000"
            st, _ = fetch(url, os.path.join(RAW, "espn", code, f"{y}.json"), "espn")
            print(code, y, st)


def from_list(which):
    with open(os.path.join(HERE, "capture_urls.csv"), newline="") as f:
        for row in csv.DictReader(f):
            if row["source_id"] != which:
                continue
            ext = ".json" if "api.php" in row["url"] or "/api/" in row["url"] else ".html"
            st, _ = fetch(row["url"], os.path.join(RAW, which, row["key"] + ext), which)
            print(which, row["key"], st)


def meta():
    """robots.txt answers (kept whatever the status) and the ESPN league-code list"""
    for h in ("www.rsssf.org", "site.api.espn.com", "en.wikipedia.org", "fixturedownload.com"):
        dest = os.path.join(RAW, "robots", h + ".txt")
        if os.path.exists(dest):
            continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        req = urllib.request.Request("https://%s/robots.txt" % h, headers={"User-Agent": UA})
        try:
            body = urllib.request.urlopen(req, timeout=60).read()
        except urllib.error.HTTPError as e:
            body = e.read()
        open(dest, "wb").write(body)
        time.sleep(1)
    fetch("https://site.api.espn.com/apis/site/v2/leagues/dropdown?sport=soccer&limit=1000",
          os.path.join(RAW, "espn_meta", "dropdown.json"), "espn")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("meta", "all"):
        meta()
    if what in ("espn", "all"):
        espn()
    if what in ("rsssf", "all"):
        from_list("rsssf")
    if what in ("wiki", "all"):
        from_list("wiki")
