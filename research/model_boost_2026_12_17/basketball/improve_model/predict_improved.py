"""Improved basketball model (improvement round, 18 December 2026): predict_best + a better market-residual model.

    from predict_improved import predict
    rows = predict(game, contracts)                  # same signature and fields as best/predict_best.py
    rows = predict(game, contracts, as_of="2026-11-20")

What changes against best/predict_best.py (chosen on development years only; validate_improved.py):
  * the residual that moves the market's probability at the request's line is refitted with more inputs:
      - NBA opening totals ("stack"): the GBM's distance to the line in sd units next to the plain, fast and slow
        ratings' distances, and the availability shift as its own term (from the request's Out: line when given,
        else the played-last-game rule);
      - NBA opening spreads ("ctx_int", newly used): line, early season, playoffs, rest, back-to-backs, availability;
      - NCAA spreads and totals, close and open ("stack_ctx"): the stacked distances plus line, pace, early season,
        rest and back-to-backs;
    fitted as an offset logistic (logit p = logit market_p + a + b'x), refitted each 1 January on every earlier game
    with that line; the committed weights use every game to 15 Dec 2026, and for as_of before that the weights of
    the fit made at the start of as_of's year (no look-ahead);
  * everywhere else (NBA closing lines, all WNBA lines, winner rows) p is predict_best's (the market's).
  * the WATCH rule adds the improved opening-total rule (frozen on development years, tested once on 2023-26; see
    results/improve_rule_test.json).  bet is never "BET": the rule's interval was above 0, but the data audit found
    the return rests partly on ESPN core openers far from the close, so it is held at WATCH.
  * NBA availability: when predict_best's committed player state is stale, the DATA agent's
    improve_data/features.py (refreshed player state and cached official injury reports) is used if it applies.
Returned per contract: predict_best's fields (p, p_push, p_model, market_p, market_p_assumed, blend_line, info_used,
info_missing, info_ignored, quality, bet, basis) with p from the improved residual where it is used, plus p_best
(predict_best's own p) and model ("improved" or "best").
"""
from __future__ import annotations

import json
import math
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
BB = HERE.parent
for _p in (HERE, BB / "best", BB):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import improve_lib as IL  # noqa: E402
import predict_best as PB  # noqa: E402

P = PB.P
LABS = {PB.NBA: "NBA", PB.NCAA: "NCAA", "Basketball/WNBA": "WNBA"}
RULE = "NBA opening total, improved residual EV rule"


@lru_cache(maxsize=1)
def params():
    return json.loads((HERE / "params/improved_params.json").read_text())


def _data_features():
    """the DATA agent's feature module, if present (optional)"""
    try:
        p = str(BB / "improve_data")
        if p not in sys.path:
            sys.path.insert(0, p)
        import features as DF  # noqa: F401
        return DF
    except Exception:
        return None


def _weights(key, as_of):
    c = params()["cells"].get(key)
    if c is None or not c.get("deployed", True):
        return None
    if as_of is not None and str(as_of)[:10] <= c["last_date"]:
        yr = int(str(as_of)[:4])
        fit = c["fits_by_year"].get(str(yr))
        return fit           # None when no fit existed before as_of's year: no residual (p = market)
    return {k: c[k] for k in ("cols", "lam", "intercept", "coef")}


def _spy_distribution(cap):
    orig_dist, orig_tp = P.distribution, P._tree_predict

    def tp(trees, base, x):
        cap["x"] = list(x)
        return orig_tp(trees, base, x)

    def dist(game, as_of=None):
        P._tree_predict = tp
        try:
            d = orig_dist(game, as_of)
        finally:
            P._tree_predict = orig_tp
        cap["dist"] = d
        return d
    return orig_dist, dist


def _feats(fam, L_home, dist, x, ph, shift, lab):
    a = 0 if fam == "S" else 1
    mu = (dist["mu_margin"] if fam == "S" else dist["mu_total"]) + shift
    sd = dist["sd_margin"] if fam == "S" else dist["sd_total"]
    f = IL.features(fam, [L_home], [mu], [sd], [ph], [shift], [min(_n(x[11]), _n(x[12]))], [x[24]], [x[5]], [x[6]],
                    [x[3]], [x[4]], [x[17]], [x[18]], [x[21]], params()["pace_mu"].get(lab, x[17]),
                    [x[a]], [x[27 + a]], [x[29 + a]])
    return {k: float(v[0]) for k, v in f.items()}


def _n(v):
    return 0.0 if v is None or v != v else float(v)


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    cap = {}
    orig, spy = _spy_distribution(cap)
    P.distribution = spy
    try:
        rows = PB.predict(game, contracts, as_of)
    finally:
        P.distribution = orig
    dist, x = cap.get("dist"), cap.get("x")
    if dist is None or x is None:
        return [{**r, "p_best": r.get("p"), "model": "best"} for r in rows]
    comp = dist["competition"]
    lab = LABS.get(comp)
    info = PB.info_of(game)
    g2 = dict(game)
    if "neutral" in " ".join(info.get("venue", [])).lower():
        g2["neutral"] = True
    av = PB.availability(g2, dist, as_of, info)
    dm, dt, variant = av[0], av[1], av[2]
    lag = av[5] if len(av) > 5 else (0.0, 0.0)
    extra_notes = []
    if lab == "NBA" and variant is None:
        DF = _data_features()
        if DF is not None and dist["home"] and dist["away"]:
            try:
                r = DF.nba_availability_from_game(g2, dist["home"], dist["away"], as_of=as_of)
            except Exception as e:          # never let the optional module break a prediction
                r = {"applied": False, "notes": [f"improve_data availability failed: {e}"]}
            if r.get("applied"):
                dm, dt, variant = r["adj_margin"], r["adj_total"], r["variant"]
                lag = (r["lag_adj_margin"], r["lag_adj_total"])
                extra_notes.append("availability from improve_data/features.py: " + "; ".join(r.get("notes", [])[-1:]))
    out = []
    for r in rows:
        r = dict(r)
        r["p_best"] = r.get("p")
        r["model"] = "best"
        fam = str(r.get("family", "")).upper()
        fam = "WINNER" if fam in ("MONEYLINE", "ML") else fam
        if r.get("p") is None or fam not in ("TOTAL", "HANDICAP") or lab is None:
            out.append(r)
            continue
        side = str(r.get("side", "")).upper()
        line = float(r["line"])
        when = r.get("blend_line", "close")
        fc = "T" if fam == "TOTAL" else "S"
        key = f"{lab}|{fc}|{when}"
        w = _weights(key, as_of)
        push = r["p_push"]
        home_side = side in ("HOME", "OVER")
        L_home = line if fam == "TOTAL" else (line if side == "HOME" else -line)
        notes = []
        if w is not None:
            shift = (dm if fc == "S" else dt) if lab == "NBA" else 0.0
            _, _, ph = PB.score_prob(dist, fam, side, line, dm if lab == "NBA" else 0.0, dt if lab == "NBA" else 0.0)
            f = _feats(fc, L_home, dist, x, ph, shift, lab)
            mp_home = r["market_p"] if home_side else 1 - r["market_p"]
            p_home = float(IL.apply_export(w, f, mp_home))
            p_dec = p_home if home_side else 1 - p_home
            p_dec = min(max(p_dec, 1e-6), 1 - 1e-6)
            r["p"] = float(p_dec * (1 - push))
            r["model"] = "improved"
            notes.append(f"improved: p = market {r['market_p']:.3f} moved by the {key} residual "
                         f"({params()['cells'][key]['features']}) to {p_dec:.3f} (predict_best "
                         f"{r['p_best'] / max(1 - push, 1e-9):.3f})")
            # improved opening-total rule (lagged availability, as tested)
            ru = params().get("rule") or {}
            if key == "NBA|T|open" and ru.get("tau") and ru.get("status") in ("BET", "WATCH"):
                _, _, ph_l = PB.score_prob(dist, fam, side, line, lag[0], lag[1])
                fl = _feats(fc, L_home, dist, x, ph_l, lag[1], lab)
                pl_home = float(IL.apply_export(w, fl, mp_home))
                pl = pl_home if home_side else 1 - pl_home
                items = PB.priced_items(info.get("price", []), g2) or PB.priced_items(info.get("opening", []), g2)
                dec = next((it["dec"] for it in items if PB._same(r, it) and it["side"] == side and it["dec"]),
                           PB.DEC110)
                if pl * dec - 1 >= ru["tau"] * PB.DEC110 - 1 and variant is not None:
                    r["bet"] = f"WATCH: {RULE}"         # held at WATCH whatever the interval (data audit)
                    t = ru["test"]
                    notes.append(f"{r['bet']} (rule p {pl:.3f} at price {dec:.3f}; frozen test 2023-26: "
                                 f"{int(t['bets'])} bets, hit {t['hit']:.3f}, return {t['ret']:+.3f}, interval "
                                 f"{t['ret_lo']:+.3f} to {t['ret_hi']:+.3f}; held at WATCH: the return rests partly on "
                                 "ESPN core openers far from the close, whose quality is unverified)")
        elif key in params()["cells"] and not params()["cells"][key].get("deployed", True):
            notes.append(f"improved residual not used here: {params()['cells'][key].get('not_deployed_reason')}")
        if extra_notes:
            notes += extra_notes
        if notes:
            r["basis"] = r["basis"] + "; " + "; ".join(notes)
        out.append(r)
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[3]))
    from ml.one_chat_ops import contracts_for, parse_message, split_messages
    text = Path(sys.argv[1]).read_text(encoding="utf8") if len(sys.argv) > 1 else sys.stdin.read()
    msgs = [m for m in split_messages(text) if "basketball" in m.split("\n", 1)[0].lower()]
    g = parse_message(msgs[0] if msgs else text)
    for row in predict(g, contracts_for(g), sys.argv[2] if len(sys.argv) > 2 else None):
        print(row["family"], row["side"], row["line"], round(row["p"], 4), "best", round(row["p_best"], 4),
              "model", round(row["p_model"], 4), "market", round(row["market_p"], 4), row["model"], row["quality"],
              row["bet"])
