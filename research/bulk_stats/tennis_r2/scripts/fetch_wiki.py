"""Wikipedia (en.wikipedia.org/wiki/ only; ml.source_audit script=ALLOWED, re-audited per path type) tennis season, tournament and
singles-draw pages. Raw HTML saved as-is (gzip) with RECEIPTS.csv; no parsing of results here (no derived tables).
Link discovery is a light index only (data/wiki_index.csv: title, year, kind, found_on, url). One connection, 4 s delay,
stop on 403/429 (written to ../STOPPED_HOSTS.txt). Resumable: cached pages are not refetched.
Usage: python3 -I fetch_wiki.py YEAR [YEAR ...]   (years in priority order)"""
import sys as _s  # WIKI_STOPPED
print("en.wikipedia.org is stopped (HTTP 429, 9 Dec 2026); script disabled until the owner lifts it"); _s.exit(3)
import os, sys, re, csv, html, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from politefetch import Fetcher, HostStopped
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://en.wikipedia.org/wiki/"
f = Fetcher(ROOT, delay=4.0)
IDX = os.path.join(ROOT, "data", "wiki_index.csv")
os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
seen_idx = set()
if os.path.exists(IDX):
    for r in csv.reader(open(IDX, newline="")):
        seen_idx.add(r[0])
else:
    csv.writer(open(IDX, "w", newline="")).writerow(["title", "year", "kind", "found_on", "url"])

def enc(title):
    return urllib.parse.quote(title.replace(" ", "_"), safe="_(),'!*~.-")

def log_idx(title, year, kind, found_on):
    if title in seen_idx: return
    seen_idx.add(title)
    csv.writer(open(IDX, "a", newline="")).writerow([title, year, kind, found_on, BASE + enc(title)])

def links(body):
    t = body.decode("utf-8", "replace")
    out = []
    for m in re.finditer(r'href="(?:https://en\.wikipedia\.org)?/wiki/([^"#?]+)"', t):
        l = urllib.parse.unquote(html.unescape(m.group(1)))
        if ":" in l: continue          # File:, Category:, Special:, Talk: ... namespaces
        out.append(l)
    return list(dict.fromkeys(out))

def fetch(title, year, kind, found_on):
    log_idx(title, year, kind, found_on)
    st, body, _ = f.get(BASE + enc(title))
    print(st, len(body), title, flush=True)
    return st, body

BAD = re.compile(r"(?i)doubles|mixed|ranking|season|_in_tennis|_Tour$|junior|wheelchair|quad|legends|exhibition|_Series$|Calendar")

def run_year(y):
    P = f"{y}_"
    tour_seeds = [f"{y}_ATP_Tour", f"{y}_WTA_Tour", f"{y}_ATP_Challenger_Tour", f"{y}_WTA_125_tournaments", f"{y}_WTA_125K_series"]
    other_seeds = [f"{y}_ITF_Men's_World_Tennis_Tour", f"{y}_ITF_Women's_World_Tennis_Tour", f"{y}_ITF_Women's_World_Tennis_Tour_(January–June)",
                   f"{y}_ITF_Women's_World_Tennis_Tour_(July–December)", f"{y}_ITF_Men's_World_Tennis_Tour_(January–June)",
                   f"{y}_ITF_Men's_World_Tennis_Tour_(July–December)",
                   f"{y}_ATP_Finals", f"{y}_WTA_Finals", f"{y}_ATP_Cup", f"{y}_United_Cup", f"{y}_Laver_Cup",
                   f"{y}_ATP_Next_Generation_Finals", f"{y}_WTA_Elite_Trophy", f"{y}_Hopman_Cup"]
    slam_seeds = [f"{y}_Australian_Open", f"{y}_French_Open", f"{y}_Wimbledon_Championships", f"{y}_US_Open_(tennis)"]
    cup_seeds = [f"{y}_Davis_Cup", f"{y}_Billie_Jean_King_Cup", f"{y-1}–{y}_Davis_Cup" ]
    bodies = {}
    for s in tour_seeds + slam_seeds + cup_seeds + other_seeds:
        st, b = fetch(s, y, "season_page", "seed")
        if st == 200: bodies[s] = b
    todo = {}
    for s, b in bodies.items():
        if s in tour_seeds:
            for l in links(b):
                if l.startswith(P) and l != s and not BAD.search(l): todo.setdefault(l, s)
        elif s in slam_seeds or s in cup_seeds or s.endswith(("Finals", "United_Cup", "ATP_Cup", "Laver_Cup")):
            for l in links(b):
                if l.startswith(s) and l != s and not BAD.search(l): todo.setdefault(l, s)
    print(f"year {y}: {len(todo)} linked event/singles pages to fetch", flush=True)
    for t, src in todo.items():
        fetch(t, y, "singles_draw" if re.search(r"(?i)singles", t) else "event_page", src)

if __name__ == "__main__":
    try:
        for y in sys.argv[1:]:
            run_year(int(y))
        print("DONE", flush=True)
    except HostStopped as e:
        open(os.path.join(os.path.dirname(ROOT), "STOPPED_HOSTS.txt"), "a").write(f"en.wikipedia.org tennis_r2 {e}\n")
        print("STOPPED", e, flush=True)
        sys.exit(3)
