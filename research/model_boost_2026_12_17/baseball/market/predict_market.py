"""Market-anchored baseball probabilities (18 December 2026; owner allowed bookmaker lines as model inputs).

    from predict_market import predict
    rows = predict(game, contracts, as_of=None, market=None)

`game` and `contracts` are what ml.one_chat_ops.parse_message / contracts_for return. Each contract row's own "line"
(from the owner's request) is the market input. `market` (optional dict) may add:
    when            "close" (default; the request's line is treated as a late price) or "open" (an early line)
    prices          {"TOTAL|OVER": -105, "TOTAL|UNDER": -115, "WINNER|HOME": -150, "WINNER|AWAY": 130,
                     "HANDICAP|HOME": 140, "HANDICAP|AWAY": -160}  American (|x| >= 100) or decimal odds
A contract row may also carry its own "price". Optional pre-game game keys are those of ../edge/predict_v2.py
(temp_f, roof_closed, night, umpire_effect_runs, home/away_bullpen_outs_3d, ...); missing ones take their averages.

Returns each contract row with:
    p          P(side wins), pushes separated: p(side) + p(other side) + p_push = 1
    p_push     P(push) at an integer line (from the model's score distribution)
    market_p   the line's implied no-vig probability of the side (0.5 at a standard -110 two-way line unless prices
               are given); "market_p_assumed" True when no price was supplied
    p_model    the score-only model's probability (predict_v2) for reference
    ev         expected return per unit at the supplied (or assumed -110) price
    basis      which model produced p

Which model (frozen on development years 2014-2022, see REPORT_MARKET.md; parameters refitted on 2014-2026):
    MLB TOTAL, close: blend  logit p = c + a*logit(market) + b*(logit(model) - logit(market))
    MLB TOTAL, open : market-residual (resid_x): logit p = logit(market) + b'x (model gap, line, temperature, roof,
                      night, umpire, bullpen fatigue, April); also "p_close_hat" = the opening-line model's predicted
                      closing probability and "f3_signal" (rule F3: EV at the opener >= 2% using p_close_hat)
    MLB WINNER, open: blend; close: the market itself (the model adds nothing at the close)
    MLB HANDICAP (run line): the market itself
    WINNER / HANDICAP without prices, and every non-MLB competition: the model's own probability (no market
    anchor is possible from a line alone; said in basis).
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "edge"))
sys.path.insert(0, str(HERE.parent))
import predict_v2 as P2  # noqa: E402

PARAMS = json.loads((HERE / "params_market.json").read_text(encoding="utf8"))
FIT = "deploy_2014_2026"
STD_PRICE = -110.0


def _logit(p):
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _sig(z):
    return 1 / (1 + math.exp(-z))


def _dec(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    if abs(v) >= 100:
        return 1 + v / 100 if v > 0 else 1 + 100 / abs(v)
    return v if v > 1 else None


def _f(game, key):
    v = game.get(key)
    try:
        return float(v) if v is not None and str(v).strip() != "" else None
    except (TypeError, ValueError):
        return None


def _flag(game, key):
    v = game.get(key)
    if v is None:
        return None
    return 1.0 if str(v).lower() in ("1", "true", "yes") else 0.0


def _month(game):
    s = game.get("scheduled_start") or game.get("date")
    try:
        t = datetime.fromisoformat(str(s))
        if t.tzinfo is not None:
            t = t.astimezone(timezone.utc) - timedelta(hours=5)  # US local date of an MLB game
        return t.month
    except (TypeError, ValueError):
        return None


def _prices(fam, side, c, market):
    other = {"HOME": "AWAY", "AWAY": "HOME", "OVER": "UNDER", "UNDER": "OVER"}.get(side)
    pr = (market or {}).get("prices") or {}
    own = _dec(c.get("price")) or _dec(pr.get(f"{fam}|{side}"))
    opp = _dec(pr.get(f"{fam}|{other}"))
    return own, opp


def _market_p(own, opp):
    if own and opp:
        return (1 / own) / (1 / own + 1 / opp), False
    if own:
        return min(max((1 / own) / 1.045, 0.01), 0.99), False  # one price: remove a typical 4.5% margin
    if opp:
        return 1 - min(max((1 / opp) / 1.045, 0.01), 0.99), False
    return 0.5, True


def _features(game, when, line, model_mean):
    m = PARAMS["feature_means"][when]
    dome = _flag(game, "roof_closed")
    dome = m["dome"] if dome is None else dome
    t = _f(game, "temp_f")
    temp = 0.0 if dome == 1.0 else (m["temp"] if t is None else (t - 72) / 10)
    night = _flag(game, "night")
    ump = _f(game, "umpire_effect_runs")
    h3, a3 = _f(game, "home_bullpen_outs_3d"), _f(game, "away_bullpen_outs_3d")
    pen3 = m["pen3"] if h3 is None or a3 is None else (h3 + a3) / 54
    mo = _month(game)
    return {"const": 1.0, "line_minus_8.5": line - 8.5, "model_mean_minus_line": model_mean - line, "temp": temp,
            "dome": dome, "night": m["night"] if night is None else night,
            "umpire": m["ump"] if ump is None else ump / 8.8, "bullpen_fatigue": pen3,
            "april": 0.0 if mo is None else float(mo <= 4)}


def _apply(fit, lm, gap, x):
    z = 0.0 if fit["spec"] in ("blend", "recal") else lm
    for nm, b in zip(fit["names"], fit["coef"]):
        if nm == "logit_mkt":
            z += b * lm
        elif nm == "model_minus_mkt":
            z += b * gap
        else:
            z += b * x.get(nm, 0.0)
    return _sig(z)


def predict(game: dict, contracts: list[dict], as_of=None, market: dict | None = None) -> list[dict]:
    market = market or {}
    when = "o" if str(market.get("when", "close")).lower().startswith("o") else "c"
    g = dict(game)
    if when == "o":  # the opening-time models were fitted without wind and lineups (not known at the opener)
        g.pop("wind_out_mph", None), g.pop("wind_in_mph", None)
    rows = P2.predict(g, contracts, as_of)
    comp, lh, la, J, notes = P2.joint(g, as_of)
    k = np.arange(J.shape[0])
    mean_tot = float((J * (k[:, None] + k[None, :])).sum())
    mlb = comp == "MLB"
    out = []
    for r in rows:
        r = dict(r)
        fam, side = r.get("family"), r.get("side")
        if r.get("p") is None:
            out.append(r)
            continue
        push = float(r.get("p_push") or 0.0)
        pm_dec = r["p"] / max(1 - push, 1e-9)  # model P(side | decided)
        own, opp = _prices(fam, side, r, market)
        mp, assumed = _market_p(own, opp)
        r.update(p_model=r["p"], market_p=mp, market_p_assumed=assumed)
        anchored = mlb and (fam == "TOTAL" or not assumed) and fam in ("TOTAL", "WINNER", "HANDICAP")
        if not anchored:
            why = ("not MLB: no market-anchored fit" if not mlb else
                   f"no {fam} price given: a line alone does not fix the market probability")
            r["basis"] = f"market model: model-only probability ({why}); " + r["basis"]
            p_dec = pm_dec
        else:
            spec = PARAMS["frozen_model"].get(f"{fam}|{when}") or PARAMS["frozen_model"].get(f"{fam}|c")
            key = f"{fam}|{when}|{FIT}" if f"{fam}|{when}|{FIT}" in PARAMS["fits"] else f"{fam}|c|{FIT}"
            fit = PARAMS["fits"][key]
            if fam == "TOTAL":
                # fitted on the OVER side: convert to over, then back to the requested side
                line = float(r.get("line") or 0)
                mo = mp if side == "OVER" else 1 - mp
                po_model = pm_dec if side == "OVER" else 1 - pm_dec
                x = _features(g, when, line, mean_tot)
                lm, gap = _logit(mo), _logit(po_model) - _logit(mo)
                po = mo if spec == "market" else _apply(fit, lm, gap, x)
                p_dec = po if side == "OVER" else 1 - po
                if when == "o":
                    om = PARAMS["fits"][f"TOTAL|o|opener_move|{FIT}"]
                    xv = [1.0, _logit(po_model) - lm, lm, x["temp"], x["dome"], x["night"], x["umpire"],
                          x["bullpen_fatigue"], x["line_minus_8.5"], x["april"]]
                    pc = _sig(lm + sum(b * v for b, v in zip(om["coef"], xv)))
                    pcs = pc if side == "OVER" else 1 - pc
                    r["p_close_hat"] = pcs
                    dec = own or _dec(STD_PRICE)
                    ev3 = pcs * (1 - push) * dec + push - 1
                    r["f3_signal"] = bool(ev3 >= 0.02)
                    r["f3_ev"] = ev3
            else:
                # fitted on the HOME side
                mh = mp if side == "HOME" else 1 - mp
                ph_model = pm_dec if side == "HOME" else 1 - pm_dec
                ph = mh if spec == "market" else _apply(fit, _logit(mh), _logit(ph_model) - _logit(mh), {})
                p_dec = ph if side == "HOME" else 1 - ph
            r["basis"] = (f"market model MLB {fam} {'open' if when == 'o' else 'close'}: {spec} "
                          f"(market_p {mp:.3f}{', assumed -110' if assumed else ''}; model {pm_dec:.3f}); "
                          + r["basis"])
        r["p"] = min(max(p_dec * (1 - push), 1e-6), 1 - 1e-6)
        dec = own or _dec(STD_PRICE)
        r["ev"] = r["p"] * dec + push - 1
        out.append(r)
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[3]))
    from ml.one_chat_ops import contracts_for, parse_message

    msg = Path(sys.argv[1]).read_text(encoding="utf8") if len(sys.argv) > 1 else sys.stdin.read()
    gm = parse_message(msg)
    for r in predict(gm, contracts_for(gm)):
        print(r["family"], r["side"], r.get("line"), round(r["p"], 4), round(r["p_push"], 4),
              round(r["market_p"], 3), "|", r["basis"][:160])
