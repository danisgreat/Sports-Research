"""Derived stats for the 23 Dec 2026 retrain (plan_20261223.md, round two): three groups, each from results before the game day only.

A pass over the innings table in date order; a day's results enter after every game of that day has its row. Nothing here is a recorded
stat: these are model inputs. A side or ground without history gets the neutral value (0, or 0.5 for a share), never an invented result."""
from __future__ import annotations

import math

import numpy as np

import model as M

ELO_K, ELO_SCALE, SHRINK = 24.0, 400.0, 3.0
GROUPS = {
    "G1": ["elo_bat", "elo_bowl", "elo_gap", "win_bat", "win_bowl", "sos_bat", "sos_bowl"],
    "G2": ["fast_bat", "fast_bowl", "slow_bat", "slow_bowl", "vol_bat", "vol_bowl", "wkl_bat", "wkt_bowl", "load_bat", "load_bowl"],
    "G3": ["mid_bat", "mid_bowl", "end_bat", "end_bowl", "ven_mid", "ven_end", "ven_gap", "edge", "at_home", "moved_bat", "moved_bowl"],
}
COLS = [c for g in GROUPS.values() for c in g]


def blank():
    return {k: {} for k in ("elo", "res", "opp", "form", "days", "phase", "vphase", "vgap", "edge", "city")}


def _ew(d, key, x, h):
    """Decayed sum and weight; read with _rd (shrunk to 0)."""
    s = d.setdefault(key, [0.0, 0.0])
    s[0], s[1] = s[0] * (1 - 1 / h) + x, s[1] * (1 - 1 / h) + 1


def _rd(d, key, k=SHRINK):
    s = d.get(key)
    return s[0] / (s[1] + k) if s else 0.0


def keys(g):
    f = "ODI" if g["fmt"] == "ODI" else "T20"
    a, b = (f"{M.canon(g[s])}|{f}|{g['gender']}" for s in ("bat", "bowl"))
    return a, b, f


def row(st, g):
    """g: fmt, gender, comp, bat, bowl, venue, city, day, city_bat, city_bowl (the familiarity inputs model.features already gives)."""
    a, b, f = keys(g)
    ea, eb = st["elo"].get(a, 0.0), st["elo"].get(b, 0.0)
    share = lambda k: (sum(st["res"].get(k, [])) + 2.0) / (len(st["res"].get(k, [])) + 4.0)
    sos = lambda k: sum(st["opp"].get(k, [])) / (len(st["opp"].get(k, [])) + 2.0)
    load = lambda k: float(sum(1 for d in st["days"].get(k, []) if g["day"] - d <= 14))
    v = f"{M.venue_key(g.get('venue') or '')}|{f}"
    ck = M.city_key(g.get("city") or "", g.get("venue") or "")
    home = float(np.clip((g.get("city_bat") or 0.0) - (g.get("city_bowl") or 0.0), -1, 1)) if ck != "?" else 0.0
    moved = lambda k: 0.0 if ck == "?" or k not in st["city"] else float(st["city"][k] != ck)
    F, P = st["form"], st["phase"]
    known = not v.startswith("?")
    return [ea, eb, ea - eb, share(a), share(b), sos(a), sos(b),
            _rd(F, a + "|bat|fast"), _rd(F, b + "|bowl|fast"), _rd(F, a + "|bat|slow"), _rd(F, b + "|bowl|slow"), _rd(F, a + "|bat|vol"), _rd(F, b + "|bowl|vol"),
            _rd(F, a + "|bat|wk"), _rd(F, b + "|bowl|wk"), load(a), load(b),
            _rd(P, a + "|bat|mid"), _rd(P, b + "|bowl|mid"), _rd(P, a + "|bat|end"), _rd(P, b + "|bowl|end"),
            _rd(st["vphase"], v + "|mid") if known else 0.0, _rd(st["vphase"], v + "|end") if known else 0.0, _rd(st["vgap"], v) if known else 0.0,
            _rd(st["edge"], g["comp"], 20.0), home, moved(a), moved(b)]


def update(st, day, rows):
    """rows: the day's innings with y_total, valid_total, naive_tot (before the game), level inputs, phase runs and the match result."""
    for g in rows:
        a, b, f = keys(g)
        if g["inns"] == 1:
            for k in (a, b):
                st["days"][k] = (st["days"].get(k, []) + [day])[-12:]
            ck = M.city_key(g.get("city") or "", g.get("venue") or "")
            if ck != "?":
                st["city"][a] = st["city"][b] = ck
            w = g.get("first_won")
            if w is not None and w == w:
                ea, eb = st["elo"].get(a, 0.0), st["elo"].get(b, 0.0)
                x = 1 / (1 + 10 ** ((eb - ea) * 100 / ELO_SCALE))          # elo kept in hundreds of points
                st["elo"][a], st["elo"][b] = ea + ELO_K / 100 * (w - x), eb - ELO_K / 100 * (w - x)
                for k, r, o in ((a, w, eb), (b, 1 - w, ea)):
                    st["res"][k] = (st["res"].get(k, []) + [float(r)])[-10:]
                    st["opp"][k] = (st["opp"].get(k, []) + [o])[-10:]
        if g["inns"] == 1 and g["valid_total"] and math.isfinite(g["naive_tot"]) and g["naive_tot"] > 0:
            r = float(np.clip(g["y_total"] / g["naive_tot"] - 1, -0.8, 1.0))
            for k, s in ((a, "bat"), (b, "bowl")):
                _ew(st["form"], f"{k}|{s}|fast", r, 4.0)
                _ew(st["form"], f"{k}|{s}|slow", r, 30.0)
                _ew(st["form"], f"{k}|{s}|vol", abs(r) - 0.16, 15.0)
                _ew(st["form"], f"{k}|{s}|wk", g["wkts"] / 7.0 - 1, 10.0)
            h = float(np.clip((g.get("city_bat") or 0.0) - (g.get("city_bowl") or 0.0), -1, 1))
            if abs(h) >= 0.2:
                _ew(st["edge"], g["comp"], r * (1 if h > 0 else -1), 60.0)
        for nm in ("mid", "end"):
            x = g.get("rel_" + nm)
            if x is not None and x == x:
                x = float(np.clip(x, -0.8, 1.0))
                _ew(st["phase"], f"{a}|bat|{nm}", x, 10.0)
                _ew(st["phase"], f"{b}|bowl|{nm}", x, 10.0)
                v = M.venue_key(g.get("venue") or "")
                if v != "?":
                    _ew(st["vphase"], f"{v}|{f}|{nm}", x, 25.0)
        if g.get("gap") is not None and g["gap"] == g["gap"]:
            v = M.venue_key(g.get("venue") or "")
            if v != "?":
                _ew(st["vgap"], f"{v}|{f}", float(np.clip(g["gap"], -0.8, 0.8)), 25.0)


def prepare(t, phases):
    """Columns the pass needs. t: the rebuilt table (model features included); phases: free_fit.phases(t) = relative (powerplay, middle, death) runs."""
    first, second = t[t.inns.eq(1)].set_index("match_id"), t[t.inns.eq(2)].drop_duplicates("match_id").set_index("match_id")
    m = t.match_id
    plain = t.method.fillna("").eq("")
    tot2, tgt = m.map(second.total), m.map(second.target_runs)
    w = np.where(t.winner.fillna("").ne(""), (t.winner == t.bat).astype(float), np.nan)
    w = np.where((t.winner.fillna("") != "") & (t.winner != t.bat) & (t.winner != t.bowl), np.nan, w)
    read = t.winner.fillna("").eq("") & t.source_added & plain & tot2.notna() & tgt.notna()   # added rows: the score decided it (checked against the stated result)
    w = np.where(read & (tot2 >= tgt), 0.0, np.where(read & (tot2 < tgt - 1), 1.0, w))
    pace = t.y_total / t.legal_balls.where(t.legal_balls >= 30)
    gap = m.map(pace[t.inns.eq(2)].set_axis(m[t.inns.eq(2)]).groupby(level=0).first()) / m.map(pace[t.inns.eq(1)].set_axis(m[t.inns.eq(1)]).groupby(level=0).first()) - 1
    return dict(first_won=np.where(t.inns.eq(1), w, np.nan), rel_mid=phases[1], rel_end=phases[2], gap=np.where(t.inns.eq(2) & plain, gap, np.nan))


def build(t, phases):
    """(rows x COLS array, final state). t sorted by date, match, innings."""
    q = t[["inns", "fmt", "gender", "comp", "bat", "bowl", "venue", "city", "day", "city_bat", "city_bowl", "y_total", "valid_total", "naive_tot", "wkts"]].assign(**prepare(t, phases))
    recs, st, X = q.to_dict("records"), blank(), np.zeros((len(q), len(COLS)))
    i = 0
    while i < len(recs):
        j, day = i, recs[i]["day"]
        while j < len(recs) and recs[j]["day"] == day:
            j += 1
        for k in range(i, j):
            X[k] = row(st, recs[k])
        update(st, day, recs[i:j])
        i = j
    return X, st
