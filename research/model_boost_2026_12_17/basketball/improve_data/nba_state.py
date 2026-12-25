"""Incremental NBA player-availability state (improvement round, DATA agent, 18 Dec 2026).  Pure functions, no network.

The edge round (edge/players.py) and best/build_best.py rebuild every player's lagged value by replaying all NBA player
boxes since 2008.  That needs the whole history, so the committed state (best/params/players_nba.json.gz, 15 Dec 2026)
could not be moved forward on the owner's machine.  This module keeps the EWMA ACCUMULATORS instead of only the final
values, so new box scores can be applied one game at a time and give exactly the same numbers as a full replay:

  rates (gs, pm, pts per minute): EWMA half-life 25 played games, shrunk with K=300 prior minutes
      q = (S_x + K*prior) / (S_m + K),  S_x = decayed sum of x, S_m = decayed sum of max(minutes, 1)
  expected minutes: EWMA half-life 10 played games, adjust=True  ->  S_min / W
  'exposed' values (what the next game sees) are the values BEFORE the player's latest played game, exactly as the
      edge replay (player_rates shifts by one played game; the state then stores that shifted value).
  team baseline: EWMA half-life 8 team games of sum(expmin x rate) over roster players who actually played.

State dict (JSON-serialisable):
  {"state_date": "YYYY-MM-DD", "players": {athlete_id: {...}}, "teams": {team_id: {...}}, "built_utc": ..., "source": ...}
"""
from __future__ import annotations

from datetime import datetime

RATES = ("gs", "pm", "pts")
HL_RATE, HL_MIN, HL_BASE, K_PRIOR = 25.0, 10.0, 8.0, 300.0
ROSTER_DAYS = 250
PRIOR = {"gs": 0.33, "pm": -0.02, "pts": 0.40}
A_RATE = 1 - 0.5 ** (1 / HL_RATE)
A_MIN = 1 - 0.5 ** (1 / HL_MIN)
A_BASE = 1 - 0.5 ** (1 / HL_BASE)


def empty_state():
    return {"state_date": None, "players": {}, "teams": {}}


def _t(x):
    """ISO timestamp (UTC) -> datetime (naive UTC) for day differences"""
    return datetime.fromisoformat(str(x).replace("Z", "+00:00").replace("+00:00", ""))


def game_score(r):
    """Hollinger game score from a box row dict (missing components -> None, then treated as 0 like the edge)"""
    try:
        return (r["points"] + 0.4 * r["fgm"] - 0.7 * r["fga"] - 0.4 * (r["fta"] - r["ftm"]) + 0.7 * r["oreb"]
                + 0.3 * r["dreb"] + r["stl"] + 0.7 * r["ast"] + 0.7 * r["blk"] - 0.4 * r["pf"] - r["tov"])
    except (TypeError, KeyError):
        return None


def _rates_from_acc(acc):
    q = {}
    for k in RATES:
        q["q_" + k] = (acc["S_" + k] + K_PRIOR * PRIOR[k]) / (acc["S_m"] + K_PRIOR)
    q["expmin"] = acc["S_min"] / acc["W_min"]
    return q


def roster(state, team_id, t_iso):
    t = _t(t_iso)
    return [a for a, s in state["players"].items() if s["team"] == team_id and s["expmin"] > 0
            and (t - _t(s["t"])).days <= ROSTER_DAYS]


def apply_team_game(state, team_id, team_name, game_id, t_iso, date, box):
    """Apply one team-game.  box: list of dicts with athlete_id, name, minutes (None/0 = did not play), points, fgm,
    fga, ftm, fta, oreb, dreb, ast, stl, blk, tov, pf, plus_minus.  Returns the roster D values the game would have
    had under the lagged rule (for checks).  Must be called in time order (t, game_id) over all team-games."""
    P, T = state["players"], state["teams"]
    team_id = str(team_id)
    ros = roster(state, team_id, t_iso)
    played_now = {str(r["athlete_id"]) for r in box if (r.get("minutes") or 0) > 0}
    tm = T.setdefault(team_id, {"name": team_name, "base": {}, "last_played": [], "last_game": None,
                                "last_t": None, "last_game_id": None})
    last = set(tm["last_played"])
    D = {}
    for k in ("min",) + RATES:
        s = 0.0
        for a in ros:
            if a in last:
                s += P[a]["expmin"] * (1.0 if k == "min" else P[a]["q_" + k])
        b = tm["base"].get(k)
        D[k] = (s - b) if b is not None else 0.0
    for k in ("min",) + RATES:
        v = sum(P[a]["expmin"] * (1.0 if k == "min" else P[a]["q_" + k]) for a in ros if a in played_now)
        b = tm["base"].get(k)
        tm["base"][k] = v if b is None else (1 - A_BASE) * b + A_BASE * v
    for r in box:
        mins = r.get("minutes") or 0
        if mins <= 0:
            continue
        a = str(r["athlete_id"])
        old = P.get(a)
        acc = old["acc"] if old else None
        if acc is None:
            exposed = {"expmin": float(mins), **{"q_" + k: PRIOR[k] for k in RATES}}
            acc = {"S_min": 0.0, "W_min": 0.0, "S_m": 0.0, **{"S_" + k: 0.0 for k in RATES}}
        else:
            exposed = _rates_from_acc(acc)
        m = max(float(mins), 1.0)
        gs = game_score(r)
        x = {"gs": gs if gs is not None else 0.0, "pm": r.get("plus_minus") or 0.0, "pts": r.get("points") or 0.0}
        for k in RATES:
            acc["S_" + k] = (1 - A_RATE) * acc["S_" + k] + float(x[k])
        acc["S_m"] = (1 - A_RATE) * acc["S_m"] + m
        acc["S_min"] = (1 - A_MIN) * acc["S_min"] + float(mins)
        acc["W_min"] = (1 - A_MIN) * acc["W_min"] + 1.0
        P[a] = {"team": team_id, "t": t_iso, "date": date, "name": r.get("name") or (old or {}).get("name"),
                "last_listed": (old or {}).get("last_listed"), **exposed, "acc": acc}
    tm.update({"name": team_name, "last_played": sorted(played_now), "last_game": date, "last_t": t_iso,
               "last_game_id": str(game_id)})
    if state["state_date"] is None or date > state["state_date"]:
        state["state_date"] = date
    return D


def mark_listed(state, athlete_id, date):
    p = state["players"].get(str(athlete_id))
    if p is not None and (p.get("last_listed") is None or date > p["last_listed"]):
        p["last_listed"] = date


def export_players_nba(state, active_since="2026-07-01"):
    """The best/params/players_nba.json.gz format (keyed by team display name) that best/predict_best.py reads."""
    teams = {}
    for tid, tm in state["teams"].items():
        if tm["last_game"] is None or tm["last_game"] < active_since:
            continue
        ros = roster(state, tid, tm["last_t"])
        lp = set(tm["last_played"])
        pl = []
        for a in sorted(ros, key=lambda a: -state["players"][a]["expmin"]):
            s = state["players"][a]
            pl.append({"id": a, "name": s["name"], "last_game": s["date"], "expmin": round(s["expmin"], 4),
                       "q_gs": round(s["q_gs"], 5), "q_pts": round(s["q_pts"], 5), "q_pm": round(s["q_pm"], 5),
                       "played_last": a in lp, "last_listed": s.get("last_listed")})
        teams[tm["name"]] = {"team_id": tid, "last_game": tm["last_game"],
                             "baseline": {k: round(v, 5) for k, v in tm["base"].items()}, "players": pl}
    return {"state_date": state["state_date"], "built_utc": state.get("built_utc"),
            "source": state.get("source", "improve_data/nba_state.py incremental state"), "teams": teams}
