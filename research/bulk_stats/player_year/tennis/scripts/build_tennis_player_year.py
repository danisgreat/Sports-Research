#!/usr/bin/env python3 -I
"""Build tennis year-by-year player tables from the already-extracted tables in B/tennis_r2/data and B/tennis/data.

Rebuild:  python3 -I <B>/player_year/tennis/scripts/build_tennis_player_year.py
No cross-source merging: each source gets its own pair of tables
    <source>_player_year_surface.csv   one row per player x competition x calendar year x surface
    <source>_player_year_allsurf.csv   same with the surface collapsed (surface = 'All')
Player identity = the source's own player id (TML id, WTA numeric id, slam feed id, TennisExplorer slug) or, for the
Match Charting Project (names only), the name as written.  Singles, doubles and mixed are separate competitions.
Matches are counted as played unless the source marks a walkover (walkovers counted separately).  Retirements count as
played; only completed sets (>=6 games with a 2-game lead, 7-5/7-6, or a match tie-break 1-0/10-x) count as sets won/lost;
games are the games recorded in every set, including an unfinished set.  Serve/return stats are summed only over matches
where the source recorded them (matches_with_stats says how many); the stat columns are blank when none were recorded.
Never summed: ratios, percentages, rankings, speeds.  No odds/price columns exist in the inputs.
"""
import os, re, json, gzip
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
B = os.path.dirname(os.path.dirname(OUT))
R2 = os.path.join(B, "tennis_r2", "data")
R1 = os.path.join(B, "tennis", "data")
CUTOFF = "2026-12-09"
FIRST = "2021-01-01"

TOK = re.compile(r"^\[?(\d+)-(\d+)(?:\((\d+)\))?\]?$")


def set_winner(a, b):
    """+1 if first side won the (completed) set, -1 if second, 0 if the set is not a completed set."""
    if a is None or b is None or np.isnan(a) or np.isnan(b):
        return 0
    hi, lo = max(a, b), min(a, b)
    ok = (hi >= 6 and hi - lo >= 2) or (hi == 7 and lo >= 5) or (hi + lo == 1) or (hi >= 10 and hi - lo >= 2)
    if not ok:
        return 0
    return 1 if a > b else -1


def parse_score(s):
    """Score string written winner-first ('6-4 3-6 7-6(5) RET').  Returns dict for the winner side (w) and loser side (l)."""
    r = dict(sets_w=np.nan, sets_l=np.nan, games_w=np.nan, games_l=np.nan, kind="", n_sets=0)
    if not isinstance(s, str) or not s.strip():
        return r
    low = s.lower()
    kind = ""
    if "w/o" in low or "walkover" in low:
        kind = "walkover"
    elif "ret" in low:
        kind = "retired"
    elif "def" in low:
        kind = "default"
    sets_w = sets_l = gw = gl = n = 0
    for t in s.replace(",", " ").split():
        m = TOK.match(t)
        if not m:
            continue
        a, b = int(m.group(1)), int(m.group(2))
        n += 1
        w = set_winner(a, b)
        sets_w += w == 1
        sets_l += w == -1
        gw += a
        gl += b
    r.update(sets_w=sets_w, sets_l=sets_l, games_w=gw, games_l=gl, kind=kind, n_sets=n)
    return r


def minutes_from_hms(x):
    if not isinstance(x, str) or ":" not in x:
        return np.nan
    p = x.split(":")
    try:
        return int(p[0]) * 60 + int(p[1]) + (int(p[2]) / 60 if len(p) > 2 else 0)
    except ValueError:
        return np.nan


def write_table(df, name):
    path = os.path.join(OUT, "data", name + ".csv")
    df.to_csv(path, index=False)
    sz = os.path.getsize(path)
    if sz > 3_000_000:
        with open(path, "rb") as f, gzip.open(path + ".gz", "wb", 6) as g:
            g.write(f.read())
        os.remove(path)
        path += ".gz"
        sz = os.path.getsize(path)
    assert sz < 36_000_000
    return path, sz


def aggregate(long, stat_cols, name, info, meta):
    """long: one row per player-match. Writes the surface and the all-surface tables."""
    long = long.copy()
    for c in ("sets_w", "sets_l", "games_w", "games_l"):
        if c not in long:
            long[c] = np.nan
    long["played"] = long.played.astype(int)
    long["has_stats"] = long[stat_cols].notna().any(axis=1).astype(int) if stat_cols else 0
    for c in ["won", "lost", "wo_win", "wo_loss", "ret_loss", "ret_win"]:
        long[c] = long[c].fillna(0).astype(int)
    base = ["competition", "year", "source_player_id"]
    spec = dict(player_name_source=("player_name", lambda s: s.dropna().mode().iloc[0] if s.notna().any() else ""),
                matches_played=("played", "sum"), matches_won=("won", "sum"), matches_lost=("lost", "sum"),
                walkover_wins=("wo_win", "sum"), walkover_losses=("wo_loss", "sum"),
                retirement_losses=("ret_loss", "sum"), retirement_wins=("ret_win", "sum"),
                sets_won=("sets_w", lambda s: s.sum(min_count=1)), sets_lost=("sets_l", lambda s: s.sum(min_count=1)),
                games_won=("games_w", lambda s: s.sum(min_count=1)), games_lost=("games_l", lambda s: s.sum(min_count=1)),
                matches_with_stats=("has_stats", "sum"), first_match_date=("date", "min"), last_match_date=("date", "max"))
    for c in stat_cols:
        spec[c] = (c, lambda s: s.sum(min_count=1))
    outs = {}
    if not meta.get("results", True):
        for k in ("matches_won", "matches_lost", "walkover_wins", "walkover_losses", "retirement_losses", "retirement_wins", "sets_won", "sets_lost", "games_won", "games_lost"):
            spec.pop(k)
        spec["matches_charted"] = spec.pop("matches_played")
        spec.pop("matches_with_stats")
    for label, keys in (("surface", base + ["surface"]), ("allsurf", base)):
        t = long.groupby(keys, dropna=False).agg(**spec).reset_index()
        if label == "allsurf":
            t.insert(2, "surface", "All")
        t["source_name"] = meta["source_name"]
        t["provenance"] = meta["provenance"]
        order = ["competition", "year", "surface", "source_player_id", "player_name_source"]
        rest = [c for c in t.columns if c not in order]
        t = t[order + rest].sort_values(["competition", "year", "surface", "player_name_source"])
        p, sz = write_table(t, f"{name}_player_year_{label}")
        outs[label] = dict(path=p, rows=len(t), bytes=sz)
    info[name] = dict(outs, player_match_rows=len(long), **meta.get("counts", {}))
    long.to_pickle(os.path.join(OUT, "data", f"_long_{name}.pkl")) if os.environ.get("KEEP_LONG") else None
    return long


def finish(rec, extra=None):
    d = dict(sets_w=np.nan, sets_l=np.nan, games_w=np.nan, games_l=np.nan)
    d.update(rec)
    return d


# ====================================================================== TML (ATP tour-level singles, with stats)
TML_LEVEL = {"G": "ATP Grand Slam singles", "M": "ATP Masters 1000 singles", "500": "ATP 500 singles", "250": "ATP 250 singles",
             "A": "ATP Tour (other) singles", "F": "ATP Finals singles", "D": "Davis Cup singles (TML)", "O": "Olympics singles (TML)"}
TML_STATS = ["minutes", "aces", "double_faults", "service_points", "first_serves_in", "first_serve_points_won", "second_serve_points_won",
             "service_games", "bp_saved", "bp_faced"]


def build_tml(info):
    t = pd.read_csv(os.path.join(R2, "tml_matches.csv.gz"), low_memory=False)
    raw = len(t)
    t["date"] = pd.to_datetime(t.tourney_date.astype("Int64").astype(str), format="%Y%m%d", errors="coerce").dt.strftime("%Y-%m-%d")
    und = int(t.date.isna().sum())
    late = int((t.date > CUTOFF).sum())
    early = int((t.date < FIRST).sum())
    t = t[t.date.notna() & (t.date <= CUTOFF) & (t.date >= FIRST)]
    key = ["tourney_id", "match_num", "winner_id", "loser_id"]
    dup = int(t.duplicated(key).sum())
    t = t.drop_duplicates(key)
    rows = []
    parsed = [parse_score(s) for s in t.score]
    for (_, r), p in zip(t.iterrows(), parsed):
        wo = p["kind"] == "walkover"
        comp = TML_LEVEL.get(str(r.tourney_level), "ATP other singles")
        surf = r.surface if isinstance(r.surface, str) else "unknown"
        yr = int(r.date[:4])
        for side in ("w", "l"):
            me, op = ("winner", "loser") if side == "w" else ("loser", "winner")
            pre = "w_" if side == "w" else "l_"
            rec = dict(competition=comp, year=yr, surface=surf, source_player_id=r[f"{me}_id"], player_name=r[f"{me}_name"], date=r.date,
                       match_key=f"{r.tourney_id}|{r.match_num}|{r.winner_id}|{r.loser_id}",
                       played=not wo, won=(side == "w") and not wo, lost=(side == "l") and not wo,
                       wo_win=wo and side == "w", wo_loss=wo and side == "l",
                       ret_loss=p["kind"] == "retired" and side == "l", ret_win=p["kind"] == "retired" and side == "w")
            if not wo:
                a, b = (("w", "l") if side == "w" else ("l", "w"))
                rec.update(sets_w=p[f"sets_{a}"], sets_l=p[f"sets_{b}"], games_w=p[f"games_{a}"], games_l=p[f"games_{b}"])
                rec.update(minutes=r.minutes, aces=r[pre + "ace"], double_faults=r[pre + "df"], service_points=r[pre + "svpt"],
                           first_serves_in=r[pre + "1stIn"], first_serve_points_won=r[pre + "1stWon"], second_serve_points_won=r[pre + "2ndWon"],
                           service_games=r[pre + "SvGms"], bp_saved=r[pre + "bpSaved"], bp_faced=r[pre + "bpFaced"])
            rows.append(rec)
    long = pd.DataFrame(rows)
    for c in TML_STATS:
        long[c] = pd.to_numeric(long.get(c), errors="coerce")
    meta = dict(source_name="TML-Database (Tennismylife) ATP tour-level singles, tml_matches.csv.gz",
                provenance="tennis_r2/data/tml_matches.csv.gz; year = year of tourney_date (tournament start); dedupe key tourney_id+match_num+winner_id+loser_id; "
                           "singles only; ends 2026-01-21 (TML stopped updating)",
                counts=dict(raw_matches=raw, undated_excluded=und, after_cutoff_excluded=late, before_2021_excluded=early, duplicates_dropped=dup))
    return aggregate(long, TML_STATS, "tml", info, meta)


# ====================================================================== WTA official API (singles / doubles / mixed, main + qualifying)
WTA_STATS = ["minutes", "aces", "double_faults", "service_points", "first_serve_points_played", "first_serve_points_won", "service_points_won",
             "service_games", "first_serve_points_lost", "bp_opportunities", "bp_converted", "total_points_won", "bp_faced_from_opp_side", "bp_saved_from_opp_side"]
WTA_FORMAT = {"S": "singles", "D": "doubles", "X": "mixed"}
WTA_ROUND = {"M": "main", "Q": "qualifying", "X": "main"}


def build_wta(info):
    m = pd.read_csv(os.path.join(R2, "wta_matches.csv.gz"), low_memory=False)
    s = pd.read_csv(os.path.join(R2, "wta_match_stats.csv.gz"), low_memory=False)
    tt = pd.read_csv(os.path.join(R2, "wta_tournaments.csv"), low_memory=False).drop_duplicates(["tournament_group_id", "year"])
    raw = len(m)
    m["date"] = m.match_time_stamp.str[:10]
    und = int(m.date.isna().sum())
    late = int((m.date > CUTOFF).sum())
    early = int((m.date < FIRST).sum())
    notfinal = int((m.match_state != "F").sum())
    m = m[m.date.notna() & (m.date <= CUTOFF) & (m.date >= FIRST) & (m.match_state == "F")]
    K = ["tournament_group_id", "tournament_year", "event_id", "match_id"]
    dup = int(m.duplicated(K).sum())
    m = m.drop_duplicates(K)
    m = m.merge(tt[["tournament_group_id", "year", "level", "surface"]].rename(columns={"year": "tournament_year"}), on=["tournament_group_id", "tournament_year"], how="left")
    # match stats (whole match = set_num 0), side A / B
    s0 = s[s.set_num == 0].drop_duplicates(K + ["side"])
    cols = {"aces": "aces", "dblflt": "double_faults", "totservplayed": "service_points", "ptsplayed1stserv": "first_serve_points_played",
            "ptswon1stserv": "first_serve_points_won", "ptstotwonserv": "service_points_won", "servgamesplayed": "service_games",
            "pts1stservlost": "first_serve_points_lost", "breakptsplayed": "bp_opportunities", "breakptsconv": "bp_converted", "totptswon": "total_points_won"}
    sa = s0[s0.side == "A"].set_index(K)[list(cols)].rename(columns=cols).add_prefix("A_")
    sb = s0[s0.side == "B"].set_index(K)[list(cols)].rename(columns=cols).add_prefix("B_")
    m = m.merge(sa, left_on=K, right_index=True, how="left").merge(sb, left_on=K, right_index=True, how="left")
    rows = []
    for _, r in m.iterrows():
        w = r.winner
        wside = "A" if w in (2, 4, 6) else ("B" if w in (3, 5, 7) else None)
        wo = w in (6, 7)
        ret = w in (4, 5)
        fmt = WTA_FORMAT.get(r.draw_match_type, "other")
        lvl = str(r.level)
        comp = f"{lvl if lvl.startswith('WTA') else 'WTA ' + lvl} {fmt} {WTA_ROUND.get(r.draw_level_type, 'main')}"
        surf = r.surface if isinstance(r.surface, str) else "unknown"
        sa_w = sb_w = ga = gb = 0
        for i in range(1, 6):
            a, b = r[f"score_set{i}_a"], r[f"score_set{i}_b"]
            if pd.notna(a) and pd.notna(b):
                wset = set_winner(a, b)
                sa_w += wset == 1
                sb_w += wset == -1
                ga += a
                gb += b
        mins = round(minutes_from_hms(r.match_time_total), 2)
        for side in ("A", "B"):
            opp = "B" if side == "A" else "A"
            ids = [(r[f"player_id_{side.lower()}"], r[f"player_name_first_{side.lower()}"], r[f"player_name_last_{side.lower()}"])]
            if fmt != "singles":
                ids.append((r[f"player_id_{side.lower()}2"], r[f"player_name_first_{side.lower()}2"], r[f"player_name_last_{side.lower()}2"]))
            for pid, fn, ln in ids:
                if pd.isna(pid):
                    continue
                pid = str(int(pid)) if isinstance(pid, (int, float, np.floating)) else str(pid)
                rec = dict(competition=comp, year=int(r.date[:4]), surface=surf, source_player_id=pid, player_name=f"{fn} {ln}".strip(), date=r.date,
                           match_key="|".join(str(r[k]) for k in K), played=(wside is not None) and not wo,
                           won=(wside == side) and not wo, lost=(wside == opp) and not wo,
                           wo_win=wo and wside == side, wo_loss=wo and wside == opp,
                           ret_loss=ret and wside == opp, ret_win=ret and wside == side)
                if wside is not None and not wo:
                    sw, sl = (sa_w, sb_w) if side == "A" else (sb_w, sa_w)
                    gw, gl = (ga, gb) if side == "A" else (gb, ga)
                    rec.update(sets_w=sw, sets_l=sl, games_w=gw, games_l=gl, minutes=mins)
                    for c in cols.values():
                        rec[c] = r[f"{side}_{c}"]
                    oo, op_ = r[f"{opp}_bp_opportunities"], r[f"{opp}_bp_converted"]
                    rec["bp_faced_from_opp_side"] = oo
                    rec["bp_saved_from_opp_side"] = oo - op_ if pd.notna(oo) and pd.notna(op_) else np.nan
                rows.append(rec)
    long = pd.DataFrame(rows)
    for c in WTA_STATS:
        long[c] = pd.to_numeric(long.get(c), errors="coerce")
    # a match with no stats rows: minutes alone must not make has_stats true
    nostat = long[[c for c in WTA_STATS if c != "minutes"]].isna().all(axis=1)
    long.loc[nostat, "minutes"] = np.nan
    meta = dict(source_name="WTA official API api.wtatennis.com (wta_matches + wta_match_stats + wta_tournaments)",
                provenance="tennis_r2/data/wta_*.csv.gz; date = match_time_stamp (UTC) of the match list; level/surface from wta_tournaments; "
                           "winner code 2/4/6 = side A, 3/5/7 = side B (4/5 retirement, 6/7 walkover); doubles/mixed stats are team stats given to both partners; "
                           "bp_faced/bp_saved taken from the opposing side's break-point opportunities/conversions in the same match; Grand Slam matches exist only for 2025-2026",
                counts=dict(raw_matches=raw, undated_excluded=und, after_cutoff_excluded=late, before_2021_excluded=early, not_final_state_excluded=notfinal, duplicates_dropped=dup))
    return aggregate(long, WTA_STATS, "wta_api", info, meta)


# ====================================================================== Match Charting Project (charted subset, names only)
MCP_COLS = {"serve_pts": "service_points", "aces": "aces", "dfs": "double_faults", "first_in": "first_serves_in", "first_won": "first_serve_points_won",
            "second_in": "second_serves_in", "second_won": "second_serve_points_won", "bk_pts": "bp_faced", "bp_saved": "bp_saved",
            "return_pts": "return_points", "return_pts_won": "return_points_won", "winners": "winners", "winners_fh": "winners_fh",
            "winners_bh": "winners_bh", "unforced": "unforced_errors", "unforced_fh": "unforced_fh", "unforced_bh": "unforced_bh"}
MCP_STATS = list(MCP_COLS.values())


def build_mcp(info):
    mm = pd.read_csv(os.path.join(R2, "mcp_matches.csv.gz"), low_memory=False)
    o = pd.read_csv(os.path.join(R2, "mcp_stats_Overview.csv.gz"), low_memory=False)
    o = o[o["set"] == "Total"]
    raw = len(o)
    mm = mm.drop_duplicates(["tour", "match_id"])
    mm["date"] = pd.to_datetime(mm.Date.astype("Int64").astype(str), format="%Y%m%d", errors="coerce").dt.strftime("%Y-%m-%d")
    o = o.merge(mm[["tour", "match_id", "date", "Surface", "Tournament"]], on=["tour", "match_id"], how="left")
    und = int(o.date.isna().sum())
    late = int((o.date > CUTOFF).sum())
    early = int((o.date < FIRST).sum())
    o = o[o.date.notna() & (o.date <= CUTOFF) & (o.date >= FIRST)]
    dup = int(o.duplicated(["tour", "match_id", "player"]).sum())
    o = o.drop_duplicates(["tour", "match_id", "player"])
    long = pd.DataFrame(dict(competition="MCP charted " + o.tour + " singles", year=o.date.str[:4].astype(int),
                             surface=o.Surface.fillna("unknown"), source_player_id=o.player, player_name=o.player, date=o.date,
                             match_key=o.tour + "|" + o.match_id, played=True, won=np.nan, lost=np.nan, wo_win=0, wo_loss=0, ret_loss=0, ret_win=0))
    for src, dst in MCP_COLS.items():
        long[dst] = pd.to_numeric(o[src], errors="coerce").values
    long["charted_matches"] = 1
    long = long.reset_index(drop=True)
    meta = dict(source_name="Match Charting Project (Jeff Sackmann) mcp_matches + mcp_stats_Overview, Total rows",
                provenance="tennis_r2/data/mcp_*.csv.gz; crowd-charted subset only (not all matches); no winner/score in the source so matches_won/lost, sets and games are blank; "
                           "doubles not present; player = name as typed (no ids); year from match Date; dedupe tour+match_id+player; 2021+ only",
                results=False, counts=dict(raw_total_rows=raw, undated_excluded=und, after_cutoff_excluded=late, before_2021_excluded=early, duplicates_dropped=dup))
    return aggregate(long, MCP_STATS, "mcp", info, meta)


# ====================================================================== Grand Slam 2026 official feeds (singles, with stats)
SLAM_SURFACE = {"us_open": "Hard", "wimbledon": "Grass", "roland_garros": "Clay"}
SLAM_NAME = {"us_open": "US Open", "wimbledon": "Wimbledon", "roland_garros": "Roland-Garros"}
SLAM_STATS = ["aces", "double_faults", "service_points", "service_points_won", "first_serves_in", "first_serve_points_won", "second_serve_points_played",
              "second_serve_points_won", "service_games", "bp_opportunities", "bp_converted", "net_approaches", "net_points_won", "winners",
              "unforced_errors", "return_points_played", "return_points_won", "total_points_won", "bp_faced_from_opp_side", "bp_saved_from_opp_side"]
IBM_MAP = {("base_stats", "t_ace"): "aces", ("base_stats", "df"): "double_faults", ("base_stats", "t_f_srv"): "first_serves_attempted",
           ("base_stats", "t_f_srv_in"): "first_serves_in", ("base_stats", "t_f_srv_w"): "first_serve_points_won",
           ("base_stats", "t_s_srv"): "second_serve_points_played", ("base_stats", "t_s_srv_w"): "second_serve_points_won",
           ("base_stats", "t_bp"): "bp_opportunities", ("base_stats", "t_bp_w"): "bp_converted", ("base_stats", "t_na"): "net_approaches",
           ("base_stats", "t_np_w"): "net_points_won", ("base_stats", "t_w"): "winners", ("base_stats", "t_ue"): "unforced_errors",
           ("serve_stats", "t_p"): "service_points", ("serve_stats", "t_p_w"): "service_points_won", ("serve_stats", "t_gms"): "service_games",
           ("return_stats", "t_rtn_p"): "return_points_played", ("return_stats", "t_rtn_p_w"): "return_points_won"}


def frac(v):
    m = re.match(r"^\s*(\d+)\s*/\s*(\d+)", str(v))
    return (int(m.group(1)), int(m.group(2))) if m else (np.nan, np.nan)


def slam_stats():
    out = {}
    for t in ("usopen", "wimbledon"):
        s = pd.read_csv(os.path.join(R2, f"{t}2026_match_stats.csv.gz"), low_memory=False, dtype={"value": str})
        s = s[s.scope == "match"]
        for (g, st), name in IBM_MAP.items():
            x = s[(s.stat_group == g) & (s.stat == st)]
            for mid, tn, v, tour in zip(x.match_id, x.team_no, x.value, x.tournament):
                out.setdefault((tour, str(mid), int(tn)), {})[name] = pd.to_numeric(v, errors="coerce")
    s = pd.read_csv(os.path.join(R2, "rolandgarros2026_match_stats.csv.gz"), low_memory=False, dtype={"value": str, "match_id": str})
    s = s[s.scope == "match"]
    for mid, tn, st, v, tour in zip(s.match_id, s.team_no, s.stat, s.value, s.tournament):
        d = out.setdefault((tour, str(mid), int(tn)), {})
        if st in ("aces", "double_faults", "total_points_won", "unforced_errors", "winners"):
            d[{"aces": "aces", "double_faults": "double_faults", "total_points_won": "total_points_won",
               "unforced_errors": "unforced_errors", "winners": "winners"}[st]] = pd.to_numeric(v, errors="coerce")
        elif st == "break_point":
            d["bp_converted"], d["bp_opportunities"] = frac(v)
        elif st == "first_serve_rate_in":
            d["first_serves_in"], d["first_serves_attempted"] = frac(v)
        elif st == "net_points_won":
            d["net_points_won"], d["net_approaches"] = frac(v)
        elif st == "return_points":
            d["return_points_won"], d["return_points_played"] = frac(v)
        elif st == "win_rate_on_first_serve":
            d["first_serve_points_won"], _ = frac(v)
        elif st == "win_rate_on_second_serve":
            d["second_serve_points_won"], d["second_serve_points_played"] = frac(v)
    for d in out.values():
        if pd.notna(d.get("first_serves_attempted")) and pd.notna(d.get("second_serve_points_played", np.nan)) or "first_serves_attempted" in d:
            d.setdefault("service_points", d.get("first_serves_attempted", np.nan))
        if "service_points_won" not in d and pd.notna(d.get("first_serve_points_won", np.nan)) and pd.notna(d.get("second_serve_points_won", np.nan)):
            d["service_points_won"] = d["first_serve_points_won"] + d["second_serve_points_won"]
    return out


def slam_rows(m, tournament, stats, with_stats, doubles_feed=False):
    rows = []
    for _, r in m.iterrows():
        status = str(r.status)
        wo = status.lower() in ("walkover", "w/o")
        ret = status.lower() == "retired"
        ev = r.event_name
        fmt = "doubles" if "doubles" in ev.lower() else "singles"
        if "mixed" in ev.lower():
            fmt = "mixed doubles"
        comp = f"{SLAM_NAME[tournament]} {ev}"
        wn = r.winner
        sets = {}
        gam = {}
        calc = {1: 0, 2: 0}
        for i in range(1, 6):
            a, b = r.get(f"set{i}_t1_games"), r.get(f"set{i}_t2_games")
            if pd.notna(a) and pd.notna(b):
                w_ = set_winner(a, b)
                if w_ == 1:
                    calc[1] += 1
                elif w_ == -1:
                    calc[2] += 1
        for tm in (1, 2):
            sets[tm] = pd.to_numeric(r.get(f"team{tm}_total_sets_won"), errors="coerce")
            if pd.isna(sets[tm]):
                sets[tm] = calc[tm]   # Roland-Garros feed has no total-sets field: completed sets counted from the set scores
            g = 0.0
            for i in range(1, 6):
                a, b = r.get(f"set{i}_t1_games"), r.get(f"set{i}_t2_games")
                if pd.notna(a) and pd.notna(b):
                    mtb = pd.notna(r.get(f"set{i}_match_tiebreak"))
                    if max(a, b) >= 10:   # match tie-break entered as a set by the schedule feed
                        mtb = True
                    if not mtb:
                        g += (a if tm == 1 else b)
            gam[tm] = g
        for tm in (1, 2):
            op = 2 if tm == 1 else 1
            players = []
            if doubles_feed:
                for p in ("a", "b"):
                    pid = r.get(f"team{tm}_player_{p}_id")
                    if pd.notna(pid):
                        players.append((str(pid), f"{r.get(f'team{tm}_player_{p}_first')} {r.get(f'team{tm}_player_{p}_last')}"))
            else:
                players.append((str(r[f"team{tm}_player_id"]), f"{r[f'team{tm}_first_name']} {r[f'team{tm}_last_name']}"))
            for pid, nm in players:
                won = (wn == tm) and not wo
                rec = dict(competition=comp, year=int(r.match_date[:4]), surface=SLAM_SURFACE[tournament], source_player_id=pid, player_name=nm,
                           date=r.match_date, match_key=f"{tournament}|{r.match_id}|{ev}", played=not wo, won=won, lost=(wn == op) and not wo,
                           wo_win=wo and wn == tm, wo_loss=wo and wn == op, ret_loss=ret and wn == op, ret_win=ret and wn == tm)
                if not wo:
                    rec.update(sets_w=sets[tm], sets_l=sets[op], games_w=gam[tm], games_l=gam[op])
                    if with_stats:
                        mine = stats.get((tournament, str(r.match_id), tm), {})
                        theirs = stats.get((tournament, str(r.match_id), op), {})
                        for c in SLAM_STATS:
                            if c in mine:
                                rec[c] = mine[c]
                        o_, c_ = theirs.get("bp_opportunities", np.nan), theirs.get("bp_converted", np.nan)
                        rec["bp_faced_from_opp_side"] = o_
                        rec["bp_saved_from_opp_side"] = o_ - c_ if pd.notna(o_) and pd.notna(c_) else np.nan
                rows.append(rec)
    return rows


def build_slams(info):
    stats = slam_stats()
    rows = []
    raw = und = late = early = 0
    for t, f in (("us_open", "usopen"), ("wimbledon", "wimbledon"), ("roland_garros", "rolandgarros")):
        m = pd.read_csv(os.path.join(R2, f"{f}2026_matches.csv"), low_memory=False)
        raw += len(m)
        und += int(m.match_date.isna().sum())
        late += int((m.match_date > CUTOFF).sum())
        early += int((m.match_date < FIRST).sum())
        m = m[m.match_date.notna() & (m.match_date <= CUTOFF) & (m.match_date >= FIRST)]
        for c in ("set1_match_tiebreak", "set2_match_tiebreak", "set3_match_tiebreak", "set4_match_tiebreak", "set5_match_tiebreak"):
            if c not in m:
                m[c] = np.nan
        rows += slam_rows(m, t, stats, True)
    long = pd.DataFrame(rows)
    for c in SLAM_STATS:
        long[c] = pd.to_numeric(long.get(c), errors="coerce")
    meta = dict(source_name="Grand Slam 2026 official match feeds (usopen.org, wimbledon.com IBM feeds; rolandgarros.com pages): slams2026 matches + match_stats",
                provenance="tennis_r2/data/{usopen,wimbledon,rolandgarros}2026_matches.csv + *_match_stats.csv.gz (scope=match rows); every singles event in the feeds "
                           "(main, qualifying, junior, wheelchair, quad, exhibition) as separate competitions; sets = feed's total sets won (match tie-break not a set); "
                           "games exclude match tie-break pseudo-sets; surface fixed per slam (Hard/Grass/Clay); doubles are in slams2026_dayfeed (results only)",
                counts=dict(raw_matches=raw, undated_excluded=und, after_cutoff_excluded=late, before_2021_excluded=early))
    return aggregate(long, SLAM_STATS, "slams2026", info, meta)


def build_dayfeed(info):
    dm = pd.read_csv(os.path.join(R2, "slams2026_day_feed_matches.csv"), low_memory=False)
    raw = len(dm)
    und = int(dm.match_date.isna().sum())
    late = int((dm.match_date > CUTOFF).sum())
    dm = dm[dm.match_date.notna() & (dm.match_date <= CUTOFF)]
    dup = int(dm.duplicated(["tournament", "match_id", "event_name"]).sum())
    dm = dm.drop_duplicates(["tournament", "match_id", "event_name"])
    for i in range(1, 6):
        if f"set{i}_match_tiebreak" not in dm:
            dm[f"set{i}_match_tiebreak"] = np.nan
    rows = []
    for t in ("us_open", "wimbledon"):
        x = dm[dm.tournament == t]
        rows += slam_rows(x[x.event_name.str.contains("Doubles", case=False)], t, {}, False, doubles_feed=True)
        rows += slam_rows(x[~x.event_name.str.contains("Doubles", case=False)].rename(
            columns={"team1_player_a_id": "team1_player_id", "team2_player_a_id": "team2_player_id", "team1_player_a_first": "team1_first_name",
                     "team1_player_a_last": "team1_last_name", "team2_player_a_first": "team2_first_name", "team2_player_a_last": "team2_last_name"}),
                          t, {}, False)
    long = pd.DataFrame(rows)
    meta = dict(source_name="US Open / Wimbledon 2026 official day feeds (slams2026_day_feed_matches): results only, singles + doubles + mixed",
                provenance="tennis_r2/data/slams2026_day_feed_matches.csv; NO serve/return stats (results, sets, games only); overlaps with slams2026 singles table (same matches); "
                           "Roland-Garros not in the day feed; sets = feed's total sets won; games exclude match tie-break pseudo-sets",
                counts=dict(raw_matches=raw, undated_excluded=und, after_cutoff_excluded=late, duplicates_dropped=dup))
    return aggregate(long, [], "slams2026_dayfeed", info, meta)


# ====================================================================== TennisExplorer results (no per-match stats)
def te_rows(df, comp_of, a="winner", b="loser", by_sets=False):
    rows = []
    parsed = [parse_score(s) for s in df.score]
    for (_, r), p in zip(df.iterrows(), parsed):
        if by_sets:
            s1, s2 = r.side1_sets, r.side2_sets
            if pd.isna(s1) or pd.isna(s2) or s1 == s2:
                unresolved = True
            else:
                unresolved = False
            wside = 1 if (not unresolved and s1 > s2) else 2
            ids = {1: (r.side1_id, r.side1_name), 2: (r.side2_id, r.side2_name)}
            win, los = ids[wside], ids[3 - wside]
            sw, sl = (s1, s2) if wside == 1 else (s2, s1)
        else:
            win, los = (r.winner_id, r.winner_name), (r.loser_id, r.loser_name)
            sw, sl = r.winner_sets, r.loser_sets
            unresolved = False
        status = str(r.status)
        wo = ("walkover" in status and "incomplete" not in status) or (isinstance(r.score, str) and ("w/o" in r.score.lower())) or unresolved
        # side1/side2 results with no score: not played
        if not isinstance(r.score, str) or not r.score.strip():
            wo = True
        ret = "retirement" in status or p["kind"] == "retired"
        comp, surf = comp_of(r)
        for who, me, opp_sets, my_sets, gw, gl in (("w", win, sl, sw, p["games_w"], p["games_l"]), ("l", los, sw, sl, p["games_l"], p["games_w"])):
            rows.append(dict(competition=comp, year=int(r.date[:4]), surface=surf, source_player_id=me[0], player_name=me[1], date=r.date,
                             match_key=str(r.match_id), played=not wo, won=(who == "w") and not wo, lost=(who == "l") and not wo,
                             wo_win=wo and who == "w", wo_loss=wo and who == "l", ret_loss=ret and who == "l" and not wo, ret_win=ret and who == "w" and not wo,
                             sets_w=np.nan if wo else my_sets, sets_l=np.nan if wo else opp_sets,
                             games_w=np.nan if wo else gw, games_l=np.nan if wo else gl))
    return rows


def build_te_round1(info):
    m = pd.read_csv(os.path.join(R1, "matches.csv"), low_memory=False)
    raw = len(m)
    und = int(m.date.isna().sum())
    late = int((m.date > CUTOFF).sum())
    early = int((m.date < FIRST).sum())
    m = m[m.date.notna() & (m.date <= CUTOFF) & (m.date >= FIRST)]
    dup = int(m.duplicated("match_id").sum())
    m = m.drop_duplicates("match_id")
    rows = te_rows(m, lambda r: (f"TE {r.tour} {str(r.tier).replace(' (inferred)', '')} singles", r.surface))
    long = pd.DataFrame(rows)
    meta = dict(source_name="TennisExplorer round-one results (tennis/data/matches.csv): ATP/WTA tour-level singles, results only",
                provenance="tennis/data/matches.csv; NO per-match serve/return stats in this source; player id = TennisExplorer slug; sets = source winner_sets/loser_sets "
                           "(inferred 1-0 for retirements); games parsed from score; status walkover_or_unplayed = not played; tier labelled '(inferred)' by the downloader",
                counts=dict(raw_matches=raw, undated_excluded=und, after_cutoff_excluded=late, before_2021_excluded=early, duplicates_dropped=dup))
    return aggregate(long, [], "te_round1", info, meta)


def build_te_lower(info):
    import glob
    fs = sorted(glob.glob(os.path.join(R2, "te_lower_matches_20*.csv")))
    m = pd.concat([pd.read_csv(f, low_memory=False) for f in fs], ignore_index=True)
    raw = len(m)
    und = int(m.date.isna().sum())
    late = int((m.date > CUTOFF).sum())
    early = int((m.date < FIRST).sum())
    m = m[m.date.notna() & (m.date <= CUTOFF) & (m.date >= FIRST)]
    dup = int(m.duplicated("match_id").sum())
    m = m.drop_duplicates("match_id")
    rows = te_rows(m, lambda r: (f"TE {r.tour} {str(r.competition_class).split(' (')[0]} singles", "unknown"), by_sets=True)
    long = pd.DataFrame(rows)
    meta = dict(source_name="TennisExplorer lower tiers (te_lower_matches_2021..2026): ATP Challenger, WTA 125, ITF women, Davis Cup, BJK Cup, United Cup, exhibitions - results only",
                provenance="tennis_r2/data/te_lower_matches_<year>.csv; NO per-match stats; surface not in source ('unknown'); player id = TennisExplorer slug (can be a bare surname, "
                           "so different players may share an id); winner = side with more sets (ties/missing sets and no-score rows count as not played); date after 2026-12-09 excluded",
                counts=dict(raw_matches=raw, undated_excluded=und, after_cutoff_excluded=late, before_2021_excluded=early, duplicates_dropped=dup))
    return aggregate(long, [], "te_lower", info, meta)


def main():
    os.makedirs(os.path.join(OUT, "data"), exist_ok=True)
    info = {}
    keep = os.environ.get("ONLY")
    for name, fn in (("tml", build_tml), ("wta_api", build_wta), ("mcp", build_mcp), ("slams2026", build_slams),
                     ("slams2026_dayfeed", build_dayfeed), ("te_round1", build_te_round1), ("te_lower", build_te_lower)):
        if keep and name not in keep.split(","):
            continue
        print("building", name, flush=True)
        fn(info)
    path = os.path.join(OUT, "data", "_build_info.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    old.update(info)
    json.dump(old, open(path, "w"), indent=1, default=str)
    print(json.dumps(info, indent=1, default=str))


if __name__ == "__main__":
    main()
