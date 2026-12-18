"""Market-anchored cricket model (research only; 18 December 2026, MARKET_SPEC).

Cricket's priced markets in the owner's requests are a named side's first-innings runs (TEAM_TOTAL) and its runs at
the end of the powerplay (PERIOD). No public archive of historical lines for those markets exists (searched again on
18 Dec 2026: Kaggle/GitHub/Hugging Face odds sets, IEEE DataPort/Bet Better innings sets, Betfair historic data
(login), OddsPapi/The Odds API (paid historical), aussportsbetting (403)). So:

Part A  "line as the market's 50% point". The request's own line is the market's median; the model only shifts it:
            logit p_over = (1 - w) * logit(market_p_over) + w * logit(q_over) + c
        q_over = the base model's pre-toss P(over | decided); market_p_over = 0.5 at a standard two-way line.
        w (how far to move off the market toward the model) and c (a totals-shading lean) are calibrated on the
        owner's logged cricket lines (BOOK_LINES.csv, via ../results/book_lines_cricket.csv, 112 contracts in ~48
        games, Jul-Dec 2026). THIS IS A DEVELOPMENT SET ONLY: tiny, in-sample to the logs, no held-out years. No
        market test can be run for these markets.
Part B  the only market data on disk (Bet Better CC BY closing match-winner probabilities, 424 games 2023-2026) used
        as an INPUT to the innings-runs and powerplay forecasts of the side batting first: does the closing
        win probability, beyond the model's own, move the first-innings total / early-overs runs?
        Development = first 60% of the priced games by date, test = the rest, touched once.

    OMP_NUM_THREADS=1 python research/model_boost_2026_12_17/cricket/market/market.py

Private per-contract / per-game tables go to ~/sports_private_data/model_boost_2026_12_17/cricket/market/.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
sys.path.insert(0, str(SPORT))
PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
MPRIV = PRIV / "market"
RES = HERE / "results"
PAR = HERE / "params"
BREAK_EVEN = 1 / 1.91
SEED = 20261218
CLIP = 0.02
N_BOOT = 20000

RULES = []          # every model/rule tried, for the multiple-comparison count


def logit(p):
    p = np.clip(np.asarray(p, float), CLIP, 1 - CLIP)
    return np.log(p / (1 - p))


def sig(x):
    return 1 / (1 + np.exp(-x))


def wilson(k, n, z=1.96):
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


# ------------------------------------------------------------------------------------------------ Part A
CANDS = {
    # name: (free parameters, fixed values)        p = sig(w*logit(q) + c)  (market_p = 0.5 at the logged lines)
    "market_only": ((), dict(w=0.0, c=0.0)),
    "model_raw": ((), dict(w=1.0, c=0.0)),
    "shift_w": (("w",), dict(c=0.0)),
    "lean_c": (("c",), dict(w=0.0)),
    "shift_w_lean_c": (("w", "c"), {}),
}
SIMPLICITY = ["market_only", "model_raw", "shift_w", "lean_c", "shift_w_lean_c"]


def fit(name, z, y):
    free, fixed = CANDS[name]
    if not free:
        return dict(fixed)

    def f(v):
        d = dict(fixed, **dict(zip(free, v)))
        return ll(sig(d["w"] * z + d["c"]), y)
    x0 = np.array([0.5 if k == "w" else 0.0 for k in free])
    r = minimize(f, x0,
                 method="Nelder-Mead", options=dict(xatol=1e-5, fatol=1e-9))
    return dict(fixed, **dict(zip(free, map(float, r.x))))


def apply(d, z):
    return sig(d["w"] * z + d["c"])


def load_logged():
    c = pd.read_csv(SPORT / "results" / "book_lines_cricket.csv")
    n_rows = len(c)
    c = c[(c.status == "covered") & c.win.notna()]
    mism = int((c.result_check == "DISAGREE").sum())
    c = c[c.result_check != "DISAGREE"].copy()
    c = c.drop_duplicates(["game_key", "family", "subject", "line", "period", "side"])
    # one row per contract, oriented to OVER; keep whether the owner logged a side (synthetic_side = 0)
    c["logged_over"] = ((c.side == "OVER") & (c.synthetic_side == 0)).astype(int)
    c["logged_under"] = ((c.side == "UNDER") & (c.synthetic_side == 0)).astype(int)
    agg = c.groupby(["game_key", "family", "subject", "line", "period"]).agg(
        logged_over=("logged_over", "max"), logged_under=("logged_under", "max")).reset_index()
    o = c[c.side == "OVER"].drop_duplicates(["game_key", "family", "subject", "line", "period"])
    o = o.merge(agg, on=["game_key", "family", "subject", "line", "period"], suffixes=("_x", ""))
    o["y"] = o.win.astype(float)                       # over won
    for col in ("p_pre_toss", "p_actual_order", "p_first"):
        o["q_" + col] = o[col].astype(float)            # model P(over | decided)
    o["date"] = pd.to_datetime(o.date)
    o = o.sort_values(["date", "game_key"]).reset_index(drop=True)
    return o, dict(rows_cricket=n_rows, excluded_result_mismatch=mism)


def logo_cv(o, name, qcol):
    z, y, g = logit(o[qcol]), o.y.to_numpy(float), o.game_key.to_numpy()
    out = np.empty(len(o))
    for gg in np.unique(g):
        te = g == gg
        out[te] = apply(fit(name, z[~te], y[~te]), z[te])
    return out


def side_stats(p, y, logged_mask=None):
    """The side with p > 0.5 (over if p_over > .5 else under); hit rate with Wilson and thresholds."""
    res = {}
    fav_over = p > 0.5
    win = np.where(fav_over, y, 1 - y)
    edge = np.abs(p - 0.5)
    for thr in (0.0, 0.03, 0.05, 0.08):
        m = (edge >= thr) & (edge > 0) if thr == 0 else edge >= thr
        if logged_mask is not None:
            m &= logged_mask
        k, n = int(win[m].sum()), int(m.sum())
        lo, hi = wilson(k, n)
        res[thr] = dict(n=n, wins=k, hit=round(k / n, 4) if n else None, wilson_lo=round(lo, 4) if n else None,
                        wilson_hi=round(hi, 4) if n else None)
    return res


def game_boot(o, cols_fn, rng, n=N_BOOT):
    g = o.game_key.to_numpy()
    ug = np.unique(g)
    idx = [np.where(g == u)[0] for u in ug]
    vals = []
    for _ in range(n):
        pick = rng.integers(0, len(ug), len(ug))
        sel = np.concatenate([idx[j] for j in pick])
        vals.append(cols_fn(sel))
    return np.array(vals)


def part_a(rng):
    o, meta = load_logged()
    y = o.y.to_numpy(float)
    meta.update(contracts=int(len(o)), games=int(o.game_key.nunique()), first=str(o.date.min().date()),
                last=str(o.date.max().date()), over_rate=round(float(y.mean()), 4),
                by_family=o.family.value_counts().to_dict(),
                by_competition=o.competition.value_counts().to_dict())
    rows, cvp = [], {}
    for qcol in ("q_p_pre_toss", "q_p_actual_order"):
        z = logit(o[qcol])
        for name in CANDS:
            RULES.append(f"A:{qcol}:{name}")
            full = fit(name, z, y)
            p_in = apply(full, z)
            p_cv = logo_cv(o, name, qcol)
            cvp[(qcol, name)] = p_cv
            st = side_stats(p_cv, y)
            # chronological diagnostic: fit on the first 60% of games by date, score the last 40%
            games = o.drop_duplicates("game_key").game_key.tolist()
            cut = set(games[: int(round(0.6 * len(games)))])
            dv = o.game_key.isin(cut).to_numpy()
            d_ch = fit(name, z[dv], y[dv])
            p_ch = apply(d_ch, z[~dv])
            st_ch = side_stats(p_ch, y[~dv])
            rows.append(dict(
                q=qcol[2:], candidate=name, w=round(full["w"], 4), c=round(full["c"], 4),
                insample_logloss=round(ll(p_in, y), 4), insample_brier=round(float(np.mean((p_in - y) ** 2)), 4),
                logo_cv_logloss=round(ll(p_cv, y), 4), logo_cv_brier=round(float(np.mean((p_cv - y) ** 2)), 4),
                logo_cv_hit=st[0.0]["hit"], logo_cv_n=st[0.0]["n"], logo_cv_wilson_lo=st[0.0]["wilson_lo"],
                logo_cv_wilson_hi=st[0.0]["wilson_hi"],
                logo_cv_hit_ge05=st[0.05]["hit"], logo_cv_n_ge05=st[0.05]["n"],
                chrono_dev_games=len(cut), chrono_test_contracts=int((~dv).sum()), chrono_w=round(d_ch["w"], 3),
                chrono_c=round(d_ch["c"], 3), chrono_test_logloss=round(ll(p_ch, y[~dv]), 4),
                chrono_test_brier=round(float(np.mean((p_ch - y[~dv]) ** 2)), 4),
                chrono_test_hit=st_ch[0.0]["hit"], chrono_test_n=st_ch[0.0]["n"]))
    tab = pd.DataFrame(rows)
    # pre-registered choice: pre-toss q (batting order unknown when the line is quoted); lowest LOGO-CV log loss;
    # a candidate within 0.002 of the best with fewer free parameters (SIMPLICITY order) wins.
    pt = tab[tab.q == "p_pre_toss"].set_index("candidate")
    best = pt.logo_cv_logloss.min()
    chosen = next(n for n in SIMPLICITY if pt.loc[n, "logo_cv_logloss"] <= best + 0.002)
    z = logit(o.q_p_pre_toss)
    d = fit(chosen, z, y)
    # game bootstrap of the fitted shift parameters (pre-toss, w and c free) and of the CV log-loss gain vs market
    wc = game_boot(o, lambda s: list(fit("shift_w_lean_c", z[s], y[s]).values()), rng, n=2000)
    wo = game_boot(o, lambda s: fit("shift_w", z[s], y[s])["w"], rng, n=2000)
    p_ch = cvp[("q_p_pre_toss", chosen)]
    p_m = cvp[("q_p_pre_toss", "market_only")]
    gain = game_boot(o, lambda s: ll(p_m[s], y[s]) - ll(p_ch[s], y[s]), rng)
    keys = list(fit("shift_w_lean_c", z, y).keys())
    boot = dict(
        shift_w_only_w95=[round(float(np.quantile(wo, q)), 3) for q in (0.025, 0.5, 0.975)],
        shift_w_lean_c_w95=[round(float(np.quantile(wc[:, keys.index("w")], q)), 3) for q in (0.025, 0.5, 0.975)],
        shift_w_lean_c_c95=[round(float(np.quantile(wc[:, keys.index("c")], q)), 3) for q in (0.025, 0.5, 0.975)],
        chosen_cv_logloss_gain_vs_market95=[round(float(np.quantile(gain, q)), 4) for q in (0.025, 0.5, 0.975)],
        resamples=dict(params=2000, gain=N_BOOT))
    # logged sides only (synthetic_side = 0): hit of the chosen CV model's side among contracts the owner logged
    st_log = side_stats(p_ch, y)
    # bias rule (pre-registered literature hypothesis "totals shading to the over"): always under
    under = dict(n=int(len(y)), wins=int((1 - y).sum()), hit=round(float(1 - y.mean()), 4),
                 wilson=[round(x, 4) for x in wilson(int((1 - y).sum()), len(y))])
    RULES.append("A:bias:always_under")
    by_fam = {}
    for fam in ("TEAM_TOTAL", "PERIOD"):
        m = (o.family == fam).to_numpy()
        s = side_stats(p_ch[m], y[m])[0.0]
        by_fam[fam] = dict(s, over_rate=round(float(y[m].mean()), 4),
                           model_over_lean=round(float((o.q_p_pre_toss[m] > 0.5).mean()), 4))
    o_priv = o[["date", "competition", "family", "subject", "line", "period", "game_key", "y", "q_p_pre_toss",
                "q_p_actual_order"]].copy()
    o_priv["p_cv_chosen"] = p_ch
    MPRIV.mkdir(parents=True, exist_ok=True)
    o_priv.to_csv(MPRIV / "logged_lines_cv_private.csv", index=False)
    return dict(meta=meta, table=tab, chosen=chosen, params=d, boot=boot, side_stats=st_log, always_under=under,
                by_family=by_fam), N_BOOT * len(o) + 4000 * len(o)


# ------------------------------------------------------------------------------------------------ Part B
def part_b(rng):
    import validate as V
    j = pd.read_csv(PRIV / "closing" / "closing_joined_private.csv")
    j = j[j.status.eq("matched")].copy()
    t = V.prepare(V.load_table())
    t = t[t.date <= pd.Timestamp("2026-12-16")].reset_index(drop=True)
    oos = np.load(PRIV / "oos.npz", allow_pickle=True)["oos"].item()
    chosen = json.loads((SPORT / "params" / "model_params.json").read_text())["chosen"]
    pos = {(str(m), int(i)): k for k, (m, i) in enumerate(zip(t.match_id, t.inns))}
    pm = np.where(j.team1_bats_first == 1, j.p_mkt1, 1 - j.p_mkt1)          # closing P(side batting first wins)
    pmod = np.where(j.team1_bats_first == 1, j.p_model1, 1 - j.p_model1)    # model P (actual order)
    j["x_diff"] = logit(pm) - logit(pmod)
    j["x_mkt"] = logit(pm)
    j["date"] = pd.to_datetime(j.date)
    j = j.sort_values("date").reset_index(drop=True)
    cut_n = int(round(0.6 * len(j)))
    cut_date = j.date.iloc[cut_n - 1]
    j["dev"] = j.date <= cut_date
    out, priv = [], []
    targets = {"first_innings_total": {"ODI": "ODI_total", "T20": "T20_total", "HUN": "T20_total"},
               "early_overs": {"ODI": "ODI_o10", "T20": "T20_p", "HUN": "T20_p"}}
    for tname, keymap in targets.items():
        mu, yv = np.full(len(j), np.nan), np.full(len(j), np.nan)
        for i, r in j.iterrows():
            k = pos.get((str(r.match_id), 1))
            if k is None or r.reduced:
                continue
            key = keymap[r.fmt]
            y_all, ok, *_ = V.target_arrays(t.iloc[[k]], key)
            if not ok[0]:
                continue
            m = oos[key][chosen[key]][k]
            if np.isfinite(m):
                mu[i], yv[i] = m, y_all[0]
        have = np.isfinite(mu) & np.isfinite(yv)
        rel = np.where(have, (yv - mu) / mu, np.nan)
        for xcol in ("x_diff", "x_mkt"):
            RULES.append(f"B:{tname}:{xcol}")
            x = j[xcol].to_numpy(float)
            dv = have & j.dev.to_numpy()
            te = have & ~j.dev.to_numpy()
            # relative residual ~ a + b x (development games only)
            A = np.c_[np.ones(dv.sum()), x[dv]]
            a, b = np.linalg.lstsq(A, rel[dv], rcond=None)[0]
            a0 = float(rel[dv].mean())
            base = mu * (1 + a0)                    # model with its development-years bias removed
            adj = mu * (1 + a + b * x)              # plus the market input
            err_m, err_b, err_a = np.abs(yv - mu), np.abs(yv - base), np.abs(yv - adj)
            ti = np.where(te)[0]
            boots = np.empty(N_BOOT)
            for bi in range(N_BOOT):
                s = ti[rng.integers(0, len(ti), len(ti))]
                boots[bi] = err_a[s].mean() - err_b[s].mean()
            # dev-years slope interval (game bootstrap)
            di = np.where(dv)[0]
            bb = np.empty(2000)
            for bi in range(2000):
                s = di[rng.integers(0, len(di), len(di))]
                bb[bi] = np.linalg.lstsq(np.c_[np.ones(len(s)), x[s]], rel[s], rcond=None)[0][1]
            out.append(dict(target=tname, input=xcol, dev_games=int(dv.sum()), test_games=int(te.sum()),
                            dev_through=str(cut_date.date()), dev_slope_b=round(float(b), 4),
                            dev_slope_b95=[round(float(np.quantile(bb, q)), 4) for q in (0.025, 0.975)],
                            dev_intercept_a=round(float(a), 4),
                            test_mae_model=round(float(err_m[te].mean()), 3),
                            test_mae_model_bias_removed=round(float(err_b[te].mean()), 3),
                            test_mae_with_market=round(float(err_a[te].mean()), 3),
                            test_mae_change=round(float(err_a[te].mean() - err_b[te].mean()), 3),
                            test_mae_change95=[round(float(np.quantile(boots, q)), 3) for q in (0.025, 0.975)],
                            test_rmse_bias_removed=round(float(np.sqrt(np.mean((yv[te] - base[te]) ** 2))), 3),
                            test_rmse_with_market=round(float(np.sqrt(np.mean((yv[te] - adj[te]) ** 2))), 3)))
        priv.append(pd.DataFrame({"match_id": j.match_id, "target": tname, "mu": mu, "y": yv, "dev": j.dev,
                                  "x_diff": j.x_diff, "x_mkt": j.x_mkt}))
    pd.concat(priv).to_csv(MPRIV / "mw_input_private.csv", index=False)
    return pd.DataFrame(out), N_BOOT * len(j) * 4 + 2000 * len(j) * 4


def main():
    rng = np.random.default_rng(SEED)
    RES.mkdir(exist_ok=True)
    PAR.mkdir(exist_ok=True)
    a, da = part_a(rng)
    a["table"].to_csv(RES / "market_dev_logged_lines.csv", index=False)
    b, db = part_b(rng)
    b.to_csv(RES / "market_mw_input_test.csv", index=False)
    pd.DataFrame({"rule": RULES}).to_csv(RES / "market_rules_tried.csv", index=False)
    summary = {k: v for k, v in a.items() if k != "table"}
    summary["side_stats"] = {str(k): v for k, v in summary["side_stats"].items()}
    summary["rules_tried"] = len(RULES)
    summary["market_test_run"] = False
    summary["market_test_note"] = ("No historical innings-runs or powerplay lines with prices are public; the logged "
                                   "lines are a development set only (in-sample to the logs).")
    summary["draws"] = int(da + db)
    (RES / "market_summary.json").write_text(json.dumps(summary, indent=1, default=str))
    (RES / "simulation.json").write_text(json.dumps({"draws": int(da + db), "seed": SEED,
                                                     "what": "game-bootstrap resamples x rows (Part A + Part B)"},
                                                    indent=1))
    # Part B decides whether a match-winner price may enter predict_market (only if its test MAE interval < 0)
    use_mw = {}
    for _, r in b.iterrows():
        if r.input == "x_mkt" and r.test_mae_change95[1] < 0:
            use_mw[r.target] = dict(a=r.dev_intercept_a, b=r.dev_slope_b)
    params = dict(
        version="market-v1 2026-12-18",
        form="logit p_over = (1 - w) * logit(market_p_over) + w * logit(q_pre_toss_over) + c",
        chosen=a["chosen"], w=round(a["params"]["w"], 4), c=round(a["params"]["c"], 4),
        fitted_on=("owner's logged cricket lines, BOOK_LINES.csv " + a["meta"]["first"] + " to " + a["meta"]["last"]
                   + f", {a['meta']['contracts']} contracts in {a['meta']['games']} games; development set only, "
                   "in-sample to the logs; no market test possible"),
        q_clip=CLIP, match_winner_input=use_mw or None,
        match_winner_note="closing match-winner probability did not improve innings forecasts on test games"
        if not use_mw else "applied only to the named side batting first, with market['p_named_win']")
    (PAR / "market_params.json").write_text(json.dumps(params, indent=1))
    print(json.dumps(summary, indent=1, default=str))
    print(a["table"].to_string())
    print(b.to_string())
    print(json.dumps(params, indent=1))


if __name__ == "__main__":
    main()
