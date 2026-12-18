"""AFL Tables (afltables.com, NO_RULES_FILE) crawler: season pages, season stats/crowds pages, every game page.
Resumable (RECEIPTS.csv cache), one connection, 2.5 s delay. Writes light index data/afltables_games_index.csv."""
import csv, os, re, sys, gzip
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher, HostStopped
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YEARS = [int(y) for y in (sys.argv[1:] or "2026 2025 2024 2023 2022 2021".split())]
f = Fetcher(ROOT, delay=2.5)
idx_path = os.path.join(ROOT, "data", "afltables_games_index.csv")
seen = set()
if os.path.exists(idx_path):
    seen = {r["game_url"] for r in csv.DictReader(open(idx_path, newline=""))}
else:
    with open(idx_path, "w", newline="") as fh:
        csv.writer(fh).writerow(["competition", "season", "game_url", "game_code", "source", "raw_status"])
base = "https://afltables.com/afl/"
try:
    for y in YEARS:
        st, body, _ = f.get(f"{base}seas/{y}.html")
        if st != 200:
            print("season fail", y, st, flush=True); continue
        links = sorted(set(re.findall(r'href="\.\./(stats/games/%d/\d+\.html)"' % y, body.decode("latin-1")))) or \
                sorted(set(re.findall(r'(stats/games/%d/\d+\.html)' % y, body.decode("latin-1"))))
        print(y, "games listed", len(links), flush=True)
        for extra in (f"stats/{y}.html", f"crowds/{y}.html", f"stats/{y}s.html"):
            f.get(base + extra)
        for l in links:
            u = base + l
            st, b, _ = f.get(u)
            if u not in seen:
                with open(idx_path, "a", newline="") as fh:
                    csv.writer(fh).writerow(["AFL", y, u, os.path.basename(l)[:-5], "afltables.com", st])
                seen.add(u)
except HostStopped as e:
    open(os.path.join(ROOT, "STOPPED_HOSTS.txt"), "a").write(str(e) + "\n")
    print("STOPPED", e, flush=True)
print("DONE", flush=True)
