"""Fetch Flashscore tournament results pages (ITF men/women singles, Challenger men singles) for the latest season,
plain HTML only, one request every 5 s (robots.txt Crawl-delay for ClaudeBot; /tennis/<cat>/<event>/results/ is not
disallowed). The match rows are read from the page's own embedded 'summary-results' block by fs_parse.py; no feed
endpoint, key or signed header is used. A 403/429/challenge page stops the run (never retried or got round).

Slug list: Flashscore's public sitemap (sitemap/core.xml). Order: slugs whose event name was played in 2025-26
(Sackmann names) first, women's ITF, then men's ITF, then Challenger, then the rest.
Raw pages: PRIVATE/raw/flashscore/<cat>/<slug>.html.gz with receipts PRIVATE/raw/flashscore_receipts.csv.
Resumable: a slug with a receipt is skipped.  Usage: python3 -I fetch_flashscore.py [max_pages]
"""
from __future__ import annotations

if __name__ == "__main__":
    raise SystemExit("Not run: Flashscore's terms of use forbid automated collecting.")

import csv, gzip, hashlib, re, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis/improve_data"
RAW = PRIV / "raw/flashscore"
REC = PRIV / "raw/flashscore_receipts.csv"
SACK = Path.home() / "sports_private_data/audit_20261217/gap_fill/tennis/raw"
UA = "sports-research-model/1.0 (research; contact via repository)"
BASE = "https://www.flashscore.com"
CATS = ["itf-women-singles", "itf-men-singles", "challenger-men-singles", "challenger-women-singles"]


def http(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read() if hasattr(e, "read") else b""


def receipt(url, status, body, dest):
    new = not REC.exists()
    REC.parent.mkdir(parents=True, exist_ok=True)
    with REC.open("a", newline="") as fp:
        w = csv.writer(fp)
        if new:
            w.writerow(["retrieved_utc", "url", "status", "bytes", "sha256", "file"])
        w.writerow([datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), url, status, len(body),
                    hashlib.sha256(body).hexdigest(), dest])


def recent_names():
    import pandas as pd
    names = set()
    for f in ["sackmann_atp_fork/atp_matches_futures_2025.csv", "sackmann_atp_fork/atp_matches_futures_2026.csv",
              "sackmann_wta_fork/wta_matches_qual_itf_2025.csv", "sackmann_wta_fork/wta_matches_qual_itf_2026.csv"]:
        try:
            d = pd.read_csv(SACK / f, usecols=["tourney_name"])
        except Exception:
            continue
        for n in d.tourney_name.dropna().unique():
            names.add(re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-"))
    return names


def slug_list():
    sm = PRIV / "raw/flashscore_sitemap_core.xml"
    if not sm.exists():
        st, body = http(BASE + "/sitemap/core.xml")
        receipt(BASE + "/sitemap/core.xml", st, body, str(sm.relative_to(PRIV)))
        if st != 200:
            raise SystemExit(f"sitemap status {st}")
        sm.write_bytes(body)
        time.sleep(5)
    s = sm.read_text()
    urls = re.findall(r"<loc>https://www\.flashscore\.com/tennis/([a-z-]+)/([a-z0-9-]+)/</loc>", s)
    names = recent_names()
    out = []
    for cat, slug in urls:
        if cat not in CATS:
            continue
        base = re.sub(r"-\d+$", "", slug)
        known = base in names or any(base.startswith(n[:12]) for n in names if n[:3] == base[:3]) if cat.startswith("itf") else True
        pri = (0 if known else 2) * 10 + CATS.index(cat)
        out.append((pri, cat, slug))
    out.sort()
    return out


def main(max_pages=10**9):
    done = set()
    if REC.exists():
        with REC.open() as fp:
            for r in csv.DictReader(fp):
                done.add(r["url"])
    todo = [(c, s) for _, c, s in slug_list() if f"{BASE}/tennis/{c}/{s}/results/" not in done]
    print(f"{len(todo)} pages to fetch", flush=True)
    n = 0
    for cat, slug in todo:
        if n >= max_pages:
            break
        url = f"{BASE}/tennis/{cat}/{slug}/results/"
        st, body = http(url)
        dest = RAW / cat / f"{slug}.html.gz"
        blocked = st in (403, 429) or b"Just a moment" in body[:3000] or b"_Incapsula_" in body[:3000]
        if st == 200 and not blocked:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(gzip.compress(body))
        receipt(url, st, body, str(dest.relative_to(PRIV)) if st == 200 else "")
        n += 1
        if blocked:
            print(f"STOP: blocked status {st} at {url}", flush=True)
            break
        if n % 50 == 0:
            print(f"{n} fetched, last {cat}/{slug} {st}", flush=True)
        time.sleep(5)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 10**9)
