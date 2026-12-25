"""Out-of-time check of the best cricket model and an ablation of every information key (research only, 18 Dec 2026).

    python research/model_boost_2026_12_17/cricket/best/info_features.py   # private team-sheet variants (~30 s)
    python research/model_boost_2026_12_17/cricket/best/validate_best.py   # this file (~5 CPU minutes)

Everything uses the base model's walk-forward machinery (../validate.py): for a game in year Y, the mean model fitted on
years before Y (private wf_models/<target>_<Y>.json, the kind chosen on 2012-2017), that year's residual distribution
(wf_dists.json, built from earlier years' out-of-time residuals) and features from innings dated before the game day.
Nothing here refits or re-selects anything, so no information key can be tuned on the test years.

1. Information-key ablation per innings (test years 2016-2026; 2018-2026 never touched by any choice):
     base      the base model as validated (venue known, last team sheet)
     no_venue  "Venue:" missing: venue and city-familiarity inputs unknown (what predict does without a venue)
     xi        "Lineups:" given: the game's announced XI replaces the last team sheet (plug-in, same coefficients)
     out       "Out:" given: absent players removed from the last team sheet, no replacements
   On the base model's own line grid (5 lines per innings at the competition's lagged typical score, +-0.5 and +-1 sd):
   MAE, Brier and log loss, and the paired change against base with a match-bootstrap 95% interval.
2. Batting order ("Batting first:" / "Toss:"): for every completed match both sides' contracts (team total at
   20/50 overs, early overs) priced pre-toss (average of batting first and chasing) against priced with the actual
   order (chasing side: chase simulation, ../simulate.py). Same line grid, match bootstrap.
3. Market blend on the owner's logged lines (../results/book_lines_cricket.csv, 112 contracts / 48 games; the set the
   market weight was chosen on, so in-sample): line only, base, best (clip), best with the toss; and the WATCH rule's
   flat-stake return at 1.91 with a game bootstrap.
Writes results/best_ablation.csv, best_toss.csv, best_logged_lines.csv, best_summary.json, simulation.json.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
sys.path.insert(0, str(SPORT))
import model as M  # noqa: E402
import simulate as S  # noqa: E402

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
RES = HERE / "results"
SEED = 20261218 + 7
MAIN = {"T20_total": "total", "T20_p": "p", "ODI_total": "total", "ODI_o10": "p", "ODI_o5": "p"}
XI_COLS = ["xi_bat_r", "xi_bat_o", "xi_bat_known", "xi_bowl_r", "xi_bowl_w", "xi_bowl_known", "xi_pp_bat", "xi_pp_bowl"]
N_BOOT = 2000
CHASE_DRAWS = 4000


def load():
    t = pd.read_parquet(PRIV / "features.parquet")
    t = t[t.date <= pd.Timestamp("2026-12-16")].reset_index(drop=True)
    t["year"] = t.date.dt.year
    t["inns2"] = (t.inns == 2).astype(float)
    t["y_pmain"] = np.select([t.fmt.eq("ODI"), t.fmt.eq("HUN")], [t.y_o10, t.y_o5], t.y_o6)
    t["valid_pmain"] = np.select([t.fmt.eq("ODI"), t.fmt.eq("HUN")], [t.valid_o10, t.valid_o5], t.valid_o6).astype(bool)
    v = pd.read_parquet(PRIV / "best" / "xi_variants.parquet")
    assert (v.match_id.to_numpy() == t.match_id.to_numpy()).all() and (v.inns.to_numpy() == t.inns.to_numpy()).all()
    return t, v


def variant(t, v, name):
    x = t.copy()
    if name == "no_venue":
        f_t = (1 + x.ven_tot.fillna(0.0))
        f_p = (1 + x.ven_p.fillna(0.0))
        x["naive_tot"] = x.naive_tot / f_t
        x["naive_p"] = x.naive_p / f_p
        x[["ven_tot", "ven_p", "ven_n", "city_bat", "city_bowl"]] = 0.0
    elif name in ("xi", "out"):
        for c in XI_COLS:
            x[c] = v[f"{name}__{c}"].to_numpy()
    return x


class WF:
    def __init__(self):
        self.chosen = json.loads((SPORT / "params" / "model_params.json").read_text())["chosen"]
        self.chase = json.loads((SPORT / "params" / "model_params.json").read_text())["chase"]
        self.dists = json.loads((PRIV / "wf_dists.json").read_text())
        self._m = {}

    def model(self, key, year):
        k = (key, year)
        if k not in self._m:
            f = PRIV / "wf_models" / f"{key}_{year}.json"
            self._m[k] = json.loads(f.read_text())[self.chosen[key]] if f.exists() else None
        return self._m[k]

    def mu(self, x, key, rows, inns2=None):
        out = np.full(len(x), np.nan)
        year = x.year.to_numpy()
        for Y in np.unique(year[rows]):
            m = self.model(key, int(Y))
            r = rows & (year == Y)
            if m is None:
                continue
            X = np.array(x.loc[r, m["cols"]].to_numpy(float), copy=True)
            if inns2 is not None and "inns2" in m["cols"]:
                X[:, m["cols"].index("inns2")] = inns2
            out[r] = M.predict_mean(m, X)
        return out

    def p_over(self, key, year, mu, L):
        """P(Y > line) for half-point lines, rows of L."""
        d = self.dists[key][str(year)]
        sd = M.sd_of(d, mu)
        return (1 - M.cdf(d, ((L - mu[:, None]) / sd[:, None]).ravel())).reshape(L.shape)


def metrics(p, hit):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return (p - hit) ** 2, -(hit * np.log(p) + (1 - hit) * np.log(1 - p))


def boot_diff(a, b, groups, rng, n=N_BOOT):
    """Mean(a - b) per row-pair with a cluster (match) bootstrap interval."""
    d = np.asarray(a - b, float)
    g, inv = np.unique(groups, return_inverse=True)
    s = np.bincount(inv, d)
    c = np.bincount(inv)
    k = len(g)
    idx = rng.integers(0, k, size=(n, k))
    est = s[idx].sum(1) / c[idx].sum(1)
    return float(d.mean()), float(np.quantile(est, 0.025)), float(np.quantile(est, 0.975))


def ablation(t, v, wf, rng):
    probs = np.load(PRIV / "oos_probs.npz")
    year = t.year.to_numpy()
    i1 = t.inns.eq(1).to_numpy()
    rows_out, draws = [], 0
    X = {n: variant(t, v, n) for n in ("base", "no_venue", "xi", "out")}
    for key, fam in MAIN.items():
        L_all = probs[key + "_L"]
        if fam == "total":
            y, ok = t.y_total.to_numpy(float), t.valid_total.to_numpy(bool)
        else:
            col = {"T20_p": "y_pmain", "ODI_o10": "y_o10", "ODI_o5": "y_o5"}[key]
            vcol = {"T20_p": "valid_pmain", "ODI_o10": "valid_o10", "ODI_o5": "valid_o5"}[key]
            y, ok = t[col].to_numpy(float), t[vcol].to_numpy(bool)
        grp_ok = (t.fmt.ne("ODI") if key.startswith("T20") else t.fmt.eq("ODI")).to_numpy()
        test = ok & grp_ok & i1 & np.isfinite(L_all).all(1) & (year >= 2016)
        res = {}
        for name, x in X.items():
            mu = wf.mu(x, key, test, inns2=0.0 if fam == "p" else None)
            P = np.full(L_all.shape, np.nan)
            for Y in range(2016, 2027):
                r = test & (year == Y) & np.isfinite(mu)
                if r.any():
                    P[r] = wf.p_over(key, Y, mu[r], L_all[r])
            res[name] = (mu, P)
        if key in MAIN:   # the base model's stored walk-forward P must be reproduced exactly
            stored = probs[key + "_P"]
            chk = test & np.isfinite(res["base"][1]).all(1)
            assert np.nanmax(np.abs(res["base"][1][chk] - stored[chk])) < 1e-6, key
        hit = (y[:, None] > L_all).astype(float)
        for per, (a, b) in (("2016-2026", (2016, 2026)), ("2018-2026", (2018, 2026))):
            r = test & (year >= a) & (year <= b) & np.all([np.isfinite(res[n][1]).all(1) for n in res], axis=0)
            mids = t.match_id.to_numpy()[r]
            bb, lb = metrics(res["base"][1][r], hit[r])
            ae_b = np.abs(res["base"][0][r] - y[r])
            for name in res:
                mu, P = res[name]
                br, ll = metrics(P[r], hit[r])
                ae = np.abs(mu[r] - y[r])
                row = dict(target=key, period=per, variant=name, innings=int(r.sum()), pairs=int(r.sum() * 5),
                           mae=round(float(ae.mean()), 3), brier=round(float(br.mean()), 5),
                           logloss=round(float(lb.mean() if name == "base" else ll.mean()), 5))
                if name != "base":
                    for lab, aa, bbv in (("logloss", ll.mean(1), lb.mean(1)), ("brier", br.mean(1), bb.mean(1)),
                                         ("mae", ae, ae_b)):
                        m_, lo, hi = boot_diff(aa, bbv, mids, rng)
                        row[f"d_{lab}"] = round(m_, 5)
                        row[f"d_{lab}_lo"] = round(lo, 5)
                        row[f"d_{lab}_hi"] = round(hi, 5)
                    draws += 3 * N_BOOT * len(np.unique(mids))
                rows_out.append(row)
        print("ablation", key, flush=True)
    return pd.DataFrame(rows_out), draws


def toss(t, wf, rng):
    """Pre-toss against known batting order, both sides of every completed match."""
    probs = np.load(PRIV / "oos_probs.npz")
    year = t.year.to_numpy()
    rows_out, draws = [], 0
    sim_rng = np.random.default_rng(SEED)
    by = {}
    for (mid, inns), idx in t.groupby(["match_id", "inns"]).groups.items():
        by[(mid, inns)] = idx[0]
    pairs = [(by[(m, 1)], by[(m, 2)]) for (m, i) in by if i == 1 and (m, 2) in by]
    a = np.array([p[0] for p in pairs])
    b = np.array([p[1] for p in pairs])
    for key, fam in MAIN.items():
        L = probs[key + "_L"][a]
        is_grp = (t.fmt.ne("ODI") if key.startswith("T20") else t.fmt.eq("ODI")).to_numpy()[a]
        alloc = 50 if key.startswith("ODI") else 20
        base_ok = is_grp & np.isfinite(L).all(1) & (year[a] >= 2016)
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
        # first-innings-style mean for each side (inns2 = 0) and the chasing mean for early overs (inns2 = 1)
        muA_first = wf.mu(t, key, A, inns2=0.0 if fam == "p" else None)[a[ok]]
        muB_first = wf.mu(t, key, B_, inns2=0.0 if fam == "p" else None)[b[ok]]
        Lk = L[ok]
        yrs = year[a[ok]]
        pA_first = np.full(Lk.shape, np.nan)
        pB_first = np.full(Lk.shape, np.nan)
        pA_chase = np.full(Lk.shape, np.nan)
        pB_chase = np.full(Lk.shape, np.nan)
        if fam == "p":
            muA_ch = wf.mu(t, key, A, inns2=1.0)[a[ok]]
            muB_ch = wf.mu(t, key, B_, inns2=1.0)[b[ok]]
        ch = wf.chase["ODI" if key.startswith("ODI") else "T20"]
        for Y in np.unique(yrs):
            r = yrs == Y
            pA_first[r] = wf.p_over(key, Y, muA_first[r], Lk[r])
            pB_first[r] = wf.p_over(key, Y, muB_first[r], Lk[r])
            if fam == "p":
                pA_chase[r] = wf.p_over(key, Y, muA_ch[r], Lk[r])
                pB_chase[r] = wf.p_over(key, Y, muB_ch[r], Lk[r])
            else:
                d = wf.dists[key][str(Y)]
                idx = np.where(r)[0]
                for s in range(0, len(idx), 500):
                    q = idx[s:s + 500]
                    # side B chasing A's total (actual order), and side A chasing B's total (counterfactual)
                    simB = S.chase_draws(muA_first[q], muB_first[q], d, ch["shift"], ch["rho"],
                                         np.asarray(ch["overshoot"]), CHASE_DRAWS, sim_rng)
                    simA = S.chase_draws(muB_first[q], muA_first[q], d, ch["shift"], ch["rho"],
                                         np.asarray(ch["overshoot"]), CHASE_DRAWS, sim_rng)
                    pB_chase[q] = (simB[:, :, None] > Lk[q][:, None, :]).mean(1)
                    pA_chase[q] = (simA[:, :, None] > Lk[q][:, None, :]).mean(1)
                    draws += 2 * len(q) * CHASE_DRAWS
        hitA = (y1[ok][:, None] > Lk).astype(float)
        hitB = (y2[ok][:, None] > Lk).astype(float)
        mids = t.match_id.to_numpy()[a[ok]]
        known = np.concatenate([pA_first, pB_chase])
        pre = np.concatenate([0.5 * (pA_first + pA_chase), 0.5 * (pB_first + pB_chase)])
        wrong = np.concatenate([pA_chase, pB_first])      # the opposite batting order (a wrong "Batting first:")
        first_only = np.concatenate([pA_first, pB_first])  # the base predict's "p": named side assumed batting first
        hit = np.concatenate([hitA, hitB])
        g2 = np.concatenate([mids, mids])
        for per, lo_y in (("2016-2026", 2016), ("2018-2026", 2018)):
            r = np.concatenate([yrs >= lo_y, yrs >= lo_y])
            bk, lk = metrics(known[r], hit[r])
            row = dict(target=key, period=per, matches=int((yrs >= lo_y).sum()), contracts=int(r.sum()),
                       pairs=int(r.sum() * 5))
            for name, pp in (("pre_toss", pre), ("known_order", known), ("assume_named_bats_first", first_only),
                             ("wrong_order", wrong)):
                br, ll = metrics(pp[r], hit[r])
                row[f"logloss_{name}"] = round(float(ll.mean()), 5)
                row[f"brier_{name}"] = round(float(br.mean()), 5)
            bp, lp = metrics(pre[r], hit[r])
            m_, lo, hi = boot_diff(lk.mean(1), lp.mean(1), g2[r], rng)
            row.update(d_logloss_known_vs_pre=round(m_, 5), d_lo=round(lo, 5), d_hi=round(hi, 5))
            m_, lo, hi = boot_diff(bk.mean(1), bp.mean(1), g2[r], rng)
            row.update(d_brier_known_vs_pre=round(m_, 5), d_brier_lo=round(lo, 5), d_brier_hi=round(hi, 5))
            draws += 2 * N_BOOT * int((yrs >= lo_y).sum())
            rows_out.append(row)
        print("toss", key, flush=True)
    return pd.DataFrame(rows_out), draws


def logged_lines(rng):
    """Owner's logged lines (in-sample to the market weight): line, base, best, best + toss; WATCH rule return."""
    b = pd.read_csv(SPORT / "results" / "book_lines_cricket.csv")
    c = b[b.status.eq("covered") & b.result_check.ne("DISAGREE") & b.win.notna()].copy()
    c = c.drop_duplicates(["game_key", "subject", "family", "period", "line", "side"])
    # one row per contract, oriented to the over (as in ../market/market.py)
    c = c[c.side.eq("OVER")].copy()
    c["game"] = c.game_key
    win = c.win.to_numpy(float)
    clip = json.loads((SPORT / "market" / "params" / "market_params.json").read_text())["q_clip"]
    # predict_best uses the market blend at w = 1, c = 0 WITHOUT market v1's [0.02, 0.98] clip (best_clip.csv: the clip
    # costs log loss out of time); the clipped version is kept for reference
    cands = {"line_only": np.full(len(c), 0.5), "base_pre_toss": c.p_pre_toss.to_numpy(float),
             "market_v1_clipped_pre_toss": np.clip(c.p_pre_toss.to_numpy(float), clip, 1 - clip),
             "best_pre_toss": c.p_pre_toss.to_numpy(float),
             "best_with_toss": c.p_actual_order.to_numpy(float)}
    rows, draws = [], 0
    for name, p in cands.items():
        br, ll = metrics(p, win)
        fav = p != 0.5
        hits = ((p > 0.5) == (win == 1))[fav]
        rows.append(dict(set="logged lines (in-sample to market w)", candidate=name, contracts=len(c),
                         games=c.game.nunique(), logloss=round(float(ll.mean()), 5), brier=round(float(br.mean()), 5),
                         hit=round(float(hits.mean()), 4) if fav.any() else None, n_fav=int(fav.sum())))
    # WATCH rule: the model's side when |p - 0.5| >= 0.05 (pre-toss, or toss-known when given), flat stake at 1.91
    for name in ("best_pre_toss", "best_with_toss"):
        p = cands[name]
        sel = np.abs(p - 0.5) >= 0.05
        won = ((p > 0.5) == (win == 1))[sel]
        ret = np.where(won, 0.91, -1.0)
        g = c.game.to_numpy()[sel]
        m_, lo, hi = boot_diff(ret, np.zeros_like(ret), g, rng, n=20000)
        draws += 20000 * len(np.unique(g))
        k, n = int(won.sum()), int(sel.sum())
        z = 1.96
        ph = k / n
        cen = (ph + z * z / (2 * n)) / (1 + z * z / n)
        half = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        dates = pd.to_datetime(c.date).to_numpy()[sel]
        late = dates >= np.datetime64("2026-09-01")
        rows.append(dict(set="WATCH rule |p-0.5|>=0.05 at 1.91", candidate=name, contracts=n, games=len(np.unique(g)),
                         hit=round(ph, 4), wilson_lo=round(cen - half, 4), wilson_hi=round(cen + half, 4),
                         ret=round(m_, 4), ret_lo=round(lo, 4), ret_hi=round(hi, 4),
                         late_hit=round(float(won[late].mean()), 4) if late.any() else None, late_n=int(late.sum())))
    return pd.DataFrame(rows), draws


def decide():
    """Decision rule (BEST_SPEC: an input may change p only if validation shows it improves out-of-time accuracy),
    applied mechanically to every key and target: an information key may change p for a target only if
    its 2018-2026 match-bootstrap interval of the log-loss change is entirely on the helpful side."""
    ab = pd.read_csv(RES / "best_ablation.csv")
    ts = pd.read_csv(RES / "best_toss.csv")
    ll = pd.read_csv(RES / "best_logged_lines.csv")
    clean = ab[ab.period.eq("2018-2026")]
    dec = {"rule": "a key changes p for a target only if its 2018-2026 match-bootstrap 95% interval of the log-loss "
                   "change is entirely on the helpful side (validate_best.py)", "venue": {}, "lineups": {}, "out": {},
           "batting_first": {}}
    for _, r in clean.iterrows():
        if r.variant == "no_venue":
            dec["venue"][r.target] = bool(r.d_logloss_lo > 0)
        elif r.variant == "xi":
            dec["lineups"][r.target] = bool(r.d_logloss_hi < 0)
        elif r.variant == "out":
            dec["out"][r.target] = bool(r.d_logloss_hi < 0)
    for _, r in ts[ts.period.eq("2018-2026")].iterrows():
        dec["batting_first"][r.target] = bool(r.d_hi < 0)
    w = ll[ll.set.str.startswith("WATCH") & ll.candidate.eq("best_pre_toss")].iloc[0]
    dec["passed_rules"] = []
    dec["watch_rules"] = [{"name": "logged-lines model side |p-0.5|>=0.05", "threshold": 0.05,
                           "evidence": f"owner's logged lines Jul-Dec 2026 (in-sample, no untouched test): "
                                       f"{int(round(w.hit * w.contracts))}/{int(w.contracts)} = {w.hit:.1%}, Wilson "
                                       f"{w.wilson_lo:.1%}-{w.wilson_hi:.1%}; return at 1.91 {w.ret:+.1%} "
                                       f"({w.ret_lo:+.1%} to {w.ret_hi:+.1%}); Sep-Dec only {w.late_hit:.1%} of "
                                       f"{int(w.late_n)}"}]
    (HERE / "params").mkdir(exist_ok=True)
    (HERE / "params" / "best_params.json").write_text(json.dumps(dec, indent=1))
    return dec


def clip_check(t, rng):
    """The market blend's only effect at w = 1 is the clip to [q_clip, 1 - q_clip]: its out-of-time effect on the base
    model's stored walk-forward probabilities (named side batting first, the 5-line grid)."""
    probs = np.load(PRIV / "oos_probs.npz")
    clip = json.loads((SPORT / "market" / "params" / "market_params.json").read_text())["q_clip"]
    year = t.year.to_numpy()
    rows = []
    for key, fam in MAIN.items():
        P, L = probs[key + "_P"], probs[key + "_L"]
        if fam == "total":
            y = t.y_total.to_numpy(float)
        else:
            y = t[{"T20_p": "y_pmain", "ODI_o10": "y_o10", "ODI_o5": "y_o5"}[key]].to_numpy(float)
        for per, lo_y in (("2016-2026", 2016), ("2018-2026", 2018)):
            r = np.isfinite(P).all(1) & (year >= lo_y) & np.isfinite(y)
            hit = (y[r][:, None] > L[r]).astype(float)
            _, l0 = metrics(P[r], hit)
            _, l1 = metrics(np.clip(P[r], clip, 1 - clip), hit)
            m_, lo, hi = boot_diff(l1.mean(1), l0.mean(1), t.match_id.to_numpy()[r], rng)
            rows.append(dict(target=key, period=per, innings=int(r.sum()),
                             share_clipped=round(float(((P[r] < clip) | (P[r] > 1 - clip)).mean()), 5),
                             logloss_base=round(float(l0.mean()), 5), logloss_clipped=round(float(l1.mean()), 5),
                             d_logloss=round(m_, 6), d_lo=round(lo, 6), d_hi=round(hi, 6)))
    out = pd.DataFrame(rows)
    out.to_csv(RES / "best_clip.csv", index=False)
    return out


def main():
    if "--clip-only" in sys.argv:
        t, _ = load()
        print(clip_check(t, np.random.default_rng(SEED + 1)).to_string())
        return
    if "--decide-only" in sys.argv:
        print(json.dumps(decide(), indent=1))
        return
    t0 = time.time()
    RES.mkdir(exist_ok=True)
    rng = np.random.default_rng(SEED)
    t, v = load()
    wf = WF()
    ab, d1 = ablation(t, v, wf, rng)
    ab.to_csv(RES / "best_ablation.csv", index=False)
    ts, d2 = toss(t, wf, rng)
    ts.to_csv(RES / "best_toss.csv", index=False)
    ll, d3 = logged_lines(rng)
    ll.to_csv(RES / "best_logged_lines.csv", index=False)
    print(clip_check(t, rng).to_string())
    draws = int(d1 + d2 + d3)
    (RES / "simulation.json").write_text(json.dumps({"draws": draws, "draws_ablation_bootstrap": int(d1),
                                                     "draws_toss_chase_and_bootstrap": int(d2),
                                                     "draws_logged_lines_bootstrap": int(d3), "seed": SEED}, indent=1))
    print(ab.to_string())
    print(ts.to_string())
    print(ll.to_string())
    print(json.dumps(decide(), indent=1))
    print("draws", draws, "seconds", round(time.time() - t0))


if __name__ == "__main__":
    main()
