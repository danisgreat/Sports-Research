"""Market-anchored rugby league probabilities (market.py, 18 December 2026).

    predict(game, contracts, as_of=None, market=None) -> list[dict]

Each contract row's own "line" (from the owner's request) is the market input. At a standard two-way line the
market's probability is taken as 0.5; when `market` gives prices the de-margined probability is used instead:

    market = {"HANDICAP": {"HOME": 1.90, "AWAY": 1.95},
              "TOTAL":    {"OVER": 1.87, "UNDER": 2.00},
              "WINNER":   {"HOME": 1.55, "AWAY": 2.60}}       # any subset; decimal prices

The score model's own probability at that line (../predict.py, walk-forward rating blend) is combined with the
market's probability by the blend fitted on Betfair NRL/NRLW development events only (params_market.json):

    logit p = intercept + a_market * logit(market_p) + b_model * logit(p_model)

Pushes: whole-number lines keep the score model's P(push); the two sides add up to 1 - p_push. Every row gets "p",
"p_push", "basis", "market_p" and "p_model" (the score model's own probability, for reference). The coefficients were
fitted on NRL and NRLW; other competitions use them too and the basis says so. WINNER rows without prices have no
market anchor: they get the score model's probability and the basis says so.
"""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
_cache: dict = {}


def _base():
    if "base" not in _cache:
        spec = importlib.util.spec_from_file_location("rl_predict_base", HERE.parent / "predict.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _cache["base"] = m
    return _cache["base"]


def _params():
    if "par" not in _cache:
        _cache["par"] = json.loads((HERE / "params_market.json").read_text())
    return _cache["par"]


def _logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _sig(x):
    return 1 / (1 + math.exp(-x))


FIRST = {"HANDICAP": "HOME", "TOTAL": "OVER", "WINNER": "HOME"}
SECOND = {"HANDICAP": "AWAY", "TOTAL": "UNDER", "WINNER": "AWAY"}


def _market_first(fam, market):
    """De-margined probability of the first side (home / over) from prices, or None."""
    if not market or fam not in market:
        return None
    pr = market[fam] or {}
    a, b = pr.get(FIRST[fam]), pr.get(SECOND[fam])
    try:
        a, b = float(a), float(b)
    except (TypeError, ValueError):
        return None
    if a <= 1 or b <= 1:
        return None
    qa, qb = 1 / a, 1 / b
    return qa / (qa + qb)


def predict(game: dict, contracts: list[dict], as_of=None, market: dict | None = None) -> list[dict]:
    base = _base().predict(game, contracts, as_of)
    par = _params()
    comp = str(game.get("competition", ""))
    nrl_like = _base().resolve_pool(comp)[0] in ("NRL", "NRLW")
    out = []
    for r in base:
        r = dict(r)
        fam, side = r.get("family"), r.get("side")
        if r.get("p") is None or fam not in FIRST:
            r.setdefault("market_p", None)
            out.append(r)
            continue
        push = float(r.get("p_push") or 0.0)
        live = max(1 - push, 1e-9)
        pm_side = r["p"] / live                       # score model, P(side | no push)
        first = side == FIRST[fam]
        pm_first = pm_side if first else 1 - pm_side
        mk = _market_first(fam, market)
        note = []
        if mk is None and fam == "WINNER":
            q_first = pm_first
            note.append("no head-to-head price given: score model only (no market anchor)")
            mk_first = None
        else:
            if mk is None:
                mk_first = 0.5
                note.append("market_p 0.5 (standard two-way line, no prices given)")
            else:
                mk_first = mk
                note.append(f"market_p {mk:.3f} from the given prices (de-margined)")
            bl = par[fam]["deploy_blend"]
            q_first = _sig(bl["intercept"] + bl["a_market"] * _logit(mk_first) + bl["b_model"] * _logit(pm_first))
            note.append(f"blend a={bl['a_market']:.2f} b={bl['b_model']:.2f} c={bl['intercept']:+.3f} "
                        f"(Betfair NRL/NRLW, {bl['fitted_on']})")
        if not nrl_like:
            note.append("coefficients fitted on NRL/NRLW, applied to this competition")
        q_side = q_first if first else 1 - q_first
        r["p_model"] = r["p"]
        r["p"] = q_side * live
        r["p_push"] = push
        r["market_p"] = None if mk_first is None else (mk_first if first else 1 - mk_first)
        r["basis"] = "market-anchored: " + "; ".join(note) + f" | score model p {r['p_model']:.3f}: " + str(r.get("basis", ""))
        out.append(r)
    return out
