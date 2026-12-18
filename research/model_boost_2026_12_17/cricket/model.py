"""Online, strictly lagged features for cricket first-innings totals and early-overs runs (research only).

A single pass over innings in date order. For a game on day D the features use only innings dated before D
(results are known from D + 1). Everything the features need is held in a plain-dict State, which is saved as
JSON (params/state.json) so predict.py rebuilds identical features from committed files.

Feature groups (all relative to the competition's current scoring level, so they carry across eras):
  level    exponentially weighted first-innings total and early-overs runs of the competition (scoring inflation)
           and of the format+gender family, with a trend term (fast minus slow level)
  venue    shrunk mean relative residual of innings at the ground (all formats share one relative scale)
  team     opponent-adjusted batting and bowling ratings (relative runs) for totals and for the first overs,
           online Elo-style updates; second-innings early overs also update the early-overs ratings
  players  strength of each side's LAST known team sheet (never the game's own XI): batting runs and
           dismissals per ball, bowling economy and wickets per ball, each relative to where they were made
  context  familiarity of each side with the city (home proxy), rest days, games played
"""
from __future__ import annotations

import math
import re

import numpy as np

# Online settings chosen by walk-forward on 2012-2017 only (coordinate search, ridge MAE; tune_online.json).
P = dict(h_comp=30.0, h_fg=500.0, k_comp=25.0, k_venue=4.0, h_venue=25.0, h_team=10.0, k_team=3.0,
         h_player=60.0, k_bat=40.0, k_bowl=90.0, h_city=15.0)
# Early-overs target that drives the period ratings: T20 over 6, Hundred 25 balls (5 sets), ODI over 10.
PERIOD_OVER = {"T20": 6, "HUN": 5, "ODI": 10}
FEATURES = [
    "lvl_tot", "lvl_p", "lvl_fg_tot", "lvl_fg_p", "trend_tot", "trend_p", "comp_n",
    "ven_tot", "ven_p", "ven_n",
    "bat_tot", "bat_p", "bowl_tot", "bowl_p", "bat_n", "bowl_n", "bat_rr2", "bowl_rr2",
    "xi_bat_r", "xi_bat_o", "xi_bat_known", "xi_bowl_r", "xi_bowl_w", "xi_bowl_known",
    "city_bat", "city_bowl", "rest_bat", "rest_bowl", "female", "odi", "hun", "intl",
    "naive_tot", "naive_p", "xi_pp_bat", "xi_pp_bowl",
]


def venue_key(v: str) -> str:
    v = (v or "").split(",")[0].lower()
    v = re.sub(r"[^a-z0-9 ]", " ", v)
    v = re.sub(r"\b(the|cricket|ground|stadium|international|oval|park)\b", " ", v)
    return " ".join(v.split()) or "?"


def city_key(c: str, v: str) -> str:
    c = (c or "").strip().lower()
    if not c and "," in (v or ""):
        c = v.split(",")[-1].strip().lower()
    return c or "?"


def fg_of(fmt: str, gender: str) -> str:
    return f"{fmt}|{gender}"


# Renamed franchises keep one rating history (name in the newest season -> one key).
RENAMED = {
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru", "Kings XI Punjab": "Punjab Kings",
    "Delhi Daredevils": "Delhi Capitals", "Rising Pune Supergiants": "Rising Pune Supergiant",
    "Sharjah Warriors": "Sharjah Warriorz", "Manchester Originals": "Manchester Super Giants",
    "Northern Superchargers": "Sunrisers Leeds", "Oval Invincibles": "MI London",
    "Trinidad & Tobago Red Steel": "Trinbago Knight Riders", "St Lucia Zouks": "St Lucia Kings",
    "St Lucia Stars": "St Lucia Kings", "Barbados Tridents": "Barbados Royals",
}


def canon(team: str) -> str:
    return RENAMED.get(team, team)


def team_key(team: str, fmt: str, gender: str) -> str:
    return f"{canon(team)}|{'T20' if fmt == 'HUN' else fmt}|{gender}"


def blank_state() -> dict:
    return {"comp": {}, "fg": {}, "venue": {}, "team": {}, "bat": {}, "bowl": {}, "sheet": {}, "city": {},
            "rate": {}, "P": dict(P)}


def _ew(old, x, h, n):
    """Exponentially weighted mean with an effective window that grows to h."""
    w = 1.0 / min(h, n)
    return x if old is None else old + w * (x - old)


def level(state, comp, fg):
    c = state["comp"].get(comp)
    f = state["fg"].get(fg)
    p = state["P"]
    if f is None:
        f = {"tot": None, "p": None, "n": 0, "slow_tot": None, "slow_p": None}
    ft = f["tot"] if f["tot"] is not None else np.nan
    fp = f["p"] if f["p"] is not None else np.nan
    if c is None or c["n"] == 0:
        return ft, fp, ft, fp, 0.0, 0.0, 0.0
    # Shrink a young competition towards its format+gender family.
    k = p["k_comp"]
    lt = (c["n"] * c["tot"] + k * ft) / (c["n"] + k) if math.isfinite(ft) else c["tot"]
    lp = (c["n"] * c["p"] + k * fp) / (c["n"] + k) if math.isfinite(fp) and c["p"] is not None else (c["p"] or fp)
    tt = (c["tot"] - c["slow_tot"]) if c["slow_tot"] is not None else 0.0
    tp = (c["p"] - c["slow_p"]) if c.get("slow_p") is not None and c["p"] is not None else 0.0
    return lt, lp, ft, fp, tt, tp, math.log1p(c["n"])


def sheet_strength(state, players, fmtc):
    """Strength of a team sheet: weighted batting runs/outs ratios and bowling economy/wicket ratios."""
    if not players:
        return [np.nan] * 8
    p = state["P"]
    br, bo, bw, ow, kb, kw = [], [], [], [], [], []
    ppb, ppw = [], []
    for pid in players:
        b = state["bat"].get(f"{pid}|{fmtc}")
        if b:
            # b = [runs, exp_runs, outs, exp_outs, balls, inns]
            w = (b[4] + 40.0) / (b[5] + 3.0)
            br.append((w, (b[0] + p["k_bat"]) / (b[1] + p["k_bat"]),
                       (b[2] + p["k_bat"] / 25.0) / (b[3] + p["k_bat"] / 25.0)))
            kb.append(b[4] >= 30)
            pos = b[9] / b[10] if b[10] > 0 else 6.0
            ppb.append((pos, (b[8] + 20.0) / (b[5] + 2.0), (b[6] + p["k_bat"]) / (b[7] + p["k_bat"])))
        else:
            kb.append(False)
            ppb.append((6.0, 3.0, 1.0))
        o = state["bowl"].get(f"{pid}|{fmtc}")
        if o and o[4] > 0:
            # o = [runs, exp_runs, wkts, exp_wkts, balls, games]
            w = o[4] / (o[5] + 2.0)
            bw.append((w, (o[0] + p["k_bowl"] * 1.3) / (o[1] + p["k_bowl"] * 1.3),
                       (o[2] + p["k_bowl"] / 20.0) / (o[3] + p["k_bowl"] / 20.0)))
            kw.append(o[4] >= 30)
            ppw.append((o[8] / (o[5] + 2.0), (o[6] + p["k_bowl"]) / (o[7] + p["k_bowl"])))
        else:
            kw.append(False)
    # Players with no record count as average with a small weight.
    br += [(3.0, 1.0, 1.0)] * (len(players) - len(br))
    a = np.array(br)
    out = [float(a[:, 0] @ a[:, 1] / a[:, 0].sum()), float(a[:, 0] @ a[:, 2] / a[:, 0].sum()), float(np.mean(kb))]
    if bw:
        c = np.array(bw)
        top = c[np.argsort(-c[:, 0])[:6]]   # the six main bowlers by usage
        out += [float(top[:, 0] @ top[:, 1] / top[:, 0].sum()), float(top[:, 0] @ top[:, 2] / top[:, 0].sum()),
                float(np.mean(kw))]
    else:
        out += [1.0, 1.0, 0.0]
    # Early-overs strength: the three usual top-order batters, and the three main early-overs bowlers.
    top = sorted(ppb)[:3]
    out.append(float(sum(w * r for _, w, r in top) / sum(w for _, w, _ in top)))
    if ppw:
        c = np.array(sorted(ppw, reverse=True)[:3])
        out.append(float(c[:, 0] @ c[:, 1] / c[:, 0].sum()) if c[:, 0].sum() > 0 else 1.0)
    else:
        out.append(1.0)
    return out


def features(state, g: dict) -> list:
    """Feature row for team g['bat'] batting against g['bowl'] (the side named in the request bats first)."""
    fmt, gender, comp = g["fmt"], g["gender"], g["comp"]
    fg = fg_of(fmt, gender)
    lt, lp, ft, fp, tt, tp, cn = level(state, comp, fg)
    v = state["venue"].get(venue_key(g.get("venue", "")))
    vk = state["P"]["k_venue"]
    if v:
        ven_t = v["st"] / (v["nt"] + vk)
        ven_p = v["sp"] / (v["np"] + vk)
        ven_n = math.log1p(v["nt"])
    else:
        ven_t = ven_p = ven_n = 0.0
    day = g["day"]
    ta = state["team"].get(team_key(g["bat"], fmt, gender))
    tb = state["team"].get(team_key(g["bowl"], fmt, gender))
    kt = state["P"]["k_team"]

    def shr(t, key, nkey):
        return 0.0 if not t else t[key] * t[nkey] / (t[nkey] + kt)

    bat_tot, bat_p = shr(ta, "bt", "nbt"), shr(ta, "bp", "nbp")
    bowl_tot, bowl_p = shr(tb, "wt", "nwt"), shr(tb, "wp", "nwp")
    bat_rr2 = shr(ta, "b2", "nb2")
    bowl_rr2 = shr(tb, "w2", "nw2")
    fmtc = "ODI" if fmt == "ODI" else "T20"
    sa = sheet_strength(state, state["sheet"].get(team_key(g["bat"], fmt, gender)), fmtc)
    sb = sheet_strength(state, state["sheet"].get(team_key(g["bowl"], fmt, gender)), fmtc)
    s_bat, s_bowl = sa[:3], sb[3:6]
    ck = city_key(g.get("city", ""), g.get("venue", ""))
    ca = state["city"].get(f"{canon(g['bat'])}|{gender}", {}).get(ck, 0.0)
    cb = state["city"].get(f"{canon(g['bowl'])}|{gender}", {}).get(ck, 0.0)
    rest_a = min(day - ta["last"], 60) if ta else 60
    rest_b = min(day - tb["last"], 60) if tb else 60
    naive_t = lt * (1 + ven_t) * (1 + bat_tot) * (1 + bowl_tot) if math.isfinite(lt) else np.nan
    naive_p = lp * (1 + ven_p) * (1 + bat_p) * (1 + bowl_p) if math.isfinite(lp) else np.nan
    return [lt, lp, ft, fp, tt, tp, cn, ven_t, ven_p, ven_n, bat_tot, bat_p, bowl_tot, bowl_p,
            math.log1p(ta["nbt"]) if ta else 0.0, math.log1p(tb["nwt"]) if tb else 0.0, bat_rr2, bowl_rr2,
            *s_bat, *s_bowl, ca, cb, rest_a, rest_b, float(gender == "female"), float(fmt == "ODI"),
            float(fmt == "HUN"), float(g.get("intl", False)), naive_t, naive_p, sa[6], sb[7]]


def _team(state, key):
    return state["team"].setdefault(key, {"bt": 0.0, "nbt": 0, "bp": 0.0, "nbp": 0, "wt": 0.0, "nwt": 0,
                                          "wp": 0.0, "nwp": 0, "b2": 0.0, "nb2": 0, "w2": 0.0, "nw2": 0,
                                          "last": 0})


def update(state, rows: list[dict], players: list[dict] | None = None):
    """Apply every innings of one day (rows: innings dicts; players: per-player match lines)."""
    p = state["P"]
    for g in rows:
        fmt, gender, comp = g["fmt"], g["gender"], g["comp"]
        fg = fg_of(fmt, gender)
        lt, lp, *_ = level(state, comp, fg)
        ta = _team(state, team_key(g["bat"], fmt, gender))
        tb = _team(state, team_key(g["bowl"], fmt, gender))
        vk = venue_key(g.get("venue", ""))
        v = state["venue"].setdefault(vk, {"st": 0.0, "nt": 0.0, "sp": 0.0, "np": 0.0})
        hv = p["h_venue"]
        yp = g.get("y_p")
        valid_p = g.get("valid_p") and yp is not None and math.isfinite(yp)
        if g["inns"] == 1 and g.get("valid_total"):
            y = g["y_total"]
            if math.isfinite(lt) and lt > 0:
                ven = v["st"] / (v["nt"] + p["k_venue"])
                exp_b = lt * (1 + ven) * (1 + tb["wt"] * tb["nwt"] / (tb["nwt"] + p["k_team"]))
                exp_a = lt * (1 + ven) * (1 + ta["bt"] * ta["nbt"] / (ta["nbt"] + p["k_team"]))
                ta["nbt"] += 1
                ta["bt"] = _ew(ta["bt"] if ta["nbt"] > 1 else None, y / exp_b - 1, p["h_team"], ta["nbt"])
                tb["nwt"] += 1
                tb["wt"] = _ew(tb["wt"] if tb["nwt"] > 1 else None, y / exp_a - 1, p["h_team"], tb["nwt"])
                # venue residual relative to level only (decayed sum)
                dec = 1 - 1 / hv
                v["st"] = v["st"] * dec + (y / lt - 1)
                v["nt"] = v["nt"] * dec + 1
            c = state["comp"].setdefault(comp, {"tot": None, "p": None, "n": 0, "slow_tot": None, "slow_p": None})
            c["n"] += 1
            c["tot"] = _ew(c["tot"], y, p["h_comp"], c["n"])
            c["slow_tot"] = _ew(c["slow_tot"], y, p["h_comp"] * 4, c["n"])
            f = state["fg"].setdefault(fg, {"tot": None, "p": None, "n": 0, "slow_tot": None, "slow_p": None})
            f["n"] += 1
            f["tot"] = _ew(f["tot"], y, p["h_fg"], f["n"])
        if valid_p:
            # early overs: both innings (a chase rarely ends inside the first overs)
            if math.isfinite(lp) and lp > 0:
                ven = v["sp"] / (v["np"] + p["k_venue"])
                exp_b = lp * (1 + ven) * (1 + tb["wp"] * tb["nwp"] / (tb["nwp"] + p["k_team"]))
                exp_a = lp * (1 + ven) * (1 + ta["bp"] * ta["nbp"] / (ta["nbp"] + p["k_team"]))
                ta["nbp"] += 1
                ta["bp"] = _ew(ta["bp"] if ta["nbp"] > 1 else None, yp / exp_b - 1, p["h_team"], ta["nbp"])
                tb["nwp"] += 1
                tb["wp"] = _ew(tb["wp"] if tb["nwp"] > 1 else None, yp / exp_a - 1, p["h_team"], tb["nwp"])
                dec = 1 - 1 / hv
                v["sp"] = v["sp"] * dec + (yp / lp - 1)
                v["np"] = v["np"] * dec + 1
            if g["inns"] == 1:
                c = state["comp"].setdefault(comp, {"tot": None, "p": None, "n": 0, "slow_tot": None, "slow_p": None})
                cnp = c.setdefault("np", 0) + 1
                c["np"] = cnp
                c["p"] = _ew(c["p"], yp, p["h_comp"], cnp)
                c["slow_p"] = _ew(c.get("slow_p"), yp, p["h_comp"] * 4, cnp)
                f = state["fg"].setdefault(fg, {"tot": None, "p": None, "n": 0, "slow_tot": None, "slow_p": None})
                fnp = f.setdefault("np", 0) + 1
                f["np"] = fnp
                f["p"] = _ew(f["p"], yp, p["h_fg"], fnp)
        if g["inns"] == 2 and g.get("legal_balls", 0) >= 30 and math.isfinite(lt) and lt > 0:
            # second-innings scoring pace relative to the level pace (chases finish early when batting is good)
            balls = g["legal_balls"]
            alloc = (50 if fmt == "ODI" else 20) * (5 if fmt == "HUN" else 6)
            rr = g["y_total"] / balls * alloc / lt - 1
            ta["nb2"] += 1
            ta["b2"] = _ew(ta["b2"] if ta["nb2"] > 1 else None, rr, p["h_team"], ta["nb2"])
            tb["nw2"] += 1
            tb["w2"] = _ew(tb["w2"] if tb["nw2"] > 1 else None, rr, p["h_team"], tb["nw2"])
        ta["last"] = g["day"]
        tb["last"] = g["day"]
        if g.get("xi_bat") is not None and len(g["xi_bat"]):
            state["sheet"][team_key(g["bat"], fmt, gender)] = [str(x) for x in g["xi_bat"]]
        if g.get("xi_bowl") is not None and len(g["xi_bowl"]):
            state["sheet"][team_key(g["bowl"], fmt, gender)] = [str(x) for x in g["xi_bowl"]]
        ck = city_key(g.get("city", ""), g.get("venue", ""))
        if g["inns"] == 1:
            for t in (g["bat"], g["bowl"]):
                d = state["city"].setdefault(f"{canon(t)}|{gender}", {})
                for k in list(d):
                    d[k] *= 1 - 1 / p["h_city"]
                    if d[k] < 0.02:
                        del d[k]
                d[ck] = d.get(ck, 0.0) + 1 / p["h_city"]
        # competition per-ball rates for player ratings (all innings)
        r = state["rate"].setdefault(comp, {"rpb": None, "opb": None, "n": 0, "pprpb": None, "npp": 0})
        if valid_p:
            r["npp"] += 1
            r["pprpb"] = _ew(r["pprpb"], yp / (PERIOD_OVER[fmt] * (5 if fmt == "HUN" else 6)), 200, r["npp"])
        if g.get("legal_balls", 0) >= 30:
            r["n"] += 1
            r["rpb"] = _ew(r["rpb"], g["y_total"] / g["legal_balls"], 200, r["n"])
            r["opb"] = _ew(r["opb"], g["wkts"] / g["legal_balls"], 200, r["n"])
    if players:
        dec = 1 - 1 / p["h_player"]
        for pl in players:
            r = state["rate"].get(pl["comp"])
            if not r or r["rpb"] is None:
                continue
            fmtc = "ODI" if pl["fmt"] == "ODI" else "T20"
            if pl["bat_balls"] > 0 or pl["bat_outs"] > 0:
                b = state["bat"].setdefault(f"{pl['player']}|{fmtc}", [0.0] * 11)
                b[:] = [x * dec for x in b]
                b[0] += pl["bat_runs"]
                b[1] += pl["bat_balls"] * r["rpb"] * 0.95   # balls faced exclude wides
                b[2] += pl["bat_outs"]
                b[3] += pl["bat_balls"] * r["opb"]
                b[4] += pl["bat_balls"]
                b[5] += 1
                b[6] += pl["pp_bat_runs"]
                b[7] += pl["pp_bat_balls"] * (r["pprpb"] or r["rpb"]) * 0.95
                b[8] += pl["pp_bat_balls"]
                if pl["bat_pos"] > 0:
                    b[9] += pl["bat_pos"]
                    b[10] += 1
            if pl["bowl_balls"] > 0:
                o = state["bowl"].setdefault(f"{pl['player']}|{fmtc}", [0.0] * 9)
                o[:] = [x * dec for x in o]
                o[0] += pl["bowl_runs"]
                o[1] += pl["bowl_balls"] * r["rpb"] * 0.97
                o[2] += pl["bowl_wkts"]
                o[3] += pl["bowl_balls"] * r["opb"] * 0.9
                o[4] += pl["bowl_balls"]
                o[5] += 1
                o[6] += pl["pp_bowl_runs"]
                o[7] += pl["pp_bowl_balls"] * (r["pprpb"] or r["rpb"]) * 0.97
                o[8] += pl["pp_bowl_balls"]


def build_table(inn, pl, params: dict | None = None, until=None):
    """Features for every innings row (computed before that day's updates) and the final state.

    inn: innings DataFrame from data.py; pl: players DataFrame. Returns (X ndarray, state)."""
    import pandas as pd

    state = blank_state()
    if params:
        state["P"].update(params)
    inn = inn.sort_values(["date", "match_id", "inns"]).reset_index(drop=True)
    if until is not None:
        inn = inn[inn.date <= pd.Timestamp(until)].reset_index(drop=True)
    meta = inn[["match_id", "comp", "fmt"]].drop_duplicates("match_id").set_index("match_id")
    pl = pl[pl.match_id.isin(meta.index)].copy()
    pl["comp"] = meta.comp.reindex(pl.match_id).to_numpy()
    pl["fmt"] = meta.fmt.reindex(pl.match_id).to_numpy()
    pl_by_day = {d: g.to_dict("records") for d, g in pl.groupby(pl.date.map(lambda t: t.toordinal()))}
    yp = np.select([inn.fmt.eq("ODI"), inn.fmt.eq("HUN")], [inn.y_o10, inn.y_o5], inn.y_o6)
    vp = np.select([inn.fmt.eq("ODI"), inn.fmt.eq("HUN")], [inn.valid_o10, inn.valid_o5], inn.valid_o6).astype(bool)
    recs = inn.assign(day=inn.date.map(lambda t: t.toordinal()), y_p=yp, valid_p=vp,
                      intl=inn.team_type.eq("international")).to_dict("records")
    X = np.full((len(recs), len(FEATURES)), np.nan)
    i = 0
    while i < len(recs):
        j = i
        day = recs[i]["day"]
        while j < len(recs) and recs[j]["day"] == day:
            j += 1
        for k in range(i, j):
            X[k] = features(state, recs[k])
        update(state, recs[i:j], pl_by_day.get(day))
        i = j
    return X, state, inn


# ---------------------------------------------------------------- mean models (fit in validate.py, used by predict.py)
def impute(X, med):
    X = np.asarray(X, float)
    return np.where(np.isfinite(X), X, med)


def export_trees(hgb) -> dict:
    """A fitted sklearn HistGradientBoostingRegressor as plain lists (no pickle; any sklearn version can read it)."""
    trees = []
    for (pred,) in hgb._predictors:
        n = pred.nodes
        trees.append([n["feature_idx"].tolist(), np.round(n["num_threshold"], 9).tolist(), n["left"].tolist(),
                      n["right"].tolist(), n["is_leaf"].astype(int).tolist(), np.round(n["value"], 9).tolist()])
    return {"base": float(np.ravel(hgb._baseline_prediction)[0]), "trees": trees}


def eval_trees(m: dict, X) -> np.ndarray:
    X = np.asarray(X, float)
    out = np.full(len(X), m["base"])
    rows = np.arange(len(X))
    for feat, thr, left, right, leaf, val in m["trees"]:
        feat, thr, left, right = (np.asarray(a) for a in (feat, thr, left, right))
        leaf, val = np.asarray(leaf, bool), np.asarray(val)
        node = np.zeros(len(X), int)
        for _ in range(64):
            active = ~leaf[node]
            if not active.any():
                break
            f = feat[node[active]]
            go_left = X[rows[active], f] <= thr[node[active]]
            node[active] = np.where(go_left, left[node[active]], right[node[active]])
        out += val[node]
    return out


def predict_mean(m: dict, X) -> np.ndarray:
    """m: {"cols", "med", "mu", "sd", "ridge": {"coef", "b"} | None, "gbm": trees | None, "kind", "rel", "naive"}"""
    cols = m["cols"]
    Xz = impute(X, np.asarray(m["med"]))
    lv = Xz[:, cols.index(m["level"])] if m.get("rel") else np.ones(len(Xz))
    preds = []
    if m.get("ridge"):
        z = (Xz - np.asarray(m["mu"])) / np.asarray(m["sd"])
        preds.append((z @ np.asarray(m["ridge"]["coef"]) + m["ridge"]["b"]) * lv)
    if m.get("gbm"):
        base = Xz[:, cols.index(m["naive"])]
        preds.append(base + eval_trees(m["gbm"], Xz) * lv)
    return np.mean(preds, axis=0)


# ---------------------------------------------------------------- predictive distributions
def _phi_cdf(x):
    from math import erf, sqrt
    return 0.5 * (1 + np.vectorize(erf)(np.asarray(x, float) / sqrt(2)))


def cdf(dist: dict, x) -> np.ndarray:
    """Smoothed empirical CDF of standardised residuals (dist["zq"] = residual quantiles, dist["bw"] kernel width)."""
    zq = np.asarray(dist["zq"])
    x = np.atleast_1d(np.asarray(x, float))
    return _phi_cdf((x[:, None] - zq[None, :]) / dist["bw"]).mean(axis=1)


def sd_of(dist: dict, mu):
    return np.maximum(dist["sd_a"] + dist["sd_b"] * np.asarray(mu, float), dist.get("sd_min", 3.0))


def prob_over(dist: dict, mu, line: float):
    """(P(Y > line), P(Y == line)) for an integer outcome Y with mean mu; integer lines can push."""
    mu = np.atleast_1d(np.asarray(mu, float))
    sd = sd_of(dist, mu)
    if float(line) == int(line):
        hi = 1 - cdf(dist, (line + 0.5 - mu) / sd)
        lo = 1 - cdf(dist, (line - 0.5 - mu) / sd)
        return hi, lo - hi
    return 1 - cdf(dist, (line - mu) / sd), np.zeros_like(mu)
