"""Market-anchored Australian rules (AFL, AFLW) probabilities for the owner's request format (research only, 18 Dec 2026).

    from predict_market import predict
    rows = predict(game, contracts, as_of=None, market=None)

The request's own line is the market input. Without prices it is read as the market's 50% point (a standard two-way
line); with prices the line's probability is de-margined. The market's outcome distribution around that point is a
logistic ladder with the typical Betfair slope for the competition and market (params/market_params.json, fitted on
development games up to 31 Aug 2024). The model only moves the market's centre by a residual:

    HANDICAP: shift = b0 + b1 * (model projected margin - market median)   (R1p, fitted on development games; b1 ~ 0.29)
    TOTAL:    no shift (on development log loss no residual model beat the market, so p = market)
    P(side) = the shifted logistic ladder at the side's line (integer lines: push mass separate)

The model projection is the boost model of ../predict.py (as of 15 Dec 2026, or refitted on games before as_of).

VERDICT (REPORT_MARKET.md): no frozen rule beat the book on the test years (1 Sep 2024 - Dec 2026), and on the test years
the handicap residual was no better than the market's own probability (AFL tie, AFLW worse). Every row therefore carries
verified_edge = False. Treat p as "market probability, lightly adjusted", not as a betting signal.

market (optional) may carry:
    "prices": {label: {side: decimal}}   two-way prices of a contract (de-margined proportionally); else market_p = 0.5
    "winner_prices": {"HOME": decimal, "AWAY": decimal}   head-to-head prices for a WINNER contract
    "open" / "close": {label: line}      accepted and ignored: the 60 -> 1 minute move did not help (results/market_timing.csv)

Each returned row adds p (side wins; p + p_other + p_push = 1), p_push, market_p (the line's implied probability of the
side given no push), p_model (the base model's own p for the side), verified_edge, basis.

    python research/model_boost_2026_12_17/australian_rules/market/predict_market.py < request.txt
"""
from __future__ import annotations

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
if SPORT not in sys.path:
    sys.path.insert(0, SPORT)
import predict as P  # noqa: E402

PARAMS = os.path.join(HERE, "params", "market_params.json")
_C: dict = {}


def load() -> dict:
    if "p" not in _C:
        _C["p"] = json.load(open(PARAMS, encoding="utf8"))
    return _C["p"]


def _sig(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def _logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _shift(prm: dict | None, gap: float) -> float:
    if not prm:
        return 0.0
    mu, sd, beta = prm["mu"][0], prm["sd"][0], prm["beta"]
    return beta[0] * (gap - mu) / sd + beta[1]


def _side_probs(a: float, b: float, x: float, integer: bool) -> tuple[float, float, float]:
    """P(y > x), P(push), P(y < x) under the logistic ladder P(y > t) = sig(a + b t), b < 0, scores on whole points."""
    if integer:
        up = _sig(a + b * (x + 0.5))
        dn = 1 - _sig(a + b * (x - 0.5))
        return up, 1 - up - dn, dn
    up = _sig(a + b * x)
    return up, 0.0, 1 - up


def predict(game: dict, contracts: list[dict], as_of: str | None = None, market: dict | None = None, history=None) -> list[dict]:
    prm = load()
    market = market or {}
    base = P.predict(game, contracts, as_of=as_of, history=history, draws=100_000)   # model p and projection
    fit, _ = P._fit_for(as_of, history)
    comp = P.competition(game.get("competition", ""))
    comp_fit = comp if comp in fit["comps"] else "AFL"
    home, away = P.team_name(game.get("home", "")), P.team_name(game.get("away", ""))
    start = game.get("scheduled_start") or as_of or fit["as_of"]
    from datetime import date
    day = date.fromisoformat(str(start)[:10]).toordinal()
    text = (str(game.get("competition", "")) + " " + str(game.get("stage", ""))).lower()
    final = bool(game.get("final")) or "final" in text
    notes: list[str] = []
    row = P._features(fit, comp_fit, home, away, day, final, bool(game.get("neutral")), game.get("venue"), game.get("venue_state"), notes)
    mu_m, mu_t = (float(v) for v in P.project(fit, comp_fit, row))
    ck = "AFLW" if comp_fit == "AFLW" else "AFL"

    def ladder(fam: str, label: str, side_up: str, x_up: float, side: str):
        """Market ladder (a, b) in the up orientation (home margin > x / total > x) through the request's line."""
        b = prm["slope"][f"{ck}|{fam}"]
        pr = (market.get("prices") or {}).get(label) or {}
        other = {"HOME": "AWAY", "AWAY": "HOME", "OVER": "UNDER", "UNDER": "OVER"}[side_up]
        if side_up in pr and other in pr:
            iu, io = 1 / float(pr[side_up]), 1 / float(pr[other])
            p_up, note = iu / (iu + io), f"market prices {pr[side_up]}/{pr[other]} de-margined (margin {iu + io - 1:.1%})"
        else:
            p_up, note = 0.5, "line read as the market's 50% point (standard two-way price)"
        return _logit(p_up) - b * x_up, b, note

    # game-level market median of the margin, from the request's handicap line (used for WINNER without prices)
    hc_med = None
    for c in contracts:
        if c.get("family") == "HANDICAP" and str(c.get("line", "")).strip() not in ("", "None"):
            L = float(c["line"])
            x_up = -L if c.get("side") == "HOME" else L
            a, b, _ = ladder("HANDICAP", c["label"], "HOME", x_up, c.get("side"))
            hc_med = -a / b
            break
    out = []
    for c, r0 in zip(contracts, base):
        fam, side, label = c.get("family"), c.get("side"), c.get("label")
        r = dict(c)
        r["p_model"] = r0.get("p")
        if r0.get("p") is not None and r0.get("p_push") is not None and r0["p_push"] < 1:
            r["p_model"] = r0["p"] / (1 - r0["p_push"])
        if fam not in ("HANDICAP", "TOTAL", "WINNER"):
            out.append(dict(r, p=None, p_push=None, market_p=None, verified_edge=False, basis=f"family {fam} not priced"))
            continue
        line = float(c["line"]) if str(c.get("line", "")).strip() not in ("", "None") else 0.0
        if fam == "TOTAL":
            x_up, up_side, sgn = line, "OVER", 1
            a, b, mnote = ladder("TOTAL", label, "OVER", x_up, side)
            dep = prm["deploy"]["TOTAL"]
            proj, med = mu_t, -a / b
        else:
            up_side = "HOME"
            x_up = 0.0 if fam == "WINNER" else (-line if side == "HOME" else line)
            if fam == "WINNER":
                wp = market.get("winner_prices") or {}
                if "HOME" in wp and "AWAY" in wp:
                    ih, ia = 1 / float(wp["HOME"]), 1 / float(wp["AWAY"])
                    b = prm["slope"][f"{ck}|HANDICAP"]
                    a, mnote = _logit(ih / (ih + ia)), f"head-to-head prices {wp['HOME']}/{wp['AWAY']} de-margined"
                elif hc_med is not None:
                    b = prm["slope"][f"{ck}|HANDICAP"]
                    a, mnote = -b * hc_med, f"market median margin {hc_med:+.1f} from the request's handicap line"
                else:
                    a = b = None
                    mnote = "no market price or handicap line: model probability only"
            else:
                a, b, mnote = ladder("HANDICAP", label, "HOME", x_up, side)
            dep = prm["deploy"]["HANDICAP"]
            proj = mu_m
            med = (-a / b) if a is not None else None
        if a is None:   # WINNER without any market anchor
            out.append(dict(r, p=r0["p"], p_push=r0["p_push"], market_p=None, verified_edge=False,
                            basis=f"{mnote}; {r0['basis']}"))
            continue
        gap = proj - med
        s = _shift(dep.get("params"), gap) if dep["model"] != "market" else 0.0
        integer = abs(x_up - round(x_up)) < 1e-9
        a_s = a - b * s                       # P(y > t) = sig(a + b (t - s))
        up, push, dn = _side_probs(a_s, b, x_up, integer)
        mup, mpush, mdn = _side_probs(a, b, x_up, integer)
        if fam == "WINNER" and final:         # finals: extra time until a winner, the push mass is split by the odds
            up, dn, push = up / (up + dn), dn / (up + dn), 0.0
            mup, mdn, mpush = mup / (mup + mdn), mdn / (mup + mdn), 0.0
        p = up if side == up_side else dn
        mp = (mup if side == up_side else mdn) / max(mup + mdn, 1e-12)
        model_txt = (f"residual {dep['model']}: shift {s:+.2f} = f(model {proj:.1f} - market median {med:.1f})"
                     if dep["model"] != "market" else "no residual (development: the model did not beat the market's probability)")
        r.update(p=float(min(max(p, 1e-6), 1 - 1e-6)), p_push=float(push), market_p=float(mp), verified_edge=bool(prm["verified_edge"]),
                 basis=(f"market-anchored v1 ({ck} {fam}): {mnote}; logistic ladder slope {b:.4f}/pt; {model_txt}; "
                        f"NOT a verified edge (no rule beat the book on 2024-09..2026-12 test years)"
                        + ("; " + "; ".join(dict.fromkeys(notes)) if notes else "")))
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
    g = parse_message(msg)
    for r in predict(g, contracts_for(g)):
        print(r["label"], r["family"], r["side"], r["line"], round(r["p"], 4), round(r["p_push"], 4), "market", None if r["market_p"] is None else round(r["market_p"], 3),
              "model", None if r["p_model"] is None else round(r["p_model"], 3), "|", r["basis"])
