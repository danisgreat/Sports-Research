#!/usr/bin/env python3
"""Second-pass capture (agent soccer_cups_intl_r2). Re-runnable; every response is cached in the private raw/ folder.
Hosts: site.api.espn.com, en.wikipedia.org (/wiki/ pages only), www.rsssf.org. Plain User-Agent, <= 2 requests/second per host.
Usage: python3 capture.py robots | espn | wiki | rsssf | all
wiki / rsssf URL lists are read from capture_urls.csv (source_id,key,url). A cached .err file marks a non-200 answer."""
import csv, gzip, hashlib, os, sys, time, urllib.request, urllib.error, datetime

UA = "sports-research-gapfill/1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/soccer_cups_intl_r2")
RAW = os.path.join(PRIV, "raw")
RECEIPTS = os.path.join(PRIV, "receipts.csv")
MIN_GAP = 0.6
_last = {}

ESPN_CODES = ["ita.coppa_italia", "eng.league_cup", "conmebol.libertadores", "uefa.europa", "uefa.europa_qual",
              "uefa.europa.conf_qual", "uefa.wchampions_qual", "uefa.w.europa", "uefa.nations", "uefa.champions",
              "afc.champions", "afc.cup", "afc.champions_qual", "afc.cup_qual", "aff.championship", "bol.copa",
              "fifa.intercontinental_cup", "fifa.cwc", "concacaf.leagues.cup", "club.friendly"]
YEARS = range(2011, 2027)


def fetch(url, dest, host):
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return "cached"
    if os.path.exists(dest + ".err"):
        return "cached_err"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    wait = MIN_GAP - (time.time() - _last.get(host, 0))
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    code, body = 0, b""
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            code, body = r.status, r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:  # network error: no cache entry, can be retried
        _last[host] = time.time()
        return "error:" + type(e).__name__
    _last[host] = time.time()
    now = datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    if code != 200 or not body:
        open(dest + ".err", "w").write(f"{code} {now} {url}\n")
        if code in (403, 429):
            print("REFUSED", code, url, "- stopping this host"); raise SystemExit(2)
        return str(code)
    open(dest, "wb").write(body)
    new = not os.path.exists(RECEIPTS)
    with open(RECEIPTS, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["file", "url", "bytes", "sha256", "retrieved_utc"])
        w.writerow([os.path.relpath(dest, RAW), url, len(body), hashlib.sha256(body).hexdigest(), now])
    return "200"


def espn():
    for code in ESPN_CODES:
        for y in YEARS:
            url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={y}&limit=1000"
            print(code, y, fetch(url, os.path.join(RAW, "espn", code, f"{y}.json"), "espn"), flush=True)
    for y in YEARS:  # club friendlies also month by month, to prove the yearly call is not truncated
        for m in range(1, 13):
            url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/club.friendly/scoreboard?dates={y}{m:02d}&limit=1000"
            print("club.friendly", y, m, fetch(url, os.path.join(RAW, "espn", "club.friendly_monthly", f"{y}{m:02d}.json"), "espn"), flush=True)


def from_list(which):
    with open(os.path.join(HERE, "capture_urls.csv"), newline="") as f:
        for row in csv.DictReader(f):
            if row["source_id"] == which:
                print(which, row["key"], fetch(row["url"], os.path.join(RAW, which, row["key"] + ".html"), which), flush=True)


def robots():
    """robots.txt of each host, kept in raw/robots/ (any status: the answer itself is the record)."""
    for host in ("site.api.espn.com", "en.wikipedia.org", "www.rsssf.org"):
        dest = os.path.join(RAW, "robots", host + ".txt")
        if os.path.exists(dest):
            print("robots", host, "cached"); continue
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        req = urllib.request.Request(f"https://{host}/robots.txt", headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                code, body = r.status, r.read()
        except urllib.error.HTTPError as e:
            code, body = e.code, e.read()
        open(dest, "wb").write(body)
        print("robots", host, code)
        time.sleep(1)


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("robots", "all"):
        robots()
    if what in ("espn", "all"):
        espn()
    if what in ("wiki", "all"):
        from_list("wiki")
    if what in ("rsssf", "all"):
        from_list("rsssf")
