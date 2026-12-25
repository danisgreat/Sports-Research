"""Market-anchored models for American football (18 Dec 2026, owner decisions: bookmaker lines may be model inputs).

    python market.py build    private per-(game, market) table: closing/opening lines, prices, walk-forward model
                              forecast at the line, pre-game information          -> ~/.../market/rows.parquet (private)
    python market.py dev      development years only (games dated <= 2022-12-31): forward-chained season folds for every
                              candidate model and bet rule; freezes one rule per segment, the opening-line rules and the
                              pre-registered bias rules                          -> results/market_dev_*.csv, frozen.json
    python market.py test     frozen rules, touched once, on 2023-01-01 .. 2026-12-15 -> results/market_test*.csv
    python market.py breakdown  by-season split of the frozen rules on the test years (descriptive, no choices)
    python market.py export   fits used by predict_market.py (development-year fits, the ones tested) -> params/

The market's view enters through the line. For a spread or total at a standard two-way price the market's probability of
either side is 0.5; with real prices it is the de-margined price. Every model predicts P(side wins | line, model
forecast at that line, pre-game information); "residual" = what is left after the market.

Data (all private; reused, nothing new downloaded):
  - lines/prices: the edge round's per-game table (edge/market.csv, snapshotted to market/snap/ at 04:06 UTC 18 Dec):
      NFL 2012-2026 nflverse closing consensus spread/total/moneyline WITH prices; NFL openers 2015-16..2021-22
      (sportsbookreviewsonline, no opening prices); NCAA FBS 2012-2025 closing (median over books, cfbfastR betting
      mirror, sportsbookreviewsonline fallback) and one book's opener + that book's close; NCAA FCS 2019-2025 closing;
      NFL preseason 2016-2021 open/close. No spread/total prices for NCAA or preseason: -110 assumed.
  - model forecast: the stored walk-forward predictions of the 17 Dec model (folds/new.npz: ratings updated to the day
      before, stage-2 refitted each 1 January), i.e. strictly pre-game.
  - pre-game information: NFL starting-QB change/value (edge features, known by the inactive list before kick-off),
      nflverse kick-off wind/temperature/roof (falls back to the edge round's Open-Meteo values), rest days, team games
      this season, previous game's cover margin, college conference tier.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
sys.path.insert(0, PARENT)
import model as M  # noqa: E402
import closing as C  # noqa: E402  (read-only: dec, wilson, CL)

PRIV = os.path.join(M.PRIV, "market")
SNAP = os.path.join(PRIV, "snap")
RES = os.path.join(HERE, "results")
PAR = os.path.join(HERE, "params")
DEV_END = "2022-12-31"
TEST_START, TEST_END = "2023-01-01", "2026-12-15"
DEV_SCORE_FROM = 2017  # first season scored in the forward-chained development folds (model probabilities start 2016)
SEED = 20261218
P5 = {"SEC", "Big Ten", "ACC", "Big 12", "Pac-12"}
for p in (PRIV, RES, PAR):
    os.makedirs(p, exist_ok=True)
DRAWS = {"n": 0}


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def sigm(x):
    return 1.0 / (1.0 + np.exp(-x))


def devig(a, b):
    """Two American prices -> de-margined probability of side a (NaN if either missing)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        ia, ib = 1 / C.dec(a), 1 / C.dec(b)
        ok = np.isfinite(ia) & np.isfinite(ib) & (np.abs(a) >= 100) & (np.abs(b) >= 100)
        return np.where(ok, ia / (ia + ib), np.nan)


# ================================================================================================================ build
def team_context(d):
    """Per table row: home/away games this season before the game (same rating pool), rest days (cap 30)."""
    n = np.zeros((len(d), 2))
    rest = np.full((len(d), 2), 30.0)
    cnt, last = {}, {}
    for i, (pl, s, h, a, day) in enumerate(zip(d.rpool, d.season, d.home, d.away, d.day)):
        for j, t in enumerate((h, a)):
            k = (pl, t)
            c = cnt.get((pl, t, s), 0)
            n[i, j] = c
            if k in last:
                rest[i, j] = min(day - last[k], 30)
        for t in (h, a):
            cnt[(pl, t, s)] = cnt.get((pl, t, s), 0) + 1
            last[(pl, t)] = day
    return n, rest


def prev_cover(d, mk):
    """Per market row: the home and away team's cover margin (points beyond the closing spread) and total residual in
    their previous game with a closing line in the same pool, if that game was within 120 days (no carry over the
    off-season). Known before the next game's opening line."""
    rows = mk.row.to_numpy()
    sp = mk.close_spread_home.to_numpy(float)
    tt = mk.close_total.to_numpy(float)
    m = (mk.hs - mk.as_).to_numpy(float)
    t = (mk.hs + mk.as_).to_numpy(float)
    order = np.argsort(d.day.to_numpy()[rows], kind="stable")
    last = {}
    out = np.full((len(mk), 4), np.nan)  # cov_h, cov_a, tres_h, tres_a
    pl, hh, aa, dd = d.rpool.to_numpy(), d.home.to_numpy(), d.away.to_numpy(), d.day.to_numpy()
    for j in order:
        i = rows[j]
        for s, tm in enumerate((hh[i], aa[i])):
            k = (pl[i], tm)
            if k in last and dd[i] - last[k][0] <= 120:
                out[j, s], out[j, 2 + s] = last[k][1], last[k][2]
        cov_h = m[j] + sp[j] if np.isfinite(sp[j]) else np.nan
        tres = t[j] - tt[j] if np.isfinite(tt[j]) else np.nan
        last[(pl[i], hh[i])] = (dd[i], cov_h, tres)
        last[(pl[i], aa[i])] = (dd[i], -cov_h if np.isfinite(cov_h) else np.nan, tres)
    return out


def build():
    t0 = time.time()
    d = M.load()
    mk = pd.read_csv(os.path.join(SNAP, "market.csv"))
    z = dict(np.load(os.path.join(M.PRIV, "folds/new.npz")))
    pm, pt, mu_m, mu_t = z["pm"], z["pt"], z["mu_m"], z["mu_t"]
    fe = pd.read_parquet(os.path.join(SNAP, "features_edge.parquet"))
    nv = pd.read_csv(os.path.join(C.CL, "nflverse_games_full.csv"), low_memory=False)
    pos = {s: i for i, s in enumerate(d.source_ref.astype(str))}
    nv["row"] = nv.game_id.map(pos)
    nv = nv[nv.row.notna()].set_index(nv.row[nv.row.notna()].astype(int))
    ngp, rest = team_context(d)
    pc = prev_cover(d, mk)
    keep = np.isfinite(mu_m[mk.row.to_numpy()])  # need a walk-forward forecast
    mk, pc = mk[keep].reset_index(drop=True), pc[keep]
    r = mk.row.to_numpy()
    g = d.iloc[r].reset_index(drop=True)
    base = pd.DataFrame(dict(
        row=r, comp=mk.comp, grp=np.select([mk.comp.eq("NFL"), mk.comp.eq("NFL Preseason")], ["NFL", "PRE"], "NCAA"),
        date=mk.date, season=mk.season, neutral=g.neutral.astype(float), post=(g.stage == "POST").astype(float),
        n_h=ngp[r, 0], n_a=ngp[r, 1], rest_h=rest[r, 0], rest_a=rest[r, 1],
        cov_h=pc[:, 0], cov_a=pc[:, 1], tres_h=pc[:, 2], tres_a=pc[:, 3],
        mu_m=mu_m[r], mu_t=mu_t[r], hs=mk.hs, as_=mk.as_, ml_home=mk.ml_home, ml_away=mk.ml_away,
        ml_p_home=mk.ml_p_home, open_src=mk.open_src.fillna(""), close_src=mk.close_src))
    base["early"] = (np.minimum(base.n_h, base.n_a) < 3).astype(float)
    # college tier
    nd_h = g.home_name.astype(str).str.contains("Notre Dame").to_numpy()
    nd_a = g.away_name.astype(str).str.contains("Notre Dame").to_numpy()
    p5h = g.conf_home.isin(P5).to_numpy() | nd_h
    p5a = g.conf_away.isin(P5).to_numpy() | nd_a
    fbh, fba = g.div_home.eq("fbs").to_numpy(), g.div_away.eq("fbs").to_numpy()
    tier_h = np.where(p5h & fbh, 2, np.where(fbh, 1, 0))
    tier_a = np.where(p5a & fba, 2, np.where(fba, 1, 0))
    base["tier_h"], base["tier_a"] = tier_h, tier_a
    base["conf_game"] = g.conf_game.astype(float).to_numpy()
    # NFL information: QB (edge features, known before kick-off), weather (nflverse, else Open-Meteo), division game
    F = fe.iloc[r].reset_index(drop=True)
    for c in ("qb_change_h", "qb_change_a", "qb_new_h", "qb_new_a", "qb_delta_h", "qb_delta_a"):
        base[c] = F[c].fillna(0.0).to_numpy()
    roof = nv.roof.reindex(r).to_numpy()
    wind = nv.wind.reindex(r).to_numpy(float)
    temp = nv.temp.reindex(r).to_numpy(float)
    wind = np.where(np.isfinite(wind), wind, F.wx_wind.to_numpy(float))
    temp = np.where(np.isfinite(temp), temp, F.wx_temp.to_numpy(float))
    indoor = np.isin(roof.astype(str), ["dome", "closed"]) | (F.wx_indoor.to_numpy(float) == 1)
    base["indoor"] = indoor.astype(float)
    base["wind"] = np.where(indoor, 0.0, wind)
    base["temp"] = np.where(indoor, 70.0, temp)
    base["div_game"] = nv.div_game.reindex(r).to_numpy(float)
    rows = []
    m_res = (mk.hs - mk.as_).to_numpy(float)
    t_res = (mk.hs + mk.as_).to_numpy(float)
    for fam in ("SP", "TO"):
        Lc = mk.close_spread_home.to_numpy(float) if fam == "SP" else mk.close_total.to_numpy(float)
        Lo = mk.open_spread_home.to_numpy(float) if fam == "SP" else mk.open_total.to_numpy(float)
        Loc = mk.oc_spread_home.to_numpy(float) if fam == "SP" else mk.oc_total.to_numpy(float)
        pa_, pb_ = (mk.px_home, mk.px_away) if fam == "SP" else (mk.px_over, mk.px_under)
        ok = np.isfinite(Lc)
        x = base[ok].copy()
        j = np.flatnonzero(ok)
        x["fam"] = fam
        x["L"], x["Lo"], x["Loc"] = Lc[j], Lo[j], Loc[j]
        x["pxA"], x["pxB"] = pa_.to_numpy(float)[j], pb_.to_numpy(float)[j]
        x["res"] = np.sign(m_res[j] + Lc[j]) if fam == "SP" else np.sign(t_res[j] - Lc[j])
        x["res_o"] = np.sign(m_res[j] + Lo[j]) if fam == "SP" else np.sign(t_res[j] - Lo[j])
        pA, pB, pAo, pBo, push = (np.full(len(j), np.nan) for _ in range(5))
        for k, (i, L, L2) in enumerate(zip(r[j], Lc[j], Lo[j])):
            if fam == "SP":
                v = M.MR + L
                pA[k], pB[k], push[k] = pm[i][v > 0].sum(), pm[i][v < 0].sum(), pm[i][v == 0].sum()
                if np.isfinite(L2):
                    v2 = M.MR + L2
                    pAo[k], pBo[k] = pm[i][v2 > 0].sum(), pm[i][v2 < 0].sum()
            else:
                pA[k], pB[k], push[k] = pt[i][M.TR > L].sum(), pt[i][M.TR < L].sum(), pt[i][M.TR == L].sum()
                if np.isfinite(L2):
                    pAo[k], pBo[k] = pt[i][M.TR > L2].sum(), pt[i][M.TR < L2].sum()
        x["p_mod"] = pA / np.maximum(pA + pB, 1e-12)
        x["p_mod_o"] = pAo / np.maximum(pAo + pBo, 1e-12)
        x["p_push_mod"] = push
        x["d_mod"] = (x.mu_m + x.L) if fam == "SP" else (x.mu_t - x.L)
        x["d_mod_o"] = (x.mu_m + x.Lo) if fam == "SP" else (x.mu_t - x.Lo)
        mp = devig(x.pxA, x.pxB)
        x["p_mkt"] = np.where(np.isfinite(mp), mp, 0.5)
        x["has_px"] = np.isfinite(mp)
        rows.append(x)
    R = pd.concat(rows, ignore_index=True)
    R.to_parquet(os.path.join(PRIV, "rows.parquet"))
    print(R.groupby(["grp", "fam"]).agg(n=("row", "size"), first=("date", "min"), last=("date", "max"),
                                         open=("Lo", lambda s: int(s.notna().sum())),
                                         px=("has_px", "sum")).to_string())
    print("build", round(time.time() - t0, 1), "s")
    return R


# ============================================================================================================ features
def design(x, grp, fam):
    """Pre-game feature matrix that predict_market.py can rebuild from a live request (no opener, no previous lines)."""
    L = x.L.to_numpy(float)
    aL = np.abs(L)
    cols = dict(
        zlog=logit(x.p_mod),
        dmod=np.clip(x.d_mod.to_numpy(float), -21, 21) / 7.0,
        zmkt=logit(x.p_mkt),
        early=x.early.to_numpy(float),
        post=x.post.to_numpy(float),
        neutral=x.neutral.to_numpy(float),
    )
    if fam == "SP":
        cols.update(
            homedog=((L > 0) & (x.neutral.to_numpy() == 0)).astype(float),
            aL=np.minimum(aL, 35) / 10.0,
            # P(cover) of the favourite side changes at key numbers: signed so that + favours the home side
            key=np.sign(-L) * np.isin(aL, [3, 7, 10, 14]),
            halfkey=np.sign(-L) * np.isin(aL, [2.5, 3.5, 6.5, 7.5]),
        )
    else:
        lvl = {"NFL": 44.0, "PRE": 37.0, "NCAA": 54.0}[grp]
        cols.update(Llev=(L - lvl) / 10.0)
    if grp == "NFL":
        if fam == "SP":
            cols.update(qbd=x.qb_delta_h.to_numpy() - x.qb_delta_a.to_numpy(),
                        qbn=x.qb_new_h.to_numpy() - x.qb_new_a.to_numpy(),
                        rest=np.clip(x.rest_h.to_numpy() - x.rest_a.to_numpy(), -7, 7) / 7.0,
                        divg=np.nan_to_num(x.div_game.to_numpy(float)))
        else:
            cols.update(qbs=x.qb_delta_h.to_numpy() + x.qb_delta_a.to_numpy(),
                        qbns=x.qb_new_h.to_numpy() + x.qb_new_a.to_numpy(),
                        wind=np.maximum(np.nan_to_num(x.wind.to_numpy(float), nan=8.0) - 8.0, 0.0) / 10.0,
                        cold=((np.nan_to_num(x.temp.to_numpy(float), nan=60.0) < 35)).astype(float),
                        indoor=x.indoor.to_numpy(float))
    if grp == "NCAA":
        th, ta = x.tier_h.to_numpy(), x.tier_a.to_numpy()
        if fam == "SP":
            cols.update(p5g5=np.sign(th - ta) * ((np.maximum(th, ta) == 2) & (np.minimum(th, ta) == 1)),
                        fbsfcs=np.sign(th - ta) * (np.minimum(th, ta) == 0) * (np.maximum(th, ta) >= 1),
                        confg=x.conf_game.to_numpy(float))
        else:
            cols.update(fcsg=(np.minimum(th, ta) == 0).astype(float),
                        p5p5=((th == 2) & (ta == 2)).astype(float))
    X = pd.DataFrame(cols)
    X = X.replace([np.inf, -np.inf], 0).fillna(0.0)
    if (X.zmkt == 0).all():
        X = X.drop(columns="zmkt")
    return X


# ============================================================================================================== models
def _lr(C_):
    from sklearn.linear_model import LogisticRegression
    return LogisticRegression(C=C_, max_iter=2000)


MODELS = ["raw", "mkt", "blend", "l2_0.003", "l2_0.03", "l2_0.3", "gbm"]


def fit_predict(name, Xtr, ytr, Xte, wtr=None):
    """Return P(A) on Xte; plus the fitted object (for export)."""
    if name == "raw":
        return sigm(Xte.zlog.to_numpy()), None
    if name == "mkt":
        return sigm(Xte.zmkt.to_numpy()) if "zmkt" in Xte else np.full(len(Xte), 0.5), None
    if name == "blend":
        cols = [c for c in ("zlog", "zmkt") if c in Xtr]
        m = _lr(1e6).fit(Xtr[cols].to_numpy(), ytr, sample_weight=wtr)
        return m.predict_proba(Xte[cols].to_numpy())[:, 1], dict(kind="logit", cols=cols, mu=[0.0] * len(cols),
                                                                  sd=[1.0] * len(cols), coef=m.coef_[0].tolist(),
                                                                  b0=float(m.intercept_[0]))
    if name.startswith("l2_"):
        C_ = float(name[3:])
        cols = list(Xtr.columns)
        mu, sd = Xtr.mean().to_numpy(), Xtr.std().replace(0, 1).to_numpy()
        m = _lr(C_).fit((Xtr.to_numpy() - mu) / sd, ytr, sample_weight=wtr)
        p = m.predict_proba((Xte.to_numpy() - mu) / sd)[:, 1]
        return p, dict(kind="logit", cols=cols, mu=mu.tolist(), sd=sd.tolist(), coef=m.coef_[0].tolist(),
                       b0=float(m.intercept_[0]))
    if name == "gbm":
        from sklearn.ensemble import HistGradientBoostingClassifier
        cols = list(Xtr.columns)
        mono = [1 if c in ("zlog", "dmod", "zmkt") else 0 for c in cols]
        m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.04, max_iter=150, min_samples_leaf=300,
                                           l2_regularization=2.0, monotonic_cst=mono, random_state=0)
        m.fit(Xtr.to_numpy(), ytr, sample_weight=wtr)
        return m.predict_proba(Xte.to_numpy())[:, 1], m
    raise ValueError(name)


# ========================================================================================================= evaluation
def nboot(n_units, test=False):
    """Resamples per interval: 1,000,000 for frozen test-year intervals; otherwise enough that resamples x units >= 1e6
    (and at least 20,000 resamples)."""
    return 1_000_000 if test else max(20_000, math.ceil(1e6 / max(n_units, 1)))


def boot_mean(vals, games, rng, B):
    vals, games = np.asarray(vals, float), np.asarray(games)
    ok = np.isfinite(vals)
    vals, games = vals[ok], games[ok]
    if len(vals) == 0:
        return (np.nan, np.nan, np.nan)
    ug, inv = np.unique(games, return_inverse=True)
    s = np.bincount(inv, weights=vals, minlength=len(ug))
    c = np.bincount(inv, minlength=len(ug)).astype(float)
    n = len(ug)
    out = np.empty(B)
    step = max(1, int(1.5e7 // n))
    for a in range(0, B, step):
        k = min(step, B - a)
        ix = rng.integers(0, n, (k, n), dtype=np.int32)
        out[a:a + k] = s[ix].sum(1) / c[ix].sum(1)
    DRAWS["n"] += B * n
    return (float(vals.mean()), float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975)))


def bet_table(x, pA, ev_min, price="close"):
    """Bets where the expected value at the price exceeds ev_min. price: 'close' (real closing price where known, else
    -110) or 'open' (opening line at -110; settled against the opening line)."""
    if price == "open":
        dA = dB = np.full(len(x), C.dec(-110.0))
        res = x.res_o.to_numpy()
    else:
        pxA, pxB = x.pxA.to_numpy(float), x.pxB.to_numpy(float)
        hp = np.isfinite(pxA) & np.isfinite(pxB) & (np.abs(pxA) >= 100) & (np.abs(pxB) >= 100)
        dA = np.where(hp, C.dec(np.where(hp, pxA, -110.0)), C.dec(-110.0))
        dB = np.where(hp, C.dec(np.where(hp, pxB, -110.0)), C.dec(-110.0))
        res = x.res.to_numpy()
    evA, evB = pA * dA - 1, (1 - pA) * dB - 1
    sideA = evA >= evB
    ev = np.where(sideA, evA, evB)
    sel = ev >= ev_min
    dd = np.where(sideA, dA, dB)
    win = np.where(sideA, res > 0, res < 0)
    ret = np.where(res == 0, 0.0, np.where(win, dd - 1, -1.0))
    pn = np.where(sideA, x.p_mkt.to_numpy(), 1 - x.p_mkt.to_numpy()) if price != "open" else np.full(len(x), 0.5)
    return pd.DataFrame(dict(row=x.row.to_numpy()[sel], ret=ret[sel], win=win[sel], push=(res == 0)[sel],
                             dec=dd[sel], pnull=pn[sel], sideA=sideA[sel]))


def summarize(b, rng, test=False, null=False):
    n = len(b)
    dec_ = b[~b.push]
    k, nd = int(dec_.win.sum()), len(dec_)
    lo, hi = C.wilson(k, nd) if nd else (np.nan, np.nan)
    out = dict(bets=n, decided=nd, hit=k / nd if nd else np.nan, hit_lo=lo, hit_hi=hi)
    if n:
        m, a, z = boot_mean(b.ret.to_numpy(), b.row.to_numpy(), rng, nboot(b.row.nunique(), test))
        out.update(roi=m, roi_lo=a, roi_hi=z, boot_resamples=nboot(b.row.nunique(), test))
    if null and nd:
        out["p_null_mc"] = mc_null(dec_, rng)
    return out


def mc_null(b, rng, S=1_000_000):
    """Monte Carlo p-value: share of 1,000,000 simulated bet sequences, with each bet winning at the market's
    de-margined probability, whose mean return is >= the observed one (decided bets only)."""
    obs = float(np.where(b.win, b.dec - 1, -1.0).mean())
    key = pd.DataFrame(dict(p=np.round(b.pnull.to_numpy(), 4), d=np.round(b.dec.to_numpy(), 4)))
    grp = key.groupby(["p", "d"]).size().reset_index(name="n")
    tot = np.zeros(S)
    for p, dd, nn in grp.itertuples(index=False):
        w = rng.binomial(int(nn), float(p), S)
        tot += w * dd - nn
        DRAWS["n"] += S * int(nn)
    sim = tot / len(b)
    return float((sim >= obs - 1e-12).mean())


def scores(y, p, pm_):
    p, pm_ = np.clip(p, 1e-6, 1 - 1e-6), np.clip(pm_, 1e-6, 1 - 1e-6)
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    llm = -(y * np.log(pm_) + (1 - y) * np.log(1 - pm_))
    return ll, llm, (p - y) ** 2, (pm_ - y) ** 2


# ================================================================================================= development (only)
SEGMENTS = [("NFL", "SP"), ("NFL", "TO"), ("NCAA", "SP"), ("NCAA", "TO")]
EVS = [0.0, 0.02, 0.05, 0.08]


def load_rows():
    R = pd.read_parquet(os.path.join(PRIV, "rows.parquet"))
    R["dev"] = R.date <= DEV_END
    R["test"] = (R.date >= TEST_START) & (R.date <= TEST_END)
    R["has_mod"] = np.isfinite(R.p_mod)  # walk-forward pmfs exist from the 2016 season (stage 3 needs 2013..Y-1)
    return R


def dev():
    """All choices on games dated <= 2022-12-31. Writes the frozen rule list."""
    R = load_rows()
    rng = np.random.default_rng(SEED)
    frozen = dict(created=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), dev_end=DEV_END, primary=[], opening=[],
                  bias=[], ml=[])
    rules_tried = 0
    model_rows, rule_rows = [], []
    for grp, fam in SEGMENTS:
        x = R[R.dev & R.has_mod & R.grp.eq(grp) & R.fam.eq(fam)].reset_index(drop=True)
        X = design(x, grp, fam)
        y = np.where(x.res > 0, 1.0, np.where(x.res < 0, 0.0, np.nan))
        out = {nm: np.full(len(x), np.nan) for nm in MODELS}
        for s in sorted(s for s in x.season.unique() if s >= DEV_SCORE_FROM):
            tr = (x.season < s).to_numpy() & np.isfinite(y)
            te = (x.season == s).to_numpy()
            for nm in MODELS:
                out[nm][te], _ = fit_predict(nm, X[tr], y[tr], X[te])
        sc = np.isfinite(out["raw"]) & np.isfinite(y)
        best = None
        for nm in MODELS:
            ll, llm, br, brm = scores(y[sc], out[nm][sc], x.p_mkt.to_numpy()[sc])
            dll = boot_mean(ll - llm, x.row.to_numpy()[sc], rng, nboot(sc.sum()))
            model_rows.append(dict(segment=f"{grp} {fam}", model=nm, n=int(sc.sum()), logloss=ll.mean(),
                                   logloss_mkt=llm.mean(), d_logloss=dll[0], d_lo=dll[1], d_hi=dll[2],
                                   brier=br.mean(), brier_mkt=brm.mean()))
            if nm != "mkt" and (best is None or ll.mean() < best[1]):
                best = (nm, ll.mean(), llm.mean())
            if nm == "mkt" and "zmkt" not in X:
                continue  # at -110 the market rule bets nothing
            for ev in EVS:
                rules_tried += 1
                b = bet_table(x[sc], out[nm][sc], ev)
                s_ = summarize(b, rng) if len(b) else dict(bets=0)
                rule_rows.append(dict(segment=f"{grp} {fam}", model=nm, ev_min=ev, **s_))
        # freeze: model = lowest development log loss (excluding the market itself); threshold = the best development
        # return among thresholds with >= 150 bets
        cand = [r for r in rule_rows if r["segment"] == f"{grp} {fam}" and r["model"] == best[0] and r.get("bets", 0) >= 150]
        ev_star = max(cand, key=lambda r: r["roi"])["ev_min"] if cand else 0.05
        frozen["primary"].append(dict(segment=f"{grp} {fam}", grp=grp, fam=fam, model=best[0], ev_min=ev_star,
                                      dev_logloss=best[1], dev_logloss_mkt=best[2],
                                      beats_market_in_dev=bool(best[1] < best[2])))
        print(grp, fam, "frozen", best, ev_star, flush=True)
    pd.DataFrame(model_rows).to_csv(os.path.join(RES, "market_dev_models.csv"), index=False)
    pd.DataFrame(rule_rows).to_csv(os.path.join(RES, "market_dev_rules.csv"), index=False)
    n_open = dev_opening(R, rng, frozen)
    n_ml = dev_ml(R, rng, frozen)
    n_bias = dev_bias(R, rng, frozen)
    frozen["rules_tried"] = dict(residual=rules_tried, opening=n_open, moneyline=n_ml, bias=n_bias,
                                 total=rules_tried + n_open + n_ml + n_bias)
    frozen["dev_draws"] = DRAWS["n"]
    json.dump(frozen, open(os.path.join(HERE, "frozen.json"), "w"), indent=1, default=float)
    print(json.dumps(frozen["rules_tried"]), "draws", DRAWS["n"])


# ------------------------------------------------------------------------------------------------ opening-line model
OPEN_FEATS = ["dmod_o", "aLo", "early", "homedog_o", "covd", "post", "tier"]


def open_design(x, fam):
    Lo = x.Lo.to_numpy(float)
    cols = dict(dmod_o=np.clip(x.d_mod_o.to_numpy(float), -21, 21), early=x.early.to_numpy(float),
                post=x.post.to_numpy(float))
    if fam == "SP":
        cols.update(aLo=np.abs(Lo), homedog_o=((Lo > 0) & (x.neutral.to_numpy() == 0)).astype(float),
                    covd=np.clip(np.nan_to_num(x.cov_h.to_numpy(float)) - np.nan_to_num(x.cov_a.to_numpy(float)), -28, 28),
                    tier=np.sign(x.tier_h.to_numpy() - x.tier_a.to_numpy()))
    else:
        cols.update(Llev=Lo, tsum=np.clip(np.nan_to_num(x.tres_h.to_numpy(float)) + np.nan_to_num(x.tres_a.to_numpy(float)),
                                           -40, 40))
    return pd.DataFrame(cols).fillna(0.0)


def _ridge_fit(X, y, alpha):
    mu, sd = X.mean(0), X.std(0)
    sd[sd == 0] = 1
    Z = (X - mu) / sd
    A = np.column_stack([np.ones(len(Z)), Z])
    P = np.eye(A.shape[1]) * alpha
    P[0, 0] = 0
    beta = np.linalg.solve(A.T @ A + P, A.T @ y)
    return dict(mu=mu.tolist(), sd=sd.tolist(), beta=beta.tolist())


def _ridge_pred(f, X):
    Z = (X - np.array(f["mu"])) / np.array(f["sd"])
    return np.column_stack([np.ones(len(Z)), Z]) @ np.array(f["beta"])


def open_bets(x, pred, rule, thr):
    """rule 'move': bet the side the predicted close-open move favours when |pred| >= thr points.
    rule 'disagree': bet the model's side against the opener when |model - opener| >= thr points. Settled vs opener."""
    sig = pred if rule == "move" else x.d_mod_o.to_numpy(float)
    # SP: move = close - open in home-handicap points; negative => home becomes more favoured => bet home (A)
    # TO: move > 0 => total goes up => bet over (A). disagree: d_mod_o > 0 => model above the opener => A
    if rule == "move":
        sideA = (sig < 0) if x.fam.iloc[0] == "SP" else (sig > 0)
    else:
        sideA = sig > 0
    sel = np.abs(sig) >= thr
    res = x.res_o.to_numpy()
    win = np.where(sideA, res > 0, res < 0)
    ret = np.where(res == 0, 0.0, np.where(win, C.dec(-110.0) - 1, -1.0))
    mv = (x.Loc - x.Lo).to_numpy(float)
    clv_pts = np.where(sideA, -mv, mv) if x.fam.iloc[0] == "SP" else np.where(sideA, mv, -mv)
    b = pd.DataFrame(dict(row=x.row.to_numpy(), ret=ret, win=win, push=res == 0, dec=C.dec(-110.0), pnull=0.5,
                          clv=clv_pts))[sel]
    return b


def dev_opening(R, rng, frozen):
    rows, n = [], 0
    for grp in ("NFL", "NCAA"):
        for fam in ("SP", "TO"):
            x = R[R.dev & R.grp.eq(grp) & R.fam.eq(fam) & R.Lo.notna() & R.Loc.notna()].reset_index(drop=True)
            X = open_design(x, fam).to_numpy(float)
            y = (x.Loc - x.Lo).to_numpy(float)
            preds = {a: np.full(len(x), np.nan) for a in (1.0, 30.0, 300.0)}
            for s in sorted(s for s in x.season.unique() if s >= x.season.min() + 2):
                tr, te = (x.season < s).to_numpy(), (x.season == s).to_numpy()
                if tr.sum() < 200:
                    continue
                for a in preds:
                    preds[a][te] = _ridge_pred(_ridge_fit(X[tr], y[tr], a), X[te])
            sc = np.isfinite(preds[1.0])
            for a, p in preds.items():
                mae0 = np.abs(y[sc]).mean()
                mae = np.abs(y[sc] - p[sc]).mean()
                for thr in (0.5, 1.0, 1.5):
                    n += 1
                    b = open_bets(x[sc], p[sc], "move", thr)
                    s_ = summarize(b, rng) if len(b) else dict(bets=0)
                    rows.append(dict(segment=f"{grp} {fam}", rule="move", alpha=a, thr=thr, move_mae=mae,
                                     move_mae_zero=mae0, clv_pos=float((b.clv > 0).mean()) if len(b) else np.nan,
                                     clv_pts=float(b.clv.mean()) if len(b) else np.nan, **s_))
            for k in ((3, 5, 7) if fam == "SP" else (3, 5, 7)):
                n += 1
                b = open_bets(x[sc], None, "disagree", k)
                s_ = summarize(b, rng) if len(b) else dict(bets=0)
                rows.append(dict(segment=f"{grp} {fam}", rule="disagree", alpha=np.nan, thr=k,
                                 clv_pos=float((b.clv > 0).mean()) if len(b) else np.nan,
                                 clv_pts=float(b.clv.mean()) if len(b) else np.nan, **s_))
            seg = [r for r in rows if r["segment"] == f"{grp} {fam}" and r.get("bets", 0) >= 150]
            if seg:
                bst = max(seg, key=lambda r: r["roi"])
                a_ = bst["alpha"] if bst["rule"] == "move" else 300.0
                f = _ridge_fit(X[np.isfinite(y)], y[np.isfinite(y)], a_)
                # calibration of P(side the move favours wins at the opener) on the forward-fold predictions
                sgn = -preds[a_][sc] if fam == "SP" else preds[a_][sc]
                ro = x.res_o.to_numpy()[sc]
                k_ = ro != 0
                from sklearn.linear_model import LogisticRegression
                cal = LogisticRegression(C=1e6, fit_intercept=False).fit(sgn[k_, None], (ro[k_] > 0).astype(float))
                f["cal_k"] = float(cal.coef_[0, 0])
                base = dict(segment=f"{grp} {fam}", grp=grp, fam=fam, fit=f)
                frozen["opening"].append(dict(base, rule=bst["rule"], alpha=bst["alpha"], thr=bst["thr"],
                                              dev_roi=bst["roi"], dev_bets=bst["bets"]))
                # reference rules (reported on the test years, not used for the verdict)
                for rr, th in (("move", 1.0), ("move", 1.5), ("disagree", 5), ("disagree", 7)):
                    if (rr, th) != (bst["rule"], bst["thr"]):
                        frozen.setdefault("opening_ref", []).append(dict(base, rule=rr, alpha=a_, thr=th))
    pd.DataFrame(rows).to_csv(os.path.join(RES, "market_dev_opening.csv"), index=False)
    return n


# --------------------------------------------------------------------------------------------- NFL moneyline (blend)
def ml_rows(R):
    x = R[R.grp.eq("NFL") & R.fam.eq("SP")].copy()
    ok = np.isfinite(devig(x.ml_home, x.ml_away))
    x = x[ok].copy()
    z = dict(np.load(os.path.join(M.PRIV, "folds/new.npz")))
    pm = z["pm"][x.row.to_numpy()]
    w, l = pm[:, M.MR > 0].sum(1), pm[:, M.MR < 0].sum(1)
    x["p_mod"] = w / (w + l)
    x["p_mkt"] = devig(x.ml_home, x.ml_away)
    x["pxA"], x["pxB"] = x.ml_home.astype(float), x.ml_away.astype(float)
    m = x.hs - x.as_
    x["res"] = np.sign(m)
    x = x[np.isfinite(x.p_mod) & np.isfinite(x.p_mkt)].copy()
    X = pd.DataFrame(dict(zlog=logit(x.p_mod), zmkt=logit(x.p_mkt))).reset_index(drop=True)
    return x.reset_index(drop=True), X


def dev_ml(R, rng, frozen):
    x, X = ml_rows(R)
    keep = x.dev.to_numpy()
    x, X = x[keep].reset_index(drop=True), X[keep].reset_index(drop=True)
    y = np.where(x.res > 0, 1.0, np.where(x.res < 0, 0.0, np.nan))
    names = ["mkt", "raw", "blend", "l2_0.03"]
    out = {nm: np.full(len(x), np.nan) for nm in names}
    for s in sorted(s for s in x.season.unique() if s >= DEV_SCORE_FROM):
        tr, te = (x.season < s).to_numpy() & np.isfinite(y), (x.season == s).to_numpy()
        for nm in names:
            out[nm][te], _ = fit_predict(nm, X[tr], y[tr], X[te])
    sc = np.isfinite(out["raw"]) & np.isfinite(y)
    rows, n, best = [], 0, None
    for nm in names:
        ll, llm, br, brm = scores(y[sc], out[nm][sc], x.p_mkt.to_numpy()[sc])
        if nm != "mkt" and (best is None or ll.mean() < best[1]):
            best = (nm, ll.mean(), llm.mean())
        for ev in EVS:
            n += 1
            b = bet_table(x[sc], out[nm][sc], ev)
            s_ = summarize(b, rng) if len(b) else dict(bets=0)
            rows.append(dict(segment="NFL ML", model=nm, ev_min=ev, logloss=ll.mean(), logloss_mkt=llm.mean(),
                             brier=br.mean(), brier_mkt=brm.mean(), **s_))
    pd.DataFrame(rows).to_csv(os.path.join(RES, "market_dev_ml.csv"), index=False)
    cand = [r for r in rows if r["model"] == best[0] and r.get("bets", 0) >= 150]
    ev_star = max(cand, key=lambda r: r["roi"])["ev_min"] if cand else 0.05
    frozen["ml"].append(dict(segment="NFL ML", model=best[0], ev_min=ev_star, dev_logloss=best[1],
                             dev_logloss_mkt=best[2], beats_market_in_dev=bool(best[1] < best[2])))
    return n


# ------------------------------------------------------------------------------------- pre-registered bias hypotheses
BIAS = [
    dict(id="B1", grp="NFL", fam="SP", why="home underdogs cover more than half (literature: home-dog effect)"),
    dict(id="B2", grp="NCAA", fam="SP", why="home underdogs, college"),
    dict(id="B3", grp="NFL", fam="TO", why="unders (totals shaded towards the popular over)"),
    dict(id="B4", grp="NCAA", fam="TO", why="unders, college"),
    dict(id="B5", grp="NFL", fam="SP", why="underdog getting exactly +3 or +7 (key numbers priced at -110)"),
    dict(id="B6", grp="NFL", fam="SP", why="early season (either team <= 3 games this season): fade the team whose "
                                            "previous game beat the spread by >= 10 points more (over-reaction)"),
    dict(id="B7", grp="NCAA", fam="SP", why="early season fade of the previous-game ATS winner (gap >= 14 points)"),
    dict(id="B8", grp="NFL", fam="TO", why="wind >= 15 mph at an outdoor kick-off: under"),
    dict(id="B9", grp="NCAA", fam="SP", why="talent gap: big underdogs (closing spread >= 21) cover"),
    dict(id="B10", grp="NCAA", fam="SP", why="talent gap: FBS v FCS games, back the FCS side"),
    dict(id="B11", grp="NFL", fam="ML", why="favourite-longshot bias: back moneyline favourites with no-vig p >= 0.70"),
    dict(id="B12", grp="NFL", fam="SP", why="divisional-game underdogs cover"),
]


def bias_select(x, bid):
    """Return (selected mask, sideA) for a pre-registered rule; directions fixed before looking at the data."""
    L = x.L.to_numpy(float)
    neutral = x.neutral.to_numpy() == 1
    if bid in ("B1", "B2"):
        return (L > 0) & ~neutral, np.ones(len(x), bool)
    if bid in ("B3", "B4"):
        return np.ones(len(x), bool), np.zeros(len(x), bool)
    if bid == "B5":
        aL = np.abs(L)
        return np.isin(aL, [3, 7]), L > 0  # back the dog: home if home is getting points
    if bid in ("B6", "B7"):
        gap = np.nan_to_num(x.cov_h.to_numpy(float)) - np.nan_to_num(x.cov_a.to_numpy(float))
        have = x.cov_h.notna().to_numpy() & x.cov_a.notna().to_numpy()
        early = np.maximum(x.n_h.to_numpy(), x.n_a.to_numpy()) <= 3
        thr = 10 if bid == "B6" else 14
        return have & early & (np.abs(gap) >= thr) & (x.n_h.to_numpy() >= 1) & (x.n_a.to_numpy() >= 1), gap < 0
    if bid == "B8":
        return (x.indoor.to_numpy() == 0) & (np.nan_to_num(x.wind.to_numpy(float)) >= 15), np.zeros(len(x), bool)
    if bid == "B9":
        return np.abs(L) >= 21, L > 0
    if bid == "B10":
        th, ta = x.tier_h.to_numpy(), x.tier_a.to_numpy()
        sel = (np.minimum(th, ta) == 0) & (np.maximum(th, ta) >= 1)
        return sel, th == 0
    if bid == "B12":
        return (np.nan_to_num(x.div_game.to_numpy(float)) == 1) & (L != 0), L > 0
    raise ValueError(bid)


def bias_bets(x, bid):
    if bid == "B11":
        sel = np.maximum(x.p_mkt, 1 - x.p_mkt).to_numpy() >= 0.70
        sideA = x.p_mkt.to_numpy() >= 0.5
    else:
        sel, sideA = bias_select(x, bid)
    pxA, pxB = x.pxA.to_numpy(float), x.pxB.to_numpy(float)
    hp = np.isfinite(pxA) & np.isfinite(pxB) & (np.abs(pxA) >= 100) & (np.abs(pxB) >= 100)
    dA = np.where(hp, C.dec(np.where(hp, pxA, -110.0)), C.dec(-110.0))
    dB = np.where(hp, C.dec(np.where(hp, pxB, -110.0)), C.dec(-110.0))
    res = x.res.to_numpy()
    win = np.where(sideA, res > 0, res < 0)
    dd = np.where(sideA, dA, dB)
    ret = np.where(res == 0, 0.0, np.where(win, dd - 1, -1.0))
    pn = np.where(sideA, x.p_mkt.to_numpy(), 1 - x.p_mkt.to_numpy())
    return pd.DataFrame(dict(row=x.row.to_numpy(), ret=ret, win=win, push=res == 0, dec=dd, pnull=pn))[sel]


def dev_bias(R, rng, frozen):
    rows = []
    mlx, _ = ml_rows(R)
    for b in BIAS:
        x = mlx[mlx.dev] if b["fam"] == "ML" else R[R.dev & R.grp.eq(b["grp"]) & R.fam.eq(b["fam"])]
        bt = bias_bets(x.reset_index(drop=True), b["id"])
        s_ = summarize(bt, rng) if len(bt) else dict(bets=0)
        rows.append(dict(id=b["id"], segment=f"{b['grp']} {b['fam']}", hypothesis=b["why"], **s_))
        frozen["bias"].append(dict(id=b["id"], grp=b["grp"], fam=b["fam"], why=b["why"]))
    pd.DataFrame(rows).to_csv(os.path.join(RES, "market_dev_bias.csv"), index=False)
    return len(BIAS)


# ========================================================================================================= test (once)
def _summ_job(args):
    name, b, seed, null = args
    os.environ["OMP_NUM_THREADS"] = "1"
    rng = np.random.default_rng(seed)
    DRAWS["n"] = 0
    out = summarize(b, rng, test=True, null=null) if len(b) else dict(bets=0)
    extra = {}
    if "clv" in b and len(b):
        extra = dict(clv_pos=float((b.clv > 0).mean()), clv_pts=float(b.clv.mean()))
    return name, {**out, **extra}, DRAWS["n"]


def _ll_job(args):
    name, y, p, pm_, games, seed = args
    rng = np.random.default_rng(seed)
    DRAWS["n"] = 0
    ll, llm, br, brm = scores(y, p, pm_)
    d1 = boot_mean(ll - llm, games, rng, 1_000_000)
    d2 = boot_mean(br - brm, games, rng, 1_000_000)
    return name, dict(n=len(y), logloss=ll.mean(), logloss_mkt=llm.mean(), d_logloss=d1[0], d_logloss_lo=d1[1],
                      d_logloss_hi=d1[2], brier=br.mean(), brier_mkt=brm.mean(), d_brier=d2[0], d_brier_lo=d2[1],
                      d_brier_hi=d2[2]), DRAWS["n"]


def frozen_fit(R, grp, fam, model):
    x = R[R.dev & R.has_mod & R.grp.eq(grp) & R.fam.eq(fam)].reset_index(drop=True)
    X = design(x, grp, fam)
    y = np.where(x.res > 0, 1.0, np.where(x.res < 0, 0.0, np.nan))
    ok = np.isfinite(y)
    return X.columns.tolist(), X[ok], y[ok]


def test():
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    assert os.path.exists(os.path.join(HERE, "frozen.json"))
    marker = os.path.join(PRIV, "TEST_TOUCHED")
    if os.path.exists(marker) and "--again" not in sys.argv:
        raise SystemExit("test years already evaluated once (see %s); rerun only with --again to reproduce" % marker)
    open(marker, "w").write(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()) + "\n")
    R = load_rows()
    jobs, lljobs, meta = [], [], {}
    seed = SEED + 7
    for f in fz["primary"]:
        cols, Xtr, ytr = frozen_fit(R, f["grp"], f["fam"], f["model"])
        x = R[R.test & R.has_mod & R.grp.eq(f["grp"]) & R.fam.eq(f["fam"])].reset_index(drop=True)
        Xte = design(x, f["grp"], f["fam"]).reindex(columns=cols, fill_value=0.0)
        p, _ = fit_predict(f["model"], Xtr, ytr, Xte)
        y = np.where(x.res > 0, 1.0, np.where(x.res < 0, 0.0, np.nan))
        ok = np.isfinite(y)
        seed += 1
        lljobs.append((f"primary {f['segment']} {f['model']}", y[ok], p[ok], x.p_mkt.to_numpy()[ok],
                       x.row.to_numpy()[ok], seed))
        for ev in sorted(set([f["ev_min"]] + [0.0])):
            nm = f"primary {f['segment']} {f['model']} ev>={ev}" + ("" if ev == f["ev_min"] else " (reference)")
            seed += 1
            jobs.append((nm, bet_table(x, p, ev), seed, True))
            meta[nm] = dict(kind="primary" if ev == f["ev_min"] else "reference", segment=f["segment"],
                            seasons=f"{x.season.min()}-{x.season.max()}" if len(x) else "")
        # by competition for the NCAA segment
        if f["grp"] == "NCAA":
            for comp in ("NCAA FBS", "NCAA FCS"):
                m = x.comp.eq(comp).to_numpy()
                nm = f"primary {f['segment']} {f['model']} ev>={f['ev_min']} [{comp}]"
                seed += 1
                jobs.append((nm, bet_table(x[m], p[m], f["ev_min"]), seed, False))
                meta[nm] = dict(kind="breakdown", segment=f["segment"])
    for f in fz["opening"] + fz.get("opening_ref", []):
        ref = "dev_roi" not in f
        x = R[R.test & R.grp.eq(f["grp"]) & R.fam.eq(f["fam"]) & R.Lo.notna() & R.Loc.notna()].reset_index(drop=True)
        nm = f"opening {f['segment']} {f['rule']} thr {f['thr']}" + (" (reference)" if ref else "")
        meta[nm] = dict(kind="reference" if ref else "opening", segment=f["segment"])
        if len(x) == 0:
            meta[nm]["note"] = "no opening lines in the test years"
            jobs.append((nm, pd.DataFrame(), 0, False))
            continue
        pred = _ridge_pred(f["fit"], open_design(x, f["fam"]).to_numpy(float)) if f["rule"] == "move" else None
        seed += 1
        jobs.append((nm, open_bets(x, pred, f["rule"], f["thr"]), seed, True))
    mlx, MX = ml_rows(R)
    for f in fz["ml"]:
        tr = mlx.dev.to_numpy()
        y = np.where(mlx.res > 0, 1.0, np.where(mlx.res < 0, 0.0, np.nan))
        ok = tr & np.isfinite(y)
        te = mlx.test.to_numpy()
        p, _ = fit_predict(f["model"], MX[ok], y[ok], MX[te])
        x = mlx[te].reset_index(drop=True)
        yy = y[te]
        k = np.isfinite(yy)
        seed += 1
        lljobs.append((f"moneyline NFL {f['model']}", yy[k], p[k], x.p_mkt.to_numpy()[k], x.row.to_numpy()[k], seed))
        nm = f"moneyline NFL {f['model']} ev>={f['ev_min']}"
        seed += 1
        jobs.append((nm, bet_table(x, p, f["ev_min"]), seed, True))
        meta[nm] = dict(kind="primary", segment="NFL ML")
    for b in fz["bias"]:
        x = mlx[mlx.test] if b["fam"] == "ML" else R[R.test & R.grp.eq(b["grp"]) & R.fam.eq(b["fam"])]
        nm = f"bias {b['id']} {b['grp']} {b['fam']}: {b['why']}"
        seed += 1
        jobs.append((nm, bias_bets(x.reset_index(drop=True), b["id"]), seed, True))
        meta[nm] = dict(kind="bias", segment=f"{b['grp']} {b['fam']}")
    total = 0
    rows = []
    with Pool(2) as pool:
        for nm, s_, dr in pool.imap(_summ_job, jobs):
            total += dr
            rows.append(dict(rule=nm, **meta[nm], **s_))
            print(nm, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in s_.items()}, flush=True)
        llrows = []
        for nm, s_, dr in pool.imap(_ll_job, lljobs):
            total += dr
            llrows.append(dict(model=nm, **s_))
            print(nm, s_, flush=True)
    T = pd.DataFrame(rows)
    k = int((T.kind.isin(["primary", "opening", "bias"]) & T.bets.fillna(0).gt(0)).sum())
    T["bonferroni_p"] = np.minimum(T.get("p_null_mc", np.nan) * max(k, 1), 1.0)
    T.to_csv(os.path.join(RES, "market_test.csv"), index=False)
    pd.DataFrame(llrows).to_csv(os.path.join(RES, "market_test_scores.csv"), index=False)
    json.dump(dict(test_draws=total, frozen_rules_tested=k, run=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())),
              open(os.path.join(RES, "market_test_draws.json"), "w"), indent=1)
    print("test draws", total)


# ====================================================================================== descriptive breakdown (no choices)
def breakdown():
    """By-season split of the frozen opening-line rules and the NCAA totals model on the test years, and the same
    opening-line bets settled at the closing line. Descriptive only: no rule, threshold or fit is changed."""
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    R = load_rows()
    rng = np.random.default_rng(SEED + 99)
    rows = []
    for f in fz["opening"]:
        x = R[R.test & R.grp.eq(f["grp"]) & R.fam.eq(f["fam"]) & R.Lo.notna() & R.Loc.notna()].reset_index(drop=True)
        if len(x) == 0:
            continue
        pred = _ridge_pred(f["fit"], open_design(x, f["fam"]).to_numpy(float))
        b = open_bets(x, pred, f["rule"], f["thr"])
        keep = b.index.to_numpy()
        # the same side settled at the (median) closing line instead of the opener
        side_close = []
        for i, r_ in zip(keep, b.itertuples()):
            res = x.res.iat[i]
            sa = (pred[i] < 0) if f["fam"] == "SP" else (pred[i] > 0)
            side_close.append(0.0 if res == 0 else (C.dec(-110.0) - 1 if (res > 0) == sa else -1.0))
        b = b.assign(ret_close=side_close, season=x.season.to_numpy()[keep], src=x.open_src.to_numpy()[keep])
        for key, g in [("all", b)] + [(str(s_), g) for s_, g in b.groupby("season")] + \
                      [("book " + str(s_), g) for s_, g in b.groupby("src")]:
            s_ = summarize(g, rng)
            c_ = boot_mean(g.ret_close.to_numpy(), g.row.to_numpy(), rng, nboot(g.row.nunique()))
            rows.append(dict(rule=f"opening {f['segment']} {f['rule']} thr {f['thr']}", split=key, **s_,
                             clv_pos=float((g.clv > 0).mean()), clv_pts=float(g.clv.mean()),
                             roi_if_bet_at_close=c_[0], roi_close_lo=c_[1], roi_close_hi=c_[2]))
    for f in fz["primary"]:
        if f["segment"] != "NCAA TO":
            continue
        cols, Xtr, ytr = frozen_fit(R, f["grp"], f["fam"], f["model"])
        x = R[R.test & R.has_mod & R.grp.eq(f["grp"]) & R.fam.eq(f["fam"])].reset_index(drop=True)
        p, _ = fit_predict(f["model"], Xtr, ytr, design(x, f["grp"], f["fam"]).reindex(columns=cols, fill_value=0.0))
        for ev in (0.0, f["ev_min"]):
            b = bet_table(x, p, ev).merge(x[["row", "season", "post", "comp"]], on="row")
            for key, g in [("all", b)] + [(str(s_), g) for s_, g in b.groupby("season")] + \
                          [("postseason" if k_ else "regular season", g) for k_, g in b.groupby("post")] + \
                          [(c_, g) for c_, g in b.groupby("comp")] + [("over" if k_ else "under", g) for k_, g in b.groupby("sideA")]:
                rows.append(dict(rule=f"primary NCAA TO {f['model']} ev>={ev}", split=key, **summarize(g, rng)))
    pd.DataFrame(rows).to_csv(os.path.join(RES, "market_test_breakdown.csv"), index=False)
    print(pd.DataFrame(rows).round(3).to_string())
    print("draws", DRAWS["n"])


# =============================================================================================================== export
def export():
    """Development-year fits of the frozen models (the ones tested on 2023-2026), for predict_market.py."""
    fz = json.load(open(os.path.join(HERE, "frozen.json")))
    R = load_rows()
    out = dict(created=time.strftime("%Y-%m-%d", time.gmtime()), fitted_on=f"games dated 2016 .. {DEV_END} "
               "(walk-forward model probabilities start with the 2016 season)", segments={}, moneyline={}, opening={})
    for f in fz["primary"]:
        cols, Xtr, ytr = frozen_fit(R, f["grp"], f["fam"], f["model"])
        nm = f["model"] if f["model"] != "gbm" else "l2_0.03"  # predict_market exports logistic fits only
        _, obj = fit_predict(nm, Xtr, ytr, Xtr.iloc[:5])
        out["segments"][f"{f['grp']} {f['fam']}"] = dict(model=nm, frozen_model=f["model"], ev_min=f["ev_min"],
                                                        fit=obj, beats_market_in_dev=f["beats_market_in_dev"])
    mlx, MX = ml_rows(R)
    y = np.where(mlx.res > 0, 1.0, np.where(mlx.res < 0, 0.0, np.nan))
    ok = mlx.dev.to_numpy() & np.isfinite(y)
    for f in fz["ml"]:
        _, obj = fit_predict(f["model"], MX[ok], y[ok], MX.iloc[:5])
        out["moneyline"]["NFL"] = dict(model=f["model"], ev_min=f["ev_min"], fit=obj,
                                       beats_market_in_dev=f["beats_market_in_dev"])
    for f in fz["opening"]:
        out["opening"][f["segment"]] = dict(rule=f["rule"], thr=f["thr"], fit=f["fit"],
                                            feats=list(open_design(R.head(3).assign(fam=f["fam"]), f["fam"]).columns))
    p = os.path.join(RES, "market_test.csv")
    if os.path.exists(p):
        T = pd.read_csv(p)
        out["test_beats_book"] = {r.rule: bool(r.roi_lo > 0) for r in T[T.kind.isin(["primary", "opening", "bias"])].itertuples()
                                  if r.bets > 0}
    json.dump(out, open(os.path.join(PAR, "market_params.json"), "w"), indent=1)
    print(json.dumps(out, indent=1)[:2500])


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore", category=FutureWarning)
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    dict(build=build, dev=dev, test=test, export=export, breakdown=breakdown)[cmd]()
