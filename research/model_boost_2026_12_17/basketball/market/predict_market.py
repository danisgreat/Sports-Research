"""Market-anchored basketball probabilities (18 December 2026), from committed files only.

    from predict_market import predict
    rows = predict(game, contracts)                        # the request's own line is the market input
    rows = predict(game, contracts, market={"prices": {("HANDICAP", "HOME"): 1.87, ("HANDICAP", "AWAY"): 1.95}})

Model (fitted on games up to 31 Dec 2022, see REPORT_MARKET.md):
    logit P(home covers | decided) = logit(market_p) + a + b' x,   x = (logit of the score model's own probability at
    the request's line, line-size terms);  totals likewise for the over.
market_p is the line's de-margined probability: 0.5 at a standard -110/-110 two-way line, or from prices passed in
`market` (decimal odds for both sides of the same line).  At the closing line the fitted weights on the score model are
~0 in the NBA and small in NCAA (the market already holds what the model knows), so p stays close to market_p.
Competitions without a fitted market model (WNBA, NBL, Europe, ...) return market_p, and the basis says so.

Opening-line move model (market={"line_is": "open"}): when the request's line is an OPENER, NBA and NCAA rows also get
"move_pred" (predicted close minus open, in points, oriented toward the home side / the over) and "move_bet" (True when
|move_pred| >= the frozen threshold and the row is the side the line is predicted to move toward).  Only NBA totals
passed the untouched test (see REPORT_MARKET.md).  Live inputs differ slightly from the fitted ones: player
availability (av) is set to 0 and early-season status uses the stored games-this-season count; the basis says so.

Returns each contract row with p (side wins; push mass excluded), p_push, p_decided, market_p, score_p (the score
model's own conditional probability) and basis.  WINNER rows: no market-residual model was fitted for moneylines;
p is the score model's, and market_p is shown when prices are given.
"""
from __future__ import annotations

import json
import math
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import predict as P  # noqa: E402

LABS = {"Basketball/NBA": "NBA", "Basketball/NCAA Division I Men": "NCAA"}


@lru_cache(maxsize=1)
def params():
    return json.loads((HERE / "params_market.json").read_text())


def _logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _sig(x):
    return 1 / (1 + math.exp(-x))


def _price(market, fam, side):
    if not market:
        return None
    pr = market.get("prices") or {}
    return pr.get((fam, side)) or pr.get(f"{fam}|{side}")


def _market_p(market, fam, side, other):
    """de-margined probability of `side` (conditional on a decision); 0.5 without prices"""
    a, b = _price(market, fam, side), _price(market, fam, other)
    if a and b and a > 1 and b > 1:
        return (1 / a) / (1 / a + 1 / b), "prices given"
    return 0.5, "standard two-way line (-110/-110) assumed"


def _context(dist, game, as_of):
    """rest / back-to-back / early-season inputs from the score model's committed state (read only)."""
    from datetime import date
    start = str(game.get("scheduled_start") or "")[:10] or P.STATE_DATE
    day = date.fromisoformat(start).toordinal()
    cut = as_of or (start if start <= P.STATE_DATE else None)
    raters, ctx, _ = P._state(cut)
    pool = P.M.pool_of(dist["competition"])
    out = {}
    for side, t in (("h", dist["home"]), ("a", dist["away"])):
        cx = ctx.get((pool, t)) if t else None
        rest = min(day - cx["last"], 10) if cx else 2
        out["rest_" + side] = rest
        out["b2b_" + side] = float(rest == 1)
        rec = raters["main"].teams.get(pool, {}).get(t) if t else None
        out["n_" + side] = rec[2] if rec else 0
    out["early"] = float(min(out["n_h"], out["n_a"]) < 8)
    out["rest_d"] = min(max(out["rest_h"], 0), 4) - min(max(out["rest_a"], 0), 4)
    return out


def predict(game: dict, contracts: list[dict], as_of=None, market: dict | None = None) -> list[dict]:
    dist = P.distribution(game, as_of)
    is_open = bool(market) and str(market.get("line_is", "")).lower() == "open"
    cx = _context(dist, game, as_of) if is_open else None
    comp = dist["competition"]
    lab = LABS.get(comp)
    unknown_team = dist["home"] is None or dist["away"] is None
    par = params()
    out = []
    for c in contracts:
        r = dict(c)
        fam, side = str(c.get("family", "")).upper(), str(c.get("side", "")).upper()
        raw = str(c.get("line", "")).strip()
        line = float(raw) if raw not in ("", "None") else 0.0
        if fam == "TOTAL":
            over, push = P.prob_over(dist["mu_total"], dist["sd_total"], dist["qz_total"], line)
            score_home = over / max(1 - push, 1e-9)          # over, conditional on a decision
            home_side = side == "OVER"
            other = "UNDER" if home_side else "OVER"
            key = "T"
            L = line
        elif fam == "HANDICAP":
            L = line if side == "HOME" else -line               # home handicap
            over, push = P.prob_over(dist["mu_margin"], dist["sd_margin"], dist["qz_margin"], -L)
            score_home = over / max(1 - push, 1e-9)
            home_side = side == "HOME"
            other = "AWAY" if home_side else "HOME"
            key = "S"
        elif fam in ("WINNER", "MONEYLINE", "ML"):
            base = P.predict(game, [c], as_of)[0]
            mp = None
            other = "AWAY" if side == "HOME" else "HOME"
            if _price(market, fam, side) and _price(market, fam, other):
                mp, _ = _market_p(market, fam, side, other)
            r.update({"p": base["p"], "p_push": 0.0, "p_decided": base["p"], "market_p": mp, "score_p": base["p"],
                      "basis": "winner: no market-residual model fitted for moneylines; score model only. " + base["basis"]})
            out.append(r)
            continue
        else:
            r.update({"p": None, "p_push": None, "market_p": None, "basis": f"family {fam} not modelled"})
            out.append(r)
            continue
        mp_side, why = _market_p(market, fam, side, other)
        mp_home = mp_side if home_side else 1 - mp_side
        m = par["models"].get(f"{lab}|{key}") if lab else None
        if m is None:
            p_home = mp_home
            basis = f"{comp}: no market-residual model for this competition (no development lines); p = market_p ({why})"
        else:
            if key == "S":
                x = {"lp": _logit(score_home), "absL": abs(L) / 10, "homefav": float(L < 0), "big": float(abs(L) >= 10)}
            else:
                mu = par["comp_mu_latest"].get(comp, 0.0)
                x = {"lp": _logit(score_home), "absL": (L - mu) / 10, "homefav": 0.0, "big": 0.0}
            f = m["intercept"] + sum(b * x[cn] for cn, b in zip(m["cols"], m["coef"]))
            p_home = _sig(_logit(mp_home) + f)
            basis = (f"{comp} market-residual ({m['variant']}): market_p {mp_side:.3f} ({why}); score model "
                     f"{(score_home if home_side else 1 - score_home):.3f}; adjusted {(p_home if home_side else 1 - p_home):.3f}")
            if unknown_team:
                basis += "; unknown team in the score model (its weight is small at the line anyway)"
        p_dec = p_home if home_side else 1 - p_home
        r["p_decided"] = float(p_dec)
        r["p"] = float(min(max(p_dec * (1 - push), 1e-6), 1 - 1e-6))
        r["p_push"] = float(push)
        r["market_p"] = float(mp_side)
        r["score_p"] = float(score_home if home_side else 1 - score_home)
        mm = par.get("move_models", {}).get(f"{lab}|{key}") if (lab and is_open) else None
        if mm is not None:
            x = {"1": 1.0, "lp": _logit(score_home), "early": cx["early"], "b2b_h": cx["b2b_h"], "b2b_a": cx["b2b_a"],
                 "rest_d": cx["rest_d"], "av": 0.0,
                 "absL": abs(L) / 10 if key == "S" else (L - par["comp_mu_latest"].get(comp, 0.0)) / 10,
                 "homefav": float(L < 0) if key == "S" else 0.0}
            mv = sum(b * x[n] for n, b in zip(mm["x"], mm["coef"]))      # + = toward home / over
            r["move_pred"] = float(mv if home_side else -mv)
            r["move_bet"] = bool(abs(mv) >= mm["k"] and ((mv > 0) == home_side))
            basis += (f"; opener move model: predicted move {mv:+.2f} pts toward {'home/over' if mv > 0 else 'away/under'}"
                      f" (threshold {mm['k']}; test verdict: {par['move_models_test_verdict'][f'{lab}|{key}']};"
                      " availability input set to 0)")
        r["basis"] = basis + "; " + ("; ".join(dist["notes"]) if dist["notes"] else "teams known")
        out.append(r)
    return out


if __name__ == "__main__":
    import re
    sys.path.insert(0, str(HERE.parents[3]))
    from ml.one_chat_ops import contracts_for, parse_message
    text = Path(sys.argv[1]).read_text(encoding="utf8") if len(sys.argv) > 1 else sys.stdin.read()
    blocks = [b.strip() for b in re.split(r"\n-{3,}\s*\n", text) if "Upcoming Basketball" in b]
    g = parse_message(blocks[0] if blocks else text)
    for row in predict(g, contracts_for(g), sys.argv[2] if len(sys.argv) > 2 else None):
        print(row["family"], row["side"], row["line"], row["p"], row.get("market_p"), row.get("score_p"))
        print("  ", row["basis"])
