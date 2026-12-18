"""Out-of-time comparison of predict_improved against predict_best (cricket, research only, 18 December 2026).

    OMP_NUM_THREADS=1 python research/model_boost_2026_12_17/cricket/improve_model/experiments.py     # selection
    OMP_NUM_THREADS=1 python research/model_boost_2026_12_17/cricket/improve_model/validate_improved.py

1. Fits the chosen stage-2 correction (params/choice.json, chosen on 2014-2017 by experiments.py) for every year
   2014-2027 from earlier years only, and writes the committed parameters:
     params/stage2_params.json   per target: the per-year models (year Y fitted on 2012..Y-1) and the final model
     params/resid_state.json     residual states (competition, family, venue, teams, season clock) after 16 Dec 2026
2. Scores both models on the same innings and lines, in every situation predict_best serves:
     first_innings   named side bats first, venue known, last team sheet        (best_ablation.csv "base")
     no_venue        no "Venue:" line                                             (best_ablation.csv "no_venue")
     lineups         "Lineups:" given: announced XI (predict_best uses it where validated, else the last sheet)
     known_order     both sides of every completed match, the actual batting order (best_toss.csv "known_order")
     pre_toss        both sides, batting order unknown: average of batting first and chasing (best_toss.csv)
   Lines: the base model's grid (5 per innings). Match-bootstrap 95% intervals of the paired difference.
   Team totals: the batting-first side is unchanged (base kept, zero difference); the chasing side uses the chase
   simulation with yearly re-estimated settings (chase_experiments.py), scored in known_order, chasing_side_only
   and pre_toss with common random numbers (4,000 draws per side per match).
3. The owner's logged lines (../results/book_lines_cricket.csv): log loss of both models' pre-toss and actual-order
   probabilities on the contracts the correction touches (for reference; not used for any choice).
Writes results/improve_compare.csv, results/improve_logged_lines.csv, results/simulation.json.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
sys.path.insert(0, str(SPORT))
sys.path.insert(0, str(SPORT / "best"))
sys.path.insert(0, str(HERE))
import experiments as E  # noqa: E402
import stage2 as S2  # noqa: E402
import validate_best as VB  # noqa: E402

RES = HERE / "results"
PAR = HERE / "params"
ALPHA = {"mean_resid_a30": 30.0, "mean_resid_a300": 300.0}
PERIODS = (("dev 2016-2017", 2016, 2017), ("test 2018-2026", 2018, 2026), ("2016-2026", 2016, 2026))
SEED = 20261218 + 47


def fit_models(t, key, cand, y, mu, have, Zr):
    """{year: stage-2 model} for 2014..2027 (year Y fitted on 2012..Y-1), as experiments.fit_year."""
    year = t.year.to_numpy()
    fam = "total" if key.endswith("total") else "p"
    fit_mask = have & (True if fam == "p" else t.inns.eq(1).to_numpy())
    Zm = np.column_stack([Zr] + ([t.inns2.to_numpy(float)[:, None]] if fam == "p" else []))
    out = {}
    for Y in range(2014, 2028):
        tr = fit_mask & (year >= 2012) & (year < Y)
        pool = fit_mask & (year >= max(2012, Y - 6)) & (year < Y)
        m = E.fit_year(y, mu, Zm, None, tr, pool, ALPHA[cand], False)
        m["dist"]["zq"] = [round(v, 5) for v in m["dist"]["zq"]]
        m["mean"] = {k: (np.round(v, 7).tolist() if isinstance(v, list) else v) for k, v in m["mean"].items()}
        m["fitted_on"] = f"2012-{Y - 1} out-of-time rows ({int(tr.sum())}); distribution {max(2012, Y - 6)}-{Y - 1}"
        out[Y] = m
    return out, Zm


def stage2_p(models, mu, Z, L, year):
    """Stage-2 P on line matrix L for rows with base mean mu (any NaN mu -> NaN)."""
    P = np.full(L.shape, np.nan)
    M2 = np.full(len(mu), np.nan)
    for Y in np.unique(year):
        r = (year == Y) & np.isfinite(mu) & np.isfinite(L).all(1)
        if not r.any() or int(Y) not in models:
            continue
        m = models[int(Y)]
        mu2, sd2 = S2.apply(m, mu[r], Z[r], None)
        P[r] = S2.p_over(m, mu2, sd2, L[r])
        M2[r] = mu2
    return P, M2


def base_p(wf, key, mu, L, year):
    P = np.full(L.shape, np.nan)
    for Y in np.unique(year):
        r = (year == Y) & np.isfinite(mu) & np.isfinite(L).all(1)
        if r.any() and str(int(Y)) in wf.dists[key]:
            P[r] = wf.p_over(key, int(Y), mu[r], L[r])
    return P


def compare(rows_out, rng, scenario, key, pb, pi, hit, year, groups, mu_b=None, mu_i=None, y=None, note=""):
    ok = np.isfinite(pb).all(1) & np.isfinite(pi).all(1)
    for per, a, b in PERIODS:
        r = ok & (year >= a) & (year <= b)
        if r.sum() < 30:
            continue
        lb, bb = E.ll_br(pb[r], hit[r])
        li, bi = E.ll_br(pi[r], hit[r])
        row = dict(scenario=scenario, target=key, family="TEAM_TOTAL" if key.endswith("total") else "PERIOD",
                   period=per, contracts=int(r.sum()), lines=int(r.sum() * pb.shape[1]),
                   logloss_best=round(float(lb.mean()), 5), logloss_improved=round(float(li.mean()), 5),
                   brier_best=round(float(bb.mean()), 5), brier_improved=round(float(bi.mean()), 5))
        m_, lo, hi = E.boot_diff(li, lb, groups[r], rng)
        row.update(d_logloss=round(m_, 5), d_logloss_lo=round(lo, 5), d_logloss_hi=round(hi, 5))
        m_, lo, hi = E.boot_diff(bi, bb, groups[r], rng)
        row.update(d_brier=round(m_, 5), d_brier_lo=round(lo, 5), d_brier_hi=round(hi, 5))
        if mu_b is not None:
            row.update(mae_best=round(float(np.abs(mu_b[r] - y[r]).mean()), 3),
                       mae_improved=round(float(np.abs(mu_i[r] - y[r]).mean()), 3))
        row["note"] = note
        rows_out.append(row)
    return int(len(np.unique(groups[ok])) * E.N_BOOT * 2 * len(PERIODS))


def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    RES.mkdir(exist_ok=True)
    PAR.mkdir(exist_ok=True)
    choice = json.loads((PAR / "choice.json").read_text())["chosen"]
    chase_choice = json.loads((PAR / "chase_choice.json").read_text())["targets"]
    t, oos, chosen, probs, _ = E.load()
    tb, v = VB.load()
    assert (tb.match_id.to_numpy() == t.match_id.to_numpy()).all()
    wf = VB.WF()
    best = json.loads((SPORT / "best" / "params" / "best_params.json").read_text())
    year = t.year.to_numpy()
    i1 = t.inns.eq(1).to_numpy()
    mids = t.match_id.to_numpy()
    rows_out, calib, draws = [], [], 0
    zr_by_key = {}
    params, states = {"choice": choice, "targets": {}}, {}
    X = {n: VB.variant(tb, v, n) for n in ("base", "no_venue", "xi")}
    # pairs of innings of completed matches (for the batting-order scenarios)
    by = {(m, i): k for k, (m, i) in enumerate(zip(t.match_id, t.inns))}
    pairs = np.array([(by[(m, 1)], by[(m, 2)]) for (m, i) in by if i == 1 and (m, 2) in by])
    for key in E.MAIN:
        cand = choice[key]
        y, ok, *_ = E.V.target_arrays(t, key)
        fam = "total" if key.endswith("total") else "p"
        mu_oos = oos[key][chosen[key]]
        have = ok & np.isfinite(mu_oos)
        Zr, state = E.resid_features(t, key, y, mu_oos, have)
        zr_by_key[key] = Zr
        L = probs[key + "_L"]
        hit = (y[:, None] > L).astype(float)
        if cand == "base":
            params["targets"][key] = {"candidate": "base", "note": "no stage-2 correction beat the base on 2014-2017"}
            # identity: report the zero difference on the first-innings rows for completeness
            P = probs[key + "_P"]
            draws += compare(rows_out, rng, "first_innings", key, P, P, hit, year, mids,
                             note="batting-first team total: base kept (identical to predict_best)" if fam == "total"
                             else "base kept (identical to predict_best)")
            if fam == "total" and chase_choice.get(key, {}).get("candidate", "base") != "base":
                draws += totals_order(t, wf, key, chase_choice[key], rows_out, rng)
            print(key, "base kept", round(time.time() - t0), flush=True)
            continue
        assert fam == "p", "a team-total correction would need the chase simulation re-run here"
        models, Zm = fit_models(t, key, cand, y, mu_oos, have, Zr)
        params["targets"][key] = {"candidate": cand, "inputs": S2.RESID_COLS + (["inns2"] if fam == "p" else []),
                                  "years": {str(Y): m for Y, m in models.items()}}
        states[key] = state
        grp = (t.fmt.ne("ODI") if key.startswith("T20") else t.fmt.eq("ODI")).to_numpy()
        test = ok & grp & i1 & np.isfinite(L).all(1) & (year >= 2014)
        # ---- first innings / no venue / lineups (named side bats first: inns2 = 0)
        Lr = np.where(test[:, None], L, np.nan)
        for scen, var in (("first_innings", "base"), ("no_venue", "no_venue"), ("lineups", "xi")):
            x = X[var]
            if scen == "lineups" and not best["lineups"].get(key):
                x = X["base"]
            mu_b = wf.mu(x, key, test, inns2=0.0 if fam == "p" else None)
            Z = Zm.copy()
            if fam == "p":
                Z[:, -1] = 0.0
            if scen == "no_venue":
                Z[:, S2.RESID_COLS.index("r_venue")] = 0.0
            pb = base_p(wf, key, mu_b, Lr, year)
            pi, mu_i = stage2_p(models, mu_b, Z, Lr, year)
            if scen == "first_innings":
                st = probs[key + "_P"]
                chk = np.isfinite(st).all(1) & np.isfinite(pb).all(1)
                assert np.nanmax(np.abs(pb[chk] - st[chk])) < 1e-6
            draws += compare(rows_out, rng, scen, key, pb, pi, hit, year, mids, mu_b, mu_i, y,
                             note="predict_best uses the announced XI here" if scen == "lineups" and
                             best["lineups"].get(key) else "")
        # ---- batting order: both sides of every completed match (early overs; chaser = inns2 1)
        a, b = pairs[:, 0], pairs[:, 1]
        okp = ok[a] & ok[b] & grp[a] & np.isfinite(L[a]).all(1) & (year[a] >= 2014) & np.isfinite(y[a]) & \
            np.isfinite(y[b])
        a, b = a[okp], b[okp]
        A = np.zeros(len(t), bool)
        B = np.zeros(len(t), bool)
        A[a] = True
        B[b] = True
        Lp = np.full(L.shape, np.nan)
        Lp[a] = L[a]
        Lp[b] = L[a]          # both sides of a match are priced on the same lines (as best_toss.csv)
        res = {}
        for side, rowsmask in (("A", A), ("B", B)):
            for inn2 in (0.0, 1.0):
                mu_b = wf.mu(tb, key, rowsmask, inns2=inn2)
                Z = Zm.copy()
                Z[:, -1] = inn2
                Lq = np.where(rowsmask[:, None], Lp, np.nan)
                res[(side, inn2)] = (base_p(wf, key, mu_b, Lq, year), stage2_p(models, mu_b, Z, Lq, year)[0])
        yr = np.concatenate([year[a], year[a]])
        g2 = np.concatenate([mids[a], mids[a]])
        hit2 = np.concatenate([(y[a][:, None] > L[a]), (y[b][:, None] > L[a])]).astype(float)
        for scen, fA, fB in (("known_order", 0.0, 1.0),):
            pb = np.concatenate([res[("A", fA)][0][a], res[("B", fB)][0][b]])
            pi = np.concatenate([res[("A", fA)][1][a], res[("B", fB)][1][b]])
            draws += compare(rows_out, rng, scen, key, pb, pi, hit2, yr, g2)
        pb = np.concatenate([0.5 * (res[("A", 0.0)][0][a] + res[("A", 1.0)][0][a]),
                             0.5 * (res[("B", 0.0)][0][b] + res[("B", 1.0)][0][b])])
        pi = np.concatenate([0.5 * (res[("A", 0.0)][1][a] + res[("A", 1.0)][1][a]),
                             0.5 * (res[("B", 0.0)][1][b] + res[("B", 1.0)][1][b])])
        draws += compare(rows_out, rng, "pre_toss", key, pb, pi, hit2, yr, g2)
        # calibration near the line: deciles of the middle line (the competition's typical score) on test years
        r = test & (year >= 2018)
        mu_b = wf.mu(X["base"], key, test, inns2=0.0)
        Z0 = Zm.copy()
        Z0[:, -1] = 0.0
        for name, PP in (("best", base_p(wf, key, mu_b, Lr, year)), ("improved", stage2_p(models, mu_b, Z0, Lr, year)[0])):
            for j, lab in ((1, "typical - 0.5 sd"), (2, "typical score"), (3, "typical + 0.5 sd")):
                pm, hm = PP[r][:, j], hit[r][:, j]
                dec = np.clip((pm * 10).astype(int), 0, 9)
                for k in range(10):
                    s = dec == k
                    if s.sum():
                        calib.append(dict(target=key, model=name, line=lab, decile=k, n=int(s.sum()),
                                          mean_p=round(float(pm[s].mean()), 4), observed=round(float(hm[s].mean()), 4)))
        print(key, cand, round(time.time() - t0), flush=True)
    params["note"] = ("mu2 = mu * (1 + clip(ridge(Z), +-0.25)); Z = residual states (stage2.RESID_COLS) and, for early "
                      "overs, inns2 (1 = chasing side); P from the year's re-estimated residual shape; see stage2.py")
    (PAR / "stage2_params.json").write_text(json.dumps(params, separators=(",", ":")))
    (PAR / "resid_state.json").write_text(json.dumps(
        {"through": str(t.date.max().date()), "spec": S2.STATE_SPEC, "states": {
            k: {n: {kk: [round(float(x), 6) for x in vv] for kk, vv in d.items()} for n, d in s.items()}
            for k, s in states.items()}}, separators=(",", ":")))
    df = pd.DataFrame(rows_out)
    pd.DataFrame(calib).to_csv(RES / "improve_calibration.csv", index=False)
    df.to_csv(RES / "improve_compare.csv", index=False)
    lg, d3 = logged_lines(t, wf, params, choice, chase_choice, zr_by_key)
    draws += d3
    lg.to_csv(RES / "improve_logged_lines.csv", index=False)
    df.to_csv(RES / "improve_compare.csv", index=False)
    (RES / "simulation.json").write_text(json.dumps({"draws": int(draws), "draws_bootstrap": int(draws),
                                                     "seed": SEED}, indent=1))
    pd.set_option("display.width", 250)
    print(df.drop(columns=["note"]).to_string())
    print(lg.to_string())
    print("draws", draws, "seconds", round(time.time() - t0))


def totals_order(t, wf, key, cp, rows_out, rng, n=4000):
    """Team totals with the batting order: both sides of every settled match (known order: first-innings side
    unchanged, chaser by the chase simulation) and pre-toss (average of batting first and chasing for each side);
    predict_best's chase settings against the re-estimated ones, common random numbers."""
    import chase_experiments as CE
    grp = "ODI" if key.startswith("ODI") else "T20"
    base_par = wf.chase[grp]
    ov = np.asarray(base_par["overshoot"])
    c = CE.chase_rows(t, wf, key)
    m = c["year"] >= 2016
    a, b = c["a"][m], c["b"][m]
    muA, muB, L, yr = c["muA"][m], c["muB"][m], c["L"][m], c["year"][m]
    yA = t.y_total.to_numpy(float)[a]
    yB = c["y"][m]
    P = {k: np.full(L.shape, np.nan) for k in ("A_first", "B_first", "A_chase_b", "B_chase_b", "A_chase_i",
                                               "B_chase_i")}
    draws = 0
    for Y in np.unique(yr):
        r = yr == Y
        d = wf.dists[key][str(int(Y))]
        P["A_first"][r] = wf.p_over(key, int(Y), muA[r], L[r])
        P["B_first"][r] = wf.p_over(key, int(Y), muB[r], L[r])
        imp = cp["years"][str(int(Y))]
        for tag, par in (("b", base_par), ("i", imp)):
            rel = bool(par.get("rel"))
            P[f"B_chase_{tag}"][r] = CE.p_chase(muA[r], muB[r], L[r], d, par["shift"], par["rho"], ov, n,
                                                SEED + 7 * int(Y), rel)
            P[f"A_chase_{tag}"][r] = CE.p_chase(muB[r], muA[r], L[r], d, par["shift"], par["rho"], ov, n,
                                                SEED + 11 * int(Y), rel)
            draws += 2 * int(r.sum()) * n
    hit = np.concatenate([(yA[:, None] > L), (yB[:, None] > L)]).astype(float)
    g2 = np.concatenate([t.match_id.to_numpy()[a]] * 2)
    y2 = np.concatenate([yr, yr])
    known_b = np.concatenate([P["A_first"], P["B_chase_b"]])
    known_i = np.concatenate([P["A_first"], P["B_chase_i"]])
    pre_b = np.concatenate([0.5 * (P["A_first"] + P["A_chase_b"]), 0.5 * (P["B_first"] + P["B_chase_b"])])
    pre_i = np.concatenate([0.5 * (P["A_first"] + P["A_chase_i"]), 0.5 * (P["B_first"] + P["B_chase_i"])])
    draws += compare(rows_out, rng, "known_order", key, known_b, known_i, hit, y2, g2,
                     note=f"chase re-estimated yearly ({cp['candidate']}); first-innings side unchanged")
    draws += compare(rows_out, rng, "chasing_side_only", key, P["B_chase_b"], P["B_chase_i"],
                     (yB[:, None] > L).astype(float), yr, t.match_id.to_numpy()[a],
                     note="named side bats second (the contracts the chase change touches)")
    draws += compare(rows_out, rng, "pre_toss", key, pre_b, pre_i, hit, y2, g2,
                     note=f"chase re-estimated yearly ({cp['candidate']})")
    return draws


def logged_lines(t, wf, params, choice, chase_choice, zr_by_key):
    """Owner's logged lines (../results/book_lines_cricket.csv) on the targets either correction touches: both models'
    batting-first, chasing, pre-toss and actual-order probabilities. Reference only (never used for a choice)."""
    import chase_experiments as CE
    b = pd.read_csv(SPORT / "results" / "book_lines_cricket.csv")
    c = b[b.status.eq("covered") & b.result_check.ne("DISAGREE") & b.win.notna()].copy()
    c = c.drop_duplicates(["game_key", "subject", "family", "period", "line", "side"])
    keys = [k for k, v in choice.items() if v != "base"] + \
        [k for k, v in chase_choice.items() if v.get("candidate", "base") != "base"]
    c = c[c.side.eq("OVER") & c.key.isin(keys)].copy()
    rows, draws = [], 0
    if c.empty:
        return pd.DataFrame(rows), 0
    year = t.year.to_numpy()
    out = {n: [] for n in ("first_b", "chase_b", "first_i", "chase_i")}
    keep = []
    for _, r in c.iterrows():
        key = r.key
        if pd.isna(r.match_id) or pd.isna(r.named_bats):
            continue
        sub = t[(t.match_id.astype(str) == str(int(r.match_id)))]
        named = sub[sub.inns.eq(1 if r.named_bats == 1 else 2)]
        other = sub[sub.inns.eq(2 if r.named_bats == 1 else 1)]
        if named.empty:
            continue
        q = int(named.index[0])
        Y = int(year[q])
        L = np.array([[float(r.line)]])
        mask = np.zeros(len(t), bool)
        mask[q] = True
        res = {}
        if key.endswith("total"):
            if other.empty:
                continue
            q2 = int(other.index[0])
            mask2 = np.zeros(len(t), bool)
            mask2[q2] = True
            mu_n = wf.mu(t, key, mask)[q:q + 1]
            mu_o = wf.mu(t, key, mask2)[q2:q2 + 1]
            pf = float(wf.p_over(key, Y, mu_n, L)[0, 0])
            d = wf.dists[key][str(Y)]
            grp = "ODI" if key.startswith("ODI") else "T20"
            ov = np.asarray(wf.chase[grp]["overshoot"])
            pc = {}
            for tag, par in (("b", wf.chase[grp]), ("i", chase_choice[key]["years"][str(Y)])):
                pc[tag] = float(CE.p_chase(mu_o, mu_n, L, d, par["shift"], par["rho"], ov, 20000, SEED + q,
                                           bool(par.get("rel")))[0, 0])
                draws += 20000
            res = {0.0: (pf, pf), 1.0: (pc["b"], pc["i"])}
        else:
            st_models = {int(k): vv for k, vv in params["targets"][key]["years"].items()}
            Zr = zr_by_key[key]
            for inn2 in (0.0, 1.0):
                mu_b = wf.mu(t, key, mask, inns2=inn2)[q:q + 1]
                pb = base_p(wf, key, mu_b, L, year[q:q + 1])[0, 0]
                Z = np.column_stack([Zr[q:q + 1], [[inn2]]])
                pi = stage2_p(st_models, mu_b, Z, L, year[q:q + 1])[0][0, 0]
                res[inn2] = (pb, pi)
        keep.append(r)
        out["first_b"].append(res[0.0][0])
        out["chase_b"].append(res[1.0][0])
        out["first_i"].append(res[0.0][1])
        out["chase_i"].append(res[1.0][1])
    c = pd.DataFrame(keep)
    for k in out:
        c[k] = out[k]
    c["fam"] = np.where(c.key.str.endswith("total"), "TEAM_TOTAL", "PERIOD")
    for fam, cc in [("all", c)] + list(c.groupby("fam")):
        win = cc.win.to_numpy(float)
        nb = cc.named_bats.to_numpy() == 1
        chk = np.abs(np.where(nb, cc.first_b, cc.chase_b) - cc.p_actual_order.to_numpy(float))
        for name, p in (("best_pre_toss", 0.5 * (cc.first_b + cc.chase_b)),
                        ("improved_pre_toss", 0.5 * (cc.first_i + cc.chase_i)),
                        ("best_actual_order", np.where(nb, cc.first_b, cc.chase_b)),
                        ("improved_actual_order", np.where(nb, cc.first_i, cc.chase_i))):
            p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
            ll = -(win * np.log(p) + (1 - win) * np.log(1 - p))
            rows.append(dict(family=fam, candidate=name, contracts=len(cc), games=cc.game_key.nunique(),
                             named_side_chased=int((~nb).sum()), logloss=round(float(ll.mean()), 5),
                             brier=round(float(((p - win) ** 2).mean()), 5),
                             hit=round(float(((p > 0.5) == (win == 1)).mean()), 4),
                             note=f"recomputed best vs bookline.py p_actual_order: max |dp| {chk.max():.4f} "
                                  f"(chase draws differ)"))
    return pd.DataFrame(rows), draws


if __name__ == "__main__":
    main()
