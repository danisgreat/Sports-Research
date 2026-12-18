"""Finnish Ice Hockey Association results service (tulospalvelu.leijonat.fi) -> tables (offline, rerunnable): python3 -I scripts/gap1212/extract_leijonat_1212.py
Reads raw/leijonat_1212 (dl_leijonat_1212.py). Levels: Mestis, Auroraliiga / Naisten Liiga, Naisten Mestis, National Team (men, U20, U18, U17, U16, women, women U18).
Writes data/: fin_games, fin_game_events, fin_goalkeeper_games, fin_game_period_summary, fin_game_referees, fin_game_rosters, fin_player_games (roster rows + goals/assists/PIM
counted from the game events, derived: marked in the column names), fin_season_skaters, fin_season_goalies.
Games dated 2021-01-01 .. 2026-12-09 only. Banned column names (odds/price/prob/...) are never written."""
import sys, os, re, gzip, json, csv, collections, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import extract_common as ec
ec.PART_LIMIT = 30_000_000
DATA = os.environ.get("LEIJONAT_DATA") or os.path.join(ROOT, "data")
D0, D1 = "2021-01-01", ec.CUTOFF
REC = {}
with open(os.environ.get("LEIJONAT_RECEIPTS") or os.path.join(ROOT, "raw", "leijonat_1212", "RECEIPTS.csv"), newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        if r["http_status"] == "200" and r["raw_path"]:
            REC[r["url"]] = (r["raw_path"], r["retrieved_at"])
def snake(k):
    k = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", str(k)).lower()
    return re.sub(r"[^a-z0-9]+", "_", k).strip("_")
def load(url):
    rp, ts = REC[url]
    return json.loads(gzip.open(os.path.join(ROOT, rp)).read()), ts
def q(url):
    return dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
SKIP = re.compile(r"img|image|photo|logo|latitude|longitude|stream|live_?url|live_?feed|odds|price|prob|spread|ticket|fantasy|bet", re.I)
def scal(d, pre=""):
    out = {}
    for k, v in d.items():
        kk = snake(pre + k)
        if SKIP.search(kk): continue
        if isinstance(v, dict): out.update(scal(v, kk + "_"))
        elif isinstance(v, list): continue
        else: out[kk] = "" if v is None else v
    return out
class Tab:
    """table whose header is the union of keys: buffered, written at the end."""
    def __init__(self, name, fixed): self.name, self.fixed, self.rows, self.keys = name, list(fixed), [], collections.OrderedDict((k, 1) for k in fixed)
    def add(self, d):
        for k in d: self.keys.setdefault(k, 1)
        self.rows.append(d)
    def close(self):
        hdr = list(self.keys)
        w = ec.TableWriter(DATA, self.name, hdr)
        for d in self.rows: w.writedict(d)
        w.close(); return len(self.rows)
def main():
    os.makedirs(DATA, exist_ok=True)
    seasons = {}; levels = {}; subs = {}; teams = {}
    for u in REC:
        p = urllib.parse.urlparse(u).path
        if p.endswith("/getlevels"):
            d, _ = load(u); levels[int(q(u)["season"])] = {x["LevelID"]: x["LevelName"] for x in d}
        elif p.endswith("/getsubserie"):
            d, _ = load(u)
            teams[(int(q(u)["season"]), int(q(u)["subSerieId"]))] = {t["TeamID"]: t["TeamAbbrv"] for t in d.get("teams", [])}
            subs[(int(q(u)["season"]), int(q(u)["subSerieId"]))] = (d.get("levelId"), d.get("levelName"), d.get("subSerieName"), d.get("serieName"))
    T_g = Tab("fin_games", ["season_number", "season", "level_id", "level_name", "subserie_id", "subserie_name", "game_id", "game_date", "game_time"])
    gameinfo = {}
    nlist = 0
    for u in REC:
        p = urllib.parse.urlparse(u).path
        if not p.endswith("/getgames"): continue
        d, ts = load(u); qq = q(u); sn = int(qq["season"]); sid = int(qq["subSerieId"])
        for blk in d:
            for g in blk.get("Games", []):
                dt = g.get("GameDateDB") or ""
                if not (D0 <= dt <= D1): continue
                if int(dt[:4]) + (1 if int(dt[5:7]) >= 8 else 0) != sn: continue   # sub-series listed under several seasons: keep the season the date belongs to
                row = scal(g)
                for k in ("period_summary_period_goals_home", "period_summary_period_goals_away"): row.pop(k, None)
                pg = g.get("PeriodSummary") or {}; pgl = (pg.get("PeriodGoals") or {})
                row["period_goals_home"] = "|".join(map(str, pgl.get("Home", []))); row["period_goals_away"] = "|".join(map(str, pgl.get("Away", [])))
                row.update(season_number=sn, season=f"{sn - 1}-{str(sn)[2:]}", level_id=g.get("LevelID", blk.get("LevelID")), level_name=g.get("LevelName", blk.get("LevelName")),
                           subserie_id=sid, subserie_name=g.get("SubSerieName", ""), game_id=g["GameID"], game_date=dt, game_time=g.get("GameTime", ""),
                           source_url=u, retrieved_at=ts, source_type="original")
                for k in ("game_date_db", "game_date_short", "dow_fi", "dow_en", "dow_se", "season_1"): row.pop(k, None)
                row["game_date_text"] = g.get("GameDate", "")
                T_g.add(row); gameinfo[(sn, g["GameID"])] = row; nlist += 1
    T_ev = Tab("fin_game_events", ["season_number", "game_id", "level_name", "subserie_name", "game_date", "event_type", "team_id", "team_abbrev", "period", "game_time_s"])
    T_gk = Tab("fin_goalkeeper_games", ["season_number", "game_id", "level_name", "subserie_name", "game_date", "team_name", "gk_name", "gk_jersey"])
    T_ps = Tab("fin_game_period_summary", ["season_number", "game_id", "level_name", "subserie_name", "game_date", "stat", "home", "away", "period"])
    T_rf = Tab("fin_game_referees", ["season_number", "game_id", "game_date", "role", "name"])
    T_ro = Tab("fin_game_rosters", ["season_number", "game_id", "level_name", "subserie_name", "game_date", "side", "team_name"])
    T_pg = Tab("fin_player_games", ["season_number", "game_id", "level_name", "subserie_name", "game_date", "side", "team_name", "jersey", "player_name", "role", "line"])
    rep = {}; ros = {}
    for u in REC:
        p = urllib.parse.urlparse(u).path
        if p.endswith("/getgamereportdata"): rep[(int(q(u)["season"]), int(q(u)["gameid"]))] = u
        elif p.endswith("/helper/data"): ros[(int(q(u)["season"]), int(q(u)["game"]))] = u
    chk = collections.Counter(); bad_goals = []; n_pl = 0
    for (sn, gid), u in sorted(rep.items()):
        gi = gameinfo.get((sn, gid))
        if gi is None: continue
        d, ts = load(u)
        G = d["GamesUpdate"][0]
        ctx = dict(season_number=sn, game_id=gid, level_name=gi.get("level_name", ""), subserie_name=gi.get("subserie_name", ""), game_date=gi["game_date"])
        H, A = G["HomeTeam"], G["AwayTeam"]
        tn = {H["Id"]: H["Name"], A["Id"]: A["Name"]}
        goals = collections.Counter(); jers = collections.defaultdict(lambda: collections.Counter())
        for e in d.get("GameLogsUpdate", []):
            row = scal(e); row.pop("key", None)
            row.update(ctx, event_type=e.get("Type", ""), team_id=e.get("TeamId", ""), team_abbrev=tn.get(e.get("TeamId"), ""), period=e.get("Period", ""), game_time_s=e.get("GameTime", ""),
                       source_url=u, retrieved_at=ts, source_type="original")
            for k in ("type", "team_id_1", "period_1", "game_time"): row.pop(k, None)
            T_ev.add(row)
            tid = e.get("TeamId")
            if e.get("Type") == "Goal":
                goals[tid] += 1
                for nm, jr in (("ScorerJersey", "g"), ("FirstAssistJersey", "a"), ("SecondAssistJersey", "a")):
                    j = e.get(nm)
                    if j: jers[(tid, int(j))]["goals" if jr == "g" else "assists"] += 1
            elif e.get("Type") == "Penalty":
                j = e.get("Jersey")
                if j is not None and e.get("PenaltyMinutesNumber") is not None:
                    jers[(tid, int(j))]["pim"] += int(e["PenaltyMinutesNumber"]); jers[(tid, int(j))]["penalties"] += 1
        hg, ag = H.get("Goals"), A.get("Goals")
        if G.get("GameStatus") == 2 and hg is not None:
            ev_h, ev_a = goals[H["Id"]], goals[A["Id"]]
            ok = (ev_h == hg and ev_a == ag)
            chk["games with events"] += 1; chk["goal events == final score (both teams)"] += ok
            if not ok and len(bad_goals) < 12: bad_goals.append((sn, gid, gi.get("subserie_name"), hg, ag, ev_h, ev_a, G.get("FinishedType")))
        for gs in d.get("GoalkeeperSummary", []):
            for k in gs.get("TeamGoalkeepers", []):
                row = dict(ctx, team_name=gs.get("TeamName", ""), gk_name=k.get("GkName", ""), gk_jersey=k.get("GkJersey", ""), source_url=u, retrieved_at=ts, source_type="original")
                for s in k.get("GkSaves", []):
                    row["saves_total" if s["Period"] == 0 else f"saves_p{s['Period']}"] = s["Saves"]
                row["out_times"] = ";".join(x.get("Time", "") for x in k.get("GkOut", []))
                row["changes"] = json.dumps(k.get("GkChanges", []), ensure_ascii=False) if k.get("GkChanges") else ""
                T_gk.add(row)
        ps = d.get("PeriodSummary") or {}
        for key, lab in (("PeriodGoals", "goals"), ("PeriodSaves", "saves"), ("PeriodPenMins", "penalty_minutes"), ("PeriodPPMins", "powerplay_time"), ("PeriodPPGoals", "powerplay_goals"), ("PeriodSHGoals", "shorthanded_goals")):
            for i, x in enumerate(ps.get(key, []), 1):
                v = list(x.values())[0]; hv, av = (v.split("-", 1) + [""])[:2] if isinstance(v, str) else ("", "")
                T_ps.add(dict(ctx, stat=lab, home=hv, away=av, period=("total" if i == len(ps.get(key, [])) else i), source_url=u, retrieved_at=ts, source_type="original"))
        for r in d.get("Referees", []):
            T_rf.add(dict(season_number=sn, game_id=gid, game_date=gi["game_date"], role=r.get("RefereeRole", ""), name=r.get("RefereeName", ""), source_url=u, retrieved_at=ts, source_type="original"))
        ru = ros.get((sn, gid))
        if ru:
            rd, rts = load(ru)
            for side, tid in (("homeRoster", H["Id"]), ("awayRoster", A["Id"])):
                for pl in rd.get(side, []):
                    row = scal(pl)
                    for k in ("game_date", "stat_name"): row.pop(k, None)
                    row.update(ctx, side="home" if side == "homeRoster" else "away", team_name=pl.get("TeamName", ""), source_url=ru, retrieved_at=rts, source_type="original")
                    T_ro.add(row)
                    j = pl.get("PlayerJerseyNr"); c = jers.get((tid, int(j))) if j not in (None, "") else None
                    nm = f"{pl.get('PlayerLastName', '')} {pl.get('PlayerFirstName', '')}".strip()
                    T_pg.add(dict(ctx, side="home" if side == "homeRoster" else "away", team_name=pl.get("TeamName", ""), team_id=tid, jersey=j, player_name=nm, role=pl.get("RoleAbbrv", ""), line=pl.get("PlayerLine", ""),
                                  captain=pl.get("Captain", ""), player_dob=pl.get("PlayerDob", ""), goals_from_events=(c or {}).get("goals", 0), assists_from_events=(c or {}).get("assists", 0),
                                  pim_from_events=(c or {}).get("pim", 0), penalties_from_events=(c or {}).get("penalties", 0), source_url=u + " | " + ru, retrieved_at=rts, source_type="original"))
                    n_pl += 1
            # player sums vs team goals
            for side, tid, tg in (("homeRoster", H["Id"], hg), ("awayRoster", A["Id"], ag)):
                if G.get("GameStatus") == 2 and tg is not None and rd.get(side):
                    s = sum((jers.get((tid, int(p["PlayerJerseyNr"])), {}).get("goals", 0)) for p in rd[side] if p.get("PlayerJerseyNr") not in (None, ""))
                    chk["team-sides with roster"] += 1; chk["roster player goals == team goals"] += (s == tg)
    out = {}
    for t in (T_g, T_ev, T_gk, T_ps, T_rf, T_ro, T_pg): out[t.name] = t.close()
    # season tables
    T_sk = Tab("fin_season_skaters", ["season_number", "level_id", "level_name", "subserie_id", "subserie_name"]); T_sg = Tab("fin_season_goalies", ["season_number", "level_id", "level_name", "subserie_id", "subserie_name"])
    for u in REC:
        p = urllib.parse.urlparse(u).path
        if p.endswith("/getplayers") or p.endswith("/getgoalkeepers"):
            qq = q(u); sn = int(qq["season"]); sid = int(qq["subSerieId"]); d, ts = load(u)
            lv, ln, sname, _ = subs.get((sn, sid), (None, "", "", ""))
            for pl in d.get("Players", []) if isinstance(d, dict) else []:
                row = scal(pl); row.update(season_number=sn, level_id=lv or "", level_name=ln or "", subserie_id=sid, subserie_name=sname or "", source_url=u.split("&filters")[0], retrieved_at=ts, source_type="original")
                (T_sk if p.endswith("/getplayers") else T_sg).add(row)
    for t in (T_sk, T_sg): out[t.name] = t.close()
    print("games listed (in window)", nlist, "reports", len(rep), "rosters", len(ros), "player-game rows", n_pl)
    for k, v in chk.items(): print("CHECK", k, v)
    for b in bad_goals: print("  goals differ:", b)
    print(out)
if __name__ == "__main__":
    main()
