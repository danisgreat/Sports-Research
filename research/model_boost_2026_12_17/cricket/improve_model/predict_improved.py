"""Improved cricket model for the owner's request format (MODEL agent, improvement round, 18 Dec 2026; research only).

    from predict_improved import predict
    rows = predict(game, contracts, as_of=None)      # same signature and output fields as ../best/predict_best.py

    python research/model_boost_2026_12_17/cricket/improve_model/predict_improved.py request.txt [--as-of 2026-12-13]

It is ../best/predict_best.py (information lines, quality, market fields, NO BET / WATCH logic all unchanged) with
two corrections inside the base model, each chosen by a rule fixed before the test years were scored
(experiments.py, chase_experiments.py) and tested out of time on 2018-2026 (validate_improved.py):
  1. early overs (T20 over 6 / Hundred 25 balls, ODI over 5): the walk-forward mean is multiplied by
     1 + ridge(residual states): the base model's own recent out-of-time misses by competition (fast and slow),
     format family, venue, batting side, bowling side, and the competition's season clock (stage2.py).
     The predictive distribution is re-estimated after the correction. ODI over 10 and team totals keep the base.
  2. named side chasing a team total (params/chase_choice.json): the chase simulation's shift and correlation are
     re-chosen each year from earlier years' chases instead of the single 2012-2017 choice, when that was chosen.
Committed files only for live use: params/stage2_params.json, params/resid_state.json, params/chase_choice.json plus
the best model's own files. A replay with as_of up to 16 Dec 2026 rebuilds the residual states from innings before
as_of (private tables) and uses that year's stage-2 model, as predict_best does for the base model.
"""
from __future__ import annotations

import json
import re
import sys
import zlib
from contextlib import contextmanager
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
ROOT = SPORT.parents[2]
for _p in (str(HERE), str(SPORT / "best"), str(SPORT), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import model as M  # noqa: E402
import predict_best as PB  # noqa: E402
import stage2 as S2  # noqa: E402

base = PB.base
VERSION = "improved v1 (stage-2 residual states for early overs; chase re-estimated yearly where chosen)"


@lru_cache(maxsize=1)
def tables():
    st2 = json.loads((HERE / "params" / "stage2_params.json").read_text())
    rs = json.loads((HERE / "params" / "resid_state.json").read_text())
    cp = HERE / "params" / "chase_choice.json"
    chase = json.loads(cp.read_text())["targets"] if cp.exists() else {}
    return st2, rs, chase


@lru_cache(maxsize=4)
def _replay_state(key: str, as_of_iso: str):
    """Residual state from innings dated before as_of (private tables; leak-free replays only)."""
    import experiments as E
    import pandas as pd
    t, oos, chosen, _, _ = E.load()
    keep = (t.date < pd.Timestamp(as_of_iso)).to_numpy()
    t = t[keep].reset_index(drop=True)
    y, ok, *_ = E.V.target_arrays(t, key)
    mu = oos[key][chosen[key]][keep]
    _, st = E.resid_features(t, key, y, mu, ok & np.isfinite(mu))
    return st


def _state(key: str, as_of: str | None, live: bool):
    if live:
        return tables()[1]["states"][key]
    return _replay_state(key, as_of)


def _model_year(as_of: str | None, live: bool) -> str:
    return "2027" if live else str(date.fromisoformat(as_of).year)


def improved_base_predict(game: dict, contracts: list[dict], as_of: str | None = None, venue: str = "",
                          city: str = "", draws: int = 20000) -> list[dict]:
    """../predict.py predict() with the chosen corrections; same fields."""
    rows = _ORIG_BASE_PREDICT(game, contracts, as_of=as_of, venue=venue, city=city, draws=draws)
    st2, _, chase = tables()
    live = not (as_of and date.fromisoformat(as_of) <= base.CUTOFF + timedelta(days=1))
    if live:
        params, state = base.committed()
        through = str(base.CUTOFF)
    else:
        params, state, through = base._leakfree(date.fromisoformat(as_of))
    targets = params["targets"]
    when = date.fromisoformat(str(game.get("scheduled_start", ""))[:10]) if game.get("scheduled_start") else None
    day = (when or base.CUTOFF + timedelta(days=1)).toordinal()
    out = []
    for r in rows:
        if r.get("p") is None or r["family"] not in ("TEAM_TOTAL", "PERIOD"):
            out.append(r)
            continue
        n_total = 50 if "50_OVERS" in r.get("endpoint", "") else 20
        comp, fmt, gender, intl, _ = base.resolve_comp(game, n_total, state)
        named = base.named_side(r, game)
        other = game["away"] if named == game["home"] else game["home"]
        bat, _ = base.resolve_team(named, fmt, gender, state)
        bowl, _ = base.resolve_team(other, fmt, gender, state)
        g = dict(fmt=fmt, gender=gender, comp=comp, bat=bat, bowl=bowl, venue=venue or game.get("venue", ""),
                 city=city or game.get("city", ""), day=day, intl=intl)
        x1 = np.array(M.features(state, g) + [0.0], float)
        line = float(r["line"])
        integer = line == int(line)
        r = dict(r)
        if r["family"] == "PERIOD":
            n = int(re.search(r"OVER_(\d+)", r["period"]).group(1))
            key, nk, _ = base.period_key(fmt, n, targets)
            spec = st2["targets"].get(key, {})
            if spec.get("candidate", "base") == "base":
                out.append(r)
                continue
            m = targets[key]
            ncol = len(m["cols"])
            x2 = x1.copy()
            x2[-1] = 1.0
            scale = n / nk if nk != n else 1.0
            mu1 = float(M.predict_mean(m, x1[None, :ncol])[0])
            mu2 = float(M.predict_mean(m, x2[None, :ncol])[0])
            s2 = spec["years"][_model_year(as_of, live)]
            rs = _state(key, as_of, live)
            z = S2.row_features(rs, comp, S2.fam_id(fmt, gender, intl), S2.venue_key(g["venue"]),
                                S2.team_id(bat, fmt, gender), S2.team_id(bowl, fmt, gender), day,
                                venue_known=bool(g["venue"]))
            res = []
            for mu, inn2 in ((mu1, 0.0), (mu2, 1.0)):
                mu_c = float(S2.apply(s2, np.array([mu]), np.array([z + [inn2]]), None)[0][0]) * scale
                sd_c = float(S2.sd_of(s2["dist"], [mu_c])[0])
                res.append((mu_c, *S2.prob_over(s2, mu_c, sd_c, line)))
            (m1, po, pu), (m2, co, cu) = res
            note = (f"{VERSION}: early-overs mean {mu1 * scale:.1f} -> {m1:.1f} batting first, {mu2 * scale:.1f} -> "
                    f"{m2:.1f} chasing (residual states through {through if not live else tables()[1]['through']})")
        else:
            key = "ODI_total" if fmt == "ODI" else "T20_total"
            cp = chase.get(key)
            if not cp or cp.get("candidate", "base") == "base":
                out.append(r)
                continue
            par = cp["years"][_model_year(as_of, live)]
            m = targets[key]
            ncol = len(m["cols"])
            mu1 = float(M.predict_mean(m, x1[None, :ncol])[0])
            xr = np.array(M.features(state, dict(g, bat=bowl, bowl=bat)) + [0.0], float)
            mu_t = float(M.predict_mean(m, xr[None, :ncol])[0])
            import simulate as S
            rng = np.random.default_rng(zlib.crc32(f"{game.get('home')}|{game.get('away')}|{through}|{bat}|{line}|v2"
                                                   .encode()))
            mu_u, sh = (mu1 * (1 + par["shift"]), 0.0) if par.get("rel") else (mu1, par["shift"])
            sims = S.chase_draws(np.array([mu_t]), np.array([mu_u]), m["dist"], sh, par["rho"],
                                 np.asarray(cp["overshoot"]), draws, rng)[0]
            co, cu = float((sims > line).mean()), float((sims == line).mean())
            po, pu = None, None
            note = (f"{VERSION}: chase re-estimated (shift {par['shift']:+g}{' x mean' if par.get('rel') else ''}, "
                    f"rho {par['rho']:g}, chosen on earlier years' chases); chasing median {np.median(sims):.0f}")
        if r["side"] == "OVER":
            p = po if po is not None else r["p"]
            pc = co
        else:
            p = (1 - po - pu) if po is not None else r["p"]
            pc = 1 - co - cu
        if po is not None:
            r["p"] = round(p, 4)
            r["p_push"] = round(pu, 4) if integer else 0.0
        r.update(p_if_chasing=round(pc, 4), p_push_if_chasing=round(cu, 4) if integer else 0.0,
                 p_pre_toss=round(0.5 * (r["p"] + pc), 4), basis=f"{note}; {r.get('basis', '')}")
        out.append(r)
    return out


_ORIG_BASE_PREDICT = base.predict


@contextmanager
def _improved():
    orig = base.predict
    base.predict = improved_base_predict
    try:
        yield
    finally:
        base.predict = orig


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    with _improved():
        rows = PB.predict(game, contracts, as_of=as_of)
    for r in rows:
        if r.get("basis") and VERSION not in r["basis"]:
            r["basis"] = f"{r['basis']}; {VERSION}: no correction for this contract (base kept)"
    return rows


def main(argv=None):
    import argparse

    from ml.one_chat_ops import contracts_for, parse_message, split_messages
    ap = argparse.ArgumentParser()
    ap.add_argument("request")
    ap.add_argument("--as-of")
    a = ap.parse_args(argv)
    for msg in split_messages(Path(a.request).read_text(encoding="utf-8")):
        game = parse_message(msg)
        if game["sport"] != "Cricket":
            continue
        for r in predict(game, contracts_for(game), as_of=a.as_of):
            print(f"{r['label']} {r['side']:5} {r['line']:>6}  p={r['p']}  push={r['p_push']}  market_p={r['market_p']}"
                  f"  quality={r['quality']}  {r['bet']}\n    used={r['info_used']} missing={r['info_missing']}\n"
                  f"    {r['basis'][:400]}")


if __name__ == "__main__":
    main()
