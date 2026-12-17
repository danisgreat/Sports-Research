#!/usr/bin/env python3
"""Ice hockey gap-fill capture, 17 December 2026.

Re-runnable. Downloads only from hosts allowed by GAPFILL_SPEC.md, one request at a time per host,
at most ~2 requests/second, plain User-Agent, and caches every response under raw/<source_id>/ so
nothing is fetched twice. Every fetch is written to raw/receipts.csv (url, file, bytes, sha256, time).

Usage: python3 -I capture.py [nhl] [liiga] [hokejcz] [hokejcz_u20] [wiki] [github]   (no argument = all)
"""
import csv, hashlib, json, os, re, sys, time, urllib.request, urllib.error, urllib.parse, datetime

UA = "sports-research-gapfill/1.0"
BASE = os.path.expanduser("~/sports_private_data/audit_20261217/gap_fill/ice_hockey")
RAW = os.path.join(BASE, "raw")
RECEIPTS = os.path.join(RAW, "receipts.csv")
ALLOWED = {"api-web.nhle.com", "liiga.fi", "www.hokej.cz", "en.wikipedia.org",
           "raw.githubusercontent.com", "api.github.com", "github.com", "codeload.github.com"}
_last = {}


def _receipt(source_id, url, path, status, n, sha):
    new = not os.path.exists(RECEIPTS)
    with open(RECEIPTS, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["source_id", "url", "file", "http_status", "bytes", "sha256", "retrieved_utc"])
        w.writerow([source_id, url, os.path.relpath(path, RAW), status, n, sha,
                    datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")])


def fetch(source_id, url, name, min_gap=0.6):
    """Return the cached path for url, downloading it once. Returns None on HTTP error (recorded)."""
    host = urllib.parse.urlsplit(url).netloc
    if host not in ALLOWED:
        raise SystemExit("host not allowed: " + host)
    path = os.path.join(RAW, source_id, name)
    if os.path.exists(path):
        return path
    if os.path.exists(path + ".err"):
        return None
    os.makedirs(os.path.dirname(path), exist_ok=True)
    wait = _last.get(host, 0) + min_gap - time.time()
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            data = r.read()
            status = r.status
    except urllib.error.HTTPError as e:
        _last[host] = time.time()
        _receipt(source_id, url, path, e.code, 0, "")
        if e.code in (403, 429):
            raise SystemExit("refused (%d) by %s - stopping use of this host: %s" % (e.code, host, url))
        open(path + ".err", "w").write(str(e.code))
        return None
    _last[host] = time.time()
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)
    _receipt(source_id, url, path, status, len(data), hashlib.sha256(data).hexdigest())
    return path


# ---------------------------------------------------------------- NHL preseason (api-web.nhle.com)
def cap_nhl():
    """Weekly schedule pages covering every preseason window 2012-2026 plus the July 2020 exhibitions.
    The December 2011 and 2012 parts of the window hold no preseason (2012-13 lockout)."""
    sid = "nhl_api_web"
    starts = []
    for y in range(2012, 2027):
        d = datetime.date(y, 8, 25)
        while d <= datetime.date(y, 10, 20):
            starts.append(d)
            d += datetime.timedelta(days=7)
    for d in (datetime.date(2020, 7, 20), datetime.date(2020, 7, 27), datetime.date(2020, 8, 3),
              datetime.date(2020, 12, 21), datetime.date(2020, 12, 28), datetime.date(2021, 1, 4),
              datetime.date(2021, 1, 11), datetime.date(2013, 1, 7), datetime.date(2013, 1, 14)):
        starts.append(d)
    for d in starts:
        fetch(sid, "https://api-web.nhle.com/v1/schedule/%s" % d.isoformat(), "schedule_%s.json" % d.isoformat())


# ---------------------------------------------------------------- Liiga (liiga.fi api/v2/games)
def cap_liiga():
    sid = "liiga_api_v2"
    for season in range(2012, 2021):          # season label = spring year (2012 = 2011-12)
        for t in ("runkosarja", "playoffs", "playout", "qualifications"):
            fetch(sid, "https://liiga.fi/api/v2/games?tournament=%s&season=%d" % (t, season),
                  "games_%s_%d.json" % (t, season))


# ---------------------------------------------------------------- hokej.cz
def _hokejcz(sid, basepath, seasons):
    for s in seasons:
        q = "?matchList-filter-season=%d&matchList-filter-competition=0&matchList-filter-round=0" % s
        p = fetch(sid, "https://www.hokej.cz" + basepath + q, "season_%d_all.html" % s, min_gap=1.0)
        if not p:
            continue
        h = open(p, encoding="utf-8").read()
        m = re.search(r'<select name="competition".*?</select>', h, re.S)
        comps = re.findall(r'<option value="(\d+)"[^>]*>([^<]*)', m.group(0)) if m else []
        with open(os.path.join(RAW, sid, "season_%d_competitions.json" % s), "w", encoding="utf-8") as f:
            json.dump([[c, n.strip()] for c, n in comps if c != "0"], f, ensure_ascii=False)
        for c, n in comps:
            if c == "0":
                continue
            q = "?matchList-filter-season=%d&matchList-filter-competition=%s&matchList-filter-round=0" % (s, c)
            fetch(sid, "https://www.hokej.cz" + basepath + q, "season_%d_comp_%s.html" % (s, c), min_gap=1.0)


def cap_hokejcz():
    _hokejcz("hokejcz_elh", "/tipsport-extraliga/zapasy", range(2011, 2020))


def cap_hokejcz_u20():
    _hokejcz("hokejcz_elj", "/mladez/zapasy/kb-extraliga-junioru/4", range(2011, 2027))


# ---------------------------------------------------------------- Wikipedia (secondary source)
WIKI_PAGES = (
    ["%d AIHL season" % y for y in range(2012, 2027)]
    + ["%d Calder Cup playoffs" % y for y in range(2012, 2022)]
    + ["2019\u201320 AHL season", "2020\u201321 AHL season"]
    + ["2011\u201312 Elitserien season", "2012\u201313 Elitserien season"]
    + ["%d\u2013%02d SHL season" % (y, (y + 1) % 100) for y in range(2013, 2020)]
    + ["%d\u2013%02d HockeyAllsvenskan season" % (y, (y + 1) % 100) for y in range(2011, 2020)]
    + ["2011\u201312 AL-Bank Ligaen season", "2012\u201313 AL-Bank Ligaen season"]
    + ["%d\u2013%02d Metal Ligaen season" % (y, (y + 1) % 100) for y in range(2013, 2020)]
    # cross-check pages for the two largest original-source fills (playoff game boxes)
    + ["%d\u2013%02d Czech Extraliga season" % (y, (y + 1) % 100) for y in range(2011, 2019)]
    + ["2011\u201312 SM-liiga season", "2012\u201313 SM-liiga season"]
    + ["%d\u2013%02d Liiga season" % (y, (y + 1) % 100) for y in range(2013, 2019)]
    # title probes for scopes with no other lead (a 404 is recorded and means "no such page")
    + ["2018\u201319 Kazakhstan Hockey Championship", "2018\u201319 Kazakhstan Hockey Championship season",
       "2018\u201319 Latvian Hockey League season", "2018\u201319 Latvian Hockey Higher League season",
       "2018\u201319 Optibet Hockey League season", "2018\u201319 U20 SM-liiga season",
       "2018\u201319 Nuorten SM-liiga season", "U20 SM-sarja", "Kazakhstan Hockey Championship",
       "Latvian Hockey Higher League", "Goodall Cup"]
)


def wiki_name(title):
    return re.sub(r"[^A-Za-z0-9_-]", "_", title.replace("\u2013", "-").replace(" ", "_")) + ".html"


def cap_wiki():
    for t in WIKI_PAGES:
        url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(t.replace(" ", "_"))
        fetch("wikipedia_en", url, wiki_name(t), min_gap=1.1)


# ---------------------------------------------------------------- GitHub (workaround, undated rows only)
GH_TLONDAHL_COMMIT = "e2ba6a872839b03041b173d23c4e48fbfa23da67"


def cap_github():
    fetch("gh_tlondahl_shl19", "https://raw.githubusercontent.com/tlondahl/SHL_Predictions/%s/SHL%%2019/games.csv"
          % GH_TLONDAHL_COMMIT, "games.csv")
    fetch("gh_tlondahl_shl19", "https://raw.githubusercontent.com/tlondahl/SHL_Predictions/%s/README.md"
          % GH_TLONDAHL_COMMIT, "README.md")


TASKS = {"nhl": cap_nhl, "liiga": cap_liiga, "hokejcz": cap_hokejcz, "hokejcz_u20": cap_hokejcz_u20,
         "wiki": cap_wiki, "github": cap_github}

if __name__ == "__main__":
    todo = sys.argv[1:] or list(TASKS)
    for t in todo:
        print("capture", t, flush=True)
        TASKS[t]()
    print("done")
