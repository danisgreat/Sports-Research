"""Measured value of the improvement-round data (DATA agent, 18 Dec 2026; research only).

    python research/model_boost_2026_12_17/cricket/improve_data/evaluate.py [--skip-toss-lines]

Everything is out of time and uses the base model's walk-forward machinery read-only (../best/validate_best.py: the
year-Y mean model fitted on earlier years, that year's residual distribution, the 5-line grid per innings). Nothing in
../ or ../best/ is changed.

1. Toss (results/improve_data_toss.csv)
   a. the toss winner's decision: log loss of the lagged tendency model against the competition rate and 0.5;
   b. P(named side bats first) pre-toss: log loss of tos_p_bat_first against 0.5 (both sides of every match);
   c. pre-toss contract probabilities (team totals and early overs, both sides of every completed match) mixed with
      q = tos_p_bat_first instead of 0.5: log loss / Brier change with a match-bootstrap 95% interval.
   Test years 2018-2026 (the toss hyper-parameters were chosen on 2012-2017 toss decisions only).
2. Feature groups as a walk-forward correction of the base mean (results/improve_data_groups.csv):
   for target k and year Y a ridge regression of the residual (y - mu) / mean level on a group's columns, fitted on
   innings of 2012..Y-1, gives mu' = mu + fit x level; P(Y > line) from the year's residual distribution at mu'.
   Compared with the base and with an intercept-only correction (so a gain is the group's own), 2018-2026. A group
   is fitted on innings where all its columns are present and used only there (others keep the intercept-only
   correction): weather is missing for most 2026 games (Meteostat/ISD had not published them) and for small grounds.
Writes results/improve_compare.csv (summary), improve_data_toss.csv, improve_data_groups.csv, simulation.json.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
sys.path.insert(0, str(SPORT / "best"))
sys.path.insert(0, str(SPORT))
sys.path.insert(0, str(HERE))
import validate_best as VB  # noqa: E402  (read-only reuse of the best model's walk-forward machinery)
import simulate as S  # noqa: E402
import features as F  # noqa: E402

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
RES = HERE / "results"
SEED = 20261218 + 101
N_BOOT = 2000
CHASE_DRAWS = 2000
TEST = (2018, 2026)
FAM = {"T20_total": "total", "T20_p": "p", "ODI_total": "total", "ODI_o10": "p", "ODI_o5": "p"}


def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def boot(d, groups, rng, n=N_BOOT):
    return VB.boot_diff(np.asarray(d, float), np.zeros(len(d)), groups, rng, n)


def load():
    t, _ = VB.load()
    f = F.load()
    t = t.merge(f.drop(columns=[c for c in f.columns if c in t.columns and c not in ("match_id", "inns")]),
                on=["match_id", "inns"], how="left", validate="one_to_one")
    return t


# ---------------------------------------------------------------------------------------------------------------------
def toss_tables(t, rng):
    rows = []
    t1 = t[t.inns.eq(1)].copy()
    yr = t1.year.to_numpy()
    test = (yr >= TEST[0]) & (yr <= TEST[1])
    # a. decision
    won_a = t1.toss_won_bat.eq(1).to_numpy()
    p_w = np.where(won_a, t1.tos_bat_choose_bat, t1.tos_bowl_choose_bat)
    y = t1.toss_chose_bat.to_numpy(float)
    ctx = t1.tos_ctx_choose_bat.to_numpy(float)
    ok = test & np.isfinite(p_w) & t1.toss_decision.isin(["bat", "field"]).to_numpy()
    mids = t1.match_id.to_numpy()
    for name, p in (("tendency_model", p_w), ("context_only", ctx), ("half", np.full(len(y), 0.5))):
        rows.append(dict(item="toss decision (winner chooses to bat)", candidate=name, n=int(ok.sum()),
                         logloss=round(float(ll(p[ok], y[ok]).mean()), 5),
                         brier=round(float(((p[ok] - y[ok]) ** 2).mean()), 5)))
    m_, lo, hi = boot(ll(p_w[ok], y[ok]) - ll(ctx[ok], y[ok]), mids[ok], rng)
    rows[0].update(d_vs_context=round(m_, 5), d_lo=round(lo, 5), d_hi=round(hi, 5))
    m_, lo, hi = boot(ll(p_w[ok], y[ok]) - np.log(2), mids[ok], rng)
    rows[0].update(d_vs_half=round(m_, 5), d_half_lo=round(lo, 5), d_half_hi=round(hi, 5))
    # b. P(side bats first), both sides of each match (the inns-1 side's q, the other side's 1 - q)
    q = t1.tos_p_bat_first.to_numpy(float)
    okb = test & np.isfinite(q)
    lq = np.concatenate([ll(q[okb], 1.0), ll(1 - q[okb], 0.0)])
    g = np.concatenate([mids[okb], mids[okb]])
    m_, lo, hi = boot(lq - np.log(2), g, rng)
    rows.append(dict(item="P(named side bats first), pre-toss", candidate="tos_p_bat_first", n=int(okb.sum() * 2),
                     logloss=round(float(lq.mean()), 5), brier=round(float(((1 - q[okb]) ** 2).mean()), 5),
                     d_vs_half=round(m_, 5), d_half_lo=round(lo, 5), d_half_hi=round(hi, 5)))
    rows.append(dict(item="P(named side bats first), pre-toss", candidate="half", n=int(okb.sum() * 2),
                     logloss=round(float(np.log(2)), 5), brier=0.25))
    # by format
    for fmt in ("T20", "HUN", "ODI"):
        r = okb & t1.fmt.eq(fmt).to_numpy()
        if r.sum() > 50:
            lq = np.concatenate([ll(q[r], 1.0), ll(1 - q[r], 0.0)])
            g = np.concatenate([mids[r], mids[r]])
            m_, lo, hi = boot(lq - np.log(2), g, rng)
            rows.append(dict(item=f"P(named side bats first), pre-toss, {fmt}", candidate="tos_p_bat_first",
                             n=int(r.sum() * 2), logloss=round(float(lq.mean()), 5), d_vs_half=round(m_, 5),
                             d_half_lo=round(lo, 5), d_half_hi=round(hi, 5)))
    return rows


def toss_lines(t, wf, rng):
    """Pre-toss contracts mixed with q against 0.5 (validate_best.toss machinery, both sides of every match)."""
    probs = np.load(PRIV / "oos_probs.npz")
    year = t.year.to_numpy()
    rows, draws = [], 0
    sim_rng = np.random.default_rng(SEED)
    by = {(m, i): k for k, (m, i) in enumerate(zip(t.match_id, t.inns))}
    pairs = [(by[(m, 1)], by[(m, 2)]) for (m, i) in by if i == 1 and (m, 2) in by]
    a = np.array([p[0] for p in pairs])
    b = np.array([p[1] for p in pairs])
    qa = t.tos_p_bat_first.to_numpy(float)[a]
    for key, fam in FAM.items():
        L = probs[key + "_L"][a]
        is_grp = (t.fmt.ne("ODI") if key.startswith("T20") else t.fmt.eq("ODI")).to_numpy()[a]
        alloc = 50 if key.startswith("ODI") else 20
        base_ok = is_grp & np.isfinite(L).all(1) & (year[a] >= TEST[0]) & np.isfinite(qa)
        if fam == "total":
            y1, v1 = t.y_total.to_numpy(float)[a], t.valid_total.to_numpy(bool)[a]
            y2 = t.total.to_numpy(float)[b]
            v2 = (t.target_overs.to_numpy()[b] == alloc) & (t.sched_overs.to_numpy()[a] >= alloc) & (
                (t.total.to_numpy()[b] >= t.target_runs.to_numpy()[b]) | t.allout.to_numpy()[b] |
                t.full_alloc.to_numpy()[b])
        else:
            col = {"T20_p": "y_pmain", "ODI_o10": "y_o10", "ODI_o5": "y_o5"}[key]
            vcol = {"T20_p": "valid_pmain", "ODI_o10": "valid_o10", "ODI_o5": "valid_o5"}[key]
            y1, v1 = t[col].to_numpy(float)[a], t[vcol].to_numpy(bool)[a]
            y2, v2 = t[col].to_numpy(float)[b], t[vcol].to_numpy(bool)[b]
        ok = base_ok & v1 & v2 & np.isfinite(y1) & np.isfinite(y2)
        A = np.zeros(len(t), bool)
        B_ = np.zeros(len(t), bool)
        A[a[ok]] = True
        B_[b[ok]] = True
        muA_first = wf.mu(t, key, A, inns2=0.0 if fam == "p" else None)[a[ok]]
        muB_first = wf.mu(t, key, B_, inns2=0.0 if fam == "p" else None)[b[ok]]
        Lk = L[ok]
        yrs = year[a[ok]]
        pA1, pB1, pA2, pB2 = (np.full(Lk.shape, np.nan) for _ in range(4))
        if fam == "p":
            muA_ch = wf.mu(t, key, A, inns2=1.0)[a[ok]]
            muB_ch = wf.mu(t, key, B_, inns2=1.0)[b[ok]]
        ch = wf.chase["ODI" if key.startswith("ODI") else "T20"]
        for Y in np.unique(yrs):
            r = yrs == Y
            pA1[r] = wf.p_over(key, Y, muA_first[r], Lk[r])
            pB1[r] = wf.p_over(key, Y, muB_first[r], Lk[r])
            if fam == "p":
                pA2[r] = wf.p_over(key, Y, muA_ch[r], Lk[r])
                pB2[r] = wf.p_over(key, Y, muB_ch[r], Lk[r])
            else:
                d = wf.dists[key][str(Y)]
                idx = np.where(r)[0]
                for s in range(0, len(idx), 500):
                    qq = idx[s:s + 500]
                    simB = S.chase_draws(muA_first[qq], muB_first[qq], d, ch["shift"], ch["rho"],
                                         np.asarray(ch["overshoot"]), CHASE_DRAWS, sim_rng)
                    simA = S.chase_draws(muB_first[qq], muA_first[qq], d, ch["shift"], ch["rho"],
                                         np.asarray(ch["overshoot"]), CHASE_DRAWS, sim_rng)
                    pB2[qq] = (simB[:, :, None] > Lk[qq][:, None, :]).mean(1)
                    pA2[qq] = (simA[:, :, None] > Lk[qq][:, None, :]).mean(1)
                    draws += 2 * len(qq) * CHASE_DRAWS
        hit = np.concatenate([(y1[ok][:, None] > Lk), (y2[ok][:, None] > Lk)]).astype(float)
        q = qa[ok][:, None]
        half = np.concatenate([0.5 * (pA1 + pA2), 0.5 * (pB1 + pB2)])
        mix = np.concatenate([q * pA1 + (1 - q) * pA2, (1 - q) * pB1 + q * pB2])
        known = np.concatenate([pA1, pB2])
        g = np.concatenate([t.match_id.to_numpy()[a[ok]]] * 2)
        row = dict(item=f"pre-toss contracts {key}", matches=int(ok.sum()), contracts=int(2 * ok.sum()),
                   pairs=int(10 * ok.sum()))
        for name, pp in (("pre_toss_half", half), ("pre_toss_q", mix), ("known_order", known)):
            row[f"logloss_{name}"] = round(float(ll(pp, hit).mean()), 5)
            row[f"brier_{name}"] = round(float(((pp - hit) ** 2).mean()), 5)
        m_, lo, hi = boot(ll(mix, hit).mean(1) - ll(half, hit).mean(1), g, rng)
        row.update(d_logloss_q_vs_half=round(m_, 6), d_lo=round(lo, 6), d_hi=round(hi, 6))
        m_, lo, hi = boot(((mix - hit) ** 2).mean(1) - ((half - hit) ** 2).mean(1), g, rng)
        row.update(d_brier_q_vs_half=round(m_, 6), d_brier_lo=round(lo, 6), d_brier_hi=round(hi, 6))
        draws += 2 * N_BOOT * int(ok.sum())
        rows.append(row)
        print("toss lines", key, row["d_logloss_q_vs_half"], row["d_lo"], row["d_hi"], flush=True)
    return rows, draws


# ---------------------------------------------------------------------------------------------------------------------
GROUPS = {
    "toss_known": ["toss_won_bat", "toss_chose_bat"],
    "venue": ["vh_tot_rel", "vh_tot_rel_recent", "vh_p_rel", "vh_sd_rel", "vh_wk_rel", "vh_chase_rel",
              "vh_days_since", "vh_n_last10d", "tos_ven_bat1_win", "vh_home_bat", "vh_home_bowl"],
    "xi_roles": F.GROUPS["xi_roles"],
    "xi_roles_last": F.GROUPS["xi_roles_last"],
    "weather": ["wx_temp_aft", "wx_temp_eve", "wx_rh_aft", "wx_rh_eve", "wx_dewspread_eve", "wx_dew_eve",
                "wx_wind", "wx_prcp"],
}


def ridge_fit(X, y, alpha):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    Z1 = np.c_[np.ones(len(Z)), Z]
    A = Z1.T @ Z1 + alpha * np.diag([0.0] + [1.0] * Z.shape[1])
    w = np.linalg.solve(A, Z1.T @ y)
    return mu, sd, w


def ridge_pred(m, X):
    mu, sd, w = m
    return np.c_[np.ones(len(X)), (X - mu) / sd] @ w


def group_tables(t, wf, rng, alpha=200.0):
    probs = np.load(PRIV / "oos_probs.npz")
    year = t.year.to_numpy()
    out = []
    groups = dict(GROUPS)
    groups["all"] = sorted({c for v in GROUPS.values() for c in v})
    first_row = {m: k for k, (m, i) in enumerate(zip(t.match_id, t.inns)) if i == 1}
    idx1 = np.array([first_row.get(m, -1) for m in t.match_id])
    specs = [(k, f, 1) for k, f in FAM.items()] + [("T20_p", "p", 2), ("ODI_o10", "p", 2), ("ODI_o5", "p", 2)]
    for key, fam, inns in specs:
        L_all = probs[key + "_L"]
        if inns == 2:   # the competition's lagged line grid is the same for both innings of a match
            L_all = np.where((idx1 >= 0)[:, None], L_all[np.maximum(idx1, 0)], np.nan)
        i1 = t.inns.eq(inns).to_numpy()
        label = key if inns == 1 else f"{key}_chasing_side"
        if fam == "total":
            y, ok = t.y_total.to_numpy(float), t.valid_total.to_numpy(bool)
        else:
            col = {"T20_p": "y_pmain", "ODI_o10": "y_o10", "ODI_o5": "y_o5"}[key]
            vcol = {"T20_p": "valid_pmain", "ODI_o10": "valid_o10", "ODI_o5": "valid_o5"}[key]
            y, ok = t[col].to_numpy(float), t[vcol].to_numpy(bool)
        grp_ok = (t.fmt.ne("ODI") if key.startswith("T20") else t.fmt.eq("ODI")).to_numpy()
        rows = ok & grp_ok & i1 & np.isfinite(L_all).all(1) & (year >= 2012) & np.isfinite(y)
        mu = wf.mu(t, key, rows, inns2=(0.0 if inns == 1 else 1.0) if fam == "p" else None)
        rows &= np.isfinite(mu) & (mu > 0)
        rel = (y - np.where(rows, mu, 0.0)) / np.nanmean(mu[rows])   # residual in units of the mean level
        hit = (y[:, None] > L_all).astype(float)
        test = rows & (year >= TEST[0]) & (year <= TEST[1])
        P_base = np.full(L_all.shape, np.nan)
        for Y in range(TEST[0], TEST[1] + 1):
            r = test & (year == Y)
            if r.any():
                P_base[r] = wf.p_over(key, Y, mu[r], L_all[r])
        mids = t.match_id.to_numpy()
        lb = ll(P_base[test], hit[test]).mean(1)
        bb = ((P_base[test] - hit[test]) ** 2).mean(1)
        res = {"intercept_only": None}
        res.update({g: c for g, c in groups.items()})
        P_int = None
        for gname, cols in res.items():
            P = np.full(L_all.shape, np.nan)
            mu2 = np.full(len(t), np.nan)
            cov = []
            for Y in range(TEST[0], TEST[1] + 1):
                tr = rows & (year < Y)
                te = test & (year == Y)
                if not te.any():
                    continue
                if cols is None:
                    adj = np.full(te.sum(), np.clip(np.mean(rel[tr]), -0.2, 0.2))
                    scale = np.nanmean(mu[rows])
                else:
                    # fit on innings where every column of the group is present; innings without them get the
                    # intercept-only correction (what a model does when the information is not given)
                    Xtr = t.loc[tr, cols].to_numpy(float)
                    Xte = t.loc[te, cols].to_numpy(float)
                    ctr, cte = np.isfinite(Xtr).all(1), np.isfinite(Xte).all(1)
                    cov.append(float(cte.mean()))
                    adj = np.full(te.sum(), np.clip(np.mean(rel[tr]), -0.2, 0.2))
                    if ctr.sum() > 200 and cte.any():
                        keep = Xtr[ctr].std(0) > 1e-9
                        m = ridge_fit(Xtr[ctr][:, keep], np.clip(rel[tr][ctr], -0.8, 0.8), alpha)
                        adj[cte] = np.clip(ridge_pred(m, Xte[cte][:, keep]), -0.3, 0.3)
                    scale = np.nanmean(mu[rows])
                mu2[te] = np.maximum(mu[te] + adj * scale, 1.0)
                P[te] = wf.p_over(key, Y, mu2[te], L_all[te])
            lg = ll(P[test], hit[test]).mean(1)
            bg = ((P[test] - hit[test]) ** 2).mean(1)
            row = dict(target=label, group=gname, innings=int(test.sum()), pairs=int(5 * test.sum()),
                       coverage=round(float(np.mean(cov)), 3) if cov else 1.0,
                       logloss_base=round(float(lb.mean()), 5), logloss=round(float(lg.mean()), 5),
                       brier_base=round(float(bb.mean()), 5), brier=round(float(bg.mean()), 5),
                       mae_base=round(float(np.abs(mu[test] - y[test]).mean()), 3),
                       mae=round(float(np.abs(mu2[test] - y[test]).mean()), 3))
            m_, lo, hi = boot(lg - lb, mids[test], rng)
            row.update(d_logloss_vs_base=round(m_, 5), d_lo=round(lo, 5), d_hi=round(hi, 5))
            m_, lo, hi = boot(bg - bb, mids[test], rng)
            row.update(d_brier_vs_base=round(m_, 5), d_brier_lo=round(lo, 5), d_brier_hi=round(hi, 5))
            if cols is None:
                P_int = P
            else:
                li = ll(P_int[test], hit[test]).mean(1)
                m_, lo, hi = boot(lg - li, mids[test], rng)
                row.update(d_logloss_vs_intercept=round(m_, 5), d_int_lo=round(lo, 5), d_int_hi=round(hi, 5))
            out.append(row)
            print("group", label, gname, row["d_logloss_vs_base"], row["d_lo"], row["d_hi"],
                  row.get("d_logloss_vs_intercept"), flush=True)
    return out


def main(argv=None):
    argv = argv or sys.argv[1:]
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    RES.mkdir(exist_ok=True)
    t = load()
    wf = VB.WF()
    draws = 0
    tt = toss_tables(t, rng)
    pd.DataFrame(tt).to_csv(RES / "improve_data_toss.csv", index=False)
    draws += 4 * N_BOOT * 10000
    if "--skip-toss-lines" not in argv:
        tl, d = toss_lines(t, wf, rng)
        draws += d
        pd.DataFrame(tt + tl).to_csv(RES / "improve_data_toss.csv", index=False)
    gt = group_tables(t, wf, rng)
    pd.DataFrame(gt).to_csv(RES / "improve_data_groups.csv", index=False)
    draws += len(gt) * 2 * N_BOOT * 5000
    (RES / "simulation.json").write_text(json.dumps({"draws": int(draws), "seed": SEED,
                                                     "note": "chase draws + match-bootstrap resamples x matches"}))
    print("done", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
