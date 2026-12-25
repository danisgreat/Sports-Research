"""Out-of-time check of predict_best's combination against each component it uses, with and without each information
key (ablation).  Basketball, 18 December 2026.

    python validate_best.py          # writes results/best_*.csv and results/best_simulation.json

Inputs (private, built by the earlier rounds; nothing is refitted here):
  market/mk_games.parquet   one row per game and line source: closing and opening spread/total with prices where the
                            source has them (SBR/mirror: -110 assumed), walk-forward score-model forecasts, error banks
  edge/games_variants.parquet  NBA walk-forward forecasts with the availability corrections (lag, rep_eve, rep_day)
Every probability below is computed with predict_best's own functions (blend, rule_p_over) from those walk-forward
forecasts: the score-model probability at the line uses the base error bank with the mean shifted by the availability
correction, exactly as predict_best does live.  Choices were all made on development years (to 2022): which variant
to use (edge round), where the blend is used (market agent's development log loss), the WATCH rule (edge round).
Test years: NBA 2023-01-01 .. 2026-12-15 (CORE/ESPN real prices, mirror -110 assumed); NCAA 2025-26 (ESPN real
prices); development rows are shown for reference.  Interval: game bootstrap (2,000 resamples) of the log-loss
difference against the market's de-margined probability on the same games.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BB = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(BB / "market"))
sys.path.insert(0, str(BB))
import market_models as MM  # noqa: E402
import predict_best as PB  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
RES = HERE / "results"
SEED = 20261218
REP_START = "2021-10-19"
B = 2000
DRAWS = {"bootstrap": 0}


def p_bank(mu, sd, k, zs):
    k = np.asarray(k, float)
    cdf = lambda x: np.searchsorted(zs, x, side="right") / len(zs)  # noqa: E731
    integer = np.isfinite(k) & (np.floor(k) == k)
    hi_int = 1 - cdf((k + 0.5 - mu) / sd)
    push = cdf((k + 0.5 - mu) / sd) - cdf((k - 0.5 - mu) / sd)
    hi_half = 1 - cdf((k - mu) / sd)
    return np.where(integer, hi_int, hi_half), np.where(integer, push, 0.0)


def load():
    g = MM.primary(MM.load())
    v = pd.read_parquet(PRIV / "edge/games_variants.parquet")
    keep = ["game_id"] + [f"mu_{a}_{s}" for s in ("base", "lag", "rep_eve", "rep_day") for a in ("m", "t")]
    g = g.merge(v[keep], on="game_id", how="left")
    for s in ("lag", "rep_eve", "rep_day"):
        for a, c in (("m", "gbm_m"), ("t", "gbm_t")):
            sh = (g[f"mu_{a}_{s}"] - g[f"mu_{a}_base"]).fillna(0.0)
            g[f"sh_{a}_{s}"] = sh
    g["sh_m_base"] = 0.0
    g["sh_t_base"] = 0.0
    bk = np.load(PRIV / "market/banks.npz")
    banks = {}
    for k in bk.files:
        y, kl, i = k.split("|")
        banks.setdefault((int(y), kl), [None, None])[int(i)] = bk[k]
    return g, banks


def variant_frame(g, banks, v, fam, when):
    """MM.frame with the score model's probability recomputed for variant v (mean shifted, same bank and sd)"""
    h = g.copy()
    sc = "spread_home" if when == "close" else "spread_open"
    tc = "total" if when == "close" else "total_open"
    pcol = ("pm_" if fam == "S" else "pt_") + when
    h[pcol] = np.nan
    for (y, kl), ix in h.groupby(["year", "kl"]).groups.items():
        zm, zt = banks.get((y, kl), banks.get((y, "ncaa")))
        x = h.loc[ix]
        if fam == "S":
            sp = x[sc].to_numpy(float)
            p, pu = p_bank(x.gbm_m.to_numpy() + x[f"sh_m_{v}"].to_numpy(), x.sd_m.to_numpy(), -sp, zm)
        else:
            sp = x[tc].to_numpy(float)
            p, pu = p_bank(x.gbm_t.to_numpy() + x[f"sh_t_{v}"].to_numpy(), x.sd_t.to_numpy(), sp, zt)
        h.loc[ix, pcol] = np.where(np.isfinite(sp), p / np.maximum(1 - pu, 1e-9), np.nan)
    f = MM.frame(h, fam, when)
    f["date"] = f.date.astype(str)
    return f


def blend_vec(f, lab, fam, when, comp):
    m = PB.params()["market"]["models"].get(f"{lab}|{fam}|{when}")
    if m is None:
        return None, False
    ph = MM.sig(MM.logit(f.pm.to_numpy()))
    mp = f.pmk.to_numpy()
    L = f.L.to_numpy()
    out = np.array([PB.blend(a, b, "TOTAL" if fam == "T" else "HANDICAP", c, comp, m) for a, b, c in zip(mp, ph, L)])
    return out, m["use"]


def ll_vec(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot_ci(d, rng):
    n = len(d)
    if n < 20:
        return np.nan, np.nan
    out = []
    for i in range(0, B, 200):
        idx = rng.integers(0, n, size=(min(200, B - i), n))
        out.append(d[idx].mean(1))
    DRAWS["bootstrap"] += B * n
    o = np.concatenate(out)
    return float(np.percentile(o, 2.5)), float(np.percentile(o, 97.5))


def main():
    t0 = time.time()
    RES.mkdir(exist_ok=True)
    rng = np.random.default_rng(SEED)
    g, banks = load()
    rows, abl = [], []
    comp_of = {"NBA": MM.NBA, "NCAA": MM.NCAA, "WNBA": MM.WNBA}
    for lab in ("NBA", "NCAA", "WNBA"):
        gc = g.loc[g.clab.eq(lab)]
        for fam in ("S", "T"):
            for when in ("close", "open"):
                fr = {v: variant_frame(gc, banks, v, fam, when) for v in
                      (("base", "lag", "rep_day") if lab == "NBA" else ("base",))}
                f0 = fr["base"]
                ok = f0.y.notna().to_numpy() & np.isfinite(f0.pm.to_numpy())
                for v in fr:
                    fr[v] = fr[v].loc[ok].reset_index(drop=True)
                f0 = fr["base"]
                y = f0.y.to_numpy()
                mk = f0.pmk.to_numpy()
                cand = {"market (Price given)": mk, "market 0.5 (no Price)": np.full(len(f0), 0.5)}
                for v in fr:
                    cand[f"score model only: {v}"] = fr[v].pm.to_numpy()
                use = False
                for v in fr:
                    bl, use = blend_vec(fr[v], lab, fam, when, comp_of[lab])
                    if bl is not None:
                        cand[f"market blend with {v}"] = bl
                        f5 = fr[v].assign(pmk=0.5)
                        cand[f"market blend with {v}, no Price"], _ = blend_vec(f5, lab, fam, when, comp_of[lab])
                # predict_best as deployed: rep_day where the report exists (NBA, Out given), else lag (NBA), else base;
                # the blend only where development years showed a gain
                since = (f0.date >= REP_START).to_numpy()
                if lab == "NBA":
                    pick_out = np.where(since, cand.get("market blend with rep_day", mk), cand.get("market blend with lag", mk)) \
                        if use else mk
                    pick_noout = cand.get("market blend with lag", mk) if use else mk
                    pm_out = np.where(since, cand["score model only: rep_day"], cand["score model only: lag"])
                else:
                    pick_out = pick_noout = cand.get("market blend with base", mk) if use else mk
                    pm_out = cand["score model only: base"]
                cand["BEST (predict_best, all info)"] = pick_out
                cand["BEST without Out"] = pick_noout
                if lab == "NBA":
                    cand["BEST without Price"] = (np.where(since, cand.get("market blend with rep_day, no Price"),
                                                           cand.get("market blend with lag, no Price"))
                                                  if use else np.full(len(f0), 0.5))
                    cand["score model, no availability (base)"] = cand["score model only: base"]
                else:
                    cand["BEST without Price"] = cand.get("market blend with base, no Price") if use else np.full(len(f0), 0.5)
                cand["BEST score model only (p_model)"] = pm_out
                if lab == "NBA" and when == "open":
                    # 'Opening' ablation: the same opener priced as if it were a closing line (close weights)
                    blc, usec = blend_vec(fr["lag"], lab, fam, "close", comp_of[lab])
                    cand["BEST without Opening (line treated as close)"] = blc if usec else mk
                if lab == "NCAA" and when == "open":
                    blc, usec = blend_vec(fr["base"], lab, fam, "close", comp_of[lab])
                    cand["BEST without Opening (line treated as close)"] = blc if usec else mk
                for period in ("dev", "test"):
                    for sub, m in (("all", np.ones(len(f0), bool)), ("real prices", f0.price_real.to_numpy()),
                                   ("since injury reports", since)):
                        msk = (f0.period.to_numpy() == period) & m
                        if sub == "since injury reports" and lab != "NBA":
                            continue
                        if msk.sum() < 50:
                            continue
                        base_ll = ll_vec(mk[msk], y[msk])
                        for name, p in cand.items():
                            if p is None:
                                continue
                            l = ll_vec(p[msk], y[msk])
                            d = l - base_ll
                            lo, hi = boot_ci(d, rng) if period == "test" else (np.nan, np.nan)
                            rows.append({"comp": lab, "family": "HANDICAP" if fam == "S" else "TOTAL", "line": when,
                                         "period": period, "subset": sub, "candidate": name, "n": int(msk.sum()),
                                         "logloss": float(l.mean()), "brier": float(np.mean((p[msk] - y[msk]) ** 2)),
                                         "d_logloss_vs_market_x1000": 1000 * float(d.mean()),
                                         "d_lo_x1000": 1000 * lo if lo == lo else np.nan,
                                         "d_hi_x1000": 1000 * hi if hi == hi else np.nan,
                                         "blend_used": bool(use)})
                pairs = [("Price", "BEST (predict_best, all info)", "BEST without Price"),
                         ("Out", "BEST (predict_best, all info)", "BEST without Out"),
                         ("Out (score model p_model)", "score model only: rep_day", "score model only: lag"),
                         ("played-last-game rule (score model)", "score model only: lag", "score model only: base"),
                         ("Opening", "BEST (predict_best, all info)", "BEST without Opening (line treated as close)")]
                for period in ("dev", "test"):
                    for key, a, b in pairs:
                        if a not in cand or b not in cand or cand[a] is None or cand[b] is None:
                            continue
                        m = f0.period.to_numpy() == period
                        if key.startswith("Out"):
                            if lab != "NBA":
                                continue
                            m = m & since
                        if m.sum() < 50:
                            continue
                        d = ll_vec(cand[a][m], y[m]) - ll_vec(cand[b][m], y[m])
                        lo, hi = boot_ci(d, rng) if period == "test" else (np.nan, np.nan)
                        abl.append({"comp": lab, "family": "HANDICAP" if fam == "S" else "TOTAL", "line": when,
                                    "period": period, "info_key": key, "with": a, "without": b, "n": int(m.sum()),
                                    "d_logloss_with_minus_without_x1000": 1000 * float(d.mean()),
                                    "d_lo_x1000": 1000 * lo if lo == lo else np.nan,
                                    "d_hi_x1000": 1000 * hi if hi == hi else np.nan,
                                    "d_brier_x1000": 1000 * float(np.mean((cand[a][m] - y[m]) ** 2 - (cand[b][m] - y[m]) ** 2))})
                print(lab, fam, when, len(f0), round(time.time() - t0), "s", flush=True)
    R = pd.DataFrame(rows)
    R.to_csv(RES / "best_components.csv", index=False)
    pd.DataFrame(abl).to_csv(RES / "best_ablation.csv", index=False)
    winner(g, banks, rng)
    rest_ablation()
    watch_rule_check(g)
    (RES / "best_simulation.json").write_text(json.dumps({"draws": DRAWS["bootstrap"],
                                                           "what": "game-bootstrap resamples x games of log-loss "
                                                                   "differences (validate_best.py)"}, indent=1))
    print("done", round(time.time() - t0), "s", DRAWS, flush=True)


def winner(g, banks, rng):
    """moneyline: market de-margined close vs the score model (base / lag), same games"""
    rows = []
    for lab in ("NBA", "NCAA", "WNBA"):
        gc = g.loc[g.clab.eq(lab)].copy()
        dh = gc.ml_dec_home.where(gc.ml_dec_home > 1)
        da = gc.ml_dec_away.where(gc.ml_dec_away > 1)
        am = lambda x: np.where(x > 0, 1 + x / 100, 1 + 100 / np.abs(x))  # noqa: E731
        dh = dh.fillna(pd.Series(am(gc.ml_home.astype(float)), index=gc.index).where(gc.ml_home.abs() >= 100))
        da = da.fillna(pd.Series(am(gc.ml_away.astype(float)), index=gc.index).where(gc.ml_away.abs() >= 100))
        gc["pmk"] = (1 / dh) / (1 / dh + 1 / da)
        gc = gc.loc[gc.pmk.notna() & gc.margin.ne(0)]
        y = (gc.margin > 0).astype(float).to_numpy()
        for v in (("base", "lag", "rep_day") if lab == "NBA" else ("base",)):
            p = np.full(len(gc), np.nan)
            for (yr, kl), ix in gc.groupby(["year", "kl"]).groups.items():
                zm = banks.get((yr, kl), banks.get((yr, "ncaa")))[0]
                pos = gc.index.get_indexer(ix)
                x = gc.loc[ix]
                pp, pu = p_bank(x.gbm_m.to_numpy() + x[f"sh_m_{v}"].to_numpy(), x.sd_m.to_numpy(), np.zeros(len(x)), zm)
                p[pos] = pp / np.maximum(1 - pu, 1e-9)
            for period in ("dev", "test"):
                msk = (gc.period.to_numpy() == period) & np.isfinite(p)
                if msk.sum() < 50:
                    continue
                lm, lp = ll_vec(gc.pmk.to_numpy()[msk], y[msk]), ll_vec(p[msk], y[msk])
                lo, hi = boot_ci(lp - lm, rng) if period == "test" else (np.nan, np.nan)
                rows.append({"comp": lab, "period": period, "model": v, "n": int(msk.sum()),
                             "logloss_market": float(lm.mean()), "logloss_model": float(lp.mean()),
                             "brier_market": float(np.mean((gc.pmk.to_numpy()[msk] - y[msk]) ** 2)),
                             "brier_model": float(np.mean((p[msk] - y[msk]) ** 2)),
                             "d_logloss_model_vs_market_x1000": 1000 * float((lp - lm).mean()),
                             "d_lo_x1000": 1000 * lo if lo == lo else np.nan, "d_hi_x1000": 1000 * hi if hi == hi else np.nan})
    pd.DataFrame(rows).to_csv(RES / "best_winner.csv", index=False)


def rest_ablation():
    """the GBM fitted before 2026 on 2026 games, schedule inputs true vs a neutral default (rest = median, no
    back-to-back, median games in 7 days): the value of correct rest information"""
    import predict as P
    gm = P._models()["gbm"]["y2026"]
    g = pd.read_parquet(PRIV / "market/mk_games.parquet")
    g = g.loc[g.date >= "2026-01-01"].drop_duplicates("game_id")
    cols = ["x_rm", "x_rt", "x_neutral", "x_rest_h", "x_rest_a", "x_b2b_h", "x_b2b_a", "x_g7_h", "x_g7_a", "x_road_h",
            "x_road_a", "x_n_h", "x_n_a", "x_ntot_h", "x_ntot_a", "x_form_h", "x_form_a", "x_pace_h", "x_pace_a",
            "x_three_h", "x_three_a", "x_comp_mu", "x_comp_h", "x_comp_n", "x_playoff", "x_month", "x_kl", "x_rm_fast",
            "x_rt_fast", "x_rm_slow", "x_rt_slow"]
    rows = []
    for comp, gg in g.groupby("competition"):
        X = gg[cols].to_numpy(float)
        X2 = X.copy()
        for j, c in enumerate(cols):
            if c in ("x_rest_h", "x_rest_a", "x_g7_h", "x_g7_a"):
                X2[:, j] = np.nanmedian(X[:, j])
            if c in ("x_b2b_h", "x_b2b_a"):
                X2[:, j] = 0.0
        res = {}
        for lab, XX in (("true", X), ("default", X2)):
            mm = np.array([x[0] + P._tree_predict(gm["margin"]["trees"], gm["margin"]["base"], list(x)) for x in XX])
            tt = np.array([x[1] + P._tree_predict(gm["total"]["trees"], gm["total"]["base"], list(x)) for x in XX])
            res[lab] = (np.mean(np.abs(gg.hs - gg.as_ - mm)), np.mean(np.abs(gg.hs + gg.as_ - tt)))
        rows.append({"competition": comp, "games_2026": len(gg), "margin_mae_true_rest": res["true"][0],
                     "margin_mae_default_rest": res["default"][0], "total_mae_true_rest": res["true"][1],
                     "total_mae_default_rest": res["default"][1], "b2b_share": float(np.nanmean(X[:, 5]))})
    pd.DataFrame(rows).to_csv(RES / "best_rest_ablation.csv", index=False)


def watch_rule_check(g):
    """predict_best.rule_p_over reproduces the edge round's frozen rule selection on its own test rows"""
    sys.path.insert(0, str(BB / "edge"))
    import edge as E
    o = pd.read_parquet(PRIV / "edge/games_variants.parquet")
    gt = E.lines_for(o, "test")
    gt = gt.loc[gt.to_open.notna()]
    po_edge, _ = E.p_over(gt.mu_t_lag, gt.sd_t_lag, gt.to_open, gt.s_t_lag)
    po_best = np.array([PB.rule_p_over(m, s, c, k) for m, s, c, k in zip(gt.mu_t_lag, gt.sd_t_lag, gt.s_t_lag, gt.to_open)])
    side_p = np.maximum(po_best, 1 - po_best)
    fires = side_p - 0.5 >= 0.05
    out = {"test_games_with_open_total": int(len(gt)), "max_abs_diff_rule_p": float(np.max(np.abs(po_edge - po_best))),
           "rule_fires": int(fires.sum()), "edge_frozen_bets": 1902}
    (RES / "best_watch_rule_check.json").write_text(json.dumps(out, indent=1))
    print(out)


if __name__ == "__main__":
    main()
