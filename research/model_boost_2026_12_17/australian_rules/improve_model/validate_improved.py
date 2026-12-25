#!/usr/bin/env python3
"""Improvement round (18 December 2026), MODEL agent, Australian rules: validation driver and export.

    OMP_NUM_THREADS=1 python3 validate_improved.py score     # score-model corrections, walk-forward (score_improve.py)
    OMP_NUM_THREADS=1 python3 validate_improved.py dev       # market residual candidates, development choice, frozen
    OMP_NUM_THREADS=1 python3 validate_improved.py test      # the frozen choice on the test years (run once; deterministic)
    OMP_NUM_THREADS=1 python3 validate_improved.py compare   # results/improve_compare.csv (the coordinator's table)
    OMP_NUM_THREADS=1 python3 validate_improved.py export    # params/ for predict_improved.py (fit through 15 Dec 2026)
    OMP_NUM_THREADS=1 python3 validate_improved.py all

Comparison = predict_improved's formula against best/predict_best.py's formula on the same held-out games
(validate_best.component_probs "best"), at the lines they serve: the Betfair closing line with its price, the same line
with no price (the request line read as the market's 50% point, market_p_assumed), and the 60-minute line with its own
price. Game-bootstrap 95% intervals of (improved - best). Score-model level (p_model / p_model_info): grid log loss and
MAE on walk-forward projections, AFL and AFLW, development 2016-2022 and test 2023-2026.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
sys.path[:0] = [SPORT, os.path.join(SPORT, "best"), HERE]
PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules")
RES = os.path.join(HERE, "results")
PAR = os.path.join(HERE, "params")
AS_OF = "2026-12-16"


def cmd_score():
    import score_improve
    score_improve.main()


def cmd_dev():
    import market_improve
    market_improve.cmd_dev()


def cmd_test():
    import market_improve
    market_improve.cmd_test()


def cmd_compare():
    m = pd.read_csv(os.path.join(RES, "improve_compare_market.csv"))
    m = m[m.period.str.startswith("test")]
    rows = []
    for r in m.itertuples(index=False):
        if r.comp != "ALL" and r.market == "BOTH":
            continue
        verdict = ("better" if r.ci_hi < 0 else "worse" if r.ci_lo > 0 else "no difference (interval includes 0)")
        rows.append(dict(level="p (served probability)", test_bed=r.test_bed, period=r.period, comp=r.comp, family=r.market,
                         rows=r.rows, games=r.games, metric="log loss", best=r.logloss_best, improved=r.logloss_improved,
                         improved_minus_best=r.improved_minus_best, ci_lo=r.ci_lo, ci_hi=r.ci_hi, brier_best=r.brier_best,
                         brier_improved=r.brier_improved, market=r.logloss_market, verdict=verdict))
    s = pd.read_csv(os.path.join(RES, "improve_score_compare.csv"))
    for r in s.itertuples(index=False):
        verdict = ("better" if r.logloss_hi < 0 else "worse" if r.logloss_lo > 0 else "no difference (interval includes 0)")
        rows.append(dict(level="p_model_info (score model; observed weather, played 22)", test_bed="walk-forward threshold grid",
                         period=r.period, comp=r.comp, family="HANDICAP+TOTAL grid", rows=None, games=r.games, metric="log loss",
                         best=r.logloss_base, improved=r.logloss_info, improved_minus_best=r.logloss_change, ci_lo=r.logloss_lo,
                         ci_hi=r.logloss_hi, brier_best=r.brier_base, brier_improved=r.brier_info, market=None,
                         margin_mae_change=r.margin_mae_change, total_mae_change=r.total_mae_change,
                         total_mae_ci=f"{r.total_mae_lo:+.3f} to {r.total_mae_hi:+.3f}", verdict=verdict))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(RES, "improve_compare.csv"), index=False)
    print(df.drop(columns=["brier_best", "brier_improved"]).to_string())
    # acceptance (IMPROVE_SPEC): better in >= 1 family (interval below 0) and not worse in any, on the served p
    p = df[(df.level.str.startswith("p (")) & (df.comp == "ALL") & (df.family != "BOTH")]
    acc = dict(better_families=p[p.ci_hi < 0][["test_bed", "family"]].values.tolist(),
               worse_families=p[p.ci_lo > 0][["test_bed", "family"]].values.tolist())
    acc["switch"] = bool(acc["better_families"]) and not acc["worse_families"]
    json.dump(acc, open(os.path.join(RES, "improve_acceptance.json"), "w"), indent=1)
    print(acc)


# ------------------------------------------------------------------ export
def aflw_states(d: pd.DataFrame, new_params: dict) -> dict:
    """Per AFLW team: old (validate's rating) and new (AFLW-tuned) attack/defence after the last game in d."""
    import model as M
    import validate as V
    sub = d[d.comp == "AFLW"]
    p_old = dict(V.params())
    p_new = dict(p_old, **new_params)
    _, so = M.rate(sub, p_old, return_state=True)
    _, sn = M.rate(sub, p_new, return_state=True)
    out = {}
    for (c, t), A in so["A"].items():
        out[t] = dict(A_old=A, D_old=so["D"][(c, t)], A_new=sn["A"][(c, t)], D_new=sn["D"][(c, t)], last=int(so["last"][(c, t)]))
    return dict(teams=out, regress_old=p_old["regress"], regress_new=p_new["regress"], gap=p_old["gap"])


def selection_baseline(pg: pd.DataFrame, as_of: str) -> pd.DataFrame:
    import info_experiments as I
    pg = pg[pg.date < as_of]
    pg, hist = I.player_values(pg)
    s = I.team_strength(pg)
    last5 = s.sort_values("date").groupby("team").tail(I.BASE_N).groupby("team").S.mean().rename("B_next")
    cur = I.current_values(hist)
    return last5.reset_index(), cur


def cmd_export():
    import score_improve as S
    import validate as V
    import info_experiments as I
    os.makedirs(PAR, exist_ok=True)
    ch = json.load(open(os.path.join(RES, "improve_score_choice.json")))
    fr = json.load(open(os.path.join(RES, "improve_frozen.json")))
    d, mu = I.load_base()
    aflw_pr = S.aflw_rating(d, ch["aflw_params"])
    f = S.feature_frame(d, mu, aflw_pr)
    groups = [c for c in ch["chosen"] if c in S.GROUPS]
    # final correction coefficients: refit on every game through 2026 (the walk-forward refits each 1 January)
    _, co = S.corrected(d, mu, f, groups, [2027])
    coefs = {}
    for r in co.to_dict("records"):
        coefs[r["target"]] = {k: float(v) for k, v in r.items() if k not in ("target", "year", "n_train", "skipped") and pd.notna(v)}
    wx = pd.read_csv(os.path.join(PRIV, "best", "tables", "weather_games.csv"))
    ow = wx[wx.roofed == 0]
    st = aflw_states(d, ch["aflw_params"])
    json.dump(st, open(os.path.join(PAR, "aflw_rating_state_2026_12_15.json"), "w"), indent=0)
    pg = pd.read_csv(os.path.join(PRIV, "best", "tables", "player_games.csv"))
    base, _ = selection_baseline(pg, AS_OF)
    base["B_next"] = base.B_next.round(1)
    base.to_csv(os.path.join(PAR, "team_selection_baseline_2026_12_15.csv"), index=False)
    params = dict(
        built="2026-12-18", as_of=AS_OF,
        score=dict(chosen=ch["chosen"], aflw_params=ch["aflw_params"], aflw_swap_weight=1 / 3, coefs=coefs,
                   features=("margin: pv_lvl = (S_home - S_away)/100, pv_dev = ((S-B)_home - (S-B)_away)/100; total: pv_sum = "
                             "((S-B)_home + (S-B)_away)/100; weather (x expected total/100): log1p(rain mm), log1p(rain before), "
                             "wind km/h /10, max(12 - temp C, 0)/10, AFLW x log1p(rain); roofed ground: weather 0. "
                             "S = summed best-22 player values, B = team's mean S over its last 5 games."),
                   weather_impute=dict(rain_log1p=float(np.log1p(ow.obs_rain).mean()), rpre_log1p=float(np.log1p(ow.obs_rain_pre).mean()),
                                       wind=float(ow.obs_wind.mean()), cold=float(np.clip(12 - ow.obs_temp, 0, None).mean())),
                   replacement_value=55.0, prior_value=I.PRIOR, top_n=I.TOPN),
        market=dict(frozen=fr["choice"], rule=fr["rule"], n_candidates=fr["n_candidates"]),
        verified_edge=False,
    )
    acc_path = os.path.join(RES, "improve_acceptance.json")
    if os.path.exists(acc_path):
        params["acceptance"] = json.load(open(acc_path))
    json.dump(params, open(os.path.join(PAR, "improve_params.json"), "w"), indent=1)
    print(json.dumps(params, indent=1)[:3000])


if __name__ == "__main__":
    cmds = dict(score=cmd_score, dev=cmd_dev, test=cmd_test, compare=cmd_compare, export=cmd_export)
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    for c in (cmds if arg == "all" else [arg]):
        cmds[c]()
