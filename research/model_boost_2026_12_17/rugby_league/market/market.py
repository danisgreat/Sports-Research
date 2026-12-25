"""Market-anchored rugby league models (NRL + NRLW, Betfair exchange ladders), 18 December 2026.

    python market.py build    # private event table: ladders at 60 / 30 / 1 minute before start, model pmfs, features
    python market.py run      # development fits and rule choices, ONE test pass, results/*.csv, params_market.json
    python market.py          # both

Owner decisions (typed 18 Dec 2026, "Sure" to both): historical closing lines may be used to test models, and
bookmaker lines / prices may be model INPUTS. So here the market's own probability is the starting point and only the
residual is modelled (MARKET_SPEC.md).

Data. Betfair's free "Sports and Racing CSV files" (NRL 2021-2026, NRLW 2021-2025), already downloaded privately by
../closing.py into ~/sports_private_data/model_boost_2026_12_17/rugby_league/closing/raw/ (receipts there). Each
runner of the Handicap and Total Points ladders has best back / lay prices 60, 30 and 1 minute before the scheduled
start. For each time the ladder gives a fair market median ("fair line") and the half-point line nearest it, with the
de-margined probability and the back prices (../closing.py `_ladder`, reused). The 60-minute ladder plays the
opener, the 1-minute ladder the close. Model forecasts are the walk-forward fold predictions of the score model
(validate.py final_forecasts.npz: settings chosen on earlier years, team state from earlier days).

Split. Priced data start in 2021, so the development set is the first 60% of priced events by date (MARKET_SPEC.md);
everything later is the test set, touched once with frozen models and frozen bet rules.
Raw prices and the per-game joined table stay private (~/sports_private_data/.../rugby_league/market/); the
repository gets aggregates and fitted coefficients only.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
sys.path.insert(0, str(PARENT))

import closing as C  # noqa: E402  (ladder, matching and alias code of the closing-line test)

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_league"
MDIR = PRIV / "market"
RES = HERE / "results"
COMMISSION = 0.05
TIMES = (60, 30, 1)
DEV_FRAC = 0.60
NBOOT = 20000
SEED = 17
LOG = []          # every model / rule tried (the multiple-comparison count)


# ------------------------------------------------------------------ 1. ladders at 60 / 30 / 1 minute
def load_raw() -> pd.DataFrame:
    cols = ["EVENT_DATE", "PATH", "EVENT_ID", "MARKET_NAME", "MARKET_ID", "RUNNER_NAME", "HANDICAP", "IS_WINNER",
            "HOME_SCORE", "AWAY_SCORE", "TOTAL_MATCHED_VOLUME", "LAST_PREPLAY_PRICE"]
    for t in TIMES:
        cols += [f"BEST_BACK_PRICE_{t}_MIN_PRIOR", f"BEST_LAY_PRICE_{t}_MIN_PRIOR", f"MATCHED_VOLUME_{t}_MIN_PRIOR"]
    parts = []
    for f in sorted(C.RAW.glob("NRL*_All_Markets.csv")):
        d = pd.read_csv(f, encoding="utf-8-sig", usecols=cols, low_memory=False)
        d = d[d.MARKET_NAME.isin(C.MARKETS)].copy()
        d["file"] = f.stem
        parts.append(d)
    d = pd.concat(parts, ignore_index=True)
    d = d.drop_duplicates(["EVENT_ID", "MARKET_ID", "RUNNER_NAME", "HANDICAP"])
    d["PATH"] = d.PATH.astype(str).str.strip()
    d["comp"] = d.PATH.str.split("/").str[0].str.strip()
    return d


def _quote_t(e: pd.DataFrame, t: int):
    b = e[f"BEST_BACK_PRICE_{t}_MIN_PRIOR"].to_numpy(float)
    l = e[f"BEST_LAY_PRICE_{t}_MIN_PRIOR"].to_numpy(float)
    if t == 1:   # the closing-line test's rule: tight mid, else last traded price with volume
        return C.quote(b, l, e.LAST_PREPLAY_PRICE.to_numpy(float), e.TOTAL_MATCHED_VOLUME.to_numpy(float))
    nan = np.full(len(b), np.nan)
    return C.quote(b, l, nan, nan)   # earlier times: tight two-sided quotes only


def events_t(d: pd.DataFrame) -> pd.DataFrame:
    out = []
    for eid, e in d.groupby("EVENT_ID", sort=False):
        path, comp = e.PATH.iloc[0], e.comp.iloc[0]
        body = path.split("/", 1)[1] if "/" in path else ""
        if " v " not in body or "same game" in body.lower():
            continue
        hn, an = [x.strip() for x in body.split(" v ", 1)]
        kh, ka = C.team_key(hn, comp), C.team_key(an, comp)
        rec = dict(event_id=int(eid), comp=comp, file=e.file.iloc[0], bf_date=str(e.EVENT_DATE.iloc[0])[:10],
                   bf_home=hn, bf_away=an, key_home=kh, key_away=ka,
                   bf_home_score=e.HOME_SCORE.iloc[0], bf_away_score=e.AWAY_SCORE.iloc[0])
        rk = np.array([C.team_key(r, comp) for r in e.RUNNER_NAME])
        e = e.assign(is_home=(rk == kh), is_away=(rk == ka))
        for t in TIMES:
            q, price = _quote_t(e, t)
            et = e.assign(q=q, price=price)
            hc = et[et.MARKET_NAME.eq("Handicap") & (et.is_home | et.is_away)]
            if len(hc) and kh and ka and kh != ka:
                hh = np.where(hc.is_home, hc.HANDICAP, -hc.HANDICAP)
                tab = pd.DataFrame(dict(h=hh, home=hc.is_home.to_numpy(), q=hc.q.to_numpy(),
                                        price=hc.price.to_numpy(), won=hc.IS_WINNER.to_numpy()))
                r = C._ladder(tab, "home", "hc")
                rec.update({f"{k}_{t}": v for k, v in r.items()})
            tp = et[et.MARKET_NAME.eq("Total Points") & et.RUNNER_NAME.isin(["Over", "Under"])]
            if len(tp):
                tab = pd.DataFrame(dict(h=tp.HANDICAP.to_numpy(float), home=tp.RUNNER_NAME.eq("Over").to_numpy(),
                                        q=tp.q.to_numpy(), price=tp.price.to_numpy(), won=tp.IS_WINNER.to_numpy()))
                r = C._ladder(tab, "over", "tot", increasing=False, scale=13.0)
                rec.update({f"{k}_{t}": v for k, v in r.items()})
            hth = et[et.MARKET_NAME.eq("Head To Head") & (et.is_home | et.is_away)]
            if len(hth) >= 2 and hth.is_home.any() and hth.is_away.any():
                qh, qa = hth[hth.is_home].q.iloc[0], hth[hth.is_away].q.iloc[0]
                if np.isfinite(qh) and np.isfinite(qa):
                    rec.update({f"h2h_fair_home_{t}": qh / (qh + qa), f"h2h_over_round_{t}": qh + qa,
                                f"h2h_price_home_{t}": hth[hth.is_home].price.iloc[0],
                                f"h2h_price_away_{t}": hth[hth.is_away].price.iloc[0]})
        out.append(rec)
    return pd.DataFrame(out)


# ------------------------------------------------------------------ 2. model pmfs and pre-game features
def model_pmfs(ev: pd.DataFrame, g, F, V, model):
    """Walk-forward margin pmf (Betfair-home orientation, over model.MGRID) and total pmf per matched event."""
    settings, rows, PM, PT = {}, [], [], []
    for r in ev[ev.g_index >= 0].itertuples():
        i = int(r.g_index)
        Y = int(g.at[i, "year"])
        pool = g.at[i, "pool"]
        if Y not in settings:
            settings[Y] = V.dist_settings(g, F["m"], F["t"], Y)
        st, lumps = settings[Y]
        s = st[pool]
        mu_m, mu_t = float(F["m"][i]), float(F["t"][i])
        sdm, sdt = V.sd_for(s, np.array([mu_m]), np.array([mu_t]), None)
        lm, _ = lumps["W" if pool in V.WOMEN else "M"]
        Pm = model.pmf(np.array([mu_m]), sdm, model.MGRID, lm)[0]
        Pt = V.mixture_totals(Pm[None, :], [mu_m], [mu_t], sdm, sdt, s)[0]
        swap = model.canon(r.key_home) != g.at[i, "home"]
        if swap:
            Pm = Pm[::-1]           # MGRID is symmetric: reversing gives the Betfair-home margin
        sg = -1 if swap else 1
        rows.append(dict(event_id=r.event_id, k=len(rows), season=Y, pool=pool, date=g.at[i, "date"], day=int(g.at[i, "day"]),
                         swap=bool(swap), is_final=bool(g.at[i, "is_final"]), round=str(g.at[i, "round"]),
                         actual_margin=float(g.at[i, "margin"]) * sg, actual_total=float(g.at[i, "total"]),
                         model_m=mu_m * sg, model_t=mu_t, model_sdm=float(np.ravel(sdm)[0]),
                         model_sdt=float(np.ravel(sdt)[0]),
                         home_tkey=g.at[i, "away" if swap else "home"], away_tkey=g.at[i, "home" if swap else "away"]))
        PM.append(Pm.astype(np.float32))
        PT.append(np.asarray(Pt, dtype=np.float32))
    return pd.DataFrame(rows), np.array(PM), np.array(PT)


def pregame_features(T: pd.DataFrame, g: pd.DataFrame) -> pd.DataFrame:
    """Rest days (days since each team's previous game in any table competition), State of Origin window (an Origin
    game of the same sex within 3 days either side), early season (team's 1st-3rd game of the season), final.
    All are known before kick-off: fixture dates are published weeks ahead."""
    last = {}
    rest = {}
    nth = {}
    seen = {}
    gs = g.sort_values(["day", "match_id"])
    for r in gs.itertuples():
        for side, k in (("h", r.home), ("a", r.away)):
            prev = last.get(k)
            rest[(r.Index, side)] = (r.day - prev) if prev is not None else np.nan
            ks = (k, r.year, r.pool)
            nth[(r.Index, side)] = seen.get(ks, 0) + 1
        for k in (r.home, r.away):
            last[k] = r.day
            ks = (k, r.year, r.pool)
            seen[ks] = seen.get(ks, 0) + 1
    org_m = np.sort(g.loc[g.pool.eq("ORIGIN"), "day"].to_numpy())
    org_w = np.sort(g.loc[g.pool.eq("W_ORIGIN"), "day"].to_numpy())
    out = []
    for r in T.itertuples():
        i = r.g_index
        hs, as_ = ("a", "h") if r.swap else ("h", "a")
        rh, ra = rest.get((i, hs), np.nan), rest.get((i, as_), np.nan)
        od = org_w if r.pool == "NRLW" else org_m
        near = bool(len(od) and np.min(np.abs(od - r.day)) <= 3)
        early = min(nth.get((i, "h"), 99), nth.get((i, "a"), 99)) <= 3
        out.append(dict(event_id=r.event_id, rest_home=rh, rest_away=ra,
                        rest_diff=np.clip(np.nan_to_num(rh, nan=7) - np.nan_to_num(ra, nan=7), -7, 7),
                        short_turn=float(min(np.nan_to_num(rh, nan=7), np.nan_to_num(ra, nan=7)) <= 5),
                        origin=float(near), early=float(early)))
    return pd.DataFrame(out)


def build():
    import model
    g, F, V, _ = C.model_frame()
    MDIR.mkdir(parents=True, exist_ok=True)
    cache = MDIR / "stage1_private.pkl"
    if cache.exists():
        ev, T, PM, PT = pd.read_pickle(cache)
    else:
        d = load_raw()
        ev = events_t(d)
        ev = C.match(ev, g)
        T, PM, PT = model_pmfs(ev, g, F, V, model)
        pd.to_pickle((ev, T, PM, PT), cache)
    T = ev.merge(T, on="event_id", how="inner")
    T = T.merge(pregame_features(T, g), on="event_id", how="left")
    T = T.sort_values(["day", "event_id"]).reset_index(drop=True)
    idx = T.k.to_numpy()
    MDIR.mkdir(parents=True, exist_ok=True)
    T.to_csv(MDIR / "events_private.csv", index=False)
    np.savez_compressed(MDIR / "pmfs_private.npz", PM=PM[idx], PT=PT[idx], MGRID=model.MGRID, TGRID=model.TGRID)
    print("events", len(ev), "matched", int((ev.g_index >= 0).sum()), "table", len(T))
    for t in TIMES:
        print(t, "hc", int(T[f"hc_line_{t}"].notna().sum()) if f"hc_line_{t}" in T else 0,
              "tot", int(T[f"tot_line_{t}"].notna().sum()) if f"tot_line_{t}" in T else 0,
              "h2h", int(T[f"h2h_fair_home_{t}"].notna().sum()) if f"h2h_fair_home_{t}" in T else 0)


# ------------------------------------------------------------------ 3. long table: one row per (event, family, time)
def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def load_built():
    T = pd.read_csv(MDIR / "events_private.csv")
    Z = np.load(MDIR / "pmfs_private.npz")
    return T, Z["PM"].astype(float), Z["PT"].astype(float), Z["MGRID"], Z["TGRID"]


def norm_cdf(x):
    from scipy.stats import norm
    return norm.cdf(x)


def family_rows(T, PM, PT, MG, TG, fam: str, t: int) -> pd.DataFrame:
    """Rows for the first side (home covers / over) at the time-t line, with the 1-minute fair line for CLV."""
    tag = "hc" if fam == "HANDICAP" else "tot"
    first = "home" if fam == "HANDICAP" else "over"
    L = T[f"{tag}_line_{t}"].to_numpy(float)
    ok = np.isfinite(L)
    R = pd.DataFrame(dict(event_id=T.event_id, comp=T.comp, season=T.season, day=T.day, date=T.date,
                          line=L, p_mkt=T[f"{tag}_fair_p_{first}_{t}"], fair=T[f"{tag}_fair_line_{t}"],
                          price_a=T[f"{tag}_price_{first}_{t}"], price_b=T[f"{tag}_price_other_{t}"],
                          fair_close=T.get(f"{tag}_fair_line_1"), fair_60=T.get(f"{tag}_fair_line_60")))
    if fam == "HANDICAP":
        out = T.actual_margin.to_numpy() + np.nan_to_num(L)
        R["y"] = np.where(out > 0, 1.0, np.where(out < 0, 0.0, np.nan))
        p_mod = np.array([PM[k][MG + L[k] > 0].sum() / max(1 - PM[k][MG + L[k] == 0].sum(), 1e-9) if ok[k] else np.nan
                          for k in range(len(T))])
        # projection gap in points, toward the first side: model expected home margin vs market's fair home margin
        R["gap"] = T.model_m.to_numpy() - (-R.fair.to_numpy())
        R["sd"] = T.model_sdm.to_numpy()
        R["absline"] = np.abs(L)
        R["fav"] = np.where(L < 0, 1.0, np.where(L > 0, -1.0, 0.0))      # +1: home (first side) is the favourite
        # market move 60 -> 1 in the first side's favour (points): the fair home line falling = home more fancied
        R["move"] = -(R.fair_close - R.fair_60)
        R["rest"] = T.rest_diff.to_numpy()
    else:
        out = T.actual_total.to_numpy() - np.nan_to_num(L)
        R["y"] = np.where(out > 0, 1.0, np.where(out < 0, 0.0, np.nan))
        p_mod = np.array([PT[k][TG > L[k]].sum() / max(1 - PT[k][TG == L[k]].sum(), 1e-9) if ok[k] else np.nan
                          for k in range(len(T))])
        R["gap"] = T.model_t.to_numpy() - R.fair.to_numpy()
        R["sd"] = T.model_sdt.to_numpy()
        R["absline"] = L
        R["fav"] = 0.0
        R["move"] = R.fair_close - R.fair_60
        R["rest"] = 0.0
    R["p_mod"] = p_mod
    R["short_turn"] = T.short_turn.to_numpy()
    R["origin"] = T.origin.to_numpy()
    R["early"] = T.early.to_numpy()
    R["final"] = T.is_final.astype(float).to_numpy()
    R["nrlw"] = (T.comp == "NRLW").astype(float).to_numpy()
    R["family"], R["t"] = fam, t
    R = R[ok & np.isfinite(R.y) & np.isfinite(R.p_mkt)].reset_index(drop=True)
    return R


def h2h_rows(T, PM, MG, t: int = 1) -> pd.DataFrame:
    ok = T[f"h2h_fair_home_{t}"].notna().to_numpy()
    pw = np.array([PM[k][MG > 0].sum() / max(PM[k][MG != 0].sum(), 1e-9) for k in range(len(T))])
    R = pd.DataFrame(dict(event_id=T.event_id, comp=T.comp, season=T.season, day=T.day, date=T.date,
                          p_mkt=T[f"h2h_fair_home_{t}"], price_a=T[f"h2h_price_home_{t}"],
                          price_b=T[f"h2h_price_away_{t}"], p_mod=pw,
                          y=np.where(T.actual_margin > 0, 1.0, np.where(T.actual_margin < 0, 0.0, np.nan)),
                          rest=T.rest_diff, short_turn=T.short_turn, origin=T.origin, early=T.early,
                          final=T.is_final.astype(float), nrlw=(T.comp == "NRLW").astype(float)))
    R["gap"] = 0.0
    R["sd"] = 1.0
    R["absline"] = np.abs(logit(R.p_mkt))
    R["fav"] = np.where(R.p_mkt > 0.5, 1.0, -1.0)
    m60 = T.get(f"h2h_fair_home_60")
    R["move"] = (logit(R.p_mkt) - logit(m60)) if m60 is not None else 0.0
    R["move"] = R["move"].fillna(0.0)
    R["family"], R["t"] = "WINNER", t
    R = R[ok & np.isfinite(R.y)].reset_index(drop=True)
    return R


# ------------------------------------------------------------------ 4. models
FEATS = {"blend": [], "blend+gap": ["gapz"], "blend+x": ["gapz", "absline_s", "fav", "move_s", "rest_s",
                                                         "short_turn", "origin", "early", "final", "nrlw"]}


def design(R: pd.DataFrame, feats: list[str]) -> np.ndarray:
    R = R.copy()
    R["gapz"] = np.clip(R.gap / R.sd, -1.5, 1.5)
    R["absline_s"] = R.absline / 20.0
    R["move_s"] = np.clip(R.move.fillna(0.0), -6, 6) / 4.0
    R["rest_s"] = R.rest.fillna(0.0) / 7.0
    cols = [logit(R.p_mkt), logit(R.p_mod)] + [R[f].to_numpy(float) for f in feats]
    return np.column_stack(cols)


def fit_logit(X, y, C_=1.0, offset=None):
    """L2 logistic regression (intercept unpenalised) by Newton steps; offset optional."""
    n, k = X.shape
    Xa = np.column_stack([np.ones(n), X])
    w = np.zeros(k + 1)
    off = np.zeros(n) if offset is None else offset
    lam = np.r_[0.0, np.full(k, 1.0 / C_)]
    for _ in range(50):
        p = sigmoid(Xa @ w + off)
        gvec = Xa.T @ (p - y) + lam * w
        H = (Xa * (p * (1 - p))[:, None]).T @ Xa + np.diag(lam + 1e-9)
        step = np.linalg.solve(H, gvec)
        w -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def pred_logit(w, X, offset=None):
    off = 0.0 if offset is None else offset
    return sigmoid(np.column_stack([np.ones(len(X)), X]) @ w + off)


def logloss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(p, y):
    return float(np.mean((p - y) ** 2))


MODELS = {
    # name: (features, C, fit mode)
    "market": (None, None, "none"),
    "model_only": (None, None, "none"),
    "blend": ([], 100.0, "logit"),
    "blend+gap": (["gapz"], 100.0, "logit"),
    "blend+x C=1": (FEATS["blend+x"], 1.0, "logit"),
    "blend+x C=0.1": (FEATS["blend+x"], 0.1, "logit"),
    "residual+x C=0.1": (FEATS["blend+x"], 0.1, "offset"),   # market logit as fixed offset, residual on features
    "gbm residual": (FEATS["blend+x"], None, "gbm"),
}


def fit_predict(name, Rtr, Rte):
    feats, C_, mode = MODELS[name]
    if mode == "none":
        return (Rte.p_mkt.to_numpy() if name == "market" else Rte.p_mod.to_numpy()), None
    Xtr, Xte = design(Rtr, feats), design(Rte, feats)
    ytr = Rtr.y.to_numpy()
    if mode == "logit":
        w = fit_logit(Xtr, ytr, C_)
        return pred_logit(w, Xte), w
    if mode == "offset":
        w = fit_logit(Xtr[:, 1:], ytr, C_, offset=Xtr[:, 0])
        return pred_logit(w, Xte[:, 1:], offset=Xte[:, 0]), w
    if mode == "gbm":
        # gradient boosting on the market-residual: fit on (features), with the market logit as an input; shallow, slow
        from sklearn.ensemble import HistGradientBoostingClassifier
        m = HistGradientBoostingClassifier(max_depth=2, learning_rate=0.03, max_iter=150, min_samples_leaf=40,
                                           l2_regularization=1.0, random_state=0)
        m.fit(Xtr, ytr)
        return m.predict_proba(Xte)[:, 1], None
    raise ValueError(mode)


def loso(R: pd.DataFrame, name: str) -> np.ndarray:
    """Leave-one-season-out predictions inside the development set."""
    p = np.full(len(R), np.nan)
    for s in sorted(R.season.unique()):
        te = (R.season == s).to_numpy()
        if te.all():
            continue
        p[te], _ = fit_predict(name, R[~te], R[te])
    return p


# ------------------------------------------------------------------ 5. bets and returns
def bet_frame(R: pd.DataFrame, p: np.ndarray, thr: float, rule: str = "ev") -> pd.DataFrame:
    """Back the side with expected value after commission above thr, at that side's own back price."""
    pa, pb = R.price_a.to_numpy(float), R.price_b.to_numpy(float)
    eva = p * (pa - 1) * (1 - COMMISSION) - (1 - p)
    evb = (1 - p) * (pb - 1) * (1 - COMMISSION) - p
    eva, evb = np.nan_to_num(eva, nan=-9), np.nan_to_num(evb, nan=-9)
    side = np.where((eva >= evb) & (eva > thr), 1, np.where((evb > eva) & (evb > thr), -1, 0))
    return _settle(R, side)


def _settle(R, side):
    pa, pb = R.price_a.to_numpy(float), R.price_b.to_numpy(float)
    y = R.y.to_numpy()
    price = np.where(side == 1, pa, np.where(side == -1, pb, np.nan))
    win = np.where(side == 1, y == 1, y == 0)
    prof = np.where(win, (price - 1) * (1 - COMMISSION), -1.0)
    B = pd.DataFrame(dict(event_id=R.event_id, side=side, price=price, win=win.astype(float), profit=prof,
                          gross=np.where(win, price - 1, -1.0)))
    return B[(side != 0) & np.isfinite(price) & (price > 1)].reset_index(drop=True)


def boot(B: pd.DataFrame, nboot=NBOOT, seed=SEED, adj: int = 1):
    """Return per unit staked with a game (event) bootstrap 95% interval; with adj=k also a Bonferroni interval
    (level 1 - 0.05/k) for k simultaneous rules."""
    if len(B) == 0:
        return dict(bets=0, hit=np.nan, roi=np.nan, lo=np.nan, hi=np.nan, roi_gross=np.nan, avg_price=np.nan)
    gsum = B.groupby("event_id").agg(p=("profit", "sum"), n=("profit", "size"))
    P, N = gsum.p.to_numpy(), gsum.n.to_numpy()
    rng = np.random.default_rng(seed)
    k = len(P)
    est = []
    for c in range(0, nboot, 2000):
        ix = rng.integers(0, k, size=(min(2000, nboot - c), k))
        est.append(P[ix].sum(1) / N[ix].sum(1))
    est = np.concatenate(est)
    out = dict(bets=len(B), hit=float(B.win.mean()), roi=float(B.profit.sum() / len(B)),
               lo=float(np.quantile(est, 0.025)), hi=float(np.quantile(est, 0.975)),
               roi_gross=float(B.gross.sum() / len(B)), avg_price=float(B.price.mean()))
    if adj > 1:
        a = 0.05 / adj
        out.update(lo_bonf=float(np.quantile(est, a / 2)), hi_bonf=float(np.quantile(est, 1 - a / 2)))
    return out


def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


# ------------------------------------------------------------------ 6. pre-registered bias / timing rules
def rule_sides(name: str, R: pd.DataFrame) -> np.ndarray:
    """+1 back the first side (home / over), -1 the second, 0 no bet. Written before any test-year look."""
    f = R.family.iloc[0]
    fav, absl, mv = R.fav.to_numpy(), R.absline.to_numpy(), R.move.fillna(0).to_numpy()
    z = np.zeros(len(R), int)
    if name == "R1 handicap: back big underdog (|line|>=10.5)":
        return np.where((f == "HANDICAP") & (absl >= 10.5), -fav, 0).astype(int)
    if name == "R2 handicap: back home underdog":
        return np.where((f == "HANDICAP") & (fav == -1), 1, 0)
    if name == "R3 total: always under":
        return np.where(f == "TOTAL", -1, 0) + z
    if name == "R4 head to head: back underdog when favourite p>=0.75":
        pm = R.p_mkt.to_numpy()
        return np.where((f == "WINNER") & (pm >= 0.75), -1, np.where((f == "WINNER") & (pm <= 0.25), 1, 0))
    if name == "R5 handicap: back underdog in first 3 games of a season":
        return np.where((f == "HANDICAP") & (R.early.to_numpy() == 1), -fav, 0).astype(int)
    if name == "R6 total: under in State of Origin weeks":
        return np.where((f == "TOTAL") & (R.origin.to_numpy() == 1), -1, 0) + z
    if name == "R7 follow the 60->1 minute move (|move|>=1.5 pts)":
        return np.where(np.abs(mv) >= 1.5, np.sign(mv), 0).astype(int)
    if name == "R8 fade the 60->1 minute move (|move|>=1.5 pts)":
        return np.where(np.abs(mv) >= 1.5, -np.sign(mv), 0).astype(int)
    if name == "R9 handicap: back team on a longer rest (rest diff>=3 days)":
        r = R.rest.fillna(0).to_numpy()
        return np.where((f == "HANDICAP") & (np.abs(r) >= 3), np.sign(r), 0).astype(int)
    if name == "R10 head to head: back favourite when p in 0.55-0.75":
        pm = R.p_mkt.to_numpy()
        return np.where((f == "WINNER") & (pm >= 0.55) & (pm < 0.75), 1,
                        np.where((f == "WINNER") & (pm <= 0.45) & (pm > 0.25), -1, 0))
    raise KeyError(name)


RULES = {
    "R1 handicap: back big underdog (|line|>=10.5)": ("HANDICAP",),
    "R2 handicap: back home underdog": ("HANDICAP",),
    "R3 total: always under": ("TOTAL",),
    "R4 head to head: back underdog when favourite p>=0.75": ("WINNER",),
    "R5 handicap: back underdog in first 3 games of a season": ("HANDICAP",),
    "R6 total: under in State of Origin weeks": ("TOTAL",),
    "R7 follow the 60->1 minute move (|move|>=1.5 pts)": ("HANDICAP", "TOTAL"),
    "R8 fade the 60->1 minute move (|move|>=1.5 pts)": ("HANDICAP", "TOTAL"),
    "R9 handicap: back team on a longer rest (rest diff>=3 days)": ("HANDICAP",),
    "R10 head to head: back favourite when p in 0.55-0.75": ("WINNER",),
}


# ------------------------------------------------------------------ 7. run
def split_day(T: pd.DataFrame) -> int:
    priced = T[T.hc_line_1.notna() | T.tot_line_1.notna()].day.sort_values().to_numpy()
    return int(priced[int(np.floor(DEV_FRAC * len(priced)))])


def score_row(name, fam, part, p, R):
    y = R.y.to_numpy()
    return dict(family=fam, part=part, model=name, n=len(R), logloss=logloss(p, y), brier=brier(p, y),
                logloss_market=logloss(R.p_mkt.to_numpy(), y), brier_market=brier(R.p_mkt.to_numpy(), y))


def run():
    T, PM, PT, MG, TG = load_built()
    cut = split_day(T)
    cut_date = date.fromordinal(cut).isoformat()
    dev = T.day < cut
    info = dict(cut_date=cut_date, dev_events=int(dev.sum()), test_events=int((~dev).sum()),
                dev_seasons=sorted(T[dev].season.unique().tolist()), test_seasons=sorted(T[~dev].season.unique().tolist()))
    print(info)
    rows_model, rows_rules, rows_bets, rows_timing, params = [], [], [], [], {}
    sets = {}
    for fam in ("HANDICAP", "TOTAL"):
        for t in TIMES:
            sets[(fam, t)] = family_rows(T, PM, PT, MG, TG, fam, t)
    sets[("WINNER", 1)] = h2h_rows(T, PM, MG, 1)
    sets[("WINNER", 60)] = h2h_rows(T, PM, MG, 60)

    # ---- A. market-residual models at the close (1 minute), per family: choose on development LOSO log loss
    frozen = {}
    for fam in ("HANDICAP", "TOTAL", "WINNER"):
        R = sets[(fam, 1)]
        Rd = R[R.day < cut].reset_index(drop=True)
        Rt = R[R.day >= cut].reset_index(drop=True)
        dev_scores = {}
        for name in MODELS:
            LOG.append(f"model {fam} {name}")
            p = loso(Rd, name)
            okp = np.isfinite(p)
            sc = score_row(name, fam, "dev LOSO", p[okp], Rd[okp])
            dev_scores[name] = (sc["logloss"], p)
            rows_model.append(sc)
        best = min((n for n in MODELS if n != "model_only"), key=lambda n: dev_scores[n][0])
        # bet rule threshold on development LOSO predictions of the chosen model (if it is the market, no bets)
        thr_scores = {}
        for thr in (0.0, 0.02, 0.04, 0.06):
            LOG.append(f"threshold {fam} {thr}")
            pd_ = dev_scores[best][1]
            okp = np.isfinite(pd_)
            Bd = bet_frame(Rd[okp].reset_index(drop=True), pd_[okp], thr)
            thr_scores[thr] = Bd.profit.sum() / max(len(Bd), 1) if len(Bd) >= 30 else -np.inf
        thr = max(thr_scores, key=thr_scores.get)
        # also the deployable variant: blend on (market logit, model logit) only
        _, wdep = fit_predict("blend", Rd, Rd)
        frozen[fam] = dict(model=best, thr=thr, thr_dev_roi=thr_scores[thr])
        # ---- test: once
        p_test, w = fit_predict(best, Rd, Rt)
        rows_model.append(score_row(best, fam, "TEST (frozen)", p_test, Rt))
        p_mod_t = Rt.p_mod.to_numpy()
        rows_model.append(score_row("model_only", fam, "TEST (reference)", p_mod_t, Rt))
        p_bl, _ = fit_predict("blend", Rd, Rt)
        rows_model.append(score_row("blend", fam, "TEST (reference)", p_bl, Rt))
        # deployable form used by predict_market.py when the request gives a line but no prices: market_p = 0.5
        for part, RR in ((("dev (in-sample)", Rd), ("TEST (deploy form)", Rt)) if fam != "WINNER" else ()):
            pdp = sigmoid(wdep[0] + wdep[2] * logit(RR.p_mod.to_numpy()))
            sc = score_row("deploy blend, market_p=0.5", fam, part, pdp, RR)
            yy = RR.y.to_numpy()
            for k in (0.0, 0.03):
                sel = np.abs(pdp - 0.5) > k
                hits = int(np.sum(np.where(pdp[sel] > 0.5, yy[sel] == 1, yy[sel] == 0)))
                lo, hi = wilson(hits, int(sel.sum()))
                sc[f"picks_{k}"], sc[f"hit_{k}"], sc[f"hit_lo_{k}"], sc[f"hit_hi_{k}"] = (
                    int(sel.sum()), hits / max(sel.sum(), 1), lo, hi)
            rows_model.append(sc)
        Bt = bet_frame(Rt, p_test, thr) if best != "market" else bet_frame(Rt, Rt.p_mkt.to_numpy(), thr)
        pd_ = dev_scores[best][1]
        okp = np.isfinite(pd_)
        Bd = bet_frame(Rd[okp].reset_index(drop=True), pd_[okp], thr)
        for part, B in (("dev LOSO", Bd), ("TEST", Bt)):
            s = boot(B)
            lo, hi = wilson(B.win.sum(), len(B)) if len(B) else (np.nan, np.nan)
            rows_bets.append(dict(family=fam, part=part, model=best, threshold=thr, **s, hit_lo=lo, hit_hi=hi))
        # model-disagreement bets with the raw score model (reference: what the old model would do at the close)
        for part, RR in (("dev", Rd), ("TEST", Rt)):
            B = bet_frame(RR, RR.p_mod.to_numpy(), 0.0)
            s = boot(B)
            rows_bets.append(dict(family=fam, part=part, model="model_only (reference, EV>0)", threshold=0.0, **s))
        params[fam] = dict(chosen=best, threshold=thr, deploy_blend=dict(intercept=float(wdep[0]),
                           a_market=float(wdep[1]), b_model=float(wdep[2]), fitted_on=f"events before {cut_date}",
                           n=len(Rd)))
        if w is not None:
            params[fam]["chosen_coef"] = [float(x) for x in np.ravel(w)]
            params[fam]["chosen_features"] = ["intercept", "logit_market", "logit_model"] + list(MODELS[best][0] or [])

    # ---- B. timing: the 60-minute price as the opener; model blend fitted on the 60-minute ladder; CLV to the close
    for fam in ("HANDICAP", "TOTAL"):
        R = sets[(fam, 60)]
        Rd = R[R.day < cut].reset_index(drop=True)
        Rt = R[R.day >= cut].reset_index(drop=True)
        for name in ("blend", "blend+gap"):
            LOG.append(f"timing {fam} {name} @60")
            pdv = loso(Rd, name)
            okp = np.isfinite(pdv)
            rows_model.append(score_row(name + " @60min", fam, "dev LOSO", pdv[okp], Rd[okp]))
        name = min(("blend", "blend+gap"), key=lambda n: logloss(loso(Rd, n)[np.isfinite(loso(Rd, n))],
                                                                    Rd.y.to_numpy()[np.isfinite(loso(Rd, n))]))
        pdv = loso(Rd, name)
        okp = np.isfinite(pdv)
        thr_scores = {}
        for thr in (0.0, 0.02, 0.04):
            LOG.append(f"timing threshold {fam} {thr}")
            B = bet_frame(Rd[okp].reset_index(drop=True), pdv[okp], thr)
            thr_scores[thr] = B.profit.sum() / max(len(B), 1) if len(B) >= 30 else -np.inf
        thr = max(thr_scores, key=thr_scores.get)
        pt, _ = fit_predict(name, Rd, Rt)
        rows_model.append(score_row(name + " @60min", fam, "TEST (frozen)", pt, Rt))
        for part, RR, pp in (("dev LOSO", Rd[okp].reset_index(drop=True), pdv[okp]), ("TEST", Rt, pt)):
            B = bet_frame(RR, pp, thr)
            s = boot(B)
            # CLV: did the 1-minute fair line move toward the bet side? (first side gains when move > 0)
            mv = RR.set_index("event_id").move.reindex(B.event_id).to_numpy()
            clv = np.nanmean(np.sign(mv) * B.side.to_numpy() > 0) if len(B) else np.nan
            clv_against = np.nanmean(np.sign(mv) * B.side.to_numpy() < 0) if len(B) else np.nan
            rows_timing.append(dict(family=fam, part=part, model=name + " @60min", threshold=thr, **s,
                                    clv_toward=clv, clv_against=clv_against,
                                    mean_move_pts=float(np.nanmean(mv * B.side.to_numpy())) if len(B) else np.nan))
        # opener-vs-close: is the 60-minute fair line a worse forecast than the 1-minute one? (same events)
        R1 = sets[(fam, 1)].set_index("event_id")
        both = Rt.event_id[Rt.event_id.isin(R1.index)]
        for part, RR in (("dev", Rd), ("TEST", Rt)):
            e = RR.event_id[RR.event_id.isin(R1.index)]
            T2 = T.set_index("event_id").loc[e]
            tag = "hc" if fam == "HANDICAP" else "tot"
            act = (T2.actual_margin if fam == "HANDICAP" else T2.actual_total).to_numpy()
            f60 = T2[f"{tag}_fair_line_60"].to_numpy()
            f1 = T2[f"{tag}_fair_line_1"].to_numpy()
            mod = (T2.model_m if fam == "HANDICAP" else T2.model_t).to_numpy()
            sgn = -1 if fam == "HANDICAP" else 1
            rows_timing.append(dict(family=fam, part=part, model="forecast MAE: 60-min fair / 1-min fair / model",
                                    bets=len(e), mae_60=float(np.nanmean(np.abs(act - sgn * f60))),
                                    mae_1=float(np.nanmean(np.abs(act - sgn * f1))),
                                    mae_model=float(np.nanmean(np.abs(act - mod))),
                                    corr_model_gap_vs_move=float(pd.Series(mod - sgn * f60).corr(
                                        pd.Series(sgn * (f1 - f60))))))
        del both

    # ---- C. opening-line model: predict the 60 -> 1 minute move from the model's gap at 60; bet the opener
    for fam in ("HANDICAP", "TOTAL"):
        R = sets[(fam, 60)].copy()
        R = R[np.isfinite(R.move)].reset_index(drop=True)
        Rd = R[R.day < cut].reset_index(drop=True)
        Rt = R[R.day >= cut].reset_index(drop=True)
        LOG.append(f"opener model {fam}")
        gz = lambda RR: np.clip(RR.gap / RR.sd, -1.5, 1.5).to_numpy()
        A = np.column_stack([np.ones(len(Rd)), gz(Rd)])
        coef = np.linalg.lstsq(A, Rd.move.to_numpy(), rcond=None)[0]
        for k in (0.5, 1.0):
            LOG.append(f"opener threshold {fam} {k}")
        pred_d = coef[0] + coef[1] * gz(Rd)
        best_k, best_r = None, -np.inf
        for k in (0.5, 1.0):   # pre-set thresholds
            side = np.where(np.abs(pred_d) >= k, np.sign(pred_d), 0).astype(int)
            B = _settle(Rd, side)
            r = B.profit.sum() / max(len(B), 1) if len(B) >= 30 else -np.inf
            if r > best_r:
                best_k, best_r = k, r
        for part, RR in (("dev (in-sample move fit)", Rd), ("TEST", Rt)):
            pr = coef[0] + coef[1] * gz(RR)
            side = np.where(np.abs(pr) >= (best_k or 0.5), np.sign(pr), 0).astype(int)
            B = _settle(RR, side)
            s = boot(B)
            mv = RR.set_index("event_id").move.reindex(B.event_id).to_numpy()
            lab = (f"opener: predicted move >= {best_k} pts, bet at 60-min" if best_k is not None else
                   "opener: predicted move never reached 0.5 pts on dev (no bets; rule at 0.5 pts shown)")
            rows_timing.append(dict(family=fam, part=part, model=lab,
                                    threshold=best_k, **s,
                                    clv_toward=float(np.nanmean(np.sign(mv) * B.side.to_numpy() > 0)) if len(B) else np.nan,
                                    move_coef=float(coef[1]), max_abs_pred_move=float(np.max(np.abs(pr))),
                                    move_r=float(np.corrcoef(pr, RR.move)[0, 1])))

    # ---- D. pre-registered bias rules at the close (1-minute prices); a rule is "chosen" if its dev return > 0
    dev_roi = {}
    for name, fams in RULES.items():
        LOG.append(f"rule {name}")
        for part, sel in (("dev", lambda R: R[R.day < cut]), ("TEST", lambda R: R[R.day >= cut])):
            Bs = []
            for fam in fams:
                R = sel(sets[(fam, 1)]).reset_index(drop=True)
                Bs.append(_settle(R, rule_sides(name, R)))
            B = pd.concat(Bs, ignore_index=True)
            s = boot(B, adj=len(RULES))
            lo, hi = wilson(B.win.sum(), len(B)) if len(B) else (np.nan, np.nan)
            if part == "dev":
                dev_roi[name] = s["roi"] if len(B) >= 30 else -1
            rows_rules.append(dict(rule=name, part=part, **s, hit_lo=lo, hit_hi=hi,
                                   chosen_on_dev=bool(dev_roi.get(name, -1) > 0)))

    # ---- write
    RES.mkdir(exist_ok=True)
    pd.DataFrame(rows_model).to_csv(RES / "market_models.csv", index=False, float_format="%.5f")
    pd.DataFrame(rows_bets).to_csv(RES / "market_bets.csv", index=False, float_format="%.5f")
    pd.DataFrame(rows_rules).to_csv(RES / "market_rules.csv", index=False, float_format="%.5f")
    pd.DataFrame(rows_timing).to_csv(RES / "market_timing.csv", index=False, float_format="%.5f")
    counts = {f"{fam}@{t}": int(len(R)) for (fam, t), R in sets.items()}
    counts_dev = {f"{fam}@{t}": int((R.day < cut).sum()) for (fam, t), R in sets.items()}
    run_info = dict(info, rows=counts, rows_dev=counts_dev, tried=len(LOG), tried_list=LOG, frozen=frozen,
                    commission=COMMISSION, bootstrap=NBOOT)
    (RES / "market_run.json").write_text(json.dumps(run_info, indent=1, default=float))
    params["meta"] = dict(source="Betfair exchange NRL/NRLW ladders 2021-2026 (1 minute before start)",
                          split=f"development = events before {cut_date} (first 60% of priced events)",
                          note="deploy_blend: logit p = intercept + a_market*logit(market_p) + b_model*logit(p_model)")
    (HERE / "params_market.json").write_text(json.dumps(params, indent=1))
    print(json.dumps(run_info, indent=1, default=float)[:3000])


if __name__ == "__main__":
    import os
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("build", "all"):
        build()
    if cmd in ("run", "all"):
        run()
