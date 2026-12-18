"""Walk-forward experiments for stage 2 (point predictions) and stage 3 (distributions).

    python experiments.py stage2      -> PRIV/folds/stage2.parquet (out-of-time means for every model, 2013-2026)
    python experiments.py stage3      -> PRIV/folds/new.npz (margin/total pmfs of the chosen model for test years)

Every prediction for a game in year Y uses a model fitted on games dated before 1 January Y (state features are
updated through the day before the game). Seasons 2016-2026 are the test years; 2013-2015 folds only supply earlier
out-of-time residuals for the distribution fits.
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model as M  # noqa: E402

FOLD_YEARS = range(2013, 2027)
TEST_YEARS = range(2016, 2027)
TRAIN_FROM = {"NFL": 2002, "NFLPRE": 2011, "NCAA": 2012, "CFL": 2013}


def stage1_params():
    out = {}
    for pool in ("NFL", "NFLPRE", "NCAA", "CFL"):
        p = os.path.join(HERE, f"params/stage1_{pool}.json")
        if os.path.exists(p):
            out[pool] = json.load(open(p))
    return out


def features(d=None):
    d = M.load() if d is None else d
    F = M.rate(d, stage1_params())
    F["rest_diff"] = F.rest_h - F.rest_a
    F["bye_h"] = (F.rest_h >= 12).astype(float)
    F["bye_a"] = (F.rest_a >= 12).astype(float)
    F["short_h"] = (F.rest_h <= 5).astype(float)
    F["short_a"] = (F.rest_a <= 5).astype(float)
    F["early"] = (np.minimum(F.nh, F.na) < 3).astype(float)
    F["abs_rm"] = F.r_margin.abs()
    F["Psum"] = F.Ph + F.Pa
    F["year_frac"] = (d.day.to_numpy() - 15340) / 3652.5
    for i in range(len(M.COMPS)):
        F[f"comp_{i}"] = (F.comp_i == i).astype(float)
    return d, F


LIN = ["r_margin", "r_total", "eh", "ea", "rest_diff", "bye_h", "bye_a", "short_h", "short_a", "post", "conf_game",
       "prog_diff", "prev_diff", "nfl_diff", "nfl_sum", "early", "Psum"]
TREE = LIN + ["Ph", "Pa", "nh", "na", "gh", "ga", "rest_h", "rest_a", "neutral", "mu", "div_h", "div_a", "comp_0",
              "comp_1", "comp_2", "comp_3", "comp_4", "comp_5", "month", "dow", "abs_rm"]


def design_lin(F, comps):
    """Linear design with per-competition copies of the key terms (home edge, rating scale, total level)."""
    cols = []
    names = []
    for c in comps:
        ind = (F.comp_i.to_numpy() == M.COMPS.index(c)).astype(float)
        for f in ["r_margin", "r_total", "h", "nfl_diff", "nfl_sum", "prog_diff", "prev_diff", "early", "post"]:
            cols.append(ind * F[f].to_numpy())
            names.append(f"{c}:{f}")
        cols.append(ind)
        names.append(f"{c}:1")
        cols.append(ind * (1 - F.neutral.to_numpy()))
        names.append(f"{c}:home")
    for f in ["rest_diff", "bye_h", "bye_a", "short_h", "short_a", "conf_game", "Psum"]:
        cols.append(F[f].to_numpy())
        names.append(f)
    return np.column_stack(cols), names


def weights(d, year, half_life):
    age = (pd.Timestamp(f"{year}-01-01") - pd.to_datetime(d.date)).dt.days.to_numpy() / 365.25
    return 0.5 ** (age / half_life)


def stage2(d, F, half_life=4.0, hgb_params=None, years=FOLD_YEARS, which=("raw", "ridge", "hgb")):
    hgb_params = hgb_params or dict(max_iter=150, learning_rate=0.06, max_leaf_nodes=15, min_samples_leaf=100,
                                    l2_regularization=1.0)
    m = (d.hs - d.as_).to_numpy(float)
    t = (d.hs + d.as_).to_numpy(float)
    start = np.array([TRAIN_FROM.get(p, 2012) for p in d.rpool])
    res = pd.DataFrame(index=d.index)
    res["raw_m"], res["raw_t"] = F.r_margin, F.r_total
    X, _ = design_lin(F, M.COMPS)
    XT = F[TREE].to_numpy()
    for year in years:
        jan = (pd.Timestamp(f"{year}-01-01") - M.EPOCH).days
        tr = (d.day.to_numpy() < jan) & (d.season.to_numpy() >= start)
        te = (d.day.to_numpy() >= jan) & (d.day.to_numpy() < jan + 366) & (d.date.str[:4].astype(int).to_numpy() == year)
        if not te.any():
            continue
        print("fold", year, int(tr.sum()), int(te.sum()), flush=True)
        w = weights(d[tr], year, half_life)
        if "ridge" in which:
            mu_x = X[tr].mean(0)
            sd_x = X[tr].std(0) + 1e-9
            Z = (X - mu_x) / sd_x
            for tgt, y, base in (("m", m, F.r_margin.to_numpy()), ("t", t, F.r_total.to_numpy())):
                r = Ridge(alpha=3.0).fit(Z[tr], y[tr] - base[tr], sample_weight=w)
                res.loc[te, f"ridge_{tgt}"] = base[te] + r.predict(Z[te])
        if "hgb" in which:
            for tgt, y, base in (("m", m, F.r_margin.to_numpy()), ("t", t, F.r_total.to_numpy())):
                g = HistGradientBoostingRegressor(loss="squared_error", random_state=0, **hgb_params)
                g.fit(XT[tr], y[tr] - base[tr], sample_weight=w)
                res.loc[te, f"hgb_{tgt}"] = base[te] + g.predict(XT[te])
    return res


def summarise(d, res, cols, years=TEST_YEARS):
    m = (d.hs - d.as_).to_numpy(float)
    t = (d.hs + d.as_).to_numpy(float)
    yr = d.date.str[:4].astype(int)
    rows = []
    for comp in [c for c in M.COMPS if c != "NCAA D2/D3"] + ["ALL"]:
        k = yr.isin(list(years)).to_numpy() & (d.comp.ne("NCAA D2/D3").to_numpy() if comp == "ALL" else d.comp.eq(comp).to_numpy())
        k &= res[[c for c in cols]].notna().all(axis=1).to_numpy()
        row = {"comp": comp, "n": int(k.sum())}
        for c in cols:
            y = m if c.endswith("_m") else t
            row[c + "_mae"] = float(np.abs(y[k] - res[c].to_numpy()[k]).mean())
            row[c + "_rmse"] = float(np.sqrt(((y[k] - res[c].to_numpy()[k]) ** 2).mean()))
        rows.append(row)
    return pd.DataFrame(rows)


def _main():
    what = sys.argv[1]
    os.makedirs(os.path.join(M.PRIV, "folds"), exist_ok=True)
    if what == "stage2":
        t0 = time.time()
        d, F = features()
        F.to_parquet(os.path.join(M.PRIV, "folds/features.parquet"))
        res = stage2(d, F, which=tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else ("raw", "ridge", "hgb"))
        res.to_parquet(os.path.join(M.PRIV, "folds/stage2.parquet"))
        cols = ["raw_m", "ridge_m", "raw_t", "ridge_t"]
        if "hgb_m" in res:
            res["ens_m"] = (res.ridge_m + res.hgb_m) / 2
            res["ens_t"] = (res.ridge_t + res.hgb_t) / 2
            cols = ["raw_m", "ridge_m", "hgb_m", "ens_m", "raw_t", "ridge_t", "hgb_t", "ens_t"]
        print(summarise(d, res, cols).round(3).to_string())
        print("secs", time.time() - t0)


# ----------------------------------------------------------------------------------------------------------------------
# Stage 3: distributions
# ----------------------------------------------------------------------------------------------------------------------
SCALE_GROUP = {"NFL": "NFL", "NFL Preseason": "PRE", "NCAA FBS": "NCAA", "NCAA FCS": "NCAA", "NCAA D2/D3": "NCAA",
               "CFL": "CFL"}


def _t_loglik(y, mu, s, nu, support, w_key, kind):
    pmf = M.margin_pmf(mu, s, w_key, nu) if kind == "margin" else M.total_pmf(mu, s, w_key, nu)
    idx = np.clip(np.round(y).astype(int) - support[0], 0, len(support) - 1)
    return float(np.log(np.maximum(pmf[np.arange(len(y)), idx], 1e-12)).mean())


def fit_scale(y, mu, kind, nu, w_key, extra=None):
    """s = a + b*|mu| (margin) or a + b*mu (total), plus optional c*extra; maximum discrete likelihood (coarse search)."""
    from scipy.optimize import minimize
    support = M.MR if kind == "margin" else M.TR
    x = np.abs(mu) if kind == "margin" else mu
    ex = np.zeros_like(mu) if extra is None else extra

    def nll(th):
        s = np.clip(th[0] + th[1] * x / 10 + th[2] * ex, 3.0, 60.0)
        return -_t_loglik(y, mu, s, nu, support, w_key, kind)

    sd = np.std(y - mu)
    th0 = [sd * 0.8, 0.0, 0.0] if kind == "margin" else [sd * 0.8, 0.0, 0.0]
    r = minimize(nll, th0, method="Nelder-Mead", options=dict(xatol=1e-3, fatol=1e-6, maxiter=150))
    return r.x


def fit_dist(y, mu, kind, nu, extra=None, rounds=2):
    """Alternate scale and key-number weights."""
    w = np.ones(61) if kind == "margin" else np.ones(len(M.TR))
    th = None
    sub = np.random.default_rng(1).permutation(len(y))[:3000]  # 3 scale parameters need few rows
    ex_all = None if extra is None else extra
    for _ in range(rounds):
        th = fit_scale(y[sub], mu[sub], kind, nu, w, None if extra is None else extra[sub])
        x = np.abs(mu) if kind == "margin" else mu
        ex = np.zeros_like(mu) if ex_all is None else ex_all
        s = np.clip(th[0] + th[1] * x / 10 + th[2] * ex, 3.0, 60.0)
        w = M.fit_key_weights(mu, s, y, None, nu, kind)
    return th, w


def dist_for(mu, th, w, kind, nu, extra=None):
    x = np.abs(mu) if kind == "margin" else mu
    ex = np.zeros_like(mu) if extra is None else extra
    s = np.clip(th[0] + th[1] * x / 10 + th[2] * ex, 3.0, 60.0)
    return M.margin_pmf(mu, s, w, nu) if kind == "margin" else M.total_pmf(mu, s, w, nu)


def stage3(d, mu_m, mu_t, nu_m=8.0, nu_t=12.0, extra_m=None, extra_t=None, years=TEST_YEARS, max_train=20000):
    """Out-of-time pmfs: for test year Y the scale and key weights come from out-of-time residuals of years < Y."""
    yr = d.date.str[:4].astype(int).to_numpy()
    grp = d.comp.map(SCALE_GROUP).to_numpy()
    m = (d.hs - d.as_).to_numpy(float)
    t = (d.hs + d.as_).to_numpy(float)
    have = np.isfinite(mu_m) & np.isfinite(mu_t)
    pm = np.full((len(d), len(M.MR)), np.nan, np.float32)
    pt = np.full((len(d), len(M.TR)), np.nan, np.float32)
    fits = {}
    rng = np.random.default_rng(0)
    for year in years:
        for g in ("NFL", "PRE", "NCAA", "CFL"):
            tr = np.where(have & (grp == g) & (yr < year) & (yr >= 2013))[0]
            te = np.where(have & (grp == g) & (yr == year))[0]
            if not len(te) or len(tr) < 150:
                continue
            if len(tr) > max_train:
                tr = np.sort(rng.choice(tr, max_train, replace=False))
            em = None if extra_m is None else extra_m[tr]
            et = None if extra_t is None else extra_t[tr]
            thm, wm = fit_dist(m[tr], mu_m[tr], "margin", nu_m, em)
            tht, wt = fit_dist(t[tr], mu_t[tr], "total", nu_t, et)
            print("stage3", year, g, len(tr), flush=True)
            fits[(year, g)] = dict(thm=thm.tolist(), wm=wm.tolist(), tht=tht.tolist(), wt=wt.tolist())
            pm[te] = dist_for(mu_m[te], thm, wm, "margin", nu_m, None if extra_m is None else extra_m[te])
            pt[te] = dist_for(mu_t[te], tht, wt, "total", nu_t, None if extra_t is None else extra_t[te])
    return pm, pt, fits


def prob_metrics(d, pm, pt, centers_m, centers_t, mask):
    """Log loss / Brier of P(margin > k) and P(total > k) at k = centre + {-7,-3,0,3,7} + 0.5 and of the winner."""
    m = (d.hs - d.as_).to_numpy(float)[mask]
    t = (d.hs + d.as_).to_numpy(float)[mask]
    off = np.array([-7, -3, 0, 3, 7]) + 0.5
    km = np.floor(centers_m[mask])[:, None] + off
    kt = np.floor(centers_t[mask])[:, None] + off
    out = {}
    for name, pmf, sup, y, k in (("margin", pm[mask], M.MR, m, km), ("total", pt[mask], M.TR, t, kt)):
        p = np.clip(M.cdf_probs(pmf.astype(float), sup, k), 1e-6, 1 - 1e-6)
        o = (y[:, None] > k).astype(float)
        out[name + "_logloss"] = float(-(o * np.log(p) + (1 - o) * np.log(1 - p)).mean())
        out[name + "_brier"] = float(((p - o) ** 2).mean())
    pw = M.cdf_probs(pm[mask].astype(float), M.MR, np.zeros((mask.sum(), 1)))[:, 0]
    pl = 1 - M.cdf_probs(pm[mask].astype(float), M.MR, -np.ones((mask.sum(), 1)))[:, 0]  # P(margin <= -1)
    dec = m != 0
    pwin = np.clip(pw / np.maximum(pw + pl, 1e-9), 1e-6, 1 - 1e-6)[dec]
    o = (m[dec] > 0).astype(float)
    out["winner_logloss"] = float(-(o * np.log(pwin) + (1 - o) * np.log(1 - pwin)).mean())
    out["winner_brier"] = float(((pwin - o) ** 2).mean())
    return out


# ----------------------------------------------------------------------------------------------------------------------
# Book lines (final exam: never used to fit or choose anything)
# ----------------------------------------------------------------------------------------------------------------------
BOOK = "/tmp/claude-0/s/040641852826/scratchpad/book_lines/BOOK_LINES.csv"


def _norm(s):
    import re
    s = str(s).lower().replace("&", " and ").replace("'", "").replace(".", "")
    s = re.sub(r"\buniversity\b|\bpreseason\b", " ", s)
    return re.sub(r"[^a-z0-9 ]+", " ", s).split()


def _name_match(full, short):
    """Book names are full ('North Carolina Tar Heels'); table names are ESPN locations ('North Carolina') or full."""
    a, b = _norm(full), _norm(short)
    if not a or not b:
        return 0.0
    if a[:len(b)] == b or b[:len(a)] == a:
        return 1.0 + len(b) / 10
    inter = len(set(a) & set(b))
    return inter / max(len(set(a) | set(b)), 1)


def match_book(d, book=BOOK):
    """Map each American football book row to a game row of the table (date +-1 day, both sides by name)."""
    b = pd.read_csv(book, low_memory=False)
    b = b[b.sport.eq("American Football")].copy()
    comp_pool = {"NFL": ["NFL"], "NFL Preseason": ["NFL Preseason"], "CFL": ["CFL"],
                 "NCAA FBS": ["NCAA FBS", "NCAA FCS"], "NCAA FCS": ["NCAA FCS", "NCAA FBS"],
                 "MEAC/SWAC Challenge": ["NCAA FCS", "NCAA FBS"], "NCAAF": ["NCAA FBS", "NCAA FCS"]}
    dd = pd.to_datetime(d.date)
    hn = d.home_name.fillna(d.home).astype(str)
    an = d.away_name.fillna(d.away).astype(str)
    idx = []
    for r in b.itertuples():
        day = pd.Timestamp(r.date)
        cand = d.index[(dd >= day - pd.Timedelta(days=1)) & (dd <= day + pd.Timedelta(days=1))
                       & d.comp.isin(comp_pool.get(r.competition, list(M.COMPS))).to_numpy()]
        best, score, flip = None, 0.0, False
        for i in cand:
            s1 = min(_name_match(r.home, hn[i]), _name_match(r.away, an[i]))
            s2 = min(_name_match(r.home, an[i]), _name_match(r.away, hn[i]))
            if s1 > score:
                best, score, flip = i, s1, False
            if s2 > score:
                best, score, flip = i, s2, True
        idx.append((best if score >= 0.5 else None, flip, score))
    b["row"] = [i[0] for i in idx]
    b["flip"] = [i[1] for i in idx]
    b["match_score"] = [i[2] for i in idx]
    return b


def side_probs(b, d, pm, pt):
    """p(win), p(push) for each matched book row from the game's pmfs (home margin, total)."""
    pw, pp = np.full(len(b), np.nan), np.full(len(b), np.nan)
    for j, r in enumerate(b.itertuples()):
        if r.row is None or (isinstance(r.row, float) and np.isnan(r.row)):
            continue
        i = int(r.row)
        if not np.isfinite(pm[i, 0]):
            continue
        side = r.side
        if r.flip and side in ("HOME", "AWAY"):
            side = "AWAY" if side == "HOME" else "HOME"
        if r.family in ("HANDICAP", "WINNER"):
            L = 0.0 if r.family == "WINNER" else float(r.line)
            sgn = 1.0 if side == "HOME" else -1.0
            # side wins if sgn*margin + L > 0; push if == 0
            mm = sgn * M.MR
            pw[j] = float(pm[i][mm + L > 0].sum())
            pp[j] = float(pm[i][np.abs(mm + L) < 1e-9].sum())
        elif r.family == "TOTAL":
            L = float(r.line)
            if side == "OVER":
                pw[j] = float(pt[i][M.TR > L].sum())
            else:
                pw[j] = float(pt[i][M.TR < L].sum())
            pp[j] = float(pt[i][np.abs(M.TR - L) < 1e-9].sum())
    return pw, pp


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def book_report(b, p, label):
    """p = p(side wins | decided). Rows with a push result are dropped."""
    res = b.result.str.upper()
    ok = np.isfinite(p) & res.isin(["WIN", "LOSS"]).to_numpy()
    # both sides of one line are separate rows: keep one row per (card, family, line) so each line counts once
    L = pd.to_numeric(b.line, errors="coerce").fillna(0.0).to_numpy()
    lh = np.where(b.side.eq("AWAY").to_numpy() & b.family.eq("HANDICAP").to_numpy(), -L, L)
    key = b.card_id.astype(str) + "|" + b.family + "|" + pd.Series(lh, index=b.index).round(2).astype(str)
    first = ~key.duplicated().to_numpy()
    ok &= first
    y = (res == "WIN").to_numpy()[ok].astype(float)
    q = p[ok]
    out = {"model": label, "rows": int(ok.sum()), "brier": float(((q - y) ** 2).mean()) if ok.any() else np.nan,
           "brier_half": 0.25}
    for thr in (0.0, 0.03, 0.05, 0.08):
        sel = np.abs(q - 0.5) >= thr if thr else q != 0.5
        pick_win = np.where(q[sel] > 0.5, y[sel], 1 - y[sel])
        # each pick is the side with p > 0.5 among the rows (both sides of a line appear: count each game-line once)
        k, n = int(pick_win.sum()), int(sel.sum())
        lo, hi = wilson(k, n)
        out[f"hit_{thr}"] = k / n if n else np.nan
        out[f"n_{thr}"] = n
        out[f"lo_{thr}"], out[f"hi_{thr}"] = lo, hi
    return out


def run_stage3(model_cols=("ridge_m", "ridge_t"), nu_m=8.0, nu_t=12.0, use_extra=False, tag="new"):
    d = M.load()
    F = pd.read_parquet(os.path.join(M.PRIV, "folds/features.parquet"))
    res = pd.read_parquet(os.path.join(M.PRIV, "folds/stage2.parquet"))
    if "ens_m" not in res and "hgb_m" in res:
        res["ens_m"], res["ens_t"] = (res.ridge_m + res.hgb_m) / 2, (res.ridge_t + res.hgb_t) / 2
    mu_m, mu_t = res[model_cols[0]].to_numpy(float), res[model_cols[1]].to_numpy(float)
    ex = (F.Psum.to_numpy() / 100.0) if use_extra else None
    pm, pt, fits = stage3(d, mu_m, mu_t, nu_m, nu_t, ex, ex)
    np.savez_compressed(os.path.join(M.PRIV, f"folds/{tag}.npz"), pm=pm, pt=pt, mu_m=mu_m, mu_t=mu_t)
    json.dump({f"{k[0]}|{k[1]}": v for k, v in fits.items()}, open(os.path.join(M.PRIV, f"folds/{tag}_fits.json"), "w"))
    return d, pm, pt, mu_m, mu_t


def compare(tags=("new",), base="baseline"):
    """Probability metrics on the common set of test games (2016-2026, all competitions but D2/D3)."""
    d = M.load()
    B = np.load(os.path.join(M.PRIV, f"folds/{base}.npz"))
    models = {t: np.load(os.path.join(M.PRIV, f"folds/{t}.npz")) for t in tags}
    yr = d.date.str[:4].astype(int).to_numpy()
    common = np.isfinite(B["pm"][:, 0]) & (yr >= 2016) & d.comp.ne("NCAA D2/D3").to_numpy()
    for t, z in models.items():
        common &= np.isfinite(z["pm"][:, 0])
    first = models[tags[0]]
    cm = 0.5 * (B["proj"][:, 0] + first["mu_m"])
    ct = 0.5 * (B["proj"][:, 1] + first["mu_t"])
    rows = []
    for comp in [c for c in M.COMPS if c != "NCAA D2/D3"] + ["ALL"]:
        k = common & (d.comp.eq(comp).to_numpy() if comp != "ALL" else True)
        if not k.any():
            continue
        m = (d.hs - d.as_).to_numpy(float)[k]
        tt = (d.hs + d.as_).to_numpy(float)[k]
        for name, pm, pt, mm, mt in [("baseline", B["pm"], B["pt"], B["proj"][:, 0], B["proj"][:, 1])] + \
                [(t, z["pm"], z["pt"], z["mu_m"], z["mu_t"]) for t, z in models.items()]:
            r = {"comp": comp, "model": name, "games": int(k.sum()),
                 "margin_mae": float(np.abs(m - mm[k]).mean()), "margin_rmse": float(np.sqrt(((m - mm[k]) ** 2).mean())),
                 "total_mae": float(np.abs(tt - mt[k]).mean()), "total_rmse": float(np.sqrt(((tt - mt[k]) ** 2).mean()))}
            r.update(prob_metrics(d, pm, pt, cm, ct, k))
            rows.append(r)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    _main()
    if sys.argv[1] == "stage3":
        cols = tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else ("ridge_m", "ridge_t")
        tag = sys.argv[3] if len(sys.argv) > 3 else "new"
        nu_m = float(sys.argv[4]) if len(sys.argv) > 4 else 8.0
        nu_t = float(sys.argv[5]) if len(sys.argv) > 5 else 12.0
        extra = len(sys.argv) > 6 and sys.argv[6] == "extra"
        run_stage3(cols, nu_m, nu_t, extra, tag)
    if sys.argv[1] == "compare":
        out = compare(tuple(sys.argv[2].split(",")))
        print(out.round(4).to_string())
