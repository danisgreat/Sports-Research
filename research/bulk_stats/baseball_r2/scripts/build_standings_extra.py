"""Standings split records (12 Dec 2026): build_ref.py's flatten step leaves records_splitRecords / divisionRecords / overallRecords / leagueRecords / expectedRecords empty
(lists of dicts). This script tables them from the raw statsapi standings JSON as data/standings_records.csv, one row per team record group entry:
season, league_id, division_id, team_id, record_group, type (home, away, lastTen, extraInning, oneRun, winners, day, night, grass, turf, left, right, ... or the opponent division/league),
opponent division / league id+name where the entry is a division / league record, wins, losses, ties, pct. Values as stated by the source.
'expectedRecords' entries are the source's own expected-record fields (a model value stated by the source): kept as record_group=expectedRecords so they can be dropped by filter.
Run: python3 -I scripts/build_standings_extra.py"""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
B = "https://statsapi.mlb.com/api/v1"
D = os.path.join(common.ROOT, "data")
H = ["season", "league_id", "division_id", "team_id", "team", "record_group", "type", "opp_division_id", "opp_division", "opp_league_id", "opp_league", "wins", "losses", "ties", "pct", "source_url"]
rows = []
for y in range(2021, 2027):
    for lg in ("103,104", "117,112", "125", "595"):
        u = f"{B}/standings?leagueId={lg}&season={y}&standingsTypes=regularSeason&hydrate=team"
        if not common.have(u):
            continue
        d = json.loads(common.read_raw(u))
        for rec in d.get("records", []):
            for tr in rec.get("teamRecords", []):
                for grp, lst in (tr.get("records") or {}).items():
                    for x in lst or []:
                        rows.append([y, rec.get("league", {}).get("id"), rec.get("division", {}).get("id"), tr["team"].get("id"), tr["team"].get("name"), grp, x.get("type"),
                                     (x.get("division") or {}).get("id"), (x.get("division") or {}).get("name"), (x.get("league") or {}).get("id"), (x.get("league") or {}).get("name"),
                                     x.get("wins"), x.get("losses"), x.get("ties"), x.get("pct"), u])
tmp = os.path.join(D, "standings_records.csv.tmp")
with open(tmp, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(H); w.writerows([["" if v is None else v for v in r] for r in rows])
if os.path.getsize(tmp) > 3_000_000:
    common.gz_commit(tmp, os.path.join(D, "standings_records.csv.gz"))
else:
    os.replace(tmp, os.path.join(D, "standings_records.csv"))
print(len(rows), "rows")
