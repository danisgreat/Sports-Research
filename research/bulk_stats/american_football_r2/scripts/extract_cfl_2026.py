#!/usr/bin/env python3
"""Flat raw-extract tables for the CFL 2026 league data (source_type=original; stats.cfl.ca and cfl.ca, robots ALLOWED), 10 Dec 2026.
Reads only raw/cfl_stats_1210/ (player pages + player-list pages; its own RECEIPTS.csv), raw/stats.cfl.ca.gz (home page schedule),
raw/cfl.ca_games_<id>.gz (95 game-tracker shells; RECEIPTS.csv). No network. The pages are Nuxt SSR pages whose __NUXT_DATA__ block is
a JSON array in "devalue" form; it is only parsed as JSON and resolved by index, never executed. Values as recorded; source ids kept;
column names are the source field names in snake_case; nothing is derived. Rows dated after 2026-12-09 are dropped.
Writes data/: cfl_players_2026, cfl_player_game_logs_2026, cfl_player_game_logs_before_2026, cfl_stat_definitions, cfl_games_2026.
Usage: python3 -I scripts/extract_cfl_2026.py"""
import glob, gzip, json, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import extract_common as ec  # noqa: E402

ROOT = os.path.dirname(HERE)
RAW, DATA = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")
PL = os.path.join(RAW, "cfl_stats_1210")
SEASON = 2026
CUT = ec.CUTOFF
sys.setrecursionlimit(20000)


def snake(k):
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", k).lower()


def nuxt_data(html):
    """Resolve the devalue-style __NUXT_DATA__ array (indices) into plain python; pure JSON parsing."""
    d = json.loads(re.search(r'id="__NUXT_DATA__"[^>]*>(.*?)</script>', html, re.S).group(1))
    cache = {}

    def res(i):
        if not isinstance(i, int) or isinstance(i, bool):
            return i
        if i in cache:
            return cache[i]
        x = d[i]
        if isinstance(x, list):
            if len(x) == 2 and isinstance(x[0], str) and x[0] in ("ShallowReactive", "Reactive", "Ref", "EmptyRef", "ShallowRef"):
                out = res(x[1])
            else:
                out = []; cache[i] = out
                for j in x:
                    out.append(res(j))
        elif isinstance(x, dict):
            out = {}; cache[i] = out
            for k, v in x.items():
                out[k] = res(v)
        else:
            out = x
        cache[i] = out
        return out
    return res(1)["data"]


def rd(path):
    return gzip.open(path).read().decode("utf-8", "replace")


def main():
    os.makedirs(DATA, exist_ok=True)
    prec = ec.load_receipts(PL)                      # raw_path -> (url, retrieved_at)
    rrec = ec.load_receipts(ROOT)
    # ---- player lists (15 categories, 2026): who is listed, with which team ----
    lists = collections.defaultdict(lambda: {"cats": [], "teams": collections.OrderedDict()})
    nlist = {}
    for f in sorted(glob.glob(os.path.join(PL, "stats.cfl.ca_stats_players_*_2026.gz"))):
        cat = re.search(r"players_(.+)_2026\.gz", os.path.basename(f)).group(1)
        data = nuxt_data(rd(f))
        rows = [v for k, v in data.items() if k.startswith("player-stats-") and isinstance(v, list)]
        n = 0
        for lst in rows:
            for p in lst:
                pid = p.get("player_id")
                if pid is None:
                    continue
                n += 1
                L = lists[pid]
                if cat not in L["cats"]:
                    L["cats"].append(cat)
                L["teams"][(p.get("team_id"), p.get("team"))] = 1
        nlist[cat] = n
    # ---- player pages ----
    P, GL26, GLold = [], [], []
    defs = collections.OrderedDict()
    statcols26, statcolsold = collections.OrderedDict(), collections.OrderedDict()
    chk = collections.Counter()
    season_gp = {}
    pages = sorted(glob.glob(os.path.join(PL, "stats.cfl.ca_stats_player_[0-9]*.gz")))
    for f in pages:
        bn = os.path.basename(f)
        pid = int(re.search(r"player_(\d+)\.gz", bn).group(1))
        url, ret = prec.get("raw/cfl_stats_1210/" + bn, ("", ""))
        data = nuxt_data(rd(f))
        bio = [v for v in data.values() if isinstance(v, dict) and "firstname" in v and "birthdate" in v]
        gl = [v for v in data.values() if isinstance(v, dict) and "fixtures" in v]
        sd = [v for v in data.values() if isinstance(v, list) and v and isinstance(v[0], dict) and "stat_key" in v[0]]
        if len(bio) != 1 or len(gl) != 1:
            chk["page_structure_unexpected"] += 1; continue
        b, g = bio[0], gl[0]
        for d in (sd[0] if sd else []):
            defs.setdefault(d["stat_key"], d)
        s26 = [s for s in g.get("seasons", []) if s.get("season") == SEASON]
        L = lists.get(pid, {"cats": [], "teams": {}})
        row = {"player_id": b["ID"], "firstname": b.get("firstname"), "middlenames": b.get("middlenames"), "lastname": b.get("lastname"),
               "position": b.get("position"), "jersey_no": b.get("jersey_no"), "jersey_no_alt": b.get("jersey_no_alt"),
               "height_ft": b.get("height_ft"), "height_in": b.get("height_in"), "weight_lbs": b.get("weight_lbs"),
               "birthdate": b.get("birthdate"), "birthplace": b.get("birthplace"), "nationality": b.get("nationality"),
               "college_id": b.get("college_id"), "draft_year": b.get("draft_year"), "draft_round": b.get("draft_round"),
               "draft_pick": b.get("draft_pick"), "draft_overall_pick": b.get("draft_overall_pick"), "draft_team": b.get("draft_team"),
               "eligibility": b.get("eligibility"), "eligibility_team_id": b.get("eligibility_team_id"), "veteran_status": b.get("veteran_status"),
               "central_veteran_status": b.get("central_veteran_status"), "current_veteran_status": b.get("current_veteran_status"),
               "roster_counter": b.get("roster_counter"), "import_id": b.get("import_id"),
               "genius_id": (b.get("genius") or {}).get("id"), "genius_person_id": (b.get("genius") or {}).get("genius_person_id"),
               "headshot_url": b.get("headshot_url"), "circle_headshot_url": b.get("circle_headshot_url"),
               "revision_at": (b.get("metadata") or {}).get("revision_at"),
               "list_team_ids_2026": ";".join(str(t[0]) for t in L["teams"]), "list_teams_2026": ";".join(str(t[1]) for t in L["teams"]),
               "list_categories_2026": ";".join(L["cats"]),
               "season_team_abbreviations_2026": ";".join(str(s.get("team_abbreviation")) for s in s26),
               "game_log_fixtures_2026": sum(1 for x in g["fixtures"] if x["season"] == SEASON),
               "source_file": "raw/cfl_stats_1210/" + bn, "source_url": url, "retrieved_at": ret}
        P.append(row)
        if g.get("player_id") != b["ID"] or b["ID"] != pid:
            chk["player_id_mismatch"] += 1
        season_gp[pid] = sum(int(s.get("gamesPlayed") or 0) for s in s26)
        gp_fix = 0
        for x in g["fixtures"]:
            st = x.get("stats") or {}
            r = {"player_id": pid, "fixture_id": x.get("fixture_id"), "season": x.get("season"), "season_id": x.get("season_id"), "week": x.get("week"),
                 "start_at": x.get("start_at"), "team_id": x.get("team_id"), "team_abbreviation": x.get("team_abbreviation"),
                 "opponent_team_id": x.get("opponent_team_id"), "opponent_team_abbreviation": x.get("opponent_team_abbreviation")}
            stats = {snake("stats_record_id" if k == "id" else k): v for k, v in st.items()}
            if (x.get("start_at") or "")[:10] > CUT:
                chk["rows_after_cutoff"] += 1; continue
            tgt, cols = (GL26, statcols26) if x.get("season") == SEASON else (GLold, statcolsold)
            for k in stats:
                if not ec.banned(k):
                    cols.setdefault(k, 1)
                else:
                    chk["banned_stat_" + k] += 1
            r["_stats"] = stats; r["_src"] = ("raw/cfl_stats_1210/" + bn, url, ret)
            tgt.append(r)
            if x.get("season") == SEASON:
                gp_fix += int(st.get("gamesPlayed") or 0)
        if gp_fix != season_gp[pid]:
            chk["players_with_fixture_gp_sum_ne_season_gp"] += 1
    # ---- write players / game logs / stat definitions ----
    phdr = list(P[0].keys())
    for h in phdr:
        assert not ec.banned(h), h
    ec.write_table(DATA, "cfl_players_2026", phdr, [[ec.s(r[h]) for h in phdr] for r in sorted(P, key=lambda r: r["player_id"])])
    for name, rows, cols in (("cfl_player_game_logs_2026", GL26, statcols26), ("cfl_player_game_logs_before_2026", GLold, statcolsold)):
        base = ["player_id", "fixture_id", "season", "season_id", "week", "start_at", "team_id", "team_abbreviation", "opponent_team_id", "opponent_team_abbreviation"]
        hdr = base + list(cols) + ["source_file", "source_url", "retrieved_at"]
        rows.sort(key=lambda r: (r["season"], r["player_id"], r["start_at"], r["fixture_id"]))
        ec.write_table(DATA, name, hdr, [[ec.s(r.get(h)) if h in base else (ec.s(r["_stats"].get(h)) if h in cols else r["_src"][["source_file", "source_url", "retrieved_at"].index(h)]) for h in hdr] for r in rows])
    dh = ["stat_key", "column_name", "id", "stat_name", "property_name", "description", "category", "category_num", "unit_type", "format"]
    ec.write_table(DATA, "cfl_stat_definitions", dh, [[ec.s(d["stat_key"]), snake(d["stat_key"]), ec.s(d.get("ID")), ec.s(d.get("stat_name")), ec.s(d.get("property_name")),
                                                      ec.s(d.get("description")), ec.s(d.get("category")), ec.s(d.get("category_num")), ec.s(d.get("unit_type")), ec.s(d.get("format"))] for d in defs.values()])
    # ---- games: schedule (home page) + tracker shells ----
    home = nuxt_data(rd(os.path.join(RAW, "stats.cfl.ca.gz")))
    sched = home["home-schedule"]
    branding = home["team-branding"]
    phase_of = {"preseason": "preseason", "season": "regular", "semiFinals": "semi_final", "finals": "final"}
    sch = {}
    for key, ph in phase_of.items():
        for g in sched.get(key, []):
            sch[g["ID"]] = (ph, g)
    hurl, hret = rrec.get("raw/stats.cfl.ca.gz", ("", ""))
    G = []
    mism = collections.Counter()
    for gid in sorted(sch):
        ph, sg = sch[gid]
        f = os.path.join(RAW, f"cfl.ca_games_{gid}.gz")
        url, ret = rrec.get(f"raw/cfl.ca_games_{gid}.gz", ("", ""))
        html = rd(f) if os.path.exists(f) else ""
        fx = m = None
        if html:
            dd = nuxt_data(html)
            tr = dd.get(f"page-game-tracker-{gid}-primary") or {}
            fx, m = tr.get("fixture") or {}, (tr.get("match") or {}).get("fields") or {}
        fx = fx or {}
        if fx and fx.get("ID") != gid:
            mism["shell_fixture_id_mismatch"] += 1
        hb, ab = branding.get(str(sg["home_team_id"]), {}), branding.get(str(sg["away_team_id"]), {})
        rc = re.search(r"<p[^>]*>(Recap: [^<]+)</p>", html)
        row = {"game_id": gid, "phase": ph, "kind": fx.get("kind"), "week": fx.get("week", sg.get("week")), "season_id": fx.get("season_id"),
               "season_game_count": fx.get("season_game_count"), "game_type_id": fx.get("game_type_id"),
               "start_at": fx.get("start_at", sg.get("start_at")), "start_at_local": fx.get("start_at_local", sg.get("start_at_local")),
               "home_team_id": sg["home_team_id"], "away_team_id": sg["away_team_id"],
               "home_team_abbreviation": hb.get("abbreviation"), "home_team_location": hb.get("location"), "home_team_name": hb.get("name"),
               "away_team_abbreviation": ab.get("abbreviation"), "away_team_location": ab.get("location"), "away_team_name": ab.get("name"),
               "venue_id": fx.get("venue_id"), "venue_name": ((m or {}).get("venue") or {}).get("fields", {}).get("title"),
               "home_team_score": fx.get("home_team_score"), "away_team_score": fx.get("away_team_score"), "game_status": fx.get("game_status"),
               "total_periods": fx.get("total_periods"), "game_clock": fx.get("game_clock"), "post_season": fx.get("post_season"),
               "genius_id": (fx.get("genius") or {}).get("id"), "title": (m or {}).get("title"),
               "recap_headline": rc.group(1) if rc else "", "revision_at": (fx.get("metadata") or {}).get("revision_at"),
               "source_file": f"raw/cfl.ca_games_{gid}.gz", "source_url": url, "retrieved_at": ret,
               "schedule_source_file": "raw/stats.cfl.ca.gz", "schedule_source_url": hurl, "schedule_retrieved_at": hret}
        if (row["start_at"] or "")[:10] > CUT:
            chk["games_after_cutoff"] += 1; continue
        # fixture agreement with the schedule list
        if fx and (fx.get("home_team_id"), fx.get("away_team_id"), fx.get("start_at")) != (sg["home_team_id"], sg["away_team_id"], sg["start_at"]):
            mism["shell_vs_schedule_differs"] += 1
        G.append(row)
    ghdr = list(G[0].keys())
    ec.write_table(DATA, "cfl_games_2026", ghdr, [[ec.s(r[h]) if not isinstance(r[h], (dict, list)) else json.dumps(r[h], separators=(",", ":")) for h in ghdr] for r in G])
    # ---- checks ----
    print("player lists (rows per category 2026):", dict(nlist))
    ids_pages = {r["player_id"] for r in P}
    print(f"players: list ids {len(lists)}, pages {len(ids_pages)}, listed-not-paged {len(set(lists) - ids_pages)}, paged-not-listed {len(ids_pages - set(lists))}")
    print("players with 0 game-log fixtures in 2026:", sum(1 for r in P if r["game_log_fixtures_2026"] == 0))
    gl_per = collections.Counter(r["player_id"] for r in GL26)
    print("game-log rows per player 2026: min", min(gl_per.values()), "max", max(gl_per.values()), "total", len(GL26))
    gids = {g["game_id"] for g in G}
    fix_not_in_sched = {r["fixture_id"] for r in GL26} - gids
    print("fixture ids in game logs not in the 95-game schedule:", sorted(fix_not_in_sched)[:10], len(fix_not_in_sched))
    print("games with a log row:", len({r["fixture_id"] for r in GL26}), "of", len(G))
    team_mismatch = 0
    for r in GL26:
        pass
    print("players whose list team differs from every 2026 game-log team:",
          sum(1 for p in P if p["list_teams_2026"] and not (set(p["list_teams_2026"].split(";")) & {r["team_abbreviation"] for r in GL26 if r["player_id"] == p["player_id"]})) if False else "see below")
    teams_by_player = collections.defaultdict(set)
    for r in GL26:
        teams_by_player[r["player_id"]].add(r["team_abbreviation"])
    diff = [p["player_id"] for p in P if p["list_teams_2026"] and set(p["list_teams_2026"].split(";")) != teams_by_player.get(p["player_id"], set())]
    print("players whose list team set != game-log team set:", len(diff), diff[:8])
    print("games:", len(G), collections.Counter(g["phase"] for g in G), collections.Counter(g["game_status"] for g in G))
    miss = [g["game_id"] for g in G if g["home_team_score"] is None or g["home_team_score"] == ""]
    print("games without a score in the shell:", miss)
    rc_bad = 0
    for g in G:
        m = re.match(r"Recap: (.+?) (\d+), (.+?) (\d+)$", g["recap_headline"])
        if m:
            sc = sorted([int(m.group(2)), int(m.group(4))])
            if sc != sorted([int(g["home_team_score"] or -1), int(g["away_team_score"] or -1)]):
                rc_bad += 1
    print("recap headline score differs from fixture score:", rc_bad, "| games with a recap headline:", sum(1 for g in G if g["recap_headline"]))
    print("checks:", dict(chk), dict(mism))


if __name__ == "__main__":
    main()
