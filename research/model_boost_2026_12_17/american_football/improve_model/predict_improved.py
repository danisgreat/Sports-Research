"""Improved American football model (improvement round, 18 December 2026).

    from research.model_boost_2026_12_17.american_football.improve_model.predict_improved import predict
    rows = predict(game, contracts, as_of=None)

Same signature and outputs as best/predict_best.py (p, p_push, p_model, market_p, market_p_assumed, info_used,
info_missing, quality, bet, basis). It runs predict_best and then changes only what validate_improved.py showed to be
better out of time (development 2017-2022 chose, test 2023-2026 confirmed once; results/improve_compare.csv):

  1. WINNER with no moneyline Price, when the same request carries the spread (NFL and college): p comes from the
     line-anchored margin distribution (anchor.py: Student-t centred on the request's spread, scale by the size of the
     spread and the request's total line, key-number weights, fitted on earlier seasons' closing lines). Test years:
     log loss 0.5264 -> 0.5086 (difference -0.0178, 95% -0.0236 to -0.0121), 3,875 games.
  2. HANDICAP on whole-number college lines: P(push) comes from the same anchored distribution (key numbers sit on
     the line, not on the score model's mean); p for each side keeps best's split of the decided outcome.
     Test years, college: -0.00092 (-0.00186 to -0.00006); HANDICAP family: -0.00066 (-0.00133 to -0.00005).
  3. WINNER for NCAA FBS games with no spread line and no moneyline Price: the score model's margin mean is shifted by
     the DATA agent's college starting-QB block (QB line of the request, else the team's usual starter; table and
     ridge in params/cfb_qb_state.json, as of 15 Dec 2026, applied only to live predictions). Test years (second,
     separate run): FBS winner log loss -0.0029 (-0.0044 to -0.0014); WINNER (no line) family -0.0013
     (-0.0020 to -0.0006).
Everything else (TOTAL, NFL handicap pushes, NFL/FCS/CFL/preseason WINNER without a line, WINNER with a moneyline
Price, the WATCH rules and the bet field) is exactly predict_best's. Rules that passed a frozen test: none, so never BET.

Committed files only (numpy): ../best, ../edge/params_v2, ../market/params, ../params and params/improve_params.json.
The anchored fits are stored per calendar year (fitted on games before 1 January of that year), so a prediction as of
a past date uses only earlier games.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import anchor as A  # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PB = _load("af_improve_pb", os.path.join(PARENT, "best", "predict_best.py"))
_P: dict = {}
LIVE_FROM = "2026-12-16"  # dates after the last game in the fits use the live (2027) parameters


def _params():
    if not _P:
        _P.update(json.load(open(os.path.join(HERE, "params", "improve_params.json"), encoding="utf8")))
    return _P


def _choice(seg_start):
    for k, v in _params()["choices"].items():
        if k.startswith(seg_start):
            return v
    return None


def _year_key(as_of):
    if as_of is None or str(as_of)[:10] >= LIVE_FROM:
        return "2027"
    return str(min(max(int(str(as_of)[:4]), 2017), 2027))


def _request_lines(contracts):
    """Home spread (home side's handicap) and total line of the request (first label of each family)."""
    L_sp = L_to = None
    for c in contracts:
        fam = (c.get("family") or "").upper()
        line = c.get("line")
        if line in (None, ""):
            continue
        try:
            v = float(line)
        except ValueError:
            continue
        side = (c.get("side") or "").upper()
        if fam == "HANDICAP" and L_sp is None and side in ("HOME", "AWAY"):
            L_sp = v if side == "HOME" else -v
        elif fam == "TOTAL" and L_to is None:
            L_to = v
    return L_sp, L_to


_Q: dict = {}


def _qb_state():
    if not _Q:
        _Q.update(json.load(open(os.path.join(HERE, "params", "cfb_qb_state.json"), encoding="utf8")))
    return _Q


def _qb_side(key, name):
    """College starter features (change, new, value, value gap) for one team; name None = the team's last starter."""
    Q = _qb_state()
    t = Q["teams"].get(key or "")
    if t is None:
        return None, "team not in the college QB table"
    lm, K = Q["league_mean"], Q["k_prior"]
    qid = t["last"]
    how = "usual starter assumed"
    if name:
        nn = PB.V2._norm(name)
        cands = [k for k, q in Q["qbs"].items() if PB.V2._norm(q["name"]) == nn]
        if t["last"] in cands:
            qid, how = t["last"], "named QB is the usual starter"
        elif cands:
            qid, how = max(cands, key=lambda k: Q["qbs"][k]["n"]), "named QB found"
        else:
            qid, how = None, "named QB has no college start in the data: new starter assumed"
    if qid is None:
        n, val = 0, 0.0
    else:
        q = Q["qbs"][qid]
        n, val = q["n"], (q["ay"] + K * lm) / (q["db"] + K) - lm
    return dict(chg=float(qid != t["last"]), new=float(n < 3), delta=float(val - t["recent"]), val=float(val)), how


def _qb_shift(keys, qb_info):
    """Margin shift (points, home minus away) from the college starting-QB block; None if a team is unknown."""
    Q = _qb_state()
    sides = []
    hows = []
    for s, k in zip(("HOME", "AWAY"), keys):
        f, how = _qb_side(k, qb_info.get(s))
        if f is None:
            return None, how
        sides.append(f)
        hows.append(f"{s.lower()}: {how}")
    h, a = sides
    x = np.array([h["chg"] - a["chg"], h["new"] - a["new"], h["delta"] - a["delta"], h["val"] - a["val"]])
    return float(np.array(Q["coef"]) @ x), "; ".join(hows)


def predict(game: dict, contracts: list, as_of: str | None = None) -> list:
    rows = PB.predict(game, contracts, as_of=as_of)
    comp = PB.V1.resolve_comp(game.get("competition", "")) or "NCAA"
    grp = PB._grp(comp)
    if grp not in ("NFL", "NCAA"):
        for r in rows:
            r["basis"] = (r.get("basis") or "") + "; improvement round: no change for this competition"
        return rows
    par = _params()["anchored"][grp][_year_key(as_of)]
    L_sp, L_to = _request_lines(contracts)
    ch_push = {"HANDICAP": _choice(f"{grp} HANDICAP"), "TOTAL": _choice(f"{grp} TOTAL")}
    ch_win = _choice(f"{grp} WINNER, spread")
    qb_choice = json.load(open(os.path.join(HERE, "params", "frozen_choices_qb.json"), encoding="utf8"))["candidate"]
    live = as_of is None or str(as_of)[:10] >= LIVE_FROM
    for r in rows:
        fam = (r.get("family") or "").upper()
        side = (r.get("side") or "").upper()
        if r.get("p") is None:
            continue
        notes = []
        if fam in ("HANDICAP", "TOTAL") and ch_push[fam] == "P1 anchored":
            L = float(r["line"])
            if abs(L - round(L)) < 1e-9:
                old = float(r.get("p_push", 0.0) or 0.0)
                if fam == "HANDICAP":
                    LA = L if side == "HOME" else -L
                    new = float(A.push_margin(A.anchored_margin(par, [LA], [L_to if L_to is not None else np.nan]),
                                              [LA])[0])
                else:
                    new = float(A.push_total(A.anchored_total(par, [L]), [L])[0])
                q = r["p"] / max(1 - old, 1e-12)
                qm = r["market_p"] / max(1 - old, 1e-12) if r.get("market_p") is not None else None
                r["p"] = float(q * (1 - new))
                if qm is not None:
                    r["market_p"] = float(qm * (1 - new))
                r["p_push"] = new
                notes.append(f"P(push) {new:.3f} from the line-anchored distribution (score model {old:.3f}; key "
                             "numbers on the line; better out of time on college lines)")
        elif fam == "WINNER" and ch_win == "W1 anchored" and r.get("market_p_assumed") and L_sp is not None:
            push = float(r.get("p_push", 0.0) or 0.0)
            pw = float(A.win_tie(A.anchored_margin(par, [L_sp], [L_to if L_to is not None else np.nan]))[0][0])
            q = pw if side == "HOME" else 1 - pw
            old = r["p"] / max(1 - push, 1e-12)
            r["p"] = float(q * (1 - push))
            notes.append(f"p from the request's spread (home {L_sp:+g}"
                         + (f", total {L_to:g}" if L_to is not None else "")
                         + f") through the line-anchored distribution: {q:.3f} (score model {old:.3f}); out of time "
                         "this beat the score model by 0.018 log loss and matched the moneyline market")
        elif (fam == "WINNER" and grp == "NCAA" and r.get("market_p_assumed") and L_sp is None
              and qb_choice.startswith("R3")):
            info = PB.parse_info(game)
            g2 = dict(game)
            if info.get("neutral"):
                g2["neutral"] = True
            pm, pt, ctx = PB.PM._context(g2, as_of)
            if ctx["comp"] != "NCAA FBS":
                notes.append("college QB block applies to FBS games only")
            elif not live:
                notes.append("college QB table is as of 15 Dec 2026: not applied to an earlier as_of date (no leakage)")
            else:
                shift, how = _qb_shift(ctx["keys"], info.get("qb", {}))
                if shift is None:
                    notes.append(f"college QB block not applied ({how})")
                else:
                    C1 = PB.V1._load()
                    yk = max(C1["stage2"], key=int)
                    pm2, _ = PB.V1._pmfs(ctx["mu_m"] + shift, ctx["mu_t"], C1["stage3"][yk]["NCAA"])
                    w, l_, tie = pm2[PB.V1.MR > 0].sum(), pm2[PB.V1.MR < 0].sum(), pm2[PB.V1.MR == 0].sum()
                    q = w / (w + l_) if side == "HOME" else l_ / (w + l_)
                    push = float(r.get("p_push", 0.0) or 0.0)
                    old = r["p"] / max(1 - push, 1e-12)
                    r["p"] = float(q * (1 - push))
                    if "qb" in (info.get("present") or []):
                        r["info_used"] = sorted(set(r["info_used"]) | {"qb"})
                    else:
                        r["info_missing"] = sorted(set(r["info_missing"]) | {"qb"})
                        if r["quality"] == "FULL":
                            r["quality"] = "PARTIAL"
                    notes.append(f"college starting-QB block: margin shift {shift:+.2f} points ({how}); p {q:.3f} "
                                 f"(score model {old:.3f}); out of time this lowered FBS winner log loss by 0.0029")
        r["basis"] = (r.get("basis") or "") + ("; improvement round: " + "; ".join(notes) if notes
                                               else "; improvement round: no change for this contract")
    return rows
