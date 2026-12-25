"""Market-anchored rugby union probabilities from committed files only (numpy, pandas, scipy).

    from predict_market import predict
    rows = predict(game, contracts, as_of=None, market=None)

`game`/`contracts` are what ml.one_chat_ops.parse_message / contracts_for return. Each contract row's own "line" (from
the owner's request) is the market input. `market` may add prices, e.g.
    {"L1": {"HOME": 1.90, "AWAY": 1.90}, "L2": {"OVER": 1.87, "UNDER": 1.93}, "L3": {"HOME": 1.30, "AWAY": 3.60}}
keyed by contract label then side (decimal prices; for WINNER give the two-way or 1x2 home/away prices, optional
"DRAW"). Without prices a HANDICAP/TOTAL line is read as a standard two-way line: market_p = 0.5.

Each row comes back with:
  p        probability the side wins (HANDICAP/TOTAL: unconditional, push separate; WINNER: P(win | not drawn))
  p_push   push probability (integer lines; the 80-minute draw for WINNER), from the score model's distribution
  market_p the line's implied probability for the side, de-margined (pushes excluded)
  p_model  the score-only model's own decided probability (for reference)
  basis    what was done

Which model is used per family comes from params/market_params.json (fitted on games up to 2022-12-31, tested once on
2023-01-01..2026-12-15; see REPORT_MARKET.md). If a family's fitted model did worse than the market on the test years
the default is p = market_p ("V0"); pass variant="research" to use the failed-test coefficients anyway.
"""
from __future__ import annotations

import json
import math
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import predict as BASE  # noqa: E402  (the score-only rugby union model, ../predict.py)


@lru_cache(maxsize=1)
def _params():
    return json.loads((HERE / "params/market_params.json").read_text(encoding="utf8"))


def _logit(p):
    p = min(max(float(p), 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _sig(z):
    return 1 / (1 + math.exp(-z))


def _devig(pa, pb):
    ia, ib = 1 / float(pa), 1 / float(pb)
    return ia / (ia + ib)


def _rest_diff(game, keys, as_of):
    try:
        _, S = BASE._state(None if as_of is None else str(as_of)[:10])
        from datetime import date
        when = str(game.get("scheduled_start") or as_of or S["as_of"])[:10]
        day = date.fromisoformat(when).toordinal()
        last = S.get("last_played", {})
        r = [min(day - last.get(k, day - 60), 60) if k else 60 for k in (keys.get("home"), keys.get("away"))]
        return max(min(r[0] - r[1], 14), -14)
    except Exception:
        return 0.0


def _features(fam, line_home, z_mkt, z_mod, x, neutral, rest, comp):
    if fam == "HANDICAP":
        L = line_home
        f = dict(z_mkt=z_mkt, z_mod=z_mod, pts_edge=(x["pm"] + L) / 10, line_size=abs(L) / 10,
                 line_sgn=(L > 0) - (L < 0), home_dog=float(L > 0 and not neutral),
                 key=float(abs(L) in (2.5, 3.5, 6.5, 7.5)) * ((L > 0) - (L < 0)))
    else:
        T = line_home
        f = dict(z_mkt=z_mkt, z_mod=z_mod, pts_edge=(x["pt"] - T) / 10, line_size=(T - 47) / 10, line_sgn=0.0,
                 home_dog=0.0, key=0.0)
    f["neutral_f"] = float(neutral)
    f["rest_f"] = rest / 7
    for c in _params()["model_comps"]:
        f["c_" + c] = float(comp == c)
    return f


def _apply(spec, feats):
    z = spec["intercept"] + sum(c * feats[k] for c, k in zip(spec["coef"], spec["cols"]))
    return _sig(z)


def predict(game: dict, contracts: list, as_of: str | None = None, market: dict | None = None,
            variant: str = "default") -> list:
    P = _params()
    base_rows = BASE.predict(game, contracts, as_of)
    x = BASE.point_prediction(game, as_of)
    comp = x["comp"].split("/", 1)[1]
    neutral = bool(game.get("neutral"))
    rest = _rest_diff(game, x["keys"], as_of)
    market = market or {}
    out = []
    # model decided probabilities of side "a" (HOME cover / OVER / HOME win) per contract label
    for r in base_rows:
        r = dict(r)
        fam, side = str(r.get("family", "")).upper(), str(r.get("side", "")).upper()
        if fam not in ("HANDICAP", "TOTAL", "WINNER") or not (0 < r.get("p", float("nan")) < 1):
            r.update(market_p=float("nan"), p_model=r.get("p"))
            out.append(r)
            continue
        push = float(r["p_push"])
        p_side_model = r["p"] / max(1 - push, 1e-12) if fam != "WINNER" else r["p"]
        a_side = side in ("HOME", "OVER")
        p_a_model = p_side_model if a_side else 1 - p_side_model
        prices = market.get(r.get("label"), {}) if isinstance(market, dict) else {}
        prices = {str(k).upper(): v for k, v in prices.items()}
        A, Bn = ("HOME", "AWAY") if fam != "TOTAL" else ("OVER", "UNDER")
        note_m = "standard two-way line assumed (market_p 0.5)"
        p_a_mkt = 0.5
        if A in prices and Bn in prices:
            p_a_mkt = _devig(prices[A], prices[Bn])
            note_m = f"market prices {prices[A]}/{prices[Bn]} de-margined"
        elif fam == "WINNER":
            p_a_mkt = None
            note_m = "no winner prices given: market unknown, score model only"
        line = r.get("line", "")
        line = float(line) if str(line).strip() not in ("", "nan", "None") else 0.0
        spec = P["families"][fam]
        use = spec
        if variant == "research" and "research_failed_test" in spec:
            use = spec["research_failed_test"]
        if p_a_mkt is None:
            p_a = p_a_model
            how = "score model (no market input)"
        elif use["deployed"] == "V0":
            p_a = p_a_mkt
            how = (f"market only ({spec.get('note', 'no edge over the market')}; {fam} test log loss of the fitted "
                   f"model {spec.get('test_logloss', float('nan')):.4f} vs market {spec.get('test_logloss_market', float('nan')):.4f})")
        else:
            line_home = (line if side == "HOME" else -line) if fam == "HANDICAP" else line
            feats = _features(fam, line_home, _logit(p_a_mkt), _logit(p_a_model), x, neutral, rest, comp)
            if fam == "WINNER":
                feats = dict(z_mkt=_logit(p_a_mkt), z_mod=_logit(p_a_model))
            p_a = _apply(use, feats)
            how = f"market-anchored {use['deployed']} (dev-fitted to 2022, coefs {[round(c, 3) for c in use['coef']]})"
        p_dec = p_a if a_side else 1 - p_a
        m_side = None if p_a_mkt is None else (p_a_mkt if a_side else 1 - p_a_mkt)
        p_final = p_dec if fam == "WINNER" else p_dec * (1 - push)
        r.update(p=min(max(p_final, 1e-6), 1 - 1e-6), p_push=push, market_p=m_side if m_side is not None else float("nan"),
                 p_model=p_side_model, basis=f"{how}; {note_m}; score model: {r.get('basis', '')}")
        out.append(r)
    return out


if __name__ == "__main__":
    g = {"sport": "Rugby Union", "competition": "URC", "home": "Leinster", "away": "Munster",
         "scheduled_start": "2026-12-27T06:00:00+11:00", "neutral": False}
    cs = [dict(label="L1", family="HANDICAP", side="HOME", line="-8.5"), dict(label="L1", family="HANDICAP", side="AWAY", line="8.5"),
          dict(label="L2", family="TOTAL", side="OVER", line="45.5"), dict(label="L2", family="TOTAL", side="UNDER", line="45.5"),
          dict(label="L3", family="WINNER", side="HOME", line=""), dict(label="L3", family="WINNER", side="AWAY", line="")]
    for r in predict(g, cs, market={"L3": {"HOME": 1.25, "AWAY": 4.2}}):
        print(r["family"], r["side"], r["line"], round(r["p"], 4), round(r["p_push"], 4), round(r["market_p"], 4),
              round(r["p_model"], 4), r["basis"][:110])
