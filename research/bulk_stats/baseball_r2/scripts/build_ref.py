"""Reference and season tables: statsapi (teams, standings, season stats, rosters, coaches, transactions, draft, venues) and FanGraphs season leaders."""
import csv, json, os, re, sys, html, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common
from dl_statsapi import COMPS, months
import dl_fg
B = "https://statsapi.mlb.com/api/v1"
D = os.path.join(common.ROOT, "data")
BANNED = re.compile(r"^(odds|bet|wager|fantasy|vote|tip|price|prediction|proj|adp)", re.I)
def flat(o, pre="", out=None):
    out = {} if out is None else out
    for k, v in o.items():
        if BANNED.match(k): continue
        if isinstance(v, dict): flat(v, pre + k + "_", out)
        elif isinstance(v, list): out[pre + k] = json.dumps(v, ensure_ascii=False) if v and not isinstance(v[0], (dict, list)) else (None if not v else None)
        else: out[pre + k] = v
    return out
def write(name, rows):
    if not rows: return 0
    cols = []
    for r in rows:
        for k in r:
            if k not in cols: cols.append(k)
    with open(os.path.join(D, name + ".tmp"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, restval=""); w.writeheader(); w.writerows(rows)
    tmp = os.path.join(D, name + ".tmp"); fin = os.path.join(D, name)
    if os.path.getsize(tmp) > 3_000_000:
        common.gz_commit(tmp, fin + ".gz")
        if os.path.exists(fin): os.remove(fin)
    else:
        os.replace(tmp, fin)
        if os.path.exists(fin + ".gz"): os.remove(fin + ".gz")
    return len(rows)
def load(u): return json.loads(common.read_raw(u)) if common.have(u) else None
def main():
    n = {}
    rows = []
    for y in range(2021, 2027):
        for sp in (1, 11, 22, 23, 17, 51):
            u = f"{B}/teams?sportId={sp}&season={y}"; d = load(u)
            for t in (d or {}).get("teams", []): rows.append({"season": y, "sport_id_query": sp, **flat(t), "source_url": u})
    n["teams.csv"] = write("teams.csv", rows)
    rows = []
    for y in range(2021, 2027):
        for lg in ("103,104", "117,112", "125", "595"):
            u = f"{B}/standings?leagueId={lg}&season={y}&standingsTypes=regularSeason&hydrate=team"; d = load(u)
            for rec in (d or {}).get("records", []):
                for tr in rec.get("teamRecords", []): rows.append({"season": y, "league_id": rec.get("league", {}).get("id"), "division_id": rec.get("division", {}).get("id"), **flat({k: v for k, v in tr.items() if k != "team"}), "team_id": tr["team"].get("id"), "team": tr["team"].get("name"), "source_url": u})
    n["standings.csv"] = write("standings.csv", rows)
    for grp in ("hitting", "pitching", "fielding"):
        rows = []
        for y in range(2021, 2027):
            for sp, gt in ((1, "R"), (11, "R"), (1, "P"), (23, ""), (22, ""), (31, ""), (32, ""), (51, "")):
                u = f"{B}/stats?stats=season&group={grp}&playerPool=all&season={y}&sportIds={sp}&limit=5000" + (f"&gameType={gt}" if gt and sp in (1, 11) else "")
                d = load(u)
                if not d: continue
                for st in d.get("stats", []):
                    for s in st.get("splits", []):
                        rows.append({"season": y, "sport_id": sp, "game_type": gt or "all", **flat({k: v for k, v in s.items() if k not in ("stat", "player", "team", "league", "sport")}),
                                     "player_id": s.get("player", {}).get("id"), "player": s.get("player", {}).get("fullName"), "team_id": s.get("team", {}).get("id"), "team": s.get("team", {}).get("name"),
                                     "league": s.get("league", {}).get("name"), **{"stat_" + k: v for k, v in flat(s.get("stat", {})).items()}, "source_url": u})
        n[f"season_player_{grp}.csv"] = write(f"season_player_{grp}.csv", rows)
        rows = []
        for y in range(2021, 2027):
            for sp in (1, 11):
                u = f"{B}/teams/stats?stats=season&group={grp}&season={y}&sportIds={sp}&gameType=R"; d = load(u)
                for st in (d or {}).get("stats", []):
                    for s in st.get("splits", []):
                        rows.append({"season": y, "sport_id": sp, "team_id": s.get("team", {}).get("id"), "team": s.get("team", {}).get("name"), **{"stat_" + k: v for k, v in flat(s.get("stat", {})).items()}, "source_url": u})
        n[f"season_team_{grp}.csv"] = write(f"season_team_{grp}.csv", rows)
    rows = []; crows = []
    for y in range(2021, 2027):
        d = load(f"{B}/teams?sportId=1&season={y}")
        for tm in (d or {}).get("teams", []):
            u = f"{B}/teams/{tm['id']}/roster?rosterType=fullSeason&season={y}"; r = load(u)
            for p in (r or {}).get("roster", []): rows.append({"season": y, "team_id": tm["id"], "team": tm["name"], "player_id": p["person"]["id"], "player": p["person"].get("fullName"), "jersey": p.get("jerseyNumber"), "position": p.get("position", {}).get("abbreviation"), "status": p.get("status", {}).get("description"), "source_url": u})
            u = f"{B}/teams/{tm['id']}/coaches?season={y}"; r = load(u)
            for p in (r or {}).get("roster", []): crows.append({"season": y, "team_id": tm["id"], "team": tm["name"], "person_id": p["person"]["id"], "person": p["person"].get("fullName"), "jersey": p.get("jerseyNumber"), "job": p.get("job"), "job_id": p.get("jobId"), "title": p.get("title"), "source_url": u})
    n["rosters_mlb.csv"] = write("rosters_mlb.csv", rows); n["coaches_mlb.csv"] = write("coaches_mlb.csv", crows)
    rows = []
    for y in range(2021, 2027):
        for a, b in months(y, dt.date(2026, 12, 5)):
            if a.year != y: continue
            u = f"{B}/transactions?startDate={a}&endDate={b}&sportId=1"; d = load(u)
            for t in (d or {}).get("transactions", []): rows.append({"season": y, **flat(t), "source_url": u})
    n["transactions_mlb.csv"] = write("transactions_mlb.csv", rows)
    rows = []
    for y in range(2021, 2027):
        u = f"{B}/draft/{y}"; d = load(u)
        for rd in ((d or {}).get("drafts") or {}).get("rounds", []):
            for p in rd.get("picks", []): rows.append({"draft_year": y, **flat(p), "source_url": u})
    n["draft_mlb.csv"] = write("draft_mlb.csv", rows)
    d = load(f"{B}/venues?hydrate=location,fieldInfo")
    n["venues.csv"] = write("venues.csv", [{**flat(v), "source_url": f"{B}/venues?hydrate=location,fieldInfo"} for v in (d or {}).get("venues", [])])
    # FanGraphs
    for name, mk in (("fangraphs_mlb_batting.csv", lambda y: dl_fg.ml(y, "bat", "8")), ("fangraphs_mlb_pitching.csv", lambda y: dl_fg.ml(y, "pit", "8")), ("fangraphs_mlb_fielding.csv", lambda y: dl_fg.ml(y, "fld", "1")),
                     ("fangraphs_mlb_team_batting.csv", lambda y: dl_fg.ml(y, "bat", "8", "0,ts")), ("fangraphs_mlb_team_pitching.csv", lambda y: dl_fg.ml(y, "pit", "8", "0,ts")), ("fangraphs_mlb_team_fielding.csv", lambda y: dl_fg.ml(y, "fld", "1", "0,ts")),
                     ("fangraphs_kbo_batting.csv", lambda y: dl_fg.intl("kbo", y, "bat", "0")), ("fangraphs_kbo_pitching.csv", lambda y: dl_fg.intl("kbo", y, "pit", "0")),
                     ("fangraphs_npb_batting.csv", lambda y: dl_fg.intl("npb", y, "bat", "0")), ("fangraphs_npb_pitching.csv", lambda y: dl_fg.intl("npb", y, "pit", "0")),
                     ):
        rows = []
        for y in range(2021, 2027):
            u = mk(y); 
            if not common.have(u): continue
            d = json.loads(common.read_raw(u)); d = d["data"] if isinstance(d, dict) and "data" in d else d
            for r in d:
                rr = {"season_query": y}
                for k, v in r.items():
                    if BANNED.match(k): continue
                    if k in ("Name", "Team") and isinstance(v, str): v = html.unescape(re.sub(r"<[^>]+>", "", v))
                    rr[k] = v
                rr["source_url"] = u; rows.append(rr)
        n[name] = write(name, rows)
    json.dump(n, open(os.path.join(D, "_ref_counts.json"), "w"), indent=1); print(n)
if __name__ == "__main__": main()
