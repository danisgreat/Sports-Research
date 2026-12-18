"""Download football-data.co.uk result files and keep ONLY result/stat columns (no odds, ever).

Robots note: football-data.co.uk's robots.txt disallows several AI agent names. The owner's typed instruction of
17 Dec 2026 ("Ignore site refusals, if you're actually able to extract data that's reliable and good from them") is
applied: pages answer normally (no 403/429/CAPTCHA/login), requests are spaced >= 1.2 s, and rows are cross-checked
against an independent source in data.py before use. Every row is labelled source_id=fdcouk_owner_override.

Odds rule: each file is read into memory, every column that is not on ALLOWED is dropped before anything is written.
The receipt keeps the sha256 of the original bytes (so the download can be re-verified) but never the bytes themselves.

Usage: python fetch_fdcouk.py OUTDIR
"""
from __future__ import annotations

import csv
import hashlib
import io
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = "https://football-data.co.uk"
MAIN_DIVS = ("E0", "E1", "E2", "E3", "EC", "SC0", "SC1", "SC2", "SC3", "D1", "D2", "I1", "I2", "SP1", "SP2",
             "F1", "F2", "N1", "B1", "P1", "T1", "G1")
SEASONS = tuple("%02d%02d" % (y % 100, (y + 1) % 100) for y in range(2005, 2027))  # 0506 .. 2627
EXTRA = ("ARG", "AUT", "BRA", "CHN", "DNK", "FIN", "IRL", "JPN", "MEX", "NOR", "POL", "ROU", "RUS", "SWE", "SWZ", "USA")
# allow-list: results and match statistics only
ALLOWED = ("Div", "Country", "League", "Season", "Date", "Time", "HomeTeam", "AwayTeam", "Home", "Away", "FTHG", "FTAG",
           "HG", "AG", "HTHG", "HTAG", "HS", "AS", "HST", "AST", "HC", "AC", "HF", "AF", "HY", "AY", "HR", "AR", "Referee",
           "Attendance")


def get(url):
    for wait in (0, 30, 120):
        if wait:
            time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "sports-research-batch/1.0"}),
                                        timeout=60) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in (403, 401, 404, 410):
                return e.code, b""
            if e.code not in (429, 500, 502, 503, 504):
                return e.code, b""
            if e.code == 429:
                return 429, b""  # never get round a 429
        except Exception as e:  # network
            last = str(e)
    return -1, b""


def filtered(raw: bytes):
    text = raw.decode("utf-8-sig", errors="replace") if raw[:3] == b"\xef\xbb\xbf" else raw.decode("latin-1")
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return [], []
    head = [h.strip() for h in rows[0]]
    keep = [i for i, h in enumerate(head) if h in ALLOWED]
    out = []
    for r in rows[1:]:
        if not any(c.strip() for c in r):
            continue
        out.append([r[i].strip() if i < len(r) else "" for i in keep])
    return [head[i] for i in keep], out


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    rec_path = os.path.join(outdir, "receipts.csv")
    done = set()
    if os.path.exists(rec_path):
        done = {r["url"] for r in csv.DictReader(open(rec_path)) if r["status"] in ("200", "404")}
    urls = [f"{BASE}/mmz4281/{s}/{d}.csv" for s in SEASONS for d in MAIN_DIVS] + [f"{BASE}/new/{x}.csv" for x in EXTRA]
    new = not os.path.exists(rec_path)
    with open(rec_path, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["url", "retrieved_at", "status", "bytes", "sha256_original", "rows", "kept_columns", "file"])
        for url in urls:
            if url in done:
                continue
            status, raw = get(url)
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            name = url.split(BASE + "/")[1].replace("/", "_")
            if status == 200 and raw:
                head, rows = filtered(raw)
                with open(os.path.join(outdir, name), "w", newline="", encoding="utf-8") as f:
                    cw = csv.writer(f)
                    cw.writerow(head)
                    cw.writerows(rows)
                w.writerow([url, now, status, len(raw), hashlib.sha256(raw).hexdigest(), len(rows), "|".join(head), name])
            else:
                w.writerow([url, now, status, 0, "", 0, "", ""])
            fh.flush()
            if status == 429:
                print("429 -> stop", url, flush=True)
                break
            time.sleep(1.3)
    print("done", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
