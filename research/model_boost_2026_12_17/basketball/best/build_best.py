"""Build the committed inputs of predict_best.py (basketball, 18 December 2026).  Reads private files only; writes
params/players_nba.json.gz and params/best_params.json.

    python build_best.py            # player state as of STATE_DATE + coefficients + market blend selection

What it exports (all values computed exactly as edge/players.py does, from games dated <= STATE_DATE):
  * every NBA roster player's lagged state: expected minutes (EWMA, half-life 10 games), per-minute game score and
    points (EWMA, half-life 25 games, shrunk with 300 prior minutes), the date of his last game, whether he played in
    his team's last game, and the date he was last listed on an official NBA injury report;
  * each team's baseline (EWMA, half-life 8 team games, of the minutes-weighted value of who actually played);
  * the availability coefficients the edge round refitted on 1 January 2026 (games before 2026 only) for the 'lag'
    (played last game) and 'rep_day' (official game-day report) information sets, and the 2026 spread/scale of the
    lag total forecast used by the edge's frozen opening-total rule;
  * the market agent's deployable market-residual weights (fitted on games <= 2022) and, for each competition,
    family and price time, whether development years showed the blend improves on the market alone.
A consistency check replays every 2025-26 and 2026-27 NBA team-game through predict_best.team_delta and compares with
the edge round's stored D_*_lag values (written to the private log).
"""
from __future__ import annotations

import gzip
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BB = HERE.parent
sys.path.insert(0, str(BB / "edge"))
sys.path.insert(0, str(HERE))
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
OUT = PRIV / "best"
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
STATE_DATE = ARGS[0] if ARGS else "2026-12-15"   # refresh: python build_best.py YYYY-MM-DD
PARAMS_ONLY = "--params-only" in sys.argv          # rewrite params/best_params.json only (e.g. after market tests)
RATES = ("gs", "pm", "pts")
HL_BASE = 8.0
ROSTER_DAYS = 250


def replay_state(d):
    """edge/players.team_features with the lagged availability set, keeping the final state."""
    import players as PL
    import predict_best as PB
    d = PL.player_rates(d)
    d = d.sort_values(["t", "game_id"]).reset_index(drop=True)
    games = d.groupby(["game_id", "team_id"], sort=False).agg(t=("t", "first"), season=("season", "first"),
                                                              date=("date", "first"),
                                                              team=("team_display_name", "first")).reset_index()
    games = games.sort_values(["t", "game_id"]).reset_index(drop=True)
    by_game = {k: v for k, v in d.groupby(["game_id", "team_id"], sort=False)}
    state, last_played, base, team_last = {}, {}, {}, {}
    ab = 1 - 0.5 ** (1 / HL_BASE)
    check = []
    for row in games.itertuples(index=False):
        tm = row.team_id
        box = by_game[(row.game_id, tm)]
        roster = [a for a, s in state.items() if s["team"] == tm and s["expmin"] > 0
                  and (row.t - s["t"]).days <= ROSTER_DAYS]
        played_now = set(box.loc[box.played.eq(1), "athlete_id"])
        last = last_played.get(tm, set())
        if row.date >= "2025-10-01":
            plist = [{"expmin": state[a]["expmin"], "q_gs": state[a]["q_gs"], "q_pts": state[a]["q_pts"],
                      "q_pm": state[a]["q_pm"], "avail": 1.0 if a in last else 0.0} for a in roster]
            bse = {k: base.get((tm, k)) for k in ("min",) + RATES}
            D = PB.team_delta(plist, bse)
            check.append({"game_id": row.game_id, "team_id": tm, **{f"chk_D{k}": v for k, v in D.items()}})
        act = {}
        for k in ("min",) + RATES:
            act[k] = sum(state[a]["expmin"] * (1.0 if k == "min" else state[a]["q_" + k]) for a in roster
                         if a in played_now)
        for k, v in act.items():
            b = base.get((tm, k))
            base[(tm, k)] = v if b is None else (1 - ab) * b + ab * v
        for r in box.itertuples(index=False):
            if r.played:
                em = r.expmin if pd.notna(r.expmin) else r.minutes
                qs = {"q_" + k: (getattr(r, "q_" + k) if pd.notna(getattr(r, "q_" + k)) else PL.PRIOR[k]) for k in RATES}
                state[r.athlete_id] = {"team": tm, "season": row.season, "t": row.t, "date": row.date,
                                       "name": r.athlete_display_name, "expmin": float(em), **qs}
        last_played[tm] = played_now
        team_last[tm] = (row.date, row.t, row.team)
    return state, last_played, base, team_last, pd.DataFrame(check)


def listed_dates(d):
    """{athlete_id: [dates listed on an official injury report]} with the edge round's name matching."""
    import edge as E
    a = pd.read_parquet(PRIV / "edge/injury_reports.parquet")
    a = a.loc[a.date <= STATE_DATE]
    maps, _ = E.rep_maps(a, d)
    return maps["listed"]


def market_blend():
    mk = json.loads((BB / "market/params_market.json").read_text())
    fz = json.loads((BB / "market/results/market_frozen.json").read_text())
    out = {}
    for key, r in fz["rules"].items():
        lab, fam, when = key.split("|")
        if when not in ("close", "open"):
            continue
        out[key] = {"deployable": r["deployable"], "dev_ll_gain_x1000": r["deployable_ll_gain_x1000"],
                    # the blend changes p only where development years showed it beats the market alone
                    "use": bool(r["deployable_ll_gain_x1000"] > 0)}
    rules = {"NBA|T|open": {"tau": fz["rules"]["NBA|T|open"]["tau"],
                            "model_is_deployable": fz["rules"]["NBA|T|open"]["model"] == fz["rules"]["NBA|T|open"]["deployable"]}}
    return {"source": "market/results/market_frozen.json (created " + fz["created_utc"] + ", games <= 2022-12-31)",
            "comp_mu_latest": mk["comp_mu_latest"], "models": out, "rules": rules}


def rule_lists():
    """(passed, watch): a frozen rule passes when its test-years return interval is above 0; it is a watch rule when
    its test return is above 0 but the interval includes 0.  Read from the edge and market rounds' own test files."""
    passed, watch = [], []
    t = pd.read_csv(BB / "edge/results/edge_test_frozen.csv").iloc[0]
    name = "NBA opening total, lag model p>=0.55"
    (passed if t.roi_lo > 0 else watch if t.roi > 0 else []).append(name)
    mt = BB / "market/results/market_test.csv"
    if mt.exists():
        m = pd.read_csv(mt)
        m = m.loc[m.label.eq("frozen_rule")]
        if "sources" in m:
            m = m.loc[m.sources.eq("all")]
        r = m.loc[m.comp.eq("NBA") & m.family.eq("T") & m.when.eq("open")]
        if len(r) and "ret_lo" in r:
            r = r.iloc[0]
            nm = "NBA|T|open market-residual rule"
            (passed if r.ret_lo > 0 else watch if r.ret > 0 else []).append(nm)
    return passed, watch


def main():
    import players as PL
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    if PARAMS_ONLY:
        write_params()
        return
    d = PL.load_boxes("nba")
    d = d.loc[d.date <= STATE_DATE]
    state, last_played, base, team_last, chk = replay_state(d)
    # consistency with the edge round's stored lagged deltas
    f = pd.read_parquet(PRIV / "edge/team_features.parquet")
    m = chk.merge(f, on=["game_id", "team_id"])
    rep = {k: float(np.nanmax(np.abs(m[f"chk_D{k}"] - m[f"D{k}_lag"]))) for k in ("min", "gs", "pts")}
    rep["rows"] = len(m)
    (OUT / "consistency.json").write_text(json.dumps(rep, indent=1))
    print("consistency max abs diff", rep, flush=True)
    listed = listed_dates(d)
    teams = {}
    for tm, (dt, t, name) in team_last.items():
        if dt < "2026-07-01":
            continue                                    # franchise not active this season
        roster = [a for a, s in state.items() if s["team"] == tm and s["expmin"] > 0 and (t - s["t"]).days <= ROSTER_DAYS]
        pl = []
        for a in sorted(roster, key=lambda a: -state[a]["expmin"]):
            s = state[a]
            ld = [x for x in listed.get(a, []) if x <= STATE_DATE]
            pl.append({"id": str(a), "name": s["name"], "last_game": s["date"], "expmin": round(s["expmin"], 4),
                       "q_gs": round(s["q_gs"], 5), "q_pts": round(s["q_pts"], 5), "q_pm": round(s["q_pm"], 5),
                       "played_last": a in last_played.get(tm, set()), "last_listed": ld[-1] if ld else None})
        teams[name] = {"team_id": str(tm), "last_game": dt,
                       "baseline": {k: round(base[(tm, k)], 5) for k in ("min",) + RATES}, "players": pl}
    blob = {"state_date": STATE_DATE, "built_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "source": "sportsdataverse ESPN NBA player boxes (edge round raw/sdv), official NBA injury reports "
                      "(edge round injury_reports.parquet); computed with edge/players.py rules",
            "teams": teams}
    with gzip.open(HERE / "params/players_nba.json.gz", "wt", encoding="utf8") as fh:
        json.dump(blob, fh, separators=(",", ":"))
    write_params()
    print("teams", len(teams), "players", sum(len(t["players"]) for t in teams.values()), round(time.time() - t0), "s")


def write_params():
    # coefficients (refit 1 Jan 2026 on earlier years) and 2026 spread/scale of the variants
    co = pd.read_csv(BB / "edge/results/edge_coefficients.csv")
    co = co.loc[co.year.eq(2026)]
    coef = {}
    for v in ("lag", "rep_day", "rep_eve"):
        r_m = co.loc[co.variant.eq(v) & co.family.eq("margin")].iloc[0]
        r_t = co.loc[co.variant.eq(v) & co.family.eq("total")].iloc[0]
        coef[v] = {"margin": {"m_min": float(r_m.m_min), "m_gs": float(r_m.m_gs)},
                   "total": {"t_min": float(r_t.t_min), "t_pts": float(r_t.t_pts), "t_gs": float(r_t.t_gs)}}
    o = pd.read_parquet(PRIV / "edge/games_variants.parquet")
    x = o.loc[o.date >= "2026-01-01"].iloc[0]
    scales = {v: {k: float(x[f"{k}_{v}"]) for k in ("sd_m", "sd_t", "s_m", "s_t")} for v in ("base", "lag", "rep_day")}
    frozen = json.loads((BB / "edge/results/edge_frozen_rule.json").read_text())
    test = pd.read_csv(BB / "edge/results/edge_test_frozen.csv").iloc[0].to_dict()
    params = {"created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "state_date": STATE_DATE,
              "availability_coef_2026": coef, "variant_scales_2026": scales,
              "edge_frozen_rule": {**{k: frozen[k] for k in ("variant", "price", "family", "tau")},
                                   "test": {k: test[k] for k in ("bets", "decided", "wins", "hit", "wilson_lo",
                                                                 "wilson_hi", "roi", "roi_lo", "roi_hi")}},
              "market": market_blend(), "passed_rules": rule_lists()[0], "watch_rules": rule_lists()[1],
              "market_test_available": (BB / "market/results/market_test.csv").exists()}
    (HERE / "params/best_params.json").write_text(json.dumps(params, indent=1, default=float))


if __name__ == "__main__":
    main()
