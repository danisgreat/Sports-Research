"""en.wikipedia.org /wiki/ (script reader ALLOWED): rugby union competition main articles -> season articles 2021-2026
(teams tables with head coach / director of rugby; The Rugby Championship 2026 results). /w/ paths are BLOCKED: never used."""
import os, re, sys, csv, urllib.parse
sys.path.insert(0, os.path.dirname(__file__))
from politefetch import Fetcher, HostStopped
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = "https://en.wikipedia.org/wiki/"
MAIN = {"premiership": "Premiership_Rugby", "united-rugby-championship": "United_Rugby_Championship", "top-14": "Top_14",
        "super-rugby": "Super_Rugby_Pacific", "european-champions-cup": "European_Rugby_Champions_Cup",
        "challenge-cup": "EPCR_Challenge_Cup", "pro-d2": "Rugby_Pro_D2", "japan-rugby-league-one": "Japan_Rugby_League_One",
        "major-league-rugby": "Major_League_Rugby", "currie-cup": "Currie_Cup", "bunnings-npc": "National_Provincial_Championship",
        "the-rugby-championship": "The_Rugby_Championship", "six-nations": "Six_Nations_Championship"}
KEY = {"premiership": "premiership_rugby", "united-rugby-championship": "united_rugby_championship", "top-14": "top_14",
       "super-rugby": "super_rugby", "european-champions-cup": "champions_cup", "challenge-cup": "challenge_cup",
       "pro-d2": "pro_d2", "japan-rugby-league-one": "league_one|top_league", "major-league-rugby": "major_league_rugby",
       "currie-cup": "currie_cup", "bunnings-npc": "provincial_championship|npc", "the-rugby-championship": "rugby_championship",
       "six-nations": "six_nations"}
YR = re.compile(r"^(?:2021|2022|2023|2024|2025|2026)(?:%E2%80%93|–|-)?(?:\d{2})?_")
f = Fetcher(ROOT, delay=2.0)
idx = []
try:
    for comp, art in MAIN.items():
        st, body, _ = f.get(W + art, max_hops=3)
        if st != 200:
            print("FAIL main", comp, st, flush=True); continue
        t = body.decode("utf-8", "replace")
        links = []
        for h in re.findall(r'href="(?:https://en.wikipedia.org)?/wiki/([^"#:?]+)"', t):
            hu = urllib.parse.unquote(h)
            if YR.match(h) or re.match(r"^(2021|2022|2023|2024|2025|2026)[–-]?\d{0,2}_", hu):
                if any(k in hu.lower() for k in KEY[comp].split("|")) and "women" not in hu.lower() and h not in links:
                    links.append(h)
        print(comp, len(links), [urllib.parse.unquote(x) for x in links][:14], flush=True)
        for h in links:
            hu = urllib.parse.unquote(h)
            if re.search(r"final|squads|pool_stage|u20|first_division|\(", hu, re.I):
                continue
            idx.append((comp, hu, W + urllib.parse.quote(hu)))
    for y in range(2021, 2027):
        idx.append(("bunnings-npc", f"{y}_Bunnings_NPC_season", W + f"{y}_Bunnings_NPC_season"))
    idx.append(("the-rugby-championship", "2026_Rugby_Championship", W + "2026_Rugby_Championship"))
    seen = set(); idx = [x for x in idx if not (x[2] in seen or seen.add(x[2]))]
    with open(os.path.join(ROOT, "data", "_wiki_index.csv"), "w", newline="") as fh:
        csv.writer(fh).writerows([("comp", "title", "url")] + idx)
    for n, (comp, title, u) in enumerate(idx, 1):
        st, body, _ = f.get(u, max_hops=3)
        if st != 200: print("FAIL", st, u, flush=True)
    print("DONE", flush=True)
except HostStopped as e:
    print("HOST STOPPED", e, flush=True)
