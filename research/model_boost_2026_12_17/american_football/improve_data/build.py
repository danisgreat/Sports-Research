"""Build the private clean tables of the American football DATA improvement round (18 Dec 2026). No network.

    python build.py cfb_qb       college starting QB per team-game (cfbfastR play-level passer identities)
    python build.py cfb_absent   college key skill players absent (ex-post proxy for the availability report)
    python build.py nfl_inj      NFL injury-report statuses joined to recent snap shares (nflverse)
    python build.py openers      opening/closing lines and prices with timestamps (ESPN core API; private)
    python build.py venue        college venue / neutral-site cross-check (ESPN games table vs cfbfastR schedules)
    python build.py weather      NFL kick-off weather forecasts (Open-Meteo previous-runs / historical-forecast)
    python build.py cfl_po       CFL playoff games 2021-2026 (Wikipedia)

Tables are written to ~/sports_private_data/model_boost_2026_12_17/american_football/improve_data/tables/.
"""
from __future__ import annotations

import glob
import json
import os
import sys

import numpy as np
import pandas as pd

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/american_football/improve_data")
RAW = os.path.join(PRIV, "raw")
TAB = os.path.join(PRIV, "tables")
BOOST = os.path.dirname(PRIV)
os.makedirs(TAB, exist_ok=True)

PASS_COLS = [("completion_player_id", "completion_player"), ("incompletion_player_id", "incompletion_player"),
             ("interception_thrown_player_id", "interception_thrown_player"),
             ("sack_taken_player_id", "sack_taken_player")]


def _sched():
    s = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(RAW, "cfbr_sched", "*.parquet")))])
    return s.drop_duplicates("game_id", keep="last")


def _roster_pos():
    r = pd.concat([pd.read_parquet(f, columns=["athlete_id", "position", "season"])
                   for f in sorted(glob.glob(os.path.join(RAW, "cfbr_rosters", "*.parquet")))])
    r["athlete_id"] = pd.to_numeric(r.athlete_id, errors="coerce")
    return r.dropna(subset=["athlete_id"]).drop_duplicates(["athlete_id", "season"], keep="last")


def cfb_qb():
    """One row per (game_id, team): the de-facto starting QB = the passer of the team's first dropback among players
    who are listed at QB on that season's roster or who took >= 25% of the team's dropbacks; plus the game's primary
    passer (most dropbacks). Dropback = completion, incompletion, interception thrown or sack taken."""
    sched = _sched()
    pos = _roster_pos()
    out = []
    for f in sorted(glob.glob(os.path.join(RAW, "cfbr_ps", "player_stats_*.parquet"))):
        cols = ["game_id", "season", "week", "team", "play_id", "period", "clock_minutes", "clock_seconds",
                "completion_yds", "touchdown_player_id"] + [c for pair in PASS_COLS for c in pair]
        d = pd.read_parquet(f, columns=cols)
        parts = []
        for cid, cname in PASS_COLS:
            x = d[d[cid].notna()][["game_id", "season", "week", "team", "play_id", "period", "clock_minutes",
                                   "clock_seconds", cid, cname, "completion_yds", "touchdown_player_id"]]
            x = x.rename(columns={cid: "pid", cname: "pname"}).assign(kind=cid.split("_player")[0])
            parts.append(x)
        p = pd.concat(parts)
        p["pid"] = p.pid.astype("int64")
        p["play_n"] = pd.to_numeric(p.play_id, errors="coerce")
        p = p.drop_duplicates(["game_id", "play_id", "pid", "kind"])
        p["yds"] = np.where(p.kind == "completion", p.completion_yds.fillna(0), 0.0)
        p["int"] = (p.kind == "interception_thrown").astype(int)
        p["sack"] = (p.kind == "sack_taken").astype(int)
        p["td"] = ((p.kind == "completion") & (pd.to_numeric(p.touchdown_player_id, errors="coerce").notna())).astype(int)
        agg = p.groupby(["game_id", "season", "week", "team", "pid"]).agg(
            pname=("pname", "first"), db=("pid", "size"), first_play=("play_n", "min"), yds=("yds", "sum"),
            ints=("int", "sum"), sacks=("sack", "sum"), tds=("td", "sum")).reset_index()
        season = int(agg.season.iloc[0])
        ps = pos[pos.season == season].set_index("athlete_id").position
        agg["pos"] = agg.pid.map(ps)
        tot = agg.groupby(["game_id", "team"]).db.transform("sum")
        agg["share"] = agg.db / tot
        agg["team_db"] = tot
        agg["cand"] = agg.pos.eq("QB") | (agg.share >= 0.25)
        for (gid, team), grp in agg.groupby(["game_id", "team"]):
            prim = grp.sort_values(["db", "first_play"], ascending=[False, True]).iloc[0]
            c = grp[grp.cand]
            st = c.sort_values("first_play").iloc[0] if len(c) else prim
            out.append(dict(game_id=gid, season=season, week=int(grp.week.iloc[0]), team=team,
                            starter_id=int(st.pid), starter_name=st.pname, starter_pos=st.pos,
                            starter_db=int(st.db), starter_share=float(st.share), starter_yds=float(st.yds),
                            starter_int=int(st.ints), starter_sacks=int(st.sacks), starter_td=int(st.tds),
                            primary_id=int(prim.pid), primary_name=prim.pname, team_db=int(st.team_db),
                            team_yds=float(grp.yds.sum()), team_int=int(grp.ints.sum()), team_td=int(grp.tds.sum()),
                            team_sacks=int(grp.sacks.sum()), n_passers=len(grp),
                            method="first_QB_dropback" if len(c) else "primary_fallback"))
        print(f, len(out), flush=True)
    q = pd.DataFrame(out)
    # side and ESPN team id from the cfbfastR schedule (same ESPN game ids)
    s = sched[["game_id", "start_date", "home_team", "home_id", "away_team", "away_id"]]
    q = q.merge(s, on="game_id", how="left")
    q["side"] = np.where(q.team == q.home_team, "home", np.where(q.team == q.away_team, "away", None))
    q["team_id"] = np.where(q.side == "home", q.home_id, np.where(q.side == "away", q.away_id, np.nan))
    q = q.drop(columns=["home_team", "home_id", "away_team", "away_id"])
    # games the cfbfastR schedule lacks (most of 2026): team name -> ESPN id from every schedule year, then the side
    # from the games table (same ESPN game id)
    name_id = pd.concat([sched[["home_team", "home_id"]].set_axis(["t", "i"], axis=1),
                         sched[["away_team", "away_id"]].set_axis(["t", "i"], axis=1)]).dropna()
    name_id = name_id.groupby("t").i.agg(lambda x: x.value_counts().index[0])
    g = pd.read_csv(os.path.join(BOOST, "tables", "games.csv"), low_memory=False)
    g = g[g.source_ref.astype(str).str.startswith("espn:")]
    g = g.assign(game_id=g.source_ref.str[5:].astype("int64")).drop_duplicates("game_id").set_index("game_id")
    miss = q.side.isna()
    tid = q.loc[miss, "team"].map(name_id)
    hid = q.loc[miss, "game_id"].map(g.home).str[1:].astype(float)
    aid = q.loc[miss, "game_id"].map(g.away).str[1:].astype(float)
    q.loc[miss, "side"] = np.where(tid == hid, "home", np.where(tid == aid, "away", None))
    q.loc[miss, "team_id"] = np.where(q.loc[miss, "side"].notna(), tid, np.nan)
    q.loc[miss, "start_date"] = q.loc[miss, "game_id"].map(g.date)
    q["side_src"] = np.where(miss, "name_map+games_table", "cfbfastR_schedule")
    q.to_parquet(os.path.join(TAB, "cfb_qb_starts.parquet"), index=False)
    print(q.shape, q.side.isna().mean(), q.method.value_counts().to_dict())


def nfl_inj():
    """Per (nflverse game_id, team): snap-weighted injury-report absences known before kick-off. A player's usual role =
    mean offense/defense snap share over his last 4 appearances before the game (any team, seasons 2013+). Report
    statuses are the final weekly report (Friday; Saturday for Monday games): Out, Doubtful, Questionable."""
    inj = pd.concat([pd.read_csv(f, low_memory=False) for f in sorted(glob.glob(os.path.join(RAW, "nflv_injuries", "*.csv")))])
    snaps = pd.concat([pd.read_csv(f, low_memory=False) for f in sorted(glob.glob(os.path.join(RAW, "nflv_snaps", "*.csv")))
                       if os.path.getsize(f) > 1000])
    pl = pd.read_csv(os.path.join(RAW, "nflv_players", "players.csv"), low_memory=False)[["gsis_id", "pfr_id"]].dropna()
    pfr2gsis = pl.drop_duplicates("pfr_id").set_index("pfr_id").gsis_id
    snaps["gsis_id"] = snaps.pfr_player_id.map(pfr2gsis)
    snaps = snaps.sort_values(["season", "week"])
    snaps["ord"] = snaps.season * 100 + snaps.week
    g = snaps.groupby("pfr_player_id")
    for c in ("offense_pct", "defense_pct"):
        snaps[c + "_r4"] = g[c].transform(lambda v: v.shift(1).rolling(4, min_periods=1).mean())
    # role as of each (season, week): last row of the player strictly before that week -> use asof merge
    role = snaps[["gsis_id", "pfr_player_id", "ord", "offense_pct", "defense_pct"]].copy()
    role["r_off"] = g.offense_pct.transform(lambda v: v.rolling(4, min_periods=1).mean())
    role["r_def"] = g.defense_pct.transform(lambda v: v.rolling(4, min_periods=1).mean())
    role = role.dropna(subset=["gsis_id"]).sort_values("ord")
    inj = inj[inj.report_status.isin(["Out", "Doubtful", "Questionable"])].copy()
    inj["ord"] = inj.season * 100 + inj.week
    inj = inj.sort_values("ord")
    inj["ord_m1"] = inj.ord - 1
    m = pd.merge_asof(inj, role[["gsis_id", "ord", "r_off", "r_def"]].rename(columns={"ord": "role_ord"}),
                      left_on="ord_m1", right_on="role_ord", by="gsis_id", direction="backward")
    stale = (m.season * 100 - m.role_ord) > 200  # role older than about a season: ignore
    m.loc[stale | m.role_ord.isna(), ["r_off", "r_def"]] = 0.0
    m["w"] = m.report_status.map({"Out": 1.0, "Doubtful": 1.0, "Questionable": 0.0})
    m["q"] = m.report_status.eq("Questionable").astype(float)
    m["starter_off"] = (m.r_off >= 0.6).astype(float)
    m["starter_def"] = (m.r_def >= 0.6).astype(float)
    m["qb_out"] = (m.position.eq("QB") & (m.w == 1) & (m.r_off >= 0.6)).astype(float)
    agg = m.groupby(["season", "week", "game_type", "team"]).apply(lambda x: pd.Series(dict(
        out_off=(x.w * x.r_off).sum(), out_def=(x.w * x.r_def).sum(), q_off=(x.q * x.r_off).sum(),
        q_def=(x.q * x.r_def).sum(), out_starters_off=(x.w * x.starter_off).sum(),
        out_starters_def=(x.w * x.starter_def).sum(), out_qb=x.qb_out.max(), n_listed=len(x))), include_groups=False).reset_index()
    # attach to nflverse game ids
    nv = pd.read_csv(os.path.join(BOOST, "closing", "nflverse_games_full.csv"), low_memory=False)
    nv = nv[["game_id", "season", "week", "home_team", "away_team", "gameday"]]
    rows = []
    for side in ("home", "away"):
        x = nv.rename(columns={f"{side}_team": "team"})[["game_id", "season", "week", "team", "gameday"]].assign(side=side)
        rows.append(x)
    tg = pd.concat(rows)
    tg = tg.merge(agg.drop(columns="game_type"), on=["season", "week", "team"], how="left")
    have = inj.groupby("season").size()
    tg["report_season"] = tg.season.isin(have.index)
    for c in ("out_off", "out_def", "q_off", "q_def", "out_starters_off", "out_starters_def", "out_qb", "n_listed"):
        tg[c] = tg[c].where(tg.report_season, np.nan).fillna(0.0).where(tg.report_season)
    tg.to_parquet(os.path.join(TAB, "nfl_injury_games.parquet"), index=False)
    print(tg.groupby("season")[["out_off", "out_def", "q_off", "out_starters_off", "out_starters_def", "out_qb", "n_listed"]].mean().round(3).to_string())


def venue():
    """College venue / neutral-site table: the games table's neutral flag (ESPN neutralSite) against the cfbfastR
    (CFBD) schedule's neutral_site and venue; plus 'usual home venue' (the home team's most frequent venue in its
    earlier home games) so a non-neutral game away from the usual stadium can be flagged."""
    sched = _sched()
    g = pd.read_csv(os.path.join(BOOST, "tables", "games.csv"), low_memory=False)
    g = g[g.comp.isin(["NCAA FBS", "NCAA FCS", "NCAA D2/D3"]) & g.source_ref.astype(str).str.startswith("espn:")].copy()
    g["game_id"] = g.source_ref.str[5:].astype("int64")
    s = sched[["game_id", "neutral_site", "venue_id", "venue", "home_id", "away_id", "start_date"]]
    v = g[["game_id", "comp", "season", "date", "home", "away", "neutral", "stage"]].merge(s, on="game_id", how="left")
    v["espn_neutral"] = v.neutral.astype(bool)
    v["cfbd_neutral"] = v.neutral_site.astype("boolean")
    v["both"] = v.cfbd_neutral.notna()
    v["agree"] = np.where(v.both, v.espn_neutral == v.cfbd_neutral.fillna(False).astype(bool), np.nan)
    v["home_swapped"] = np.where(v.both, v.home.str[1:].astype(float) != v.home_id.astype(float), np.nan)
    v = v.sort_values(["date", "game_id"])
    # usual home venue from earlier non-neutral home games (CFBD venue ids)
    usual = {}
    out = []
    for r in v.itertuples():
        key = r.home
        hist = usual.get(key, {})
        uv = max(hist, key=hist.get) if hist else None
        out.append(uv)
        if r.venue_id == r.venue_id and not r.espn_neutral:
            hist[r.venue_id] = hist.get(r.venue_id, 0) + 1
            usual[key] = hist
    v["usual_venue_id"] = out
    v["at_usual_venue"] = np.where(v.venue_id.notna() & pd.notna(v.usual_venue_id),
                                   (v.venue_id == v.usual_venue_id).astype(float), np.nan)
    v = v.drop(columns=["neutral", "neutral_site"])
    v.to_parquet(os.path.join(TAB, "venue.parquet"), index=False)
    b = v[v.both]
    print("games", len(v), "with CFBD row", len(b), "neutral agree", round(b.agree.mean(), 4),
          "ESPN neutral", int(b.espn_neutral.sum()), "CFBD neutral", int(b.cfbd_neutral.sum()))
    print(b.groupby("season").agg(n=("agree", "size"), agree=("agree", "mean"), espn=("espn_neutral", "sum"),
                                  cfbd=("cfbd_neutral", "sum")).to_string())
    nn = v[(~v.espn_neutral) & (v.at_usual_venue == 0)]
    print("non-neutral games away from the home team's usual venue:", len(nn))
    print(nn[["date", "home", "away", "venue"]].tail(10).to_string())


def weather():
    """NFL kick-off weather FORECASTS (not observations) for outdoor/open games:
    - mos_d1: the latest GFS MOS run issued >= 24 h before kick-off (temperature F, wind mph, 6-h precip probability),
      interpolated to kick-off; mos_d0: the latest run issued >= 3 h before kick-off.
    - om_d1 / om_d2: Open-Meteo previous-runs forecast issued 1 / 2 days before (2024+), om_hist: Open-Meteo
      historical-forecast (stitched short-lead runs, 2022-2023). Only stadium-seasons fetched before the hosts
      answered 429 are present."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "edge"))
    from fetch_weather import kickoff_utc
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from fetch import MOS_STATION
    nv = pd.read_csv(os.path.join(BOOST, "closing", "nflverse_games_full.csv"), low_memory=False)
    nv = nv[(nv.season >= 2012) & nv.roof.isin(["outdoors", "open"]) & nv.home_score.notna()].copy()
    nv["kick"] = [kickoff_utc(a, b) for a, b in zip(nv.gameday, nv.gametime)]
    nv["kick"] = pd.to_datetime(nv.kick, utc=True)
    rows = []
    mos_cache = {}
    for r in nv.itertuples():
        st = MOS_STATION.get(r.stadium_id)
        row = dict(game_id=r.game_id, season=r.season, stadium_id=r.stadium_id, kick_utc=r.kick, nv_temp=r.temp,
                   nv_wind=r.wind)
        f = os.path.join(RAW, "mos", f"{st}_{r.season}.csv") if st else None
        if f and os.path.exists(f):
            if f not in mos_cache:
                m = pd.read_csv(f, low_memory=False)
                m["runtime"] = pd.to_datetime(m.runtime, utc=True, format="ISO8601")
                m["ftime"] = pd.to_datetime(m.ftime, utc=True, format="ISO8601")
                for c in ("tmp", "wsp", "p06"):
                    m[c] = pd.to_numeric(m[c], errors="coerce")
                mos_cache[f] = m
            m = mos_cache[f]
            for tag, lead in (("mos_d1", 24), ("mos_d0", 3)):
                runs = m.runtime[m.runtime <= r.kick - pd.Timedelta(hours=lead)]
                if runs.empty:
                    continue
                rt = runs.max()
                x = m[(m.runtime == rt)].sort_values("ftime")
                if x.empty or x.ftime.max() < r.kick or x.ftime.min() > r.kick:
                    continue
                t = (x.ftime - r.kick).dt.total_seconds().to_numpy() / 3600
                row[f"{tag}_lead_h"] = (r.kick - rt).total_seconds() / 3600
                row[f"{tag}_temp"] = float(np.interp(0, t, x.tmp.interpolate().to_numpy()))
                row[f"{tag}_wind"] = float(np.interp(0, t, x.wsp.interpolate().to_numpy())) * 1.15078  # kt -> mph
                p = x.dropna(subset=["p06"])
                row[f"{tag}_pop6"] = float(np.interp(0, (p.ftime - r.kick).dt.total_seconds().to_numpy() / 3600,
                                                     p.p06.to_numpy())) if len(p) else np.nan
        for tag, fname in (("om", f"prev_{r.stadium_id}_{r.season}.json"), ("om", f"hist_{r.stadium_id}_{r.season}.json")):
            fp = os.path.join(RAW, "openmeteo_fc", fname)
            if not os.path.exists(fp):
                continue
            h = json.load(open(fp)).get("hourly", {})
            if not h:
                continue
            tt = pd.to_datetime(pd.Series(h["time"]), utc=True)
            hrs = (tt - r.kick).dt.total_seconds().to_numpy() / 3600
            if hrs.min() > 0 or hrs.max() < 0:
                continue
            variants = (("om_d1", "_previous_day1"), ("om_d2", "_previous_day2")) if fname.startswith("prev") else (("om_hist", ""),)
            for vt, suf in variants:
                for var, nm in (("temperature_2m", "temp"), ("wind_speed_10m", "wind"), ("wind_gusts_10m", "gust"),
                                ("precipitation", "precip")):
                    vals = h.get(var + suf)
                    if vals is None:
                        continue
                    a = np.array([np.nan if v is None else v for v in vals], float)
                    if np.isfinite(a).sum() < 2:
                        continue
                    ok = np.isfinite(a)
                    row[f"{vt}_{nm}"] = float(np.interp(0, hrs[ok], a[ok]))
        rows.append(row)
    w = pd.DataFrame(rows)
    w.to_parquet(os.path.join(TAB, "weather_forecast.parquet"), index=False)
    cols = [c for c in w.columns if c.endswith(("_temp", "_wind"))]
    print(w[cols].notna().sum().to_string())
    out = []
    for c in cols:
        obs = "nv_temp" if c.endswith("temp") else "nv_wind"
        if c == obs:
            continue
        k = w[c].notna() & w[obs].notna()
        if k.sum() < 20:
            continue
        out.append(dict(forecast=c, observed=obs, games=int(k.sum()), corr=float(np.corrcoef(w[c][k], w[obs][k])[0, 1]),
                        mae=float((w[c][k] - w[obs][k]).abs().mean()), bias=float((w[c][k] - w[obs][k]).mean())))
    res = pd.DataFrame(out)
    res.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "weather_forecast_vs_observed.csv"),
               index=False)
    print(res.to_string())


def _am(x):
    """American odds string/number -> float (None if missing; 'EVEN' -> 100)."""
    if x is None:
        return np.nan
    if isinstance(x, (int, float)):
        return float(x)
    x = str(x).strip().upper()
    if x in ("EVEN", "EV", "PK", "PICK"):
        return 100.0 if x.startswith("EV") else 0.0
    try:
        return float(x.replace("+", ""))
    except ValueError:
        return np.nan


def _side(o, when):
    """(point spread, spread price, moneyline) for one team-odds block at 'open' / 'close'."""
    b = (o or {}).get(when) or {}
    ps = b.get("pointSpread") or {}
    sp = b.get("spread") or {}
    ml = b.get("moneyLine") or {}
    return _am(ps.get("american")), _am(sp.get("american")), _am(ml.get("american"))


def openers():
    """Opening and closing lines with prices, one row per (ESPN game, book), from the ESPN core API odds:
    - 2024-2026 (and wherever present): each book's 'open' and 'close' blocks (no posted time for the open);
    - NFL 2022: the teamrankings (id 1002) line-movement history with a timestamp for every line; the weekly opener is
      the first line posted within 8 days of kick-off, the look-ahead line is the first line of all.
    Spreads are from the home team's side (negative = home favoured). Raw prices stay private."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "edge"))
    from fetch_weather import kickoff_utc
    d = os.path.join(RAW, "espn_core_odds")
    nv = pd.read_csv(os.path.join(BOOST, "closing", "nflverse_games_full.csv"), low_memory=False)
    nv = nv[nv.espn.notna() & nv.gametime.notna()].copy()
    nv["espn"] = nv.espn.astype("int64")
    nv["kick"] = pd.to_datetime([kickoff_utc(a, b) for a, b in zip(nv.gameday, nv.gametime)], utc=True)
    kick = nv.set_index("espn").kick
    rows = []
    for f in sorted(glob.glob(os.path.join(d, "*.json"))):
        name = os.path.basename(f)[:-5]
        parts = name.split("_")
        lg, eid = parts[0], int(parts[1])
        js = json.load(open(f))
        if not js:
            continue
        if len(parts) == 2:  # odds list
            for it in js.get("items", []):
                prov = (it.get("provider") or {}).get("name")
                if prov is None or "Live" in prov:
                    continue
                h, a = it.get("homeTeamOdds") or {}, it.get("awayTeamOdds") or {}
                for when in ("open", "close"):
                    hs, hsp, hml = _side(h, when)
                    as_, asp, aml = _side(a, when)
                    tb = it.get(when) or {}
                    tot = _am((tb.get("total") or {}).get("american"))
                    ov = _am((tb.get("over") or {}).get("american"))
                    un = _am((tb.get("under") or {}).get("american"))
                    if all(np.isnan(v) for v in (hs, as_, tot, hml)):
                        continue
                    if np.isnan(hs) and not np.isnan(as_):
                        hs = -as_
                    rows.append(dict(league=lg, espn_id=eid, book=prov, kind=when, line_time=pd.NaT, spread_home=hs,
                                     spread_price_home=hsp, spread_price_away=asp, total=tot, over_price=ov,
                                     under_price=un, ml_home=hml, ml_away=aml, source="espn_core_odds"))
        else:  # NFL 2022 teamrankings movement: history/{0 ml, 1 spread, 2 total}
            h = int(parts[4])
            k = kick.get(eid)
            items = js.get("items", [])
            if k is None or not items:
                continue
            m = pd.DataFrame(items)
            m["t"] = pd.to_datetime(m.lineDate, utc=True, format="ISO8601")
            m = m[m.t < k].sort_values("t")
            if m.empty:
                continue
            week = m[m.t >= k - pd.Timedelta(days=8)]
            for when, x in (("lookahead", m.iloc[0]), ("open", week.iloc[0] if len(week) else None), ("close", m.iloc[-1])):
                if x is None:
                    continue
                r = dict(league=lg, espn_id=eid, book="teamrankings", kind=when, line_time=x.t, source="espn_core_movement",
                         hours_before=(k - x.t).total_seconds() / 3600)
                if h == 1:
                    r.update(spread_raw=x.line, spread_price_home=x.homeOdds, spread_price_away=x.awayOdds)
                elif h == 2:
                    r.update(total=x.line, over_price=x.overOdds, under_price=x.underOdds)
                else:
                    r.update(ml_home=x.homeOdds, ml_away=x.awayOdds)
                r["n_moves"] = len(m)
                rows.append(r)
    o = pd.DataFrame(rows)
    if "spread_raw" in o:
        # merge the three movement histories of a game into one row per (game, kind)
        mv = o[o.source == "espn_core_movement"]
        keep = ["league", "espn_id", "book", "kind", "source"]
        agg = mv.groupby(keep).agg({c: "first" for c in mv.columns if c not in keep}).reset_index()
        # sign of the movement 'line': calibrate against nflverse's closing spread (positive = home favoured)
        cl = agg[agg.kind == "close"].merge(nv[["espn", "spread_line"]], left_on="espn_id", right_on="espn")
        c = np.corrcoef(cl.spread_raw.astype(float), cl.spread_line.astype(float))[0, 1]
        sign = -1.0 if c > 0 else 1.0  # spread_home = -spread_line when the raw line is the away team's number
        agg["spread_home"] = sign * agg.spread_raw.astype(float) if c > 0 else agg.spread_raw.astype(float)
        print("movement spread sign check: corr(raw, nflverse spread_line) =", round(c, 3))
        o = pd.concat([o[o.source != "espn_core_movement"], agg.drop(columns=["spread_raw"])], ignore_index=True)
    o.to_parquet(os.path.join(TAB, "openers.parquet"), index=False)
    print(o.groupby(["league", "source", "kind"]).size().to_string())
    print(o.groupby(["league", "book"]).size().sort_values().tail(12).to_string())


def cfb_absent():
    """College 'key skill players absent' proxy, per (game_id, team): players who had >= 10% of the team's touches
    (rushes + targets/receptions) over its previous 3 games of the season and have no recorded touch or pass in this
    game. Ex-post (from the game's play-by-play): it stands in for an availability report (published pre-game by
    several conferences only since 2025); summed shares, and the count of such players."""
    out = []
    for f in sorted(glob.glob(os.path.join(RAW, "cfbr_ps", "player_stats_*.parquet"))):
        d = pd.read_parquet(f, columns=["game_id", "season", "week", "team", "play_id", "rush_player_id",
                                        "reception_player_id", "target_player_id", "completion_player_id",
                                        "incompletion_player_id", "sack_taken_player_id", "interception_thrown_player_id"])
        parts = []
        for c, kind in (("rush_player_id", "touch"), ("target_player_id", "touch"), ("reception_player_id", "touch"),
                        ("completion_player_id", "pass"), ("incompletion_player_id", "pass"),
                        ("sack_taken_player_id", "pass"), ("interception_thrown_player_id", "pass")):
            x = d[d[c].notna()][["game_id", "season", "week", "team", "play_id", c]].rename(columns={c: "pid"})
            parts.append(x.assign(kind=kind))
        p = pd.concat(parts)
        p["pid"] = p.pid.astype("int64")
        p = p.drop_duplicates(["game_id", "play_id", "pid", "kind"])
        tch = p[p.kind == "touch"].groupby(["game_id", "team", "pid"]).size().rename("n").reset_index()
        tot = tch.groupby(["game_id", "team"]).n.transform("sum")
        tch["share"] = tch.n / tot
        present = p.groupby(["game_id", "team"]).pid.agg(set)
        gm = d.groupby(["game_id", "team"]).agg(week=("week", "first"), first_play=("play_id", "min")).reset_index()
        gm = gm.sort_values(["team", "week", "game_id"])
        for team, grp in gm.groupby("team"):
            hist = []
            for r in grp.itertuples():
                if hist:
                    prev = tch[(tch.team == team) & tch.game_id.isin(hist[-3:])]
                    role = prev.groupby("pid").share.sum() / len(hist[-3:])
                    key = role[role >= 0.10]
                    pres = present.get((r.game_id, team), set())
                    miss = key[~key.index.isin(list(pres))]
                    out.append(dict(game_id=r.game_id, team=team, season=int(d.season.iloc[0]), prev_games=len(hist[-3:]),
                                    absent_share=float(miss.sum()), absent_n=int(len(miss)), key_n=int(len(key))))
                else:
                    out.append(dict(game_id=r.game_id, team=team, season=int(d.season.iloc[0]), prev_games=0,
                                    absent_share=0.0, absent_n=0, key_n=0))
                hist.append(r.game_id)
        print(f, len(out), flush=True)
    a = pd.DataFrame(out)
    q = pd.read_parquet(os.path.join(TAB, "cfb_qb_starts.parquet"))[["game_id", "team", "side", "team_id", "start_date"]]
    a = a.merge(q, on=["game_id", "team"], how="left")
    a.to_parquet(os.path.join(TAB, "cfb_absent.parquet"), index=False)
    print(a.groupby("season")[["absent_share", "absent_n", "key_n"]].mean().round(3).to_string())


def crosscheck():
    """Measured agreement of the new line data with the lines already in use (edge/market.csv: nflverse closing
    consensus for the NFL, cfbfastR-data mirror / sportsbookreviewsonline for college openers and closers)."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import model as M
    import features as F
    d = M.load()
    mk = pd.read_csv(os.path.join(BOOST, "edge", "market.csv"))
    o = F.openers(d, nfelo=None)  # ESPN-only (no market / nfelo fill)
    m = mk.set_index("row")
    rows = []
    for comp in ("NFL", "NFL Preseason", "NCAA FBS", "NCAA FCS"):
        for src in (1.0, 2.0):
            k = d.comp.eq(comp) & o.op_src.eq(src)
            idx = d.index[k].intersection(m.index)
            if not len(idx):
                continue
            for a, b, what in (("cl_spread_home", "close_spread_home", "close spread"), ("cl_total", "close_total", "close total"),
                               ("op_spread_home", "open_spread_home", "open spread"), ("op_total", "open_total", "open total")):
                x, y = o.loc[idx, a].astype(float), m.loc[idx, b].astype(float)
                ok = x.notna() & y.notna()
                if ok.sum() < 10:
                    continue
                dd = (x[ok] - y[ok]).abs()
                rows.append(dict(comp=comp, new_source="ESPN book open/close" if src == 1 else "ESPN timestamped movement",
                                 compared=what, other=str(m.loc[idx[ok.values], "close_src" if "close" in what else "open_src"].mode().iloc[0]),
                                 games=int(ok.sum()), within_0_5=float((dd <= 0.5).mean()), within_1_5=float((dd <= 1.5).mean()),
                                 same_side=float((np.sign(x[ok]) == np.sign(y[ok])).mean()) if "spread" in what else np.nan,
                                 mean_abs_diff=float(dd.mean())))
    # nfelo (NFL) against the other sources
    nf = pd.read_parquet(os.path.join(TAB, "nfl_nfelo_lines.parquet"))
    nf = nf.assign(k=nf.game_id.map(F.nfl_key)).drop_duplicates("k").set_index("k")
    nfl = d.comp.eq("NFL")
    r = nf.reindex(d.loc[nfl, "source_ref"].map(F.nfl_key).values)
    r.index = d.index[nfl]
    o2 = F.openers(d, nfelo=None)
    comps = [("open spread", r.spread_home_open, m.open_spread_home.reindex(r.index), "sbr (2015-2021)", None),
             ("open spread", r.spread_home_open, o2.loc[r.index, "op_spread_home"], "ESPN movement weekly opener (2022)", 2.0),
             ("open spread", r.spread_home_open, o2.loc[r.index, "la_spread_home"], "ESPN movement look-ahead (2022)", 2.0),
             ("open spread", r.spread_home_open, o2.loc[r.index, "op_spread_home"], "ESPN book open (2024+)", 1.0),
             ("open total", r.total_open, o2.loc[r.index, "op_total"], "ESPN book open (2024+)", 1.0),
             ("close spread", r.spread_home_close, m.close_spread_home.reindex(r.index), "nflverse", None),
             ("close total", r.total_close, m.close_total.reindex(r.index), "nflverse", None)]
    for what, x, y, other, src in comps:
        x, y = x.astype(float), y.astype(float)
        ok = x.notna() & y.notna()
        if src is not None:
            ok &= o2.loc[r.index, "op_src"].eq(src)
        if ok.sum() < 10:
            continue
        dd = (x[ok] - y[ok]).abs()
        rows.append(dict(comp="NFL", new_source="nfelo (greerreNFL/nfelo)", compared=what, other=other, games=int(ok.sum()),
                         within_0_5=float((dd <= 0.5).mean()), within_1_5=float((dd <= 1.5).mean()),
                         same_side=float((np.sign(x[ok]) == np.sign(y[ok])).mean()) if "spread" in what else np.nan,
                         mean_abs_diff=float(dd.mean())))
    res = pd.DataFrame(rows)
    res.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "openers_crosscheck.csv"), index=False)
    print(res.to_string())


def summary():
    """Committed coverage summary: share of games with each new block, by competition and season."""
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import model as M
    import features as F
    d = M.load()
    mk = pd.read_csv(os.path.join(BOOST, "edge", "market.csv"))
    blocks = {
        "college_qb (both starters identified)": (F.college_qb(d), lambda x: (x.cqb_known_h == 1) & (x.cqb_known_a == 1)),
        "college_absent proxy": (F.college_absent(d), lambda x: x.cab_absent_share_h.notna()),
        "nfl_injury_report": (F.nfl_injuries(d), lambda x: x.inj_report_h == 1),
        "opener ESPN book (price, no time)": (F.openers(d), lambda x: x.op_src == 1),
        "opener ESPN movement (price + time)": (F.openers(d), lambda x: x.op_src == 2),
        "opener any (incl. edge market table)": (F.openers(d, market=mk), lambda x: x.op_spread_home.notna()),
        "opening price (any)": (F.openers(d, market=mk), lambda x: x.op_spread_price_home.notna()),
        "weather forecast MOS day-before": (F.weather_forecast(d), lambda x: x.wxf_mos_d1_wind.notna()),
        "weather forecast Open-Meteo d1": (F.weather_forecast(d), lambda x: x.wxf_om_d1_wind.notna()),
        "venue neutral (CFBD cross-check row)": (F.venue(d), lambda x: x.ven_neutral_cfbd.notna()),
    }
    rows = []
    for name, (X, fn) in blocks.items():
        hit = fn(X).fillna(False).astype(bool)
        g = pd.DataFrame({"comp": d.comp, "season": d.season, "hit": hit})
        a = g.groupby(["comp", "season"]).agg(games=("hit", "size"), covered=("hit", "sum")).reset_index()
        a = a[a.covered > 0]
        a.insert(0, "block", name)
        rows.append(a)
    out = pd.concat(rows)
    out["share"] = (out.covered / out.games).round(3)
    out.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "coverage_improve_data.csv"), index=False)
    piv = out.pivot_table(index=["block", "comp"], columns="season", values="share").round(2)
    print(piv.to_string())


def cfl_po():
    """CFL games from the official cfl.ca schedule API (2016-2019, 2021-2026), team ids mapped to the games table's
    names through the regular-season games both hold; output = play-off games 2021-2026 in the games-table format
    (tables/cfl_playoffs.csv) and a cross-check of every overlapping game (results/cfl_crosscheck.csv)."""
    g = pd.read_csv(os.path.join(BOOST, "tables", "games.csv"), low_memory=False)
    g = g[g.comp == "CFL"].copy()
    fx = []
    for f in sorted(glob.glob(os.path.join(RAW, "cfl_api", "schedule_*.json"))):
        y = int(os.path.basename(f)[9:13])
        for x in json.load(open(f)).get("fixtures", []):
            fx.append(dict(season=y, cfl_id=x.get("ID"), kind=x.get("kind"), game_type_id=x.get("game_type_id"),
                           start_at=x.get("start_at"), start_local=x.get("start_at_local"), venue_id=x.get("venue_id"),
                           home_id=x.get("home_team_id"), away_id=x.get("away_team_id"), hs=x.get("home_team_score"),
                           as_=x.get("away_team_score"), status=x.get("game_status")))
    f = pd.DataFrame(fx)
    f["date"] = f.start_local.str[:10]
    fin = f[f.status.astype(str).str.contains("Finished") | (f.hs.notna() & f.as_.notna() & (f.date < "2026-12-16"))].copy()
    fin = fin[fin.hs.notna() & fin.as_.notna()]
    # team id -> name by matching regular-season games (date, scores) with the games table
    reg = fin[fin.game_type_id == 1]
    m = reg.merge(g[g.stage == "REG"][["date", "home", "away", "hs", "as_"]], on=["date", "hs", "as_"], how="inner",
                  suffixes=("", "_g"))
    votes = pd.concat([m[["home_id", "home"]].set_axis(["id", "name"], axis=1),
                       m[["away_id", "away"]].set_axis(["id", "name"], axis=1)])
    name = votes.groupby("id").name.agg(lambda s: s.value_counts().index[0])
    purity = votes.groupby("id").name.agg(lambda s: s.value_counts().iloc[0] / len(s))
    fin["home"] = fin.home_id.map(name)
    fin["away"] = fin.away_id.map(name)
    # usual home venue of each team (regular season)
    hv = reg.groupby("home_id").venue_id.agg(lambda s: s.value_counts().index[0])
    # cross-check every finished game that the games table also has (same date, same teams in either order)
    gg = g[["date", "home", "away", "hs", "as_", "stage", "source"]]
    found = np.zeros(len(fin), bool)
    agree = np.zeros(len(fin), bool)
    fin = fin.reset_index(drop=True)
    for shift in (0, -1, 1):  # the games table's CFL dates are UTC dates for some sources, local for others
        ff = fin.assign(date=(pd.to_datetime(fin.date) + pd.Timedelta(days=shift)).dt.strftime("%Y-%m-%d"))
        for swap in (False, True):
            hh = gg.rename(columns={"home": "away", "away": "home", "hs": "as_", "as_": "hs"}) if swap else gg
            mm = ff.merge(hh, on=["date", "home", "away"], how="left", suffixes=("", "_g"))
            hit = mm.hs_g.notna().values & ~found
            agree |= hit & ((mm.hs == mm.hs_g) & (mm.as_ == mm.as__g)).values
            found |= hit
    a = fin.assign(found=found, score_agree=agree)
    cc = a[a.game_type_id.isin([1, 2, 3, 4, 5, 6])].groupby(["season", a.game_type_id.eq(1).map({True: "REG", False: "POST"})]).agg(
        cfl_games=("found", "size"), in_games_table=("found", "sum"), scores_agree=("score_agree", "sum")).reset_index()
    cc = cc.rename(columns={"game_type_id": "stage"})
    cc.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "cfl_crosscheck.csv"), index=False)
    print(cc.to_string())
    print("team-id purity min", round(purity.min(), 3), "ids", len(name))
    po = fin[(fin.game_type_id >= 2) & (fin.game_type_id <= 6) & (fin.season >= 2021)].copy()
    po["neutral"] = (po.game_type_id == 6) & (po.venue_id != po.home_id.map(hv))
    po = po.assign(comp="CFL", pool="CFL", stage="POST", ot=-1, div_home="CFL", div_away="CFL", conf_home=np.nan,
                   conf_away=np.nan, conf_game=0, source="cfl_ca_api",
                   source_ref="cfl.ca:" + po.cfl_id.astype(str), roof=np.nan)
    po["home_name"], po["away_name"] = po.home, po.away
    cols = ["comp", "pool", "season", "date", "home", "away", "hs", "as_", "neutral", "stage", "ot", "div_home",
            "div_away", "conf_home", "conf_away", "conf_game", "source", "source_ref", "roof", "home_name", "away_name"]
    po[cols + ["game_type_id", "venue_id"]].to_csv(os.path.join(TAB, "cfl_playoffs.csv"), index=False)
    print(po[["season", "date", "home", "away", "hs", "as_", "game_type_id", "neutral"]].to_string())


def nfelo():
    """NFL opening and closing lines with prices from greerreNFL/nfelo output_data/nfelo_games.csv (public repo,
    labelled workaround mirror; upstream odds provider not stated). Spreads converted to the home side
    (negative = home favoured)."""
    n = pd.read_csv(os.path.join(RAW, "nfelo", "nfelo_games.csv"))
    keep = dict(game_id="game_id", home_line_open="spread_home_open", home_line_open_price="spread_price_home_open",
                away_line_open_price="spread_price_away_open", total_line_open="total_open",
                over_price_open="over_price_open", under_price_open="under_price_open",
                home_line_close="spread_home_close", home_line_close_price="spread_price_home_close",
                away_line_close_price="spread_price_away_close", total_line_close="total_close",
                over_price_close="over_price_close", under_price_close="under_price_close")
    t = n[list(keep)].rename(columns=keep)
    t["open_equals_close"] = t.spread_home_open == t.spread_home_close
    t["commit"] = open(os.path.join(RAW, "nfelo", "COMMIT")).read().strip()
    t.to_parquet(os.path.join(TAB, "nfl_nfelo_lines.parquet"), index=False)
    print(t.shape)


if __name__ == "__main__":
    globals()[sys.argv[1]](*sys.argv[2:])
