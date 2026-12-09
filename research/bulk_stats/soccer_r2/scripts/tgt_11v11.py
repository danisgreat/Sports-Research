"""www.11v11.com (robots ALLOWED for all agents): season match lists then match pages for Europa League, World Cup, Euro, Copa America.
Resumable. 2.5 s spacing. Usage: tgt_11v11.py"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tgt_common import *
F = Fetcher(D, delay=2.5)
IDX = "targets_index_11v11.csv"
seen = seen_index(IDX)
B = "https://www.11v11.com"
COMPS = {"uefa-europa-league": ("UEFA Europa League", "UEFA-EL"), "fifa-world-cup": ("FIFA World Cup", "WORLD-WC"),
         "uefa-european-championship": ("UEFA Euro", "UEFA-EURO"), "copa-america": ("Copa America", "CONMEBOL-CA")}
ORDER = [("fifa-world-cup", 2026), ("uefa-europa-league", 2026), ("uefa-europa-league", 2027), ("uefa-europa-league", 2025),
         ("uefa-european-championship", 2024), ("copa-america", 2024), ("fifa-world-cup", 2022), ("uefa-european-championship", 2021),
         ("uefa-european-championship", 2020), ("copa-america", 2021), ("uefa-europa-league", 2024), ("uefa-europa-league", 2023), ("uefa-europa-league", 2022)]
lists = {}
for c, y in ORDER:
    u = f"{B}/competitions/{c}/{y}/matches/"
    st, body = fetch(F, IDX, u, f"11v11/lists/{c}_{y}.html", dict(competition=COMPS[c][0], competition_code=COMPS[c][1], season=str(y), kind="season_list"), seen)
    if st != 200 or not body:
        print("list", st, u, flush=True); continue
    ids = sorted(set(re.findall(r'href="(/matches/[^"]+-\d+/)"', body.decode("utf-8", "replace"))))
    lists[(c, y)] = ids
    print("list", c, y, len(ids), flush=True)
n = 0
for key in ORDER:
    for path in lists.get(key, []):
        u = B + path
        c, y = key
        st, body = fetch(F, IDX, u, f"11v11/matches/{c}_{y}/{path.strip('/').split('/')[-1]}.html",
                         dict(competition=COMPS[c][0], competition_code=COMPS[c][1], season=str(y), kind="match_page"), seen)
        n += 1
        if n % 100 == 0:
            print("fetched", n, key, flush=True)
print("DONE", n, flush=True)
