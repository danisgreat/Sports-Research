"""Market-anchored cricket probabilities for the owner's request format (research only; 18 December 2026).

    from predict_market import predict
    rows = predict(game, contracts, as_of=None, market=None)

The request's own line is the market's 50% point (a standard two-way line at about 1.91 / -110 each side). The model
only moves off it:

    logit P(over | decided) = (1 - w) * logit(market_p_over) + w * logit(q_over) + c

q_over is the base cricket model's P(over | decided) (../predict.py): pre-toss (batting order unknown) unless
market["named_bats_first"] is given (True / False, known after the toss). w and c are in params/market_params.json,
calibrated on the owner's own logged cricket lines (BOOK_LINES.csv, 112 contracts, 48 games, Jul-Dec 2026): a TINY
development set, in-sample to the logs. No historical innings-runs or powerplay lines exist publicly, so the
market-anchored model could NOT be tested against a market. See REPORT_MARKET.md.

market (optional) may carry:
    "prices": {label: {"OVER": decimal, "UNDER": decimal}}   two-way prices for a contract (de-margined
                                                               proportionally); otherwise market_p = 0.5
    "named_bats_first": bool                                  batting order, once the toss is known
    "p_named_win": float                                      closing match-winner probability (read but not
                                                               used: it did not improve innings forecasts, Part B)

Each returned row adds: p (side wins; integer lines: p_push separate, p + p_other + p_push = 1), p_push, market_p
(the line's implied probability for the side, given no push), p_model (the base model's p for the side, given no
push), basis.

    python research/model_boost_2026_12_17/cricket/market/predict_market.py request.txt [--as-of 2026-12-13]
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
ROOT = SPORT.parents[2]
for p in (str(SPORT), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import predict as base  # noqa: E402  (research/model_boost_2026_12_17/cricket/predict.py)

PARAMS = json.loads((HERE / "params" / "market_params.json").read_text())


def _logit(p: float, clip: float) -> float:
    p = min(max(p, clip), 1 - clip)
    return math.log(p / (1 - p))


def _sig(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def _market_over(label: str, market: dict | None) -> tuple[float, str]:
    pr = ((market or {}).get("prices") or {}).get(label)
    if pr and pr.get("OVER") and pr.get("UNDER"):
        io, iu = 1 / float(pr["OVER"]), 1 / float(pr["UNDER"])
        return io / (io + iu), f"market prices {pr['OVER']}/{pr['UNDER']} de-margined (book margin {io + iu - 1:.1%})"
    return 0.5, "line read as the market's 50% point (standard two-way price)"


def predict(game: dict, contracts: list[dict], as_of: str | None = None, market: dict | None = None) -> list[dict]:
    rows = base.predict(game, contracts, as_of=as_of)
    w, c, clip = float(PARAMS["w"]), float(PARAMS["c"]), float(PARAMS["q_clip"])
    order = (market or {}).get("named_bats_first")
    by_label: dict[str, dict[str, dict]] = {}
    for r in rows:
        if r.get("p") is not None:
            by_label.setdefault(r["label"], {})[r["side"]] = r
    out = []
    for r in rows:
        r = dict(r)
        pair = by_label.get(r.get("label"), {})
        if r.get("p") is None or set(pair) != {"OVER", "UNDER"}:
            r.update(market_p=None, p_model=None)
            out.append(r)
            continue
        o, u = pair["OVER"], pair["UNDER"]
        if order is True:
            po, pu_, push, which = o["p"], u["p"], o["p_push"], "named side batting first (toss known)"
        elif order is False:
            po, pu_, push = o["p_if_chasing"], u["p_if_chasing"], o["p_push_if_chasing"]
            which = "named side chasing (toss known)"
        else:
            po, pu_ = o["p_pre_toss"], u["p_pre_toss"]
            push = 0.5 * (o["p_push"] + o["p_push_if_chasing"])
            which = "pre-toss (batting order unknown)"
        q_over = po / (po + pu_) if po + pu_ > 0 else 0.5
        m_over, mnote = _market_over(r["label"], market)
        d_over = _sig((1 - w) * _logit(m_over, 1e-9) + w * _logit(q_over, clip) + c)
        side_over = r["side"] == "OVER"
        dec = d_over if side_over else 1 - d_over
        r.update(
            p=round(dec * (1 - push), 4),
            p_push=round(push, 4),
            market_p=round(m_over if side_over else 1 - m_over, 4),
            p_model=round(q_over if side_over else 1 - q_over, 4),
            basis=(f"market-anchored v1: logit p = {1 - w:.2f}*logit(market) + {w:.2f}*logit(model) + {c:+.2f} "
                   f"(w, c from {PARAMS['fitted_on']}); {mnote}; model {which}, clipped to "
                   f"[{clip}, {1 - clip}]; match-winner price not used; base: {r['basis']}"))
        out.append(r)
    return out


def main(argv=None):
    import argparse

    from ml.one_chat_ops import contracts_for, parse_message
    ap = argparse.ArgumentParser()
    ap.add_argument("request")
    ap.add_argument("--as-of")
    a = ap.parse_args(argv)
    game = parse_message(Path(a.request).read_text(encoding="utf-8"))
    for r in predict(game, contracts_for(game), as_of=a.as_of):
        print(f"{r['label']} {r['side']:5} {r['line']:>6}  p={r['p']}  market_p={r['market_p']}  "
              f"model={r['p_model']}")


if __name__ == "__main__":
    main()
