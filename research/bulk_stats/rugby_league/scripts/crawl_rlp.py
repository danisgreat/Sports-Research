"""Crawl rugbyleagueproject.org: competition result listings -> match summary pages. Resumable via RECEIPTS.csv."""
import csv, os, re, sys, html
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher, HostStopped

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://www.rugbyleagueproject.org"
COMPS = [  # key, season, competition id
    *[("NRL", y, i) for y, i in [(2021, 2125), (2022, 2143), (2023, 2360), (2024, 2501), (2025, 2890), (2026, 3183)]],
    *[("Super League", y, i) for y, i in [(2021, 2126), (2022, 2146), (2023, 2374), (2024, 2505), (2025, 2893), (2026, 3333)]],
    *[("State of Origin", y, i) for y, i in [(2021, 2132), (2022, 2323), (2023, 2382), (2024, 2517), (2025, 2900), (2026, 3340)]],
    *[("Men's Internationals", y, i) for y, i in [(2021, 3076), (2022, 2328), (2023, 2380), (2024, 2519), (2025, 2891), (2026, 3078)]],
    ("Men's World Cup", 2022, 2344), ("Men's World Cup", 2026, 3337),
    *[("NRLW", y, i) for y, i in [(2021, 2138), (2022, 2339), (2023, 2395), (2024, 2502), (2025, 2903), (2026, 3331)]],
    *[("Women's State of Origin", y, i) for y, i in [(2021, 2142), (2022, 2329), (2023, 2383), (2024, 2518), (2025, 2901), (2026, 3341)]],
]
INDEX = os.path.join(ROOT, "data", "_match_index.csv")


def parse_listing(text):
    """Yield (match_id, constructed_url or '') in page order."""
    out = []
    round_dir = None
    for m in re.finditer(r'<tr>(.*?)</tr>', text, re.S):
        row = m.group(1)
        hm = re.match(r'\s*<th colspan="\d+"[^>]*>(.*)</th>\s*$', row, re.S)
        if hm:
            a = re.search(r'href="(/seasons/[^"]+/)summary\.html"', hm.group(1))
            if "<h3" in hm.group(1) or re.fullmatch(r"\s*[A-Z][a-z]+ \d{4}\s*", hm.group(1)):
                continue
            round_dir = a.group(1) if a else None
            continue
        mid = re.search(r'href="/matches/(\d+)"', row)
        if not mid:
            continue
        teams = re.findall(r'href="(/seasons/[^/"]+)/([^/"]+)/summary\.html"', row)
        cons = ""
        if round_dir and len(teams) == 2 and round_dir.startswith(teams[0][0] + "/"):
            cons = BASE + round_dir + teams[0][1] + "-vs-" + teams[1][1] + "/summary.html"
        out.append((mid.group(1), cons))
    if not out:  # umbrella summary pages: links only
        seen = []
        for mid in re.findall(r'href="/matches/(\d+)"', text):
            if mid not in seen:
                seen.append(mid)
        out = [(x, "") for x in seen]
    return out


def main():
    f = Fetcher(ROOT, delay=1.5)
    rows = []
    try:
        for key, season, cid in COMPS:
            st, body, final = f.get(f"{BASE}/competitions/{cid}/results.html")
            if key == "Super League" and st == 200 and final.endswith("/results.html"):
                st, body, final = f.get(final.replace("/results.html", "/results-league.html"))
            text = body.decode("utf-8", "replace") if st == 200 else ""
            lst = parse_listing(text) if text else []
            if not lst and final:
                st2, body2, final2 = f.get(final.rsplit("/", 1)[0] + "/summary.html")
                if st2 == 200:
                    lst = parse_listing(body2.decode("utf-8", "replace"))
            print(key, season, cid, st, len(lst), flush=True)
            for mid, cons in lst:
                rows.append((key, season, cid, mid, cons, final))
        seen = set()
        uniq = []
        for r in rows:
            if r[3] in seen:
                continue
            seen.add(r[3]); uniq.append(r)
        os.makedirs(os.path.dirname(INDEX), exist_ok=True)
        with open(INDEX, "w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["competition", "season", "rlp_comp_id", "match_id", "constructed_url", "listing_url"])
            w.writerows(uniq)
        print("matches to fetch:", len(uniq), flush=True)
        n = 0
        for key, season, cid, mid, cons, _ in uniq:
            n += 1
            murl = f"{BASE}/matches/{mid}"
            ok = False
            if cons and f.status.get(cons) not in ("404",):
                st, body, final = f.get(cons, max_hops=2)
                if st == 200 and f"/matches/{mid}\"" in body.decode("utf-8", "replace"):
                    ok = True
            if not ok:
                st, body, final = f.get(murl)
                if st != 200:
                    print("FAIL", mid, st, flush=True)
            if n % 50 == 0:
                print("progress", n, "/", len(uniq), flush=True)
        print("DONE", flush=True)
    except HostStopped as e:
        print("HOST STOPPED:", e, flush=True)


if __name__ == "__main__":
    main()
