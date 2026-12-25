"""Recency-first Flashscore crawl of ITF singles events of 2026 (same access rules as fetch_flashscore.py: plain HTML
results pages, robots Crawl-delay 5 s for ClaudeBot respected, stop on any block).

Flashscore names ITF events '<level> <city> <n>' with n counting that event's editions within the year, and a
results page shows the latest season. For every event base played in 2025-26 (Sackmann names), the crawl first finds
the highest edition number played in 2026 (start guess = its 2025 count), then walks down one edition per base per
round (newest weeks first across all bases) until the edition is older than the cut-off for that tour (results
already in the table: men 2026-06-01, women 2026-04-27, a week of overlap for the cross-check).
Pages already on disk are re-used (no re-fetch). Usage: python3 -I fetch_flashscore2.py [max_pages]
"""
from __future__ import annotations

if __name__ == "__main__":
    raise SystemExit("Not run: Flashscore's terms of use forbid automated collecting.")

import gzip, re, sys, time
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fetch_flashscore as F  # noqa: E402
from fs_parse import parse_results_page  # noqa: E402

CUT = {"itf-men-singles": "2026-06-01", "itf-women-singles": "2026-04-27"}
BUDGET = [10 ** 9]
USED = [0]


def counts_2025():
    import pandas as pd
    c = Counter()
    for f in ["sackmann_atp_fork/atp_matches_futures_2025.csv", "sackmann_wta_fork/wta_matches_qual_itf_2025.csv"]:
        d = pd.read_csv(F.SACK / f, usecols=["tourney_id", "tourney_name"]).drop_duplicates("tourney_id")
        for n in d.tourney_name.dropna():
            c[re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")] += 1
    return c


def page(cat, slug):
    """Return (latest-season first match date 'YYYY-MM-DD' or None, n rows) fetching only if not on disk."""
    dest = F.RAW / cat / f"{slug}.html.gz"
    if not dest.exists():
        if USED[0] >= BUDGET[0]:
            raise SystemExit("budget reached")
        url = f"{F.BASE}/tennis/{cat}/{slug}/results/"
        st, body = F.http(url)
        blocked = st in (403, 429) or b"Just a moment" in body[:3000] or b"_Incapsula_" in body[:3000]
        if st == 200 and not blocked:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(gzip.compress(body))
        F.receipt(url, st, body, str(dest.relative_to(F.PRIV)) if st == 200 else "")
        USED[0] += 1
        if USED[0] % 50 == 0:
            print(USED[0], "fetched", cat, slug, flush=True)
        time.sleep(5)
        if blocked:
            raise SystemExit(f"STOP blocked {st} {url}")
        if st != 200:
            return None, 0
    else:
        body = gzip.decompress(dest.read_bytes())
    rows = parse_results_page(body.decode("utf-8", "replace"))
    ds = sorted(r["start_utc"][:10] for r in rows if r["start_utc"])
    return (ds[0] if ds else None), len(rows)


def main():
    if len(sys.argv) > 1:
        BUDGET[0] = int(sys.argv[1])
    s = (F.PRIV / "raw/flashscore_sitemap_core.xml").read_text()
    urls = re.findall(r"<loc>https://www\.flashscore\.com/tennis/([a-z-]+)/([a-z0-9-]+)/</loc>", s)
    known = F.recent_names()
    c25 = counts_2025()
    bases = defaultdict(dict)
    for cat, slug in urls:
        if cat not in CUT:
            continue
        m = re.match(r"^(.*?)(?:-(\d+))?$", slug)
        b = m.group(1)
        if b in known:
            bases[(cat, b)][int(m.group(2) or 1)] = slug
    # women first within a round (larger gap)
    order = sorted(bases, key=lambda x: (x[0] != "itf-women-singles", x[1]))
    print(len(order), "bases", flush=True)
    # phase A: highest 2026 edition per base
    top = {}
    for key in order:
        cat, b = key
        ks = sorted(bases[key])
        k = min(max(c25.get(b, 1), 1), ks[-1])
        if k not in bases[key]:
            k = max(x for x in ks if x <= k) if any(x <= k for x in ks) else ks[0]
        d, _ = page(cat, bases[key][k])
        if d and d[:4] == "2026":
            while True:  # go up while the next edition is a 2026 one
                nxt = [x for x in ks if x > k]
                if not nxt:
                    break
                d2, _ = page(cat, bases[key][nxt[0]])
                if d2 and d2[:4] == "2026":
                    k, d = nxt[0], d2
                else:
                    break
        else:
            while True:  # go down until a 2026 edition (or none)
                low = [x for x in ks if x < k]
                if not low:
                    k = None
                    break
                k = low[-1]
                d, _ = page(cat, bases[key][k])
                if d and d[:4] == "2026":
                    break
                if d and d[:4] < "2025":
                    k = None
                    break
        if k is not None and d and d >= CUT[cat]:
            top[key] = k
    print("phase A done", len(top), "bases with 2026 editions after the cut-off", USED[0], "pages", flush=True)
    # phase B: round-robin downwards, newest editions first
    active = dict(top)
    while active:
        for key in list(active):
            cat, b = key
            low = [x for x in bases[key] if x < active[key]]
            if not low:
                del active[key]
                continue
            k = max(low)
            d, _ = page(cat, bases[key][k])
            active[key] = k
            if not d or d < CUT[cat] or d[:4] != "2026":
                del active[key]
    print("done", USED[0], "pages", flush=True)


if __name__ == "__main__":
    main()
