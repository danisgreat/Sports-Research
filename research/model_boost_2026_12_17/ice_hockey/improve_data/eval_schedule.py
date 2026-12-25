#!/usr/bin/env python3
"""Out-of-time value of the new schedule features (travel, time zones, 3-in-4, road trips, same-opponent repeats) on
top of the v4 boost model, all 17 competitions (improve round, DATA agent, 18 Dec 2026).

Base: v4 walk-forward probabilities (private fold_predictions.csv.gz, columns b_m*/b_t*; v4 already has back-to-back,
4+ days rest, playoff/preseason and early-season flags, so those are NOT re-added). For each of the 11 events (home
margin > -2.5..2.5, total > 3.5..7.5) and each competition group (NHL, AHL, KHL, Europe+other), a ridge logistic
offset model  logit p' = logit p_v4 + x @ b  is refitted each 1 January on 2013..year-1 and applied to that year.
Reported on the untouched 2020-2026 games (the v4 report's period), with a 95% game-bootstrap interval of the
difference in mean log loss (candidate minus v4; negative = better). Results: results/schedule_eval.csv.
"""
import os
import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = os.path.dirname(os.path.abspath(__file__))
PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey")
EVENTS = [("m", k) for k in (-2.5, -1.5, -0.5, 0.5, 1.5, 2.5)] + [("t", k) for k in (3.5, 4.5, 5.5, 6.5, 7.5)]
SEED, NB = 20261218, 20000


def group(c):
    return c if c in ("NHL", "AHL", "KHL") else ("NHL" if c == "NHL Preseason" else "Europe+other")


def design_min(f):
    """variant 2 (parsimonious): 3 away-minus-home contrasts, margin events only (totals keep v4)."""
    return np.column_stack([
        (np.clip(f.km_a.fillna(0), 0, 5000) - np.clip(f.km_h.fillna(0), 0, 5000)).to_numpy(float) / 1000,
        (np.clip(f.tz_a.abs().fillna(0), 0, 8) - np.clip(f.tz_h.abs().fillna(0), 0, 8)).to_numpy(float),
        ((f.g4_a >= 3).astype(float) - (f.g4_h >= 3).astype(float)).to_numpy(float),
    ])


def design(f):
    cap = lambda s, hi: np.clip(s.fillna(0).to_numpy(float), 0, hi)
    return np.column_stack([
        cap(f.km_h, 5000) / 1000, cap(f.km_a, 5000) / 1000,
        np.clip(f.tz_h.abs().fillna(0), 0, 8), np.clip(f.tz_a.abs().fillna(0), 0, 8),
        (f.g4_h >= 3).astype(float), (f.g4_a >= 3).astype(float),
        np.log(cap(f.trip_a, 8) + 1), np.log(cap(f.stand_h, 8) + 1),
        f.same_opp_a.fillna(0).to_numpy(float),
        cap(f.km7_h, 10000) / 1000, cap(f.km7_a, 10000) / 1000,
    ])


FEATS = ["km_h", "km_a", "tzabs_h", "tzabs_a", "3in4_h", "3in4_a", "log_trip_a", "log_stand_h", "same_opp", "km7_h",
         "km7_a"]


def fit(z, x, y, ridge):
    def nll(b):
        q = z + x @ b
        return np.mean(np.logaddexp(0, q) - y * q) + ridge * (b @ b) / len(y)

    def grad(b):
        q = z + x @ b
        return x.T @ (1 / (1 + np.exp(-q)) - y) / len(y) + 2 * ridge * b / len(y)

    return minimize(nll, np.zeros(x.shape[1]), jac=grad, method="L-BFGS-B").x


def main(ridge=50.0, variant="full"):
    fp = pd.read_csv(os.path.join(PRIV, "fold_predictions.csv.gz"))
    sf = pd.read_csv(os.path.join(PRIV, "improve_data", "tables", "schedule_features.csv.gz"))
    assert len(fp) == len(sf) and (fp.date.values == sf.date.values).all() and (fp.home.values == sf.home.values).all()
    d = pd.concat([fp, sf.drop(columns=["comp", "date", "home", "away"])], axis=1)
    d = d[d.date >= "2013-01-01"].reset_index(drop=True)
    d["year"] = d.date.str[:4].astype(int)
    d["grp"] = d.comp.map(group)
    X = design(d) if variant == "full" else design_min(d)
    mg, tt = (d.hg - d.ag).to_numpy(), (d.hg + d.ag).to_numpy()
    base = np.full((len(d), len(EVENTS)), np.nan)
    cand = np.full((len(d), len(EVENTS)), np.nan)
    coefs = []
    for e, (t, k) in enumerate(EVENTS):
        p = np.clip(d[f"b_{t}{k}"].to_numpy(float), 1e-6, 1 - 1e-6)
        z = np.log(p / (1 - p))
        y = ((mg if t == "m" else tt) > k).astype(float)
        ok = np.isfinite(z)
        base[:, e] = np.where(ok, -(y * np.log(p) + (1 - y) * np.log(1 - p)), np.nan)
        if variant != "full" and t == "t":
            cand[:, e] = base[:, e]
            continue
        for gname in d.grp.unique():
            gm = (d.grp == gname).to_numpy() & ok
            for yr in range(2016, 2027):
                tr = gm & (d.year.to_numpy() < yr)
                te = gm & (d.year.to_numpy() == yr)
                if te.sum() == 0 or tr.sum() < 500:
                    continue
                b = fit(z[tr], X[tr], y[tr], ridge)
                q = z[te] + X[te] @ b
                pp = np.clip(1 / (1 + np.exp(-q)), 1e-9, 1 - 1e-9)
                cand[te, e] = -(y[te] * np.log(pp) + (1 - y[te]) * np.log(1 - pp))
                if yr == 2026:
                    coefs.append(dict(variant=variant, event=f"{t}{k}", group=gname,
                                      **dict(zip(FEATS if variant == "full" else ["d_km", "d_tzabs", "d_3in4"],
                                                 np.round(b, 4)))))
    lb, lc = np.nanmean(base, axis=1), np.nanmean(cand, axis=1)
    rng = np.random.default_rng(SEED)
    rows = []
    sel_all = (d.year >= 2020).to_numpy() & np.isfinite(lb) & np.isfinite(lc)
    for per, ysel in (("2016-2019 (walk-forward, development)", (d.year >= 2016) & (d.year <= 2019)),
                      ("2020-2026 (untouched for v4)", d.year >= 2020)):
        for name, m in [("ALL", np.ones(len(d), bool))] + [(g, (d.grp == g).to_numpy()) for g in
                                                             ("NHL", "AHL", "KHL", "Europe+other")] + \
                [(c, (d.comp == c).to_numpy()) for c in sorted(d.comp.unique())] + \
                [("NHL games with a b2b side or 1000+ km trip", (d.grp == "NHL").to_numpy() &
                  ((d.b2b_h == 1) | (d.b2b_a == 1) | (d.km_a > 1000)).to_numpy()),
                 ("AHL games with a 3-in-4 side", (d.grp == "AHL").to_numpy() & ((d.g4_h >= 3) | (d.g4_a >= 3)).to_numpy()),
                 ("KHL games with |tz shift| >= 2 h", (d.grp == "KHL").to_numpy() &
                  ((d.tz_h.abs() >= 2) | (d.tz_a.abs() >= 2)).to_numpy())]:
            s = ysel.to_numpy() & m & np.isfinite(lb) & np.isfinite(lc)
            n = int(s.sum())
            if n < 50:
                continue
            diff = lc[s] - lb[s]
            bs = np.array([diff[rng.integers(0, n, n)].mean() for _ in range(2000 if n > 20000 else 4000)])
            rows.append(dict(variant=variant, period=per, subset=name, games=n, ll_v4=round(float(lb[s].mean()), 6),
                             ll_v4_sched=round(float(lc[s].mean()), 6), diff=round(float(diff.mean()), 6),
                             lo95=round(float(np.quantile(bs, 0.025)), 6), hi95=round(float(np.quantile(bs, 0.975)), 6)))
    return pd.DataFrame(rows), pd.DataFrame(coefs)


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    out = [main(50.0, "full"), main(200.0, "min")]
    r = pd.concat([o[0] for o in out])
    r.to_csv(os.path.join(HERE, "results", "schedule_eval.csv"), index=False)
    pd.concat([o[1] for o in out]).to_csv(os.path.join(HERE, "results", "schedule_eval_coefs_2026.csv"), index=False)
    print(r[r.variant == "min"].to_string())
