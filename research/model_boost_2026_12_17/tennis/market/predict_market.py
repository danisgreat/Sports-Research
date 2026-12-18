"""Tennis market-anchored predictions (18 December 2026; see REPORT_MARKET.md).

    from predict_market import predict
    rows = predict(game, contracts, as_of=None, market=None)

`game`, `contracts`: what ml.one_chat_ops.parse_message / contracts_for return for an owner request. Each contract's own
"line" is the market input: the bookmaker hung that line, so at a standard two-way price (-110 / 1.91 both sides) the
market's probability of each side (given no push) is 0.5. The model then shifts it by its own view:

    logit p = s * logit m  +  k1 * (logit p_model - logit m)  +  k2 * (logit p_v2 - logit p_model)

  m        market probability of the side, push excluded: 0.5 at the request line unless prices are given
  p_model  boosted model (../predict.py, full_ixcal) P(side | decided) at the request line
  p_v2     the same with the frozen v2 schedule/fatigue/form correction (../edge/predict_v2.py)
  s, k1, k2  fitted on 2016-2022 ATP/WTA match-winner CLOSING prices (market.py, blend_v2): s = 1.036, k1 = 0.103,
           k2 = 0.265. On the untouched 2023-2026 closes the v2 term kept its weight (0.267, z = 3.0) while the
           model's own strength term went to ~0 (0.03 +- 0.06).

IMPORTANT: games-handicap and total-games markets could NOT be price-tested (no historical games-line archive exists);
the weights are carried over from the match-winner market as an assumption. With m = 0.5 the shift is small (typically
1-2 percentage points), so p rarely clears the 52.38% break-even of a -110 price: that is the model's honest answer.

`market` (optional) may add prices, decimal (e.g. 1.87) or American (e.g. -115):
    {"prices": {"L1": {"HOME": 1.87, "AWAY": 1.95}, "L2": {"OVER": -115, "UNDER": -105}},
     "winner": {"HOME": 1.45, "AWAY": 2.80}}           # match odds, used for WINNER contracts
Two prices of a pair are de-margined by the power method (chosen on 2016-2022 closes). A contract may also carry its own
"price". Without match odds a WINNER row is the model alone (market_p None), which the closing market beats.
Each row gets "p", "p_push", "basis", "market_p" (the line's implied P(side | decided)), and "p_model", "p_v2".
"""
from __future__ import annotations

import json
import math
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
for p in (str(TENNIS), str(TENNIS / "edge")):
    if p not in sys.path:
        sys.path.insert(0, p)
import predict as P0  # noqa: E402
import predict_v2 as P2  # noqa: E402

TIERS = ["ATP Slam", "ATP 1000/F", "ATP 500", "ATP 250", "WTA Slam", "WTA 1000/F", "WTA 500", "WTA 250"]


@lru_cache(maxsize=1)
def params():
    return json.loads((HERE / "params_market.json").read_text(encoding="utf8"))


def _sig(x):
    return 1.0 / (1.0 + math.exp(-x))


def _logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def decimal_odds(o):
    if o is None or o == "":
        return None
    o = float(o)
    if o <= -100:
        return 1 + 100 / -o
    if o >= 100:
        return 1 + o / 100
    return o if o > 1 else None


def demargin_power(oa, ob):
    pa, pb = 1 / oa, 1 / ob
    lo, hi = 0.3, 3.0
    for _ in range(80):
        k = (lo + hi) / 2
        if pa ** k + pb ** k - 1 < 0:
            hi = k
        else:
            lo = k
    return pa ** ((lo + hi) / 2)


def _pair_price(market, contracts, i):
    """(own decimal price, other side's decimal price) for contract i, from the row or market['prices']."""
    c = contracts[i]
    lab, side = c.get("label"), str(c.get("side", "")).upper()
    pr = ((market or {}).get("prices") or {}).get(lab, {})
    own = decimal_odds(c.get("price", pr.get(side)))
    other = None
    for j, d in enumerate(contracts):
        if j != i and d.get("label") == lab and d.get("family") == c.get("family"):
            other = decimal_odds(d.get("price", pr.get(str(d.get("side", "")).upper())))
    return own, other


def market_prob(own, other):
    """P(side | decided) implied by the request: 0.5 at a standard line, de-margined prices when given."""
    if own and other:
        return demargin_power(own, other), "two prices, power de-margin"
    if own:
        return min(max(1 / own - 0.0236, 0.01), 0.99), "one price, a standard 4.7% two-way margin assumed"
    return 0.5, "request line taken as the market's 50% point (standard two-way price)"


def v2_score(game, as_of):
    """The frozen v2 schedule/form score (HOME minus AWAY, logit units, handicap betas): s_v2 of market.py."""
    pv = P2.params_v2()
    snap = P0.pick_snapshot(as_of)
    R, index, by_token = P0.state(snap)
    info, keys, _ = P0.game_info_for(game, R, index, by_token)
    if as_of is not None:
        day = date.fromisoformat(str(as_of)[:10]).toordinal()
    elif game.get("scheduled_start"):
        day = date.fromisoformat(str(game["scheduled_start"])[:10]).toordinal()
    else:
        day = date.fromisoformat(snap["date"]).toordinal()
    day = max(day, date.fromisoformat(snap["date"]).toordinal())
    lg = P2.LEVEL_GROUP.get(info["level"], 1)
    ka, kb = keys[0][0], keys[1][0]
    cov = pv["coverage_end"].get(f"{info['tour']}|{lg}")
    cov_ord = date.fromisoformat(cov).toordinal() if cov else 0
    fresh = ka is not None and kb is not None and day - cov_ord <= 3 and day >= P2.LOG_START
    if fresh:
        fa, fb = P2.schedule(ka, kb, day), P2.schedule(kb, ka, day)
    else:
        fa, fb = dict(pv["neutral_means_2016_2022"]), dict(pv["neutral_means_2016_2022"])
    s = P2.SURF.get(info.get("surface") or "", -1)
    sd = P2.surface_dev(snap["date"])
    for f, k in ((fa, ka), (fb, kb)):
        v = sd.get(k) if (k and s >= 0) else None
        f["sv_dev"], f["rt_dev"] = (v[2 * s], v[2 * s + 1]) if v else (0.0, 0.0)
    score = 0.0
    for c in pv["sched"]:
        score += pv["beta_m"].get(f"d_{c}", 0.0) * P2._feat(fa, fb, c, "m", pv)[f"d_{c}"]
    return score, fresh, info


def predict(game: dict, contracts: list[dict], as_of: str | None = None, market: dict | None = None) -> list[dict]:
    pm = params()
    dep = pm["deploy"]
    s_m, k1, k2 = dep["market_slope"], dep["k1_model_minus_market"], dep["k2_v2_shift"]
    base = P0.predict(game, contracts, as_of=as_of)
    v2 = P2.predict(game, contracts, as_of=as_of)
    out = []
    score = None
    for i, (rb, rv) in enumerate(zip(base, v2)):
        r = dict(rv)
        fam, side = str(r.get("family", "")).upper(), str(r.get("side", "")).upper()
        p0, pv, push = rb.get("p"), rv.get("p"), rb.get("p_push") or 0.0
        if p0 is None or push >= 1:
            r.update(market_p=None, p_model=p0, p_v2=pv,
                     basis=(r.get("basis") or "") + "; market layer: unsupported contract")
            out.append(r)
            continue
        pb_dec, pv_dec = p0 / (1 - push), pv / (1 - push)
        if fam in ("HANDICAP", "TOTAL"):
            own, other = _pair_price(market, contracts, i)
            m, how = market_prob(own, other)
            z = s_m * _logit(m) + k1 * (_logit(pb_dec) - _logit(m)) + k2 * (_logit(pv_dec) - _logit(pb_dec))
            p_dec = _sig(z)
            note = (f"market-anchored (frozen 2016-2022 on match-winner closes; games lines NOT price-tested): "
                    f"market {m:.3f} [{how}], model {pb_dec:.3f}, v2 {pv_dec:.3f} -> {p_dec:.3f}")
        elif fam == "WINNER":
            wp = (market or {}).get("winner") or {}
            oh, oa = decimal_odds(wp.get("HOME")), decimal_odds(wp.get("AWAY"))
            if oh is None or oa is None:
                own, other = _pair_price(market, contracts, i)
                oh, oa = (own, other) if side == "HOME" else (other, own)
            if oh and oa:
                if score is None:
                    score, fresh, _ = v2_score(game, as_of)
                qh = demargin_power(oh, oa)
                b = pm["winner_fits"]["blend_v2"]["beta"]
                ph_model = pb_dec if side == "HOME" else 1 - pb_dec
                ph = _sig(b[0] * _logit(qh) + b[1] * _logit(ph_model) + b[2] * score)
                m = qh if side == "HOME" else 1 - qh
                p_dec = ph if side == "HOME" else 1 - ph
                note = (f"market-anchored match winner (blend_v2, fitted on 2016-2022 closes, tested 2023-2026): "
                        f"market {m:.3f}, model {pb_dec:.3f}, v2 schedule score {score:+.3f} "
                        f"({'from matches before the playing day' if fresh else 'neutral: results data stale'})"
                        f" -> {p_dec:.3f}")
            else:
                m, p_dec = None, pb_dec
                note = "no match odds given: model alone (the closing market beats it; treat as no edge)"
        else:
            r.update(market_p=None, p_model=p0, p_v2=pv, basis=(r.get("basis") or "") + "; market layer: n/a")
            out.append(r)
            continue
        r.update(p=round(min(max(p_dec * (1 - push), 1e-6), 1 - 1e-6), 6), p_push=round(push, 6),
                 market_p=None if m is None else round(m, 6), p_model=p0, p_v2=pv,
                 basis=(r.get("basis") or "") + "; " + note)
        out.append(r)
    return out


if __name__ == "__main__":
    ROOT = HERE.parents[3]
    sys.path.insert(0, str(ROOT))
    from ml.one_chat_ops import contracts_for, parse_message

    gm = parse_message(sys.stdin.read())
    for r in predict(gm, contracts_for(gm)):
        print(r.get("request_excerpt"), "p=", r["p"], "push=", r["p_push"], "market_p=", r["market_p"],
              "model=", r["p_model"], "v2=", r["p_v2"])
    print(r["basis"])
