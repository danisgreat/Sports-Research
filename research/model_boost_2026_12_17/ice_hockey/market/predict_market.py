"""Market-anchored ice hockey (NHL) probabilities for the owner's request format (MARKET_SPEC.md, 18 Dec 2026).

predict(game, contracts, as_of=None, market=None) -> list[dict]

* `game`, `contracts`: exactly what ml.one_chat_ops.parse_message / contracts_for return.
* Each contract's own "line" (from the owner's request) is the market input. Without prices the line is taken as a
  standard two-way line (-110 / 1.91 each side): market_p = 0.5.
* `market` (optional) adds prices, by contract label and side, decimal (1.91) or American (-110 / "+105"):
      {"prices": {"L2": {"HOME": 1.80, "AWAY": 2.10}, "L3": {"OVER": -115}},     # closing / current prices
       "open_prices": {"L2": {"HOME": 1.75, "AWAY": 2.15}}}                       # opening prices, if known
  Both sides priced -> multiplicative de-margining; one side only -> the development median overround is removed.
* Returns each contract row with p (probability the side wins; integer total lines also p_push), market_p (the
  line's implied probability), model_p (the v4 boost model, ../predict.py) and basis.

The market layer (params_market.json) was fitted on sportsbookreviewsonline NHL games 2016-01-01..2022-12-31 only:
  priced moneyline / puck line / total -> the model chosen on development years (inner walk-forward log loss);
  no price -> the line-only recalibration of the model chosen the same way.
For as_of on or before 2022-12-31 the fitted layer is not used (it was fitted on those games): p falls back to the
de-margined price when one is given, else to the base model. Non-NHL competitions, 60-minute endpoints, team totals
and puck lines other than +-1.5 keep the base model's p (the layer was not fitted on them) and say so in basis.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
if SPORT not in sys.path:
    sys.path.insert(0, SPORT)
import predict as PR  # noqa: E402  (the v4 boost model)

_P = None


def _params():
    global _P
    if _P is None:
        _P = json.load(open(os.path.join(HERE, "params_market.json")))
    return _P


def _logit(p):
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _sig(z):
    return 1 / (1 + math.exp(-z))


def to_decimal(x):
    if x is None or str(x).strip() == "":
        return None
    v = float(str(x).replace("+", ""))
    if abs(v) >= 100:  # American
        return 1 + v / 100 if v > 0 else 1 + 100 / abs(v)
    if v <= 1:
        raise ValueError(f"price {x!r} is neither decimal (>1) nor American (|x|>=100)")
    return v


def _kind(r):
    fam, endpoint = r.get("family"), str(r.get("endpoint", "")).upper()
    if "REG" in endpoint and "OT" not in endpoint:
        return None
    try:
        line = float(r.get("line"))
    except (TypeError, ValueError):
        line = 0.0
    if fam == "WINNER" or (fam == "HANDICAP" and abs(line) == 0.5):
        return "ML"
    if fam == "HANDICAP" and abs(line) == 1.5:
        return "PL"
    if fam == "TOTAL":
        return "TOT"
    return None


def _side_q(prices, label, a_side, b_side, margin):
    """De-margined probability of side A for a label from whatever prices are given (None if none)."""
    d = (prices or {}).get(label) or {}
    da, db = to_decimal(d.get(a_side)), to_decimal(d.get(b_side))
    if da and db:
        ia, ib = 1 / da, 1 / db
        return ia / (ia + ib), "both sides de-margined"
    if da:
        return min(max((1 / da) / (1 + margin), 1e-4), 1 - 1e-4), f"one side, median margin {margin:.3f} removed"
    if db:
        return 1 - min(max((1 / db) / (1 + margin), 1e-4), 1 - 1e-4), f"one side, median margin {margin:.3f} removed"
    return None, None


def _apply(coefs, terms):
    z = coefs["intercept"]
    for k, v in terms.items():
        z += coefs.get(k, 0.0) * v
    return _sig(z)


def predict(game: dict, contracts: list, as_of: str | None = None, market: dict | None = None) -> list:
    P = _params()
    base = PR.predict(game, contracts, as_of=as_of)
    comp = PR.resolve_comp(game.get("competition", ""))
    fitted_ok = as_of is None or as_of[:10] > P["fit_window"][1]
    market = market or {}
    prices, oprices = market.get("prices") or {}, market.get("open_prices") or {}
    # group by label so complementary sides use the same inputs
    by_label = {}
    for r in base:
        by_label.setdefault(r.get("label"), []).append(r)
    out = []
    for r in base:
        r = dict(r)
        kind = _kind(r)
        p_model = r.get("p")
        r["model_p"] = p_model
        if p_model is None:
            r["market_p"] = None
            out.append(r)
            continue
        push = float(r.get("p_push", 0.0) or 0.0)
        side = r.get("side")
        try:
            line = float(r.get("line"))
        except (TypeError, ValueError):
            line = 0.0
        a_side, b_side = ("OVER", "UNDER") if r.get("family") == "TOTAL" else ("HOME", "AWAY")
        is_a = side == a_side
        mg = P["margins"]
        mkey = {"ML": "ml_c", "PL": "pl_c", "TOT": "tot_c"}.get(kind, "ml_c")
        qa, qnote = _side_q(prices, r.get("label"), a_side, b_side, mg[mkey])
        qa_o, qnote_o = _side_q(oprices, r.get("label"), a_side, b_side, mg.get(mkey.replace("_c", "_o"), mg[mkey]))
        # the side's own model probability given no push, oriented to side A (home / over)
        pc_side = p_model / max(1 - push, 1e-9)
        pa_model = pc_side if is_a else 1 - pc_side
        q_side = None if qa is None else (qa if is_a else 1 - qa)
        r["market_p"] = q_side if q_side is not None else (
            (qa_o if is_a else 1 - qa_o) if qa_o is not None else 0.5)
        notes = []
        if comp != "NHL" or kind is None:
            why = "competition not NHL" if comp != "NHL" else "contract type not in the fitted layer"
            if q_side is not None:
                notes.append(f"{why}: market layer not fitted; p = de-margined price ({qnote})")
                pa = qa
            else:
                notes.append(f"{why}: market layer not fitted; p = base model; market_p = 0.5 nominal (no price)")
                pa = pa_model
        elif not fitted_ok:
            if qa is not None:
                pa = qa
                notes.append("as_of inside the layer's fit window (to 2022-12-31): fitted layer not used; "
                             f"p = de-margined price ({qnote})")
            else:
                pa = pa_model
                notes.append("as_of inside the layer's fit window (to 2022-12-31): fitted layer not used; p = base model")
        else:
            M = P["models"][kind]
            home_line = line if (kind == "PL" and is_a) else (-line if kind == "PL" else 0.0)
            tline = line if kind == "TOT" else 0.0
            lfeat = {"home_is_favourite": 1.0 if home_line < 0 else 0.0, "line_minus_6": tline - 6.0,
                     "integer_line": 1.0 if (kind == "TOT" and float(tline).is_integer()) else 0.0}
            if qa is not None:
                ch = P["chosen"][kind]["priced"]
                if ch not in ("MKT", "CAL", "BLEND"):
                    ch = "BLEND"
                if ch == "MKT":
                    pa = qa
                    notes.append(f"market layer {kind}: p = de-margined price ({qnote}); on development years the "
                                 "model added nothing to the price for this market")
                else:
                    pa = _apply(M[ch], {"logit_p_mkt": _logit(qa), "logit_p_model": _logit(pa_model)})
                    notes.append(f"market layer {kind} {ch} (dev-fitted) on the price ({qnote}) and the model")
            elif qa_o is not None and kind in ("ML", "TOT") and f"{kind}_OPEN" in P["models"]:
                c = P["models"][f"{kind}_OPEN"]["OPENBL"]
                pa = _apply(c, {"logit_p_mkt_open": _logit(qa_o), "logit_p_model": _logit(pa_model)})
                notes.append(f"market layer {kind} opening blend on the opening price ({qnote_o}) and the model")
            else:
                ch = P["chosen"][kind]["noprice"]
                if ch not in ("MODEL", "LINE"):
                    ch = "LINE"
                pa = _apply(M[ch], {"logit_p_model": _logit(pa_model), **lfeat})
                notes.append(f"no price: line-only layer {kind} {ch} (dev-fitted recalibration of the model at the "
                             "request's line); market_p = 0.5 for a standard two-way line")
        p_side = pa if is_a else 1 - pa
        r["p"] = min(max(p_side * (1 - push), 1e-6), 1 - 1e-6)
        if push > 0:
            r["p_push"] = push
        r["basis"] = (r.get("basis") or "") + "; " + "; ".join(notes)
        out.append(r)
    return out
