"""en.wikipedia.org /wiki/ pages (ALLOWED for the script reader) for target competitions. 2 s spacing. Usage: tgt_wiki.py"""
import os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tgt_common import *
F = Fetcher(D, delay=2.0)
IDX = "targets_index_wikipedia.csv"
seen = seen_index(IDX)
pages = []  # (comp, code, season, title)
# priority 1: calendar 2026 / 2025-26 (and running 2026-27)
pages += [("FIFA World Cup", "WORLD-WC", "2026", "2026 FIFA World Cup")]
pages += [("FIFA World Cup", "WORLD-WC", "2026", f"2026 FIFA World Cup Group {g}") for g in "ABCDEFGHIJKL"]
pages += [("FIFA World Cup", "WORLD-WC", "2026", "2026 FIFA World Cup knockout stage"),
          ("FIFA World Cup", "WORLD-WC", "2026", "2026 FIFA World Cup squads")]
for s in ["2025–26", "2026–27", "2024–25", "2023–24", "2022–23", "2021–22"]:
    ss = s.replace("–", "-")
    if int(s[:4]) >= 2024:
        pages += [("UEFA Europa League", "UEFA-EL", ss, f"{s} UEFA Europa League"),
                  ("UEFA Europa League", "UEFA-EL", ss, f"{s} UEFA Europa League league phase"),
                  ("UEFA Europa League", "UEFA-EL", ss, f"{s} UEFA Europa League knockout phase")]
    else:
        pages += [("UEFA Europa League", "UEFA-EL", ss, f"{s} UEFA Europa League"),
                  ("UEFA Europa League", "UEFA-EL", ss, f"{s} UEFA Europa League group stage"),
                  ("UEFA Europa League", "UEFA-EL", ss, f"{s} UEFA Europa League knockout phase")]
for y in ["2026", "2025", "2024", "2023", "2022", "2021"]:
    pages += [("MLS", "USA-MLS", y, f"{y} Major League Soccer season"), ("MLS", "USA-MLS", y, f"{y} MLS Cup playoffs"),
              ("MLS Eastern Conference", "USA-MLS", y, f"{y} Major League Soccer season")]
pages = [p for p in pages if p[0] != "MLS Eastern Conference"]
for y in ["2026", "2025", "2024", "2023", "2022", "2021"]:
    pages += [("Copa Libertadores", "CONMEBOL-CL", y, f"{y} Copa Libertadores"),
              ("Copa Libertadores", "CONMEBOL-CL", y, f"{y} Copa Libertadores group stage"),
              ("Copa Libertadores", "CONMEBOL-CL", y, f"{y} Copa Libertadores knockout stage")]
# priority 2: earlier national-team tournaments
pages += [("FIFA World Cup", "WORLD-WC", "2022", "2022 FIFA World Cup")]
pages += [("FIFA World Cup", "WORLD-WC", "2022", f"2022 FIFA World Cup Group {g}") for g in "ABCDEFGH"]
pages += [("FIFA World Cup", "WORLD-WC", "2022", "2022 FIFA World Cup knockout stage")]
for y, t in [("2024", "UEFA Euro 2024"), ("2020 (played 2021)", "UEFA Euro 2020")]:
    pages += [("UEFA Euro", "UEFA-EURO", y, t)]
    pages += [("UEFA Euro", "UEFA-EURO", y, f"{t} Group {g}") for g in "ABCDEF"]
    pages += [("UEFA Euro", "UEFA-EURO", y, f"{t} knockout stage")]
for y in ["2024", "2021"]:
    pages += [("Copa America", "CONMEBOL-CA", y, f"{y} Copa América"), ("Copa America", "CONMEBOL-CA", y, f"{y} Copa América Group stage"),
              ("Copa America", "CONMEBOL-CA", y, f"{y} Copa América knockout stage")]
pages += [("Copa America", "CONMEBOL-CA", "2024", f"2024 Copa América Group {g}") for g in "ABCD"]
pages += [("Copa America", "CONMEBOL-CA", "2021", f"2021 Copa América Group {g}") for g in "AB"]
n = 0
for comp, code, season, title in pages:
    u = "https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_"))
    st, body = fetch(F, IDX, u, f"wiki/{code}_{season}_{title.replace(' ', '_').replace('/', '-')}.html",
                     dict(competition=comp, competition_code=code, season=season, kind="wiki_page"), seen)
    n += 1
    print(st, title, flush=True)
print("DONE", n, flush=True)
