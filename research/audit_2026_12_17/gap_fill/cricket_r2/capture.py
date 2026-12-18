#!/usr/bin/env python3
"""Gap-fill capture, cricket second pass (cricket_r2), 17 Dec 2026.

Original source only: cricsheet.org. robots.txt (fetched first, kept in raw/) allows everything except /data/;
only /robots.txt, /downloads/, /licensing/ and /missing/ are requested. One archive (all_json.zip) holds every match
Cricsheet has released, so the whole capture is five sequential requests, >=1 s apart, plain User-Agent.
Secondary source: en.wikipedia.org tournament pages (plain /wiki/ article URLs only; its robots.txt disallows /w/ and
/api/ for generic agents, so neither is used). A page that answers 404 is recorded in raw/<wiki id>/NOT_FOUND.txt.
Re-runnable: a file already in raw/ is not fetched again. Writes sources.csv next to this script.

Run:  python3 -I capture.py
"""
import csv, hashlib, os, sys, time, urllib.request, urllib.robotparser
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/cricket_r2")
SID = "cricsheet_org_all_json_2026_12_16"
RAW = os.path.join(PRIV, "raw", SID)
UA = "sports-research-gapfill/1.0"
BASE = "https://cricsheet.org"
FILES = [  # (url path, local name, note)
    ("/robots.txt", "robots.txt", "robots.txt as served; Disallow: /data/ only"),
    ("/downloads/", "downloads_index.html", "download index page (lists competition codes, counts, withheld-match notice)"),
    ("/licensing/", "licensing.html", "Cricsheet licensing page"),
    ("/missing/", "missing.html", "Cricsheet list of matches it knows it lacks"),
    ("/downloads/all_json.zip", "all_json.zip", "every match Cricsheet has released, JSON, one file per match + README.txt"),
]
LICENCE = "Cricsheet: Open Data Commons Attribution License (ODC-BY 1.0) per cricsheet.org/licence/, attribution to Cricsheet"


WSID = "wikipedia_en_cricket_pages_2026_12_17"
WRAW = os.path.join(PRIV, "raw", WSID)
WBASE = "https://en.wikipedia.org"
WLIC = "Wikipedia text CC BY-SA 4.0"
WIKI = [
    "2012 Women's Twenty20 Asia Cup", "2016 Women's Twenty20 Asia Cup", "2018 Women's Twenty20 Asia Cup",
    "Dubai Triangular Series 2014\u201315", "2011\u201312 Commonwealth Bank Series", "West Indies Triangular Series in 2013",
    "2014 Zimbabwe Tri-Series", "Carlton Mid Triangular Series in Australia in 2014\u201315", "2016 West Indies Tri-Series",
    "2016\u201317 Zimbabwe Tri-Series", "2016\u201317 United Arab Emirates Tri-Nation Series", "2017 Ireland Tri-Nation Series",
    "2017\u201318 Bangladesh Tri-Nation Series", "2017\u201318 United Arab Emirates Tri-Nation Series",
    "2019 Ireland Tri-Nation Series", "2024\u201325 Pakistan Tri-Nation Series", "2024 Namibia T20I Tri-Nation Series",
    "International cricket in 2011\u201312", "Women's Asia Cup",
    "International cricket in 2014\u201315", "International cricket in 2013",
]


def wname(title):
    return title.replace(" ", "_").replace("\u2013", "-").replace("'", "") + ".html"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fetch(path, dest):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": UA})
    tmp = dest + ".part"
    with urllib.request.urlopen(req, timeout=600) as r, open(tmp, "wb") as o:
        lm = r.headers.get("Last-Modified", "")
        for b in iter(lambda: r.read(1 << 20), b""):
            o.write(b)
    os.replace(tmp, dest)
    with open(dest + ".last_modified", "w") as f:
        f.write(lm)
    time.sleep(1.0)


def capture_wiki():
    import urllib.parse, urllib.error
    os.makedirs(WRAW, exist_ok=True)
    rob = os.path.join(WRAW, "robots.txt")
    if not os.path.isfile(rob):
        req = urllib.request.Request(WBASE + "/robots.txt", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=120) as r, open(rob, "wb") as o:
            o.write(r.read())
        time.sleep(1.0)
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(open(rob, encoding="utf-8", errors="replace").read().splitlines())
    nf = os.path.join(WRAW, "NOT_FOUND.txt")
    missing = set(open(nf, encoding="utf-8").read().split("\n")) if os.path.isfile(nf) else set()
    out = []
    for title in WIKI:
        url = WBASE + "/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
        if not rp.can_fetch(UA, url):
            print("ROBOTS_DISALLOW", url)
            continue
        dest = os.path.join(WRAW, wname(title))
        if title in missing:
            continue
        if not os.path.isfile(dest):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=120) as r:
                    body = r.read()
                with open(dest, "wb") as o:
                    o.write(body)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    missing.add(title)
                    with open(nf, "w", encoding="utf-8") as o:
                        o.write("\n".join(sorted(missing)))
                    time.sleep(1.0)
                    continue
                raise  # 403/429/anything else: stop, do not work around
            time.sleep(1.0)
        ts = datetime.fromtimestamp(os.path.getmtime(dest), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        out.append([WSID, "Wikipedia (English)", url, "page as served at retrieval time", wname(title),
                    os.path.getsize(dest), sha256(dest), ts, WLIC, "secondary", "article: " + title])
    return out


def main():
    os.makedirs(RAW, exist_ok=True)
    rob = os.path.join(RAW, "robots.txt")
    if not os.path.isfile(rob):
        fetch("/robots.txt", rob)
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(open(rob, encoding="utf-8", errors="replace").read().splitlines())
    rows = []
    for path, name, note in FILES:
        if not rp.can_fetch(UA, BASE + path):
            print("ROBOTS_DISALLOW", path)
            continue
        dest = os.path.join(RAW, name)
        if not os.path.isfile(dest) or os.path.getsize(dest) == 0:
            fetch(path, dest)
        lm = open(dest + ".last_modified").read().strip() if os.path.isfile(dest + ".last_modified") else ""
        ts = datetime.fromtimestamp(os.path.getmtime(dest), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows.append([SID, "Cricsheet (original site)", BASE + path, "Last-Modified: " + lm, name,
                     os.path.getsize(dest), sha256(dest), ts, LICENCE, "original", note])
    rows += capture_wiki()
    with open(os.path.join(HERE, "sources.csv"), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("source_id,provider,repo_or_url,commit_or_tag,file,bytes,sha256,retrieved_utc,licence,"
                   "source_type,notes".split(","))
        w.writerows(rows)
    print("captured", len(rows), "files")


if __name__ == "__main__":
    sys.exit(main())
