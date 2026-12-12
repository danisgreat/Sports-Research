"""12 Dec 2026 COPY for G League 2020-21 (Orlando bubble season, games from Feb 2021): same logic, tables named gleague_2020_21_* (new files; gleague_* untouched).
Original docstring: Flat raw-extract tables for the NBA G League from stats.gleague.nba.com JSON (source_type=original), 10 Dec 2026.
Reads only files already in ../raw (listed in ../RECEIPTS.csv); no network. Values as recorded (columns renamed to
snake_case); no derived fields; fantasy/odds-type columns dropped. Re-runnable: rewrites data/gleague_*.csv[.gz].
Run: python3 -I scripts/extract_gleague.py"""
import csv, glob, gzip, json, os, re, sys, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
CUTOFF = "2026-12-09"
SEASONS = ["2020-21"]
TYPES = ["Regular Season", "Playoffs", "Showcase", "PlayIn"]
BANNED = re.compile(r"fantasy|odds|price|spread|ticket|bet", re.I)


def snake(h):
    return re.sub(r"[^a-z0-9]+", "_", h.lower()).strip("_")


def load_receipts():
    rec = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "RECEIPTS.csv"), newline="", encoding="utf-8")):
        if r["http_status"] == "200" and r["raw_path"]:
            rec[r["raw_path"]] = (r["url"], r["retrieved_at"])
    return rec


def write_table(name, header, rows, limit=38 * 1024 * 1024):
    os.makedirs(DATA, exist_ok=True)
    if "retrieved_at" in header:  # provenance: source_type column right after retrieved_at (stats.gleague.nba.com = original publisher)
        ix = header.index("retrieved_at") + 1
        header = header[:ix] + ["source_type"] + header[ix:]
        rows = [list(r[:ix]) + ["original"] + list(r[ix:]) for r in rows]
    for old in glob.glob(os.path.join(DATA, name + ".csv")) + glob.glob(os.path.join(DATA, name + ".csv.gz")) + glob.glob(os.path.join(DATA, name + "_part*.csv*")):
        os.remove(old)
    p = os.path.join(DATA, name + ".csv")
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)
    if os.path.getsize(p) <= 3 * 1024 * 1024:
        return [p]
    with open(p, "rb") as fi, gzip.open(p + ".gz", "wb", compresslevel=9) as fo:
        fo.write(fi.read())
    os.remove(p)
    if os.path.getsize(p + ".gz") <= limit:
        return [p + ".gz"]
    nparts = os.path.getsize(p + ".gz") // limit + 2
    os.remove(p + ".gz")
    out, part, chunk = [], 1, max(1, -(-len(rows) // nparts))
    for i in range(0, len(rows), chunk):
        q = os.path.join(DATA, f"{name}_part{part:02d}.csv.gz")
        with gzip.open(q, "wt", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(header); w.writerows(rows[i:i + chunk])
        out.append(q); part += 1
    return out


def rs(j, name):
    for s in j["resultSets"]:
        if s["name"] == name:
            return s["headers"], s["rowSet"]
    return [], []


def keep_cols(headers):
    return [i for i, h in enumerate(headers) if not BANNED.search(h)]


def main():
    rec = load_receipts()
    dropped = set()
    # 1. game logs -> game universe (season, season type, date)
    games = {}          # gid -> dict
    log_team = {}       # (gid, team_id) -> row dict
    log_player_rows = collections.Counter()  # gid -> n player rows in log
    log_files = {}
    for s in SEASONS:
        for t in TYPES:
            for pt in ("T", "P"):
                fn = f"stats.gleague.nba.com_stats_leaguegamelog_Counter_0_DateFrom_DateTo_Direction_DESC_LeagueID_20_PlayerOrTeam_{pt}_Season_{s}_SeasonType_{t.replace(' ', '_')}_Sorter_DATE.gz"
                p = os.path.join(RAW, fn)
                if not os.path.exists(p):
                    print("missing log", fn); continue
                j = json.loads(gzip.open(p).read())
                h, rows = j["resultSets"][0]["headers"], j["resultSets"][0]["rowSet"]
                dropped |= {x for x in h if BANNED.search(x)}
                ix = {k: i for i, k in enumerate(h)}
                for r in rows:
                    gid = r[ix["GAME_ID"]]
                    if pt == "T":
                        g = games.setdefault(gid, {"season": s, "season_id": r[ix["SEASON_ID"]], "types": set(), "game_date": r[ix["GAME_DATE"]]})
                        g["types"].add(t)
                        log_team[(gid, r[ix["TEAM_ID"]])] = {k: r[i] for k, i in ix.items()}
                    elif t != "PlayIn":
                        log_player_rows[gid] += 1
    for gid, g in games.items():
        ty = g["types"] - {"PlayIn"} if g["types"] != {"PlayIn"} else g["types"]
        g["season_type"] = "|".join(sorted(ty))
        g["playin_listed"] = "PlayIn" in g["types"]
    keep = sorted(gid for gid, g in games.items() if g["game_date"] <= CUTOFF)
    print("games in logs", len(games), "kept <= cutoff", len(keep))

    G, TB, PB, LS, OF, IN = [], [], [], [], [], []
    BC, SB, SS, LM = [], [], [], []   # extra tables (12 Dec 2026): broadcasters, starters/bench, season series, last meeting
    fails = []
    pb_header = tb_header = None
    checks = collections.Counter()
    bad = []
    for gid in keep:
        g = games[gid]
        fb = f"stats.gleague.nba.com_stats_boxscoretraditionalv2_GameID_{gid}_StartPeriod_0_EndPeriod_0_StartRange_0_EndRange_0_RangeType_0.gz"
        fs = f"stats.gleague.nba.com_stats_boxscoresummaryv2_GameID_{gid}.gz"
        try:
            jb = json.loads(gzip.open(os.path.join(RAW, fb)).read())
            js = json.loads(gzip.open(os.path.join(RAW, fs)).read())
        except Exception as e:
            fails.append((gid, type(e).__name__)); continue
        ub, tb_ = rec.get("raw/" + fb, ("", ""))
        us, ts_ = rec.get("raw/" + fs, ("", ""))
        # summary
        hs, srow = rs(js, "GameSummary")
        sm = dict(zip(hs, srow[0])) if srow else {}
        hi, irow = rs(js, "GameInfo")
        gi = dict(zip(hi, irow[0])) if irow else {}
        # extra (12 Dec 2026): every GameSummary row (one per national broadcaster listed), SeasonSeries, LastMeeting
        for k, r in enumerate(srow, 1):
            d = dict(zip(hs, r))
            BC.append([gid, k, (d.get("NATL_TV_BROADCASTER_ABBREVIATION") or "").strip(), (d.get("LIVE_PERIOD_TIME_BCAST") or "").strip(), fs, us, ts_])
        hss, ssrows = rs(js, "SeasonSeries")
        for r in ssrows:
            d = dict(zip(hss, r))
            SS.append([gid] + [d.get(k) for k in SS_COLS] + [fs, us, ts_])
        hlm, lmrows = rs(js, "LastMeeting")
        for r in lmrows:
            d = dict(zip(hlm, r))
            LM.append([gid] + [d.get(k) for k in LM_COLS] + [fs, us, ts_])
        hl, lrows = rs(js, "LineScore")
        ls = {r[hl.index("TEAM_ID")]: dict(zip(hl, r)) for r in lrows}
        home, vis = sm.get("HOME_TEAM_ID"), sm.get("VISITOR_TEAM_ID")
        lh, lv = ls.get(home, {}), ls.get(vis, {})
        G.append([gid, g["season"], g["season_id"], g["season_type"], int(g["playin_listed"]), g["game_date"], sm.get("GAME_DATE_EST"), sm.get("GAME_SEQUENCE"),
                  sm.get("GAMECODE"), sm.get("GAME_STATUS_ID"), (sm.get("GAME_STATUS_TEXT") or "").strip(), sm.get("SEASON"), sm.get("LIVE_PERIOD"),
                  home, lh.get("TEAM_ABBREVIATION"), lh.get("TEAM_CITY_NAME"), lh.get("TEAM_NICKNAME"), lh.get("PTS"),
                  vis, lv.get("TEAM_ABBREVIATION"), lv.get("TEAM_CITY_NAME"), lv.get("TEAM_NICKNAME"), lv.get("PTS"),
                  gi.get("ATTENDANCE"), gi.get("GAME_TIME"), gi.get("GAME_DATE"), (sm.get("NATL_TV_BROADCASTER_ABBREVIATION") or "").strip(),
                  fs, us, ts_])
        for r in lrows:
            d = dict(zip(hl, r))
            LS.append([gid] + [d.get(k) for k in LS_COLS] + [fs, us, ts_])
        ho, orows = rs(js, "Officials")
        for r in orows:
            d = dict(zip(ho, r))
            OF.append([gid, d.get("OFFICIAL_ID"), d.get("FIRST_NAME"), d.get("LAST_NAME"), (d.get("JERSEY_NUM") or "").strip(), fs, us, ts_])
        hn, nrows = rs(js, "InactivePlayers")
        for r in nrows:
            d = dict(zip(hn, r))
            IN.append([gid, d.get("TEAM_ID"), d.get("TEAM_ABBREVIATION"), d.get("TEAM_CITY"), d.get("TEAM_NAME"), d.get("PLAYER_ID"), d.get("FIRST_NAME"), d.get("LAST_NAME"), (d.get("JERSEY_NUM") or "").strip(), fs, us, ts_])
        # box
        hp, prow = rs(jb, "PlayerStats")
        ht, trow = rs(jb, "TeamStats")
        hos, osrow = rs(js, "OtherStats")
        hsb, sbrows = rs(jb, "TeamStarterBenchStats")
        for r in sbrows:
            d = dict(zip(hsb, r))
            SB.append([gid, g["game_date"]] + [d.get(k) for k in SB_COLS] + [fb, ub, tb_])
        dropped |= {x for x in hp + ht + hos if BANNED.search(x)}
        kp, kt = keep_cols(hp), keep_cols(ht)
        if pb_header is None and hp:
            pb_header = ["game_id", "game_date"] + [snake(hp[i]) for i in kp if hp[i] != "GAME_ID"]
        for r in prow:
            PB.append([gid, g["game_date"]] + [r[i] for i in kp if hp[i] != "GAME_ID"] + [fb, ub, tb_])
        other = {r[hos.index("TEAM_ID")]: dict(zip(hos, r)) for r in osrow}
        if tb_header is None and ht:
            tb_header = ["game_id", "game_date", "home_away", "matchup", "wl"] + [snake(ht[i]) for i in kt if ht[i] != "GAME_ID"] + [snake(x) for x in OTHER_COLS]
        ptsum = collections.Counter()
        for r in prow:
            if r[hp.index("PTS")] is not None:
                ptsum[r[hp.index("TEAM_ID")]] += r[hp.index("PTS")]
        for r in trow:
            tid = r[ht.index("TEAM_ID")]
            lt = log_team.get((gid, tid), {})
            od = other.get(tid, {})
            TB.append([gid, g["game_date"], "home" if tid == home else ("away" if tid == vis else ""), lt.get("MATCHUP"), lt.get("WL")] +
                      [r[i] for i in kt if ht[i] != "GAME_ID"] + [od.get(x) for x in OTHER_COLS] + [fb, ub, tb_])
            tp = r[ht.index("PTS")]
            checks["team_rows"] += 1
            if tp == ptsum[tid]: checks["player_pts_sum_eq_team_pts"] += 1
            else: bad.append((gid, tid, "player sum", ptsum[tid], "team", tp))
            if tp == ls.get(tid, {}).get("PTS"): checks["team_pts_eq_linescore_pts"] += 1
            else: bad.append((gid, tid, "linescore", ls.get(tid, {}).get("PTS"), "team", tp))
            if lt:
                if tp == lt.get("PTS"): checks["team_pts_eq_gamelog_pts"] += 1
                else: bad.append((gid, tid, "gamelog", lt.get("PTS"), "team", tp))
            l = ls.get(tid, {})
            q = sum((l.get(k) or 0) for k in LS_COLS if k.startswith("PTS_"))
            if l and q == l.get("PTS"): checks["linescore_periods_sum_eq_pts"] += 1
        played = sum(1 for r in prow if r[hp.index("MIN")] not in (None, ""))
        if played == log_player_rows[gid]: checks["box_players_with_min_eq_gamelog_player_rows"] += 1
        else: bad.append((gid, "", "players with MIN", played, "gamelog player rows", log_player_rows[gid]))
        if not prow or not trow: fails.append((gid, "empty box"))

    prov = ["source_file", "source_url", "retrieved_at"]
    out = {}
    out["gleague_2020_21_games"] = write_table("gleague_2020_21_games", GAME_COLS + prov, G)
    out["gleague_2020_21_team_box"] = write_table("gleague_2020_21_team_box", tb_header + prov, TB)
    out["gleague_2020_21_player_box"] = write_table("gleague_2020_21_player_box", pb_header + prov, PB)
    out["gleague_2020_21_line_scores"] = write_table("gleague_2020_21_line_scores", ["game_id"] + [snake(x) for x in LS_COLS] + prov, LS)
    out["gleague_2020_21_officials"] = write_table("gleague_2020_21_officials", ["game_id", "official_id", "first_name", "last_name", "jersey_num"] + prov, OF)
    out["gleague_2020_21_inactives"] = write_table("gleague_2020_21_inactives", ["game_id", "team_id", "team_abbreviation", "team_city", "team_name", "player_id", "first_name", "last_name", "jersey_num"] + prov, IN)
    out["gleague_2020_21_game_broadcasters"] = write_table("gleague_2020_21_game_broadcasters", ["game_id", "row_no", "natl_tv_broadcaster_abbreviation", "live_period_time_bcast"] + prov, BC)
    out["gleague_2020_21_starter_bench"] = write_table("gleague_2020_21_starter_bench", ["game_id", "game_date"] + [snake(x) for x in SB_COLS] + prov, SB)
    out["gleague_2020_21_season_series"] = write_table("gleague_2020_21_season_series", ["game_id"] + [snake(x) for x in SS_COLS] + prov, SS)
    out["gleague_2020_21_last_meeting"] = write_table("gleague_2020_21_last_meeting", ["game_id"] + [snake(x) for x in LM_COLS] + prov, LM)
    print("extra rows: game_broadcasters", len(BC), "starter_bench", len(SB), "season_series", len(SS), "last_meeting", len(LM))
    print("rows: games", len(G), "team_box", len(TB), "player_box", len(PB), "line_scores", len(LS), "officials", len(OF), "inactives", len(IN))
    print("files:", {k: [os.path.basename(x) for x in v] for k, v in out.items()})
    print("dropped banned columns:", sorted(dropped))
    per = collections.Counter((games[g]["season"], games[g]["season_type"]) for g in keep)
    print("games per season/type (box rows written):")
    for k in sorted(per): print("  ", k, per[k])
    print("checks:", dict(checks), "games", len(keep))
    print("mismatches:", len(bad))
    for b in bad[:20]: print("  ", b)
    print("parse failures:", fails[:20], len(fails))


LS_COLS = ["GAME_DATE_EST", "TEAM_ID", "TEAM_ABBREVIATION", "TEAM_CITY_NAME", "TEAM_NICKNAME", "TEAM_WINS_LOSSES",
           "PTS_QTR1", "PTS_QTR2", "PTS_QTR3", "PTS_QTR4"] + [f"PTS_OT{i}" for i in range(1, 11)] + ["PTS"]
# extra (12 Dec 2026). AvailableVideo flags (video/tracking availability) are not statistics and are not tabled.
SB_COLS = ["TEAM_ID", "TEAM_NAME", "TEAM_ABBREVIATION", "TEAM_CITY", "STARTERS_BENCH", "MIN", "FGM", "FGA", "FG_PCT", "FG3M", "FG3A", "FG3_PCT", "FTM", "FTA",
           "FT_PCT", "OREB", "DREB", "REB", "AST", "STL", "BLK", "TO", "PF", "PTS"]
SS_COLS = ["HOME_TEAM_ID", "VISITOR_TEAM_ID", "GAME_DATE_EST", "HOME_TEAM_WINS", "HOME_TEAM_LOSSES", "SERIES_LEADER"]
LM_COLS = ["LAST_GAME_ID", "LAST_GAME_DATE_EST", "LAST_GAME_HOME_TEAM_ID", "LAST_GAME_HOME_TEAM_CITY", "LAST_GAME_HOME_TEAM_NAME", "LAST_GAME_HOME_TEAM_ABBREVIATION",
           "LAST_GAME_HOME_TEAM_POINTS", "LAST_GAME_VISITOR_TEAM_ID", "LAST_GAME_VISITOR_TEAM_CITY", "LAST_GAME_VISITOR_TEAM_NAME", "LAST_GAME_VISITOR_TEAM_CITY1",
           "LAST_GAME_VISITOR_TEAM_POINTS"]
OTHER_COLS = ["PTS_PAINT", "PTS_2ND_CHANCE", "PTS_FB", "LARGEST_LEAD", "LEAD_CHANGES", "TIMES_TIED", "TEAM_TURNOVERS", "TOTAL_TURNOVERS", "TEAM_REBOUNDS", "PTS_OFF_TO"]
GAME_COLS = ["game_id", "season", "season_id", "season_type", "also_listed_under_playin", "game_date", "game_date_est", "game_sequence", "gamecode",
             "game_status_id", "game_status_text", "season_start_year", "live_period",
             "home_team_id", "home_team_abbreviation", "home_team_city", "home_team_nickname", "home_pts",
             "visitor_team_id", "visitor_team_abbreviation", "visitor_team_city", "visitor_team_nickname", "visitor_pts",
             "attendance", "game_time", "game_date_text", "natl_tv_broadcaster_abbreviation"]

if __name__ == "__main__":
    main()
