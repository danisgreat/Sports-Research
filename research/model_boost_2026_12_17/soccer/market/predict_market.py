"""Market-anchored soccer probabilities for the owner's request format (committed files only).

    from research.model_boost_2026_12_17.soccer.market.predict_market import predict
    rows = predict(game, contracts)                      # game, contracts = ml.one_chat_ops.parse_message / contracts_for
    rows = predict(game, contracts, market={"L2": {"OVER": 1.95, "UNDER": 1.90}})

Owner decisions of 18 Dec 2026 allow bookmaker lines and prices as model inputs. The market's view enters here:
- with prices for a contract (market[label] or market[family] = {"OVER": decimal, "UNDER": decimal}, optionally
  "open"/"close" sub-dicts of the same form; close is preferred, then the top-level prices, then open), market_p is the
  proportionally de-margined price. With one side's price only, the other side is assumed at a standard -110 margin.
- without prices, the request's line is taken at a standard -110 / 1.91 two-way price, so market_p = 0.5.

p (probability the side wins; integer lines: push excluded, P(push) in p_push) is
    logit d = c + a * logit(market_p) + b * logit(d_model)        (d = probability of OVER given no push)
with a, b, c fitted on development years only (games to 31 Dec 2022; over/under 2.5, football-data.co.uk early prices;
params/market_params.json "blend_ou25"). The fit gives b ~ 0.05-0.09 (s.e. ~0.06-0.07): the score model adds almost
nothing once a price is known, so p stays close to market_p. Other lines and the first-half and corner families have no
historical prices: the same weights are transferred and the basis says so.

No-price requests: if the model's own probability is more than 0.12 from 0.5 (beyond the 99th percentile, 0.117, of
|model - early price| on development years), a standard -110 price on that line is implausible, so no anchor is applied:
p = the model's probability, market_p = 0.5 is still reported, and the basis asks for the real prices.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOC = HERE.parent
for _p in (str(SOC),):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import predict as BASE  # noqa: E402

STANDARD = 1.91
PLAUSIBLE_GAP = 0.12
_PARAMS = None


def _params():
    global _PARAMS
    if _PARAMS is None:
        _PARAMS = json.loads((HERE / "params" / "market_params.json").read_text())["blend_ou25"]
    return _PARAMS


def _logit(p):
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _expit(z):
    return 1 / (1 + math.exp(-z))


def _prices(market, row):
    if not market:
        return None
    m = market.get(row.get("label")) or market.get(row.get("family"))
    if not isinstance(m, dict):
        return None
    if "line" in m and str(m["line"]) != str(row.get("line")):
        return None
    for src in ("close", None, "open"):
        d = m.get(src) if src else m
        if isinstance(d, dict) and (d.get("OVER") or d.get("UNDER")):
            return src or "current", d.get("OVER"), d.get("UNDER")
    return None


def market_prob_over(prices):
    """De-margined P(over | no push) from decimal prices; one side only -> other side at the standard margin."""
    _, po, pu = prices
    io = 1 / float(po) if po and float(po) > 1 else None
    iu = 1 / float(pu) if pu and float(pu) > 1 else None
    if io and iu:
        return io / (io + iu)
    over = 2 / STANDARD
    if io:
        return min(max(io / over, 1e-4), 1 - 1e-4)
    if iu:
        return 1 - min(max(iu / over, 1e-4), 1 - 1e-4)
    return None


def predict(game: dict, contracts: list[dict], as_of=None, market: dict | None = None) -> list[dict]:
    base = BASE.predict(game, contracts, as_of=as_of)
    P = _params()
    groups = {}
    for i, r in enumerate(base):
        groups.setdefault((r.get("label"), r.get("family"), str(r.get("line"))), []).append(i)
    out = [dict(r) for r in base]
    for key, idx in groups.items():
        rows = [out[i] for i in idx]
        if any(r.get("p") is None for r in rows):
            for r in rows:
                r.update(market_p=None, p_model=None)
            continue
        over = next((r for r in rows if r["side"] == "OVER"), None)
        under = next((r for r in rows if r["side"] == "UNDER"), None)
        ref = over or under
        push = float(ref.get("p_push") or 0.0)
        p_over_model = over["p"] if over else 1 - push - under["p"]
        d_model = p_over_model / max(1e-9, 1 - push)
        pr = _prices(market, ref)
        q = market_prob_over(pr) if pr else None
        fam_note = "" if (ref.get("family") == "TOTAL" and str(ref.get("line")) == "2.5") else \
            "; weights fitted on 90-min over/under 2.5 and transferred to this line/family (no price history for it)"
        if q is not None:
            b = P["all"]
            d = _expit(b["c"] + b["a"] * _logit(q) + b["b"] * _logit(d_model))
            basis = (f"market-anchored: de-margined {pr[0]} price P(over)={q:.3f}, model {d_model:.3f} -> {d:.3f} "
                     f"(logit blend a={b['a']:.2f}, b={b['b']:.2f}, dev years to 2022)")
            if abs(d_model - q) > PLAUSIBLE_GAP:
                basis += "; model and price differ by more than 0.12: historically such gaps were the model's error"
            anchor = "prices"
        else:
            q = 0.5
            if abs(d_model - 0.5) <= PLAUSIBLE_GAP:
                b = P["near_even"]
                d = _expit(b["c"] + b["a"] * _logit(q) + b["b"] * _logit(d_model))
                basis = (f"market-anchored: no prices, line taken at standard -110 (market_p 0.5); model {d_model:.3f} "
                         f"-> {d:.3f} (near-even blend b={b['b']:.2f}); the line carries the market's view and the model "
                         "adds little to it")
                anchor = "standard_line"
            else:
                d = d_model
                basis = (f"NOT anchored: no prices and the model gives {d_model:.3f} for this line, more than 0.12 from "
                         "0.5, so a standard -110 price here is implausible; p is the score model's; supply the real "
                         "OVER/UNDER prices for a market-anchored p")
                anchor = "none"
        d = min(max(d, 1e-6), 1 - 1e-6)
        for r in rows:
            side_over = r["side"] == "OVER"
            r["p_model"] = r["p"]
            r["p"] = round((d if side_over else 1 - d) * (1 - push), 6)
            if push > 0:
                r["p_push"] = round(push, 6)
            r["market_p"] = round(q if side_over else 1 - q, 6)
            r["anchor"] = anchor
            if pr:
                price = pr[1] if side_over else pr[2]
                if price and float(price) > 1:
                    r["price"] = float(price)
                    r["ev_at_price"] = round((1 - push) * ((d if side_over else 1 - d) * float(price) - 1), 4)
            r["basis"] = basis + fam_note + " | " + r.get("basis", "")
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[3]))
    from ml.one_chat_ops import contracts_for, parse_message
    g = parse_message(sys.stdin.read())
    for r in predict(g, contracts_for(g)):
        print(r["label"], r["family"], r["side"], r["line"], r["p"], r.get("p_push", ""), r["market_p"], r["anchor"])
