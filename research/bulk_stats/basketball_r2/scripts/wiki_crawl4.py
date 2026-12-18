"""Wikipedia pages for competitions not yet covered: Greek Basket League, B.League, KBL, G League, WNBA, FIBA events, NCAA tournament, NBA season pages.
Raw HTML only (no parsing here). Follows same-event stage links. Resumable (RECEIPTS)."""
import re, sys, os, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, HostStopped, Refused
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = Fetcher(D, delay=3.0)
out = open(os.path.join(D, "wiki_pages.tsv"), "a")
seen = set(l.split("\t")[4].strip() for l in open(os.path.join(D, "wiki_pages.tsv")))
def get(title, comp, season, kind):
    url = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title, safe="()_,'!-")
    if url in seen: 
        st, body = F.get(url, "wikipedia/" + comp + "/" + re.sub(r"[^A-Za-z0-9_.-]", "_", title)[:150] + ".html")
        return body if st == 200 else None
    seen.add(url)
    st, body = F.get(url, "wikipedia/" + comp + "/" + re.sub(r"[^A-Za-z0-9_.-]", "_", title)[:150] + ".html")
    out.write(f"{comp}\t{season}\t{kind}\t{st}\t{url}\n"); out.flush()
    print(st, comp, season, kind, title, flush=True)
    return body if st == 200 else None
def seas(y): return f"{y}–{str(y+1)[2:]}"
JOBS = []  # (comp, season label, [title candidates], stage-link regex or None)
for y in range(2021, 2026):
    JOBS.append(("GRE", seas(y), [f"{seas(y)}_Greek_Basketball_League", f"{seas(y)}_Greek_Basket_League"], r"Greek_Basket"))
    JOBS.append(("BLG", seas(y), [f"{seas(y)}_B.League_season", f"{seas(y)}_Japanese_B.League_season", f"{seas(y)}_B.League"], r"B\.League"))
    JOBS.append(("KBL", seas(y), [f"{seas(y)}_KBL_season", f"{seas(y)}_Korean_Basketball_League_season"], r"KBL|Korean_Basketball"))
    JOBS.append(("GLG", seas(y), [f"{seas(y)}_NBA_G_League_season"], r"G_League"))
    JOBS.append(("NBA", seas(y), [f"{seas(y)}_NBA_season"], r"NBA_(season|playoffs|Finals|play-in)"))
JOBS.append(("GRE", "2026–27", ["2026–27_Greek_Basketball_League"], r"Greek_Basket"))
JOBS.append(("BLG", "2026–27", ["2026–27_B.League_season"], r"B\.League"))
JOBS.append(("KBL", "2026–27", ["2026–27_KBL_season"], r"KBL"))
JOBS.append(("NBA", "2026–27", ["2026–27_NBA_season"], r"NBA_(season|playoffs|Finals|play-in)"))
for y in range(2021, 2027):
    JOBS.append(("WNBA", str(y), [f"{y}_WNBA_season", f"{y}_WNBA_playoffs", f"{y}_WNBA_Finals", f"{y}_WNBA_Commissioner's_Cup"], r"WNBA_(playoffs|Finals|season|Commissioner)"))
    JOBS.append(("NCAA", str(y), [f"{y}_NCAA_Division_I_men's_basketball_tournament"], r"NCAA_Division_I_men's_basketball_tournament"))
for y in range(2021, 2027):
    JOBS.append(("NCAA", f"{y-1}–{str(y)[2:]}", [f"{y-1}–{str(y)[2:]}_NCAA_Division_I_men's_basketball_season"], None))
FIBA = [("2021", ["Basketball_at_the_2020_Summer_Olympics_–_Men's_tournament", "Basketball_at_the_2020_Summer_Olympics_–_Women's_tournament"]),
        ("2022", ["EuroBasket_2022", "2022_FIBA_Women's_Basketball_World_Cup", "EuroBasket_Women_2023"]),
        ("2023", ["2023_FIBA_Basketball_World_Cup", "2023_FIBA_Basketball_World_Cup_qualification"]),
        ("2024", ["Basketball_at_the_2024_Summer_Olympics_–_Men's_tournament", "Basketball_at_the_2024_Summer_Olympics_–_Women's_tournament", "Basketball_at_the_2024_Summer_Olympics"]),
        ("2025", ["EuroBasket_2025", "EuroBasket_Women_2025", "FIBA_AmeriCup_2025", "FIBA_AfroBasket_2025", "2025_FIBA_Asia_Cup", "FIBA_Women's_AmeriCup_2025", "FIBA_Women's_Asia_Cup_2025"]),
        ("2026", ["2026_FIBA_Women's_Basketball_World_Cup", "2027_FIBA_Basketball_World_Cup_qualification", "2027_FIBA_Basketball_World_Cup", "2026_FIBA_Women's_Basketball_World_Cup_qualification", "EuroBasket_2029_qualification", "FIBA_Basketball_World_Cup_2027_European_Qualifiers"])]
for s, ts in FIBA:
    JOBS.append(("FIBA", s, ts, "KEEP"))
try:
    for comp, S, titles, key in JOBS:
        for n in titles:
            body = get(n, comp, S, "main")
            if not body: continue
            if key is None: continue
            t = body.decode("utf-8", "replace")
            ys = set(re.findall(r"\d{4}", S)); 
            links = set()
            for h in re.findall(r'href="(?:https://en\.wikipedia\.org/wiki/|\./|/wiki/)([^"#?]+)"', t):
                h = urllib.parse.unquote(h)
                if ":" in h and not h.startswith("Basketball_at"): continue
                if key == "KEEP":
                    if not (re.search(r"(Group|group|[Rr]ound|[Ss]tage|qualif|Qualif|Knockout|knockout|Classification|classification|[Pp]layoff|[Tt]ournament)", h) and any(y in h for y in ys) and re.search(r"FIBA|EuroBasket|Basketball_at|AmeriCup|AfroBasket|Asia_Cup", h)):
                        continue
                else:
                    if not (h.startswith(S + "_") or any(h.startswith(y + "_") for y in ys)): continue
                    if not re.search(key, h): continue
                if re.search(r"award|transaction|draft|roster|Women's_tournament_squads|squads", h, re.I): continue
                links.add(h)
            for h in sorted(links)[:40]:
                get(h, comp, S, "stage")
except HostStopped as e:
    print("STOP", e, flush=True)
print("DONE", flush=True)
