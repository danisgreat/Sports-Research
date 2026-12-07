"""Fetch Wikipedia season pages (/wiki/ HTML only: ALLOWED; /w/ and /api/ are BLOCKED for the script reader).
2 s spacing, stop on 403/429 (fetchlib). Usage: wiki_fetch.py DIR"""
import os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetchlib import Fetcher, Refused, HostStopped
D = sys.argv[1]
F = Fetcher(D, delay=2.0)
W = ["2021–22", "2022–23", "2023–24", "2024–25", "2025–26", "2026–27"]
C = ["2021", "2022", "2023", "2024", "2025", "2026"]
pages = []
for s in W:
    for code, t in [("FRA-L1", "{s} Ligue 1"), ("NED-ED", "{s} Eredivisie"), ("POR-PL", "{s} Primeira Liga"),
                    ("ENG-CH", "{s} EFL Championship"), ("AUS-AL", "{s} A-League Men"), ("ENG-PL", "{s} Premier League"),
                    ("GER-BL", "{s} Bundesliga"), ("ESP-LL", "{s} La Liga"), ("ITA-SA", "{s} Serie A")]:
        pages.append((code, s.replace("–", "-"), t.format(s=s)))
for y in C:
    pages.append(("BRA-SA", y, f"{y} Campeonato Brasileiro Série A"))
for s in W[:3]:
    pages += [("UEFA-CL", s.replace("–", "-"), f"{s} UEFA Champions League group stage"),
              ("UEFA-CL", s.replace("–", "-"), f"{s} UEFA Champions League knockout phase")]
for s in W[3:]:
    pages += [("UEFA-CL", s.replace("–", "-"), f"{s} UEFA Champions League league phase"),
              ("UEFA-CL", s.replace("–", "-"), f"{s} UEFA Champions League knockout phase")]
out = open(os.path.join(D, "data", "_wiki_pages.csv"), "w", encoding="utf-8")
out.write("competition_code,season,title,url,http_status\n")
for code, s, title in pages:
    u = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
    try:
        st, body = F.get(u, f"wiki/{code}_{s}_{title.replace(' ', '_')}.html")
    except HostStopped as e:
        print("STOPPED", e); break
    except Refused as e:
        print("REFUSED", e); continue
    out.write(f'{code},{s},"{title}",{u},{st}\n'); out.flush()
    print(st, title, flush=True)
