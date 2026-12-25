"""Improved Australian rules (AFL, AFLW) predictor, improvement round 18 December 2026 (research only; committed files only).

    from predict_improved import predict
    rows = predict(game, contracts)       # same signature and fields as best/predict_best.py

What changes against best/predict_best.py (see REPORT_IMPROVE.md; results/improve_compare.csv):
  p_model       the score model with AFLW-tuned rating dynamics (faster learning, stronger early-season step, more
                off-season regression; it replaces the boost's rating component, one third of its average) and a
                player-value team strength (summed best-22 values of the team's last 5 games; the named 22 when a
                full Lineups line is given).
  p_model_info  p_model plus the weather line (rain, wind, cold; roofed ground = none) and the selection change implied by
                Out/Lineups. Walk-forward, these cut the grid log loss of the score model (AFL test 2023-2026: -0.0032,
                interval -0.0066 to +0.0003) - measured with observed weather and played teams, an upper bound.
  p             best's p, except TOTAL: the development-frozen residual s = 0.0224 x (improved projected total - market
                median) moves the market ladder. On the untouched test years this did not beat best (+0.0003 log loss,
                interval -0.0003 to +0.0009), so the coordinator's acceptance rule keeps best/predict_best.py.
Every other field (market_p, info_used, info_missing, quality, bet, ...) is best's. bet stays "NO BET" (or best's
"WATCH: ..." on the AFLW home handicap side): no betting rule was added or tried in this round.
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
for _p in (SPORT, os.path.join(SPORT, "market"), os.path.join(SPORT, "best")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import predict as P  # noqa: E402
import predict_market as PM  # noqa: E402
import predict_best as B  # noqa: E402

PAR = os.path.join(HERE, "params")
PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules")
_C: dict = {}


def load() -> dict:
    if "p" not in _C:
        _C["p"] = json.load(open(os.path.join(PAR, "improve_params.json"), encoding="utf8"))
        _C["aflw"] = json.load(open(os.path.join(PAR, "aflw_rating_state_2026_12_15.json"), encoding="utf8"))
        _C["base"] = {r["team"]: float(r["B_next"]) for r in csv.DictReader(open(os.path.join(PAR, "team_selection_baseline_2026_12_15.csv"), encoding="utf8"))}
    return _C["p"]


# ------------------------------------------------------------------ AFLW rating swap
def _aflw_state(as_of: str | None, history):
    """The committed state, or (as_of before it) the AFLW ratings re-run on games known before as_of."""
    prm = load()
    if as_of is None or as_of[:10] >= prm["as_of"]:
        return _C["aflw"], "AFLW-tuned rating state through 15 Dec 2026"
    import hashlib
    import pandas as pd
    hk = None if history is None else hashlib.sha1(pd.util.hash_pandas_object(history, index=False).values.tobytes()).hexdigest()
    key = ("aflw", as_of[:10], hk)
    if key not in _C:
        import pandas as pd
        import model as M
        import validate as V
        h = history
        if h is None:
            if not os.path.exists(P.PRIVATE_GAMES):
                _C[key] = (None, "AFLW-tuned rating not available before the committed state (no history): not applied")
                return _C[key]
            h = pd.read_csv(P.PRIVATE_GAMES)
        h = h[(h.comp == "AFLW") & (h.date.astype(str) < as_of[:10])]
        if len(h) < 20:
            _C[key] = (None, "too few AFLW games before as_of: AFLW-tuned rating not applied")
            return _C[key]
        d = M.prep(h)
        p_old = dict(V.params())
        p_new = dict(p_old, **prm["score"]["aflw_params"])
        _, so = M.rate(d, p_old, return_state=True)
        _, sn = M.rate(d, p_new, return_state=True)
        teams = {t: dict(A_old=A, D_old=so["D"][(c, t)], A_new=sn["A"][(c, t)], D_new=sn["D"][(c, t)], last=int(so["last"][(c, t)]))
                 for (c, t), A in so["A"].items()}
        _C[key] = (dict(teams=teams, regress_old=p_old["regress"], regress_new=p_new["regress"], gap=p_old["gap"]),
                   f"AFLW-tuned rating re-run on games before {as_of[:10]}")
    return _C[key]


def aflw_delta(fit: dict, home: str | None, away: str | None, day: int, st: dict | None) -> float:
    """(AFLW-tuned rating margin - base rating margin) / 3, in points (the travel/venue term is the same in both)."""
    if st is None:
        return 0.0
    w = load()["score"]["aflw_swap_weight"]
    c = fit["comps"]["AFLW"]
    sc = c["L"] * P.M.length_factor("AFLW", date.fromordinal(day).isoformat()) / 90.0

    def s(t, which):
        r = st["teams"].get(t)
        if r is None:
            return 0.0
        S = r[f"A_{which}"] + r[f"D_{which}"]
        if day - r["last"] > st["gap"]:
            S *= st[f"regress_{which}"]
        return S

    dn = (s(home, "new") - s(away, "new")) - (s(home, "old") - s(away, "old"))
    return w * dn * sc


# ------------------------------------------------------------------ player values
def _values():
    if "pv" not in _C:
        _C["pv"] = list(csv.DictReader(open(B.PLAYER_VALUES, encoding="utf8"))) if os.path.exists(B.PLAYER_VALUES) else []
    return _C["pv"]


def _match(name: str, team: str | None):
    low = name.lower().strip()
    cand = [r for r in _values() if r["team"] == team and (r["player"].lower() == low or r["player"].lower().endswith(" " + low))]
    return cand[0] if len(cand) == 1 else None


def selection_strength(info: dict, game: dict, home: str | None, away: str | None, notes: list) -> dict:
    """S (summed best-22 values) and B (last-5 mean) per side; S from a full Lineups line, else B minus Out players."""
    prm = load()["score"]
    repl, prior, topn = prm["replacement_value"], prm["prior_value"], prm["top_n"]
    out = {}
    lineups = B.parse_people(info.get("lineups", []) + info.get("lineup", []), game)
    outs = B.parse_people(info.get("out", []) + info.get("injuries", []), game)
    for side, team in (("HOME", home), ("AWAY", away)):
        b = _C["base"].get(team)
        if b is None:
            out[side] = None
            continue
        S, how = b, "usual team (last 5 games)"
        names = lineups.get(side, [])
        if len(names) >= 18:
            vals = sorted([float(m["value"]) if (m := _match(n, team)) else prior for n in names], reverse=True)[:topn]
            S = sum(vals) + prior * max(topn - len(vals), 0)
            how = f"named team ({len(names)} names)"
        else:
            lost = 0.0
            for n in outs.get(side, []):
                m = _match(n, team)
                if m:
                    lost += max(float(m["value"]) - repl, 0.0)
            if lost:
                S, how = b - lost, f"usual team minus Out ({lost:.0f} value units)"
        out[side] = dict(S=S, B=b, how=how)
    if out.get("HOME") and out.get("AWAY"):
        notes.append(f"player-value strength: {home} {out['HOME']['how']}, {away} {out['AWAY']['how']}")
    return out


# ------------------------------------------------------------------ predict
def _centre_from_market_p(p_up: float, b: float, x: float, integer: bool) -> float:
    """The ladder centre a such that the up side's share (excluding the push) at x equals p_up."""
    if not integer:
        return PM._logit(p_up) - b * x
    lo, hi = -60.0, 60.0
    for _ in range(80):
        a = (lo + hi) / 2
        up, _, dn = PM._side_probs(a, b, x, True)
        if up / (up + dn) < p_up:
            lo = a
        else:
            hi = a
    return (lo + hi) / 2


def _shift_contract(c: dict, dm: float, dt: float) -> dict:
    fam = c.get("family")
    if fam == "TOTAL":
        return dict(c, line=str(float(c["line"]) - dt))
    if fam == "HANDICAP":
        L = float(c["line"])
        return dict(c, line=str(L + dm if c.get("side") == "HOME" else L - dm))
    return c


def predict(game: dict, contracts: list[dict], as_of: str | None = None, history=None, draws: int = 100_000) -> list[dict]:
    prm = load()
    rows = B.predict(game, contracts, as_of=as_of, history=history, draws=draws)
    info = {k.lower(): v for k, v in (game.get("info") or {}).items()}
    notes: list[str] = []
    fit, _ = P._fit_for(as_of, history)
    comp = P.competition(game.get("competition", ""))
    comp_fit = comp if comp in fit["comps"] else "AFL"
    home, away = P.team_name(game.get("home", "")), P.team_name(game.get("away", ""))
    start = game.get("scheduled_start") or as_of or fit["as_of"]
    day = date.fromisoformat(str(start)[:10]).toordinal()
    g = dict(game)
    vtext = " ".join(info.get("venue", []))
    roofed = False
    if vtext:
        venue, vstate, neutral = B.resolve_venue(vtext, fit, comp_fit)
        g["venue"], g["venue_state"], g["neutral"] = venue, vstate, bool(game.get("neutral")) or neutral
        roofed = venue in B.ROOFED
    text = (str(g.get("competition", "")) + " " + str(g.get("stage", ""))).lower()
    final = bool(g.get("final")) or "final" in text
    row = P._features(fit, comp_fit, home, away, day, final, bool(g.get("neutral")), g.get("venue"), g.get("venue_state"), [])
    mu_m, mu_t = (float(v) for v in P.project(fit, comp_fit, row))
    cf = prm["score"]["coefs"]
    # ---- p_model: AFLW-tuned rating + player-value level (usual teams)
    dm = dt = 0.0
    if comp_fit == "AFLW":
        st, snote = _aflw_state(as_of, history)
        dm += aflw_delta(fit, home, away, day, st)
        notes.append(f"{snote}: margin {dm:+.1f} pts")
    sel = {}
    pv_ok = comp_fit == "AFL" and (as_of is None or as_of[:10] >= prm["as_of"])
    if comp_fit == "AFL" and not pv_ok:
        notes.append("player values are as of 15 Dec 2026: not applied before that date (leakage)")
    if pv_ok:
        sel = selection_strength({"lineups": [], "out": []}, g, home, away, [])
        if sel.get("HOME") and sel.get("AWAY"):
            dm += cf["m"].get("pv_lvl", 0.0) * (sel["HOME"]["B"] - sel["AWAY"]["B"]) / 100.0
    dm_model, dt_model = dm, dt
    # ---- p_model_info: + weather + selection change
    w = B.parse_weather(info.get("weather", []))
    wi = prm["score"]["weather_impute"]
    have_wx = bool(info.get("weather")) or roofed
    if roofed:
        rain = rpre = wind = cold = 0.0
    else:
        rain = math.log1p(w["rain_mm"]) if "rain_mm" in w else wi["rain_log1p"]
        rpre = wi["rpre_log1p"]          # rain in the hours before the bounce is not in a request line: its mean
        wind = w.get("wind_kmh", wi["wind"])
        cold = max(12.0 - w["temp_c"], 0.0) / 10.0 if "temp_c" in w else wi["cold"]
    t100 = mu_t / 100.0
    tc = cf.get("t", {})
    wx_corr = t100 * (tc.get("wx_rain", 0) * rain + tc.get("wx_rpre", 0) * rpre + tc.get("wx_wind", 0) * wind / 10.0
                      + tc.get("wx_cold", 0) * cold + tc.get("wx_rain_w", 0) * rain * (comp_fit == "AFLW"))
    sel_info = {}
    if pv_ok and any(info.get(k) for k in ("out", "injuries", "lineups", "lineup")):
        sel_info = selection_strength(info, g, home, away, notes)
    dm_info, dt_info = dm_model, dt_model + (wx_corr if have_wx else 0.0)
    dt_sel = 0.0
    if sel_info.get("HOME") and sel_info.get("AWAY"):
        h_, a_ = sel_info["HOME"], sel_info["AWAY"]
        dm_info += (cf["m"].get("pv_lvl", 0.0) * ((h_["S"] - a_["S"]) - (h_["B"] - a_["B"])) / 100.0
                    + cf["m"].get("pv_dev", 0.0) * ((h_["S"] - h_["B"]) - (a_["S"] - a_["B"])) / 100.0)
        dt_sel = tc.get("pv_sum", 0.0) * ((h_["S"] - h_["B"]) + (a_["S"] - a_["B"])) / 100.0
        dt_info += dt_sel
    if have_wx:
        notes.append(f"weather correction of the improved total {wx_corr:+.1f} pts (p_model_info)")

    def _sim(dm_, dt_):
        if abs(dm_) < 1e-9 and abs(dt_) < 1e-9:
            return None
        sh = [_shift_contract(c, dm_, dt_) for c in contracts]
        return P.predict(g, sh, as_of=as_of, history=history, draws=draws)

    r_model = _sim(dm_model, dt_model)
    r_info = _sim(dm_info, dt_info) if (dm_info, dt_info) != (dm_model, dt_model) else r_model

    def _cond(r):
        return r["p"] / (1 - r["p_push"]) if r.get("p") is not None and r.get("p_push") is not None and r["p_push"] < 1 else r.get("p")

    # ---- the market residual (frozen development choice)
    fz = prm["market"]["frozen"]
    out = []
    for i, (c, r) in enumerate(zip(contracts, rows)):
        r = dict(r)
        r["p_best"] = r.get("p")
        if r_model is not None and c.get("family") in ("HANDICAP", "TOTAL"):
            r["p_model"] = _cond(r_model[i])
        if r_info is not None and c.get("family") in ("HANDICAP", "TOTAL"):
            r["p_model_info"] = _cond(r_info[i])
        elif r_model is not None and c.get("family") in ("HANDICAP", "TOTAL"):
            r["p_model_info"] = r["p_model"]
        extra = ""
        fam = c.get("family")
        if fam == "TOTAL" and fz["TOTAL"]["use_improved"] and r.get("p") is not None and r.get("market_p") is not None:
            ck = "AFLW" if comp_fit == "AFLW" else "AFL"
            b = PM.load()["slope"][f"{ck}|TOTAL"]
            x = float(c["line"])
            integer = abs(x - round(x)) < 1e-9
            p_up_mkt = r["market_p"] if c.get("side") == "OVER" else 1 - r["market_p"]
            a = _centre_from_market_p(p_up_mkt, b, x, integer)
            med = -a / b
            proj2_t = mu_t + dt_model + wx_corr + dt_sel      # as in the development fit: weather always in (imputed if absent)
            wcoef = fz["TOTAL"]["model"]["w"][0]
            s = wcoef * (proj2_t - med)
            up, push, dn = PM._side_probs(a - b * s, b, x, integer)
            p = up if c.get("side") == "OVER" else dn
            r["p"], r["p_push"] = float(min(max(p, 1e-6), 1 - 1e-6)), float(push)
            extra = (f"improved: total residual {s:+.2f} pts = {wcoef:.4f} x (improved total {proj2_t:.1f} - market median {med:.1f}) "
                     f"[development choice; not better than best on the test years]")
        else:
            extra = "improved: p = best's p (no residual change for this family)"
        r["basis"] = (r.get("basis") or "") + "; " + extra + ("; " + "; ".join(dict.fromkeys(notes)) if notes else "") + \
            f"; improved score model: margin {mu_m + dm_model:+.1f}, total {mu_t + dt_model:.1f} (with info: {mu_m + dm_info:+.1f}, {mu_t + dt_info:.1f})"
        out.append(r)
    return out


if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(SPORT, "../../..")))
    from ml.one_chat_ops import contracts_for, parse_message
    msg = "" if sys.stdin.isatty() else sys.stdin.read()
    if not msg.strip():
        msg = ("Upcoming Australian Rules Game: Collingwood vs Carlton, AFL,\n"
               "Estimated Game Time Start: 20 March 2027, 7:40 PM AEDT (can be delayed so continue the process as normal)\n\n"
               "Collingwood -12.5\nCarlton +12.5\nCombined Total: Over/Under 165.5 Points\n")
    gm = parse_message(msg)
    for rr in predict(gm, contracts_for(gm)):
        print(rr["label"], rr["family"], rr["side"], rr["line"], round(rr["p"], 4), "best", round(rr["p_best"], 4), round(rr["p_push"], 4),
              "model", round(rr["p_model"], 3), "info", round(rr["p_model_info"], 3), rr["quality"], rr["bet"])
