"""www.rsssf.org (robots: NO_RULES_FILE) static text pages: tournament match details for WC, Euro, Copa America, European cups, Copa Libertadores, MLS.
2.5 s spacing; 404 on guessed names is not an error. Usage: tgt_rsssf.py"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tgt_common import *
F = Fetcher(D, delay=2.5)
IDX = "targets_index_rsssf.csv"
seen = seen_index(IDX)
B = "https://www.rsssf.org/"
def go(path, comp, code, season, kind="tournament_page"):
    return fetch(F, IDX, B + path, "rsssf/" + path.replace("/", "_"), dict(competition=comp, competition_code=code, season=season, kind=kind), seen)
# priority 1 (calendar 2026 / 2025-26)
go("tables/2026f.html", "FIFA World Cup", "WORLD-WC", "2026")
go("curdom.html", "index", "", "", "index")
go("recent2025.html", "index", "", "", "index")
st, body = go("ec/ec202425.html", "UEFA CL/EL/Conference", "UEFA", "2024-25")
for s in ["2025-26", "2026-27"]:
    go(f"ec/ec{s[:4]}{s[5:]}.html", "UEFA CL/EL/Conference", "UEFA", s)
for y in [2026, 2025, 2024]:
    go(f"sacups/copa{y}.html", "Copa Libertadores", "CONMEBOL-CL", str(y))
go("sacups/copalib.html", "Copa Libertadores", "CONMEBOL-CL", "overview", "overview")
go("tablesc/cacups2026.html", "CONCACAF Champions Cup", "CONCACAF", "2026")
go("tabless/subleaguescup.html", "Leagues Cup (MLS-LigaMX)", "USA-MLS", "2019-2026")
# priority 2 (2021-2025)
go("tables/2024e.html", "UEFA Euro", "UEFA-EURO", "2024")
go("tablese/eurochamp.html", "UEFA Euro", "UEFA-EURO", "overview", "overview")
go("tables/2020e.html", "UEFA Euro", "UEFA-EURO", "2020 (played 2021)")
go("tables/2021e.html", "UEFA Euro", "UEFA-EURO", "2020 (played 2021)")
go("tables/2024sa.html", "Copa America", "CONMEBOL-CA", "2024")
go("tabless/sachamp.html", "Copa America", "CONMEBOL-CA", "overview", "overview")
go("tables/2021sa.html", "Copa America", "CONMEBOL-CA", "2021")
go("tablesw/worldcup.html", "FIFA World Cup", "WORLD-WC", "overview", "overview")
go("tables/2022f.html", "FIFA World Cup", "WORLD-WC", "2022")
for s in ["2023-24", "2022-23", "2021-22"]:
    go(f"ec/ec{s[:4]}{s[5:]}.html", "UEFA CL/EL/Conference", "UEFA", s)
for y in [2023, 2022, 2021]:
    go(f"sacups/copa{y}.html", "Copa Libertadores", "CONMEBOL-CL", str(y))
for y in [2026, 2024, 2023, 2022, 2021]:
    go(f"tablesu/usa{y}.html", "MLS", "USA-MLS", str(y), "domestic_page")
go("tablesu/usa2025.html", "MLS", "USA-MLS", "2025", "domestic_page")
# MLS / USA domestic names: discover from the current domestic index when present
st, body = F.get(B + "curdom.html", "rsssf/curdom.html_")
if st == 200 and body:
    t = body.decode("latin-1")
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S | re.I):
        h, tx = m.groups(); tx = re.sub(r"\s+", " ", re.sub("<[^>]+>", "", tx)).strip()
        if re.search(r"\b(usa|united states|major league|mls)\b", tx, re.I) and not h.startswith(("http", "mailto")) and not re.search(r"wom|u-?\d|nasl|usl|nwsl", h + tx, re.I):
            print("MLS link", h, tx, flush=True)
            go(h, "MLS", "USA-MLS", "current", "domestic_page")
print("DONE", flush=True)
