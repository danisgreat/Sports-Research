"""raw.githubusercontent.com downloads for target competitions (openfootball, martj42/international_results, StatsBomb open data).
Resumable (RECEIPTS). One connection, 2 s spacing. Usage: tgt_github.py"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tgt_common import *
F = Fetcher(D, delay=2.0)
IDX = "targets_index_github.csv"
seen = seen_index(IDX)
OF = "https://raw.githubusercontent.com/openfootball"
SB = "https://raw.githubusercontent.com/statsbomb/open-data/master/data/"


def go(url, raw, comp, code, season, kind, source):
    return fetch(F, IDX, url, raw, dict(competition=comp, competition_code=code, season=season, kind=kind, source=source), seen)


# 1. openfootball Football.TXT (results, goal scorers; Euro 2024 files include line-ups)
for d, f, comp, code, season in [
        ("worldcup/master/2026--canada-usa-mexico", "cup.txt", "FIFA World Cup", "WORLD-WC", "2026"),
        ("worldcup/master/2026--canada-usa-mexico", "cup_finals.txt", "FIFA World Cup", "WORLD-WC", "2026"),
        ("worldcup/master/2022--qatar", "cup.txt", "FIFA World Cup", "WORLD-WC", "2022"),
        ("worldcup/master/2022--qatar", "cup_finals.txt", "FIFA World Cup", "WORLD-WC", "2022"),
        ("euro/master/2024--germany", "euro.txt", "UEFA Euro", "UEFA-EURO", "2024"),
        ("euro/master/2021--europe", "euro.txt", "UEFA Euro", "UEFA-EURO", "2020 (played 2021)"),
        ("copa-america/master/2024--usa", "copa.txt", "Copa America", "CONMEBOL-CA", "2024"),
        ("copa-america/master/2021--brazil", "copa.txt", "Copa America", "CONMEBOL-CA", "2021"),
        ("champions-league/master/2025-26", "cl.txt", "UEFA Champions League", "UEFA-CL", "2025-26"),
        ("champions-league/master/2024-25", "el.txt", "UEFA Europa League", "UEFA-EL", "2024-25"),
        ("champions-league/master/2023-24", "el.txt", "UEFA Europa League", "UEFA-EL", "2023-24"),
        ("champions-league/master/2022-23", "el.txt", "UEFA Europa League", "UEFA-EL", "2022-23"),
        ("champions-league/master/2021-22", "el.txt", "UEFA Europa League", "UEFA-EL", "2021-22"),
        # name probes: a 404 is not an error (file simply absent)
        ("champions-league/master/2025-26", "el.txt", "UEFA Europa League", "UEFA-EL", "2025-26"),
        ("champions-league/master/2026-27", "cl.txt", "UEFA Champions League", "UEFA-CL", "2026-27"),
        ("champions-league/master/2026-27", "el.txt", "UEFA Europa League", "UEFA-EL", "2026-27"),
        ("euro/master/2020--europe", "euro.txt", "UEFA Euro", "UEFA-EURO", "2020"),
        ("euro/master/2024--germany", "euro_finals.txt", "UEFA Euro", "UEFA-EURO", "2024"),
        ("euro/master/2021--europe", "euro_finals.txt", "UEFA Euro", "UEFA-EURO", "2020 (played 2021)")]:
    go(f"{OF}/{d}/{f}", f"openfootball/{d.replace('/master', '')}_{f}", comp, code, season, "results_txt", "openfootball")
for s in ["2021", "2022", "2023", "2024", "2025", "2026"]:
    for nm in ["mls.txt", "1-mls.txt", "usa-mls.txt"]:
        go(f"{OF}/major-league-soccer/master/{s}/{nm}", f"openfootball/mls/{s}_{nm}", "MLS", "USA-MLS", s, "results_txt", "openfootball")
for s in ["2021", "2022", "2023", "2024", "2025", "2026"]:
    for nm in ["copa.l.txt", "libertadores.txt", "copa-libertadores.txt"]:
        go(f"{OF}/south-america/master/copa-libertadores/{s}/{nm}", f"openfootball/libertadores/{s}_{nm}", "Copa Libertadores", "CONMEBOL-CL", s, "results_txt", "openfootball")

# 2. martj42/international_results: every international match 1872-present (results, goal scorers, shoot-outs)
M = "https://raw.githubusercontent.com/martj42/international_results/master"
for f in ["results.csv", "goalscorers.csv", "shootouts.csv", "former_names.csv", "README.md"]:
    go(f"{M}/{f}", f"martj42/{f}", "International A-team matches (incl. WC, Euro, Copa America, qualifiers, Nations League)", "INTL", "all", "results_csv", "martj42/international_results")

# 3. StatsBomb open data: national-team tournaments and MLS 2023 (matches, line-ups, events; then 360 freeze frames)
TARGETS = [(43, 106, "FIFA World Cup", "WORLD-WC", "2022"), (55, 282, "UEFA Euro", "UEFA-EURO", "2024"),
           (223, 282, "Copa America", "CONMEBOL-CA", "2024"), (55, 43, "UEFA Euro", "UEFA-EURO", "2020 (played 2021)"),
           (44, 107, "Major League Soccer", "USA-MLS", "2023")]
GET = lambda path, comp, code, season, kind: go(SB + path, "statsbomb/" + path, comp, code, season, kind, "statsbomb/open-data")
go(SB + "competitions.json", "statsbomb/competitions.json", "all", "", "", "competitions", "statsbomb/open-data")
mlist = {}
for cid, sid, comp, code, season in TARGETS:
    st, body = GET(f"matches/{cid}/{sid}.json", comp, code, season, "matches")
    mlist[(cid, sid)] = [m["match_id"] for m in json.loads(body)] if st == 200 and body else []
    print("matches", comp, season, len(mlist[(cid, sid)]), flush=True)
for cid, sid, comp, code, season in TARGETS:
    for mid in mlist[(cid, sid)]:
        GET(f"lineups/{mid}.json", comp, code, season, "lineups")
        GET(f"events/{mid}.json", comp, code, season, "events")
for cid, sid, comp, code, season in TARGETS:
    for mid in mlist[(cid, sid)]:
        st, _ = GET(f"three-sixty/{mid}.json", comp, code, season, "three_sixty")
print("DONE", flush=True)
