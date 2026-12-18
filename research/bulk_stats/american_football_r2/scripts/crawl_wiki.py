"""en.wikipedia.org /wiki/ article pages (script reader ALLOWED; /w/ and Special:Export are BLOCKED and never used).
NFL draft 2023-2026, NFL team season pages 2021-2026 (rosters, coaches), CFL season / team season / Grey Cup pages 2021-2026."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher, HostStopped
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = "https://en.wikipedia.org/wiki/"
NFL = ["Arizona_Cardinals", "Atlanta_Falcons", "Baltimore_Ravens", "Buffalo_Bills", "Carolina_Panthers", "Chicago_Bears",
       "Cincinnati_Bengals", "Cleveland_Browns", "Dallas_Cowboys", "Denver_Broncos", "Detroit_Lions", "Green_Bay_Packers",
       "Houston_Texans", "Indianapolis_Colts", "Jacksonville_Jaguars", "Kansas_City_Chiefs", "Las_Vegas_Raiders",
       "Los_Angeles_Chargers", "Los_Angeles_Rams", "Miami_Dolphins", "Minnesota_Vikings", "New_England_Patriots",
       "New_Orleans_Saints", "New_York_Giants", "New_York_Jets", "Philadelphia_Eagles", "Pittsburgh_Steelers",
       "San_Francisco_49ers", "Seattle_Seahawks", "Tampa_Bay_Buccaneers", "Tennessee_Titans", "Washington_Commanders"]
CFL = ["BC_Lions", "Calgary_Stampeders", "Edmonton_Elks", "Saskatchewan_Roughriders", "Winnipeg_Blue_Bombers",
       "Hamilton_Tiger-Cats", "Toronto_Argonauts", "Ottawa_Redblacks", "Montreal_Alouettes"]
ORD = {2021: "108th", 2022: "109th", 2023: "110th", 2024: "111th", 2025: "112th", 2026: "113th"}
urls = []
for y in range(2021, 2027):
    urls.append(W + f"{y}_CFL_season")
    urls.append(W + f"{ORD[y]}_Grey_Cup")
    urls += [W + f"{y}_{t}_season" for t in CFL]
for y in (2023, 2024, 2025, 2026):
    urls.append(W + f"{y}_NFL_draft")
for y in range(2021, 2027):
    for t in NFL:
        if t == "Washington_Commanders" and y == 2021:
            t = "Washington_Football_Team"
        urls.append(W + f"{y}_{t}_season")
f = Fetcher(ROOT, delay=2.0)
try:
    for n, u in enumerate(urls, 1):
        st, body, fu = f.get(u, max_hops=3)
        if st != 200:
            print("FAIL", st, u, flush=True)
        if n % 25 == 0:
            print("progress", n, len(urls), flush=True)
    print("DONE", flush=True)
except HostStopped as e:
    print("HOST STOPPED", e, flush=True)
