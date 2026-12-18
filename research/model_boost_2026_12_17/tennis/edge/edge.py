"""Tennis beat-the-book round (18 December 2026): schedule/fatigue, in-tournament form, surface serve/return and
near-the-line calibration on top of the walk-forward predictions of the boosted model (full_ixcal).

Run order (private outputs in ~/sports_private_data/model_boost_2026_12_17/tennis/edge/):
  OMP_NUM_THREADS=1 python3 -I edge.py build      # pre-match schedule / form / surface features for every match
  OMP_NUM_THREADS=1 python3 -I edge.py dev        # development: walk-forward 2018-2022 (fits on 2016..y-1 only)
  OMP_NUM_THREADS=1 python3 -I edge.py freeze     # frozen rule: chosen variant fitted on 2016-2022 -> edge_frozen.json
  OMP_NUM_THREADS=1 python3 -I edge.py test       # test years 2023-01-01..2026-12-15, touched once
  OMP_NUM_THREADS=1 python3 -I edge.py booklines  # the frozen rule on the owner's logged lines (final exam)

Why these features. The boosted model learns only from results known by the playing day, and a tournament-dated row
(no true match date in the source) becomes "known" 21 days after the tournament start. In the real world a player's
own earlier matches are always over before his next match starts (earlier rounds of the same event, earlier weeks),
so the following facts are knowable before the match and are NOT in the model's ratings:
  * schedule / fatigue: games, sets and tiebreaks in the player's previous match when it was within 3 days, games
    and matches in the last 7 and 14 days, days since the previous match, a long lay-off, and a retirement/walkover
    given by the player in the last 60 days (the order of a player's matches is certain: earlier rounds, earlier
    weeks; the estimated playing day orders them);
  * in-tournament form: the player's wins/game shares minus their pre-match expectations over his own matches whose
    result the ratings have not absorbed yet (known date after this match's playing day);
  * surface serve/return: the player's serve- and return-point residuals on this surface minus his all-surface ones
    (online, from results known before the playing day, same 21-day rule as the ratings).
Bookmaker prices are never an input (owner rule); this file reads none.
"""
from __future__ import annotations

import heapq
import json
import math
import sys
import time
from collections import deque
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE))
import validate as V  # noqa: E402

PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
EP = PRIVATE / "edge"
RES = HERE / "results"
DEV_END = date(2022, 12, 31).toordinal()
TEST_START = date(2023, 1, 1).toordinal()
TEST_END = date(2026, 12, 15).toordinal()
WV = "full_ixcal"
MGRID = V.MGRID
TGRID = V.TGRID
ROUND_RANK = {"Q1": 0, "Q2": 1, "Q3": 2, "Q4": 3, "R128": 4, "R64": 5, "R32": 6, "R16": 7, "QF": 8, "SF": 9, "F": 10,
              "RR": 6, "BR": 9, "ER": 4, "R1": 4, "R2": 5, "R3": 6, "R4": 7, "Final": 10, "First round": 4,
              "Second round": 5, "Quarterfinals": 8, "Semifinals": 9, "Q0": -1}  # Q0: query rows (book-line cards)
GROUPS = ["ITF/UTR", "Challenger/125", "Tour", "Slam main"]


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sig(x):
    return 1.0 / (1.0 + np.exp(-x))


# ------------------------------------------------------------------------------------------------ features
SCHED = ["g_prev", "tb_prev", "dec_prev", "g7", "n7", "n14", "lnrest", "layoff", "ret60", "unk_win", "unk_gs", "n_unk",
         "sv_dev", "rt_dev"]


def schedule_features(t, X, pseudo=None):
    """Per row and side: schedule / fatigue / unabsorbed-form features from the player's own earlier matches."""
    n = len(t)
    elo_d = X[:, V.M.FEATURES.index("elo_diff")]
    gelo_d = X[:, V.M.FEATURES.index("gelo_diff")]
    key = np.concatenate([(t.tour + "|" + t.pa).to_numpy(), (t.tour + "|" + t.pb).to_numpy()])
    opp = np.concatenate([(t.tour + "|" + t.pb).to_numpy(), (t.tour + "|" + t.pa).to_numpy()])
    side = np.r_[np.zeros(n, int), np.ones(n, int)]
    idx = np.r_[np.arange(n), np.arange(n)]
    day = np.r_[t.day_ord.to_numpy(), t.day_ord.to_numpy()]
    known = np.r_[t.known_ord.to_numpy(), t.known_ord.to_numpy()]
    rr = t["round"].map(ROUND_RANK).fillna(6).to_numpy()
    rr = np.r_[rr, rr]
    ga, gb = t.ga.to_numpy(), t.gb.to_numpy()
    g = np.r_[ga + gb, ga + gb].astype(float)
    myg = np.r_[ga, gb].astype(float)
    ntb = np.r_[t.n_tb.to_numpy(), t.n_tb.to_numpy()].astype(float)
    ns = t.nsets.to_numpy()
    dec = (ns == t.best_of.to_numpy()).astype(float)
    dec = np.r_[dec, dec]
    won = np.r_[t.a_won.to_numpy(), 1 - t.a_won.to_numpy()].astype(float)
    st = t.status.to_numpy()
    comp = (t.complete.to_numpy() & ~t.winner_conflict.fillna(False).to_numpy().astype(bool))
    comp = np.r_[comp, comp]
    gave_up = np.r_[np.isin(st, ["RET", "WO", "DEF"]), np.isin(st, ["RET", "WO", "DEF"])] & (won == 0)
    wo = np.r_[st == "WO", st == "WO"]
    e_win = 1 / (1 + 10 ** (-np.r_[elo_d, -elo_d] / 400))
    e_gs = 1 / (1 + 10 ** (-np.r_[gelo_d, -gelo_d] / 400))
    gshare = np.where(g > 0, myg / np.maximum(g, 1), 0.5)
    order = np.lexsort((idx, rr, day, key))
    out = np.zeros((2 * n, 12))
    prev_key = None
    hist = deque()
    last_ret = -10 ** 9
    for o in order:
        k = key[o]
        d = day[o]
        if k != prev_key:
            hist = deque()
            last_ret = -10 ** 9
            prev_key = k
        while hist and hist[0][0] < d - 30:
            hist.popleft()
        g_prev = tb_prev = dec_prev = g7 = n7 = n14 = uw = ug = nu = 0.0
        # a same-pairing row within 3 days may be a second copy of THIS match (two sources): never use it
        hh = [h for h in hist if not (h[9] == opp[o] and d - h[0] <= 3)]
        if hh:
            h = hh[-1]
            if d - h[0] <= 3 and not h[7]:
                g_prev, tb_prev, dec_prev = h[1], h[2], h[3]
            rest = d - h[0]
        else:
            rest = 60
        for h in hh:
            dd = d - h[0]
            if h[7]:  # walkover: no games played
                continue
            if dd <= 7:
                g7 += h[1]
                n7 += 1
            if dd <= 14:
                n14 += 1
            if h[4] > d and h[8]:  # result not yet in the ratings (known after this playing day), complete
                uw += h[5]
                ug += h[6]
                nu += 1
        out[o] = (g_prev, tb_prev, dec_prev, g7, n7, n14, math.log1p(min(rest, 60)), float(rest > 45 or not hh),
                  float(d - last_ret <= 60), uw, ug, nu)
        if pseudo is not None and pseudo[o % n]:
            continue  # query rows (book-line cards) are read, never added to anyone's history
        hist.append((d, g[o], ntb[o], dec[o], known[o], won[o] - e_win[o], gshare[o] - e_gs[o], wo[o], comp[o], opp[o]))
        if gave_up[o]:
            last_ret = d
    a, b = out[:n], out[n:]
    cols = SCHED[:12]
    df = pd.DataFrame(np.c_[a, b], columns=[f"a_{c}" for c in cols] + [f"b_{c}" for c in cols])
    return df


def surface_sr(t):
    """Online surface-relative serve/return residuals (logit scale), applied when results are known (21-day rule)."""
    n = len(t)
    day = t.day_ord.to_numpy()
    known = t.known_ord.to_numpy()
    surf = t.surface.map(V.M.SURF).fillna(-1).astype(int).to_numpy()
    tour = t.tour.to_numpy()
    ka = (t.tour + "|" + t.pa).to_numpy()
    kb = (t.tour + "|" + t.pb).to_numpy()
    asv = (t.a_1stWon + t.a_2ndWon).to_numpy()
    bsv = (t.b_1stWon + t.b_2ndWon).to_numpy()
    asp, bsp = t.a_svpt.to_numpy(), t.b_svpt.to_numpy()
    comp = t.complete.to_numpy() & ~t.winner_conflict.fillna(False).to_numpy().astype(bool)
    ok = comp & np.isfinite(asv) & np.isfinite(bsv) & (asp >= 20) & (bsp >= 20) & (asv <= asp) & (bsv <= bsp) & (surf >= 0)
    ctx = {}
    P = {}  # key -> [sv_all, rt_all, n_all, sv_s[4], rt_s[4], n_s[4]]
    out = np.zeros((n, 4))
    pending = []

    def get(k):
        p = P.get(k)
        if p is None:
            p = P[k] = [0.0, 0.0, 0, [0.0] * 4, [0.0] * 4, [0] * 4]
        return p

    def ew(old, x, cnt, floor=0.04):
        return old + max(1.0 / (cnt + 1), floor) * (x - old)

    def apply(j):
        s = surf[j]
        c = (tour[j], s)
        m = ctx.get(c, 0.6)
        ml = math.log(m / (1 - m))
        ra = math.log((asv[j] + 0.5) / (asp[j] - asv[j] + 0.5)) - ml
        rb = math.log((bsv[j] + 0.5) / (bsp[j] - bsv[j] + 0.5)) - ml
        pa_, pb_ = get(ka[j]), get(kb[j])
        for p, rsv, rrt in ((pa_, ra, -rb), (pb_, rb, -ra)):
            p[0] = ew(p[0], rsv, p[2])
            p[1] = ew(p[1], rrt, p[2])
            p[2] += 1
            p[3][s] = ew(p[3][s], rsv, p[5][s])
            p[4][s] = ew(p[4][s], rrt, p[5][s])
            p[5][s] += 1
        ctx[c] = 0.999 * m + 0.001 * ((asv[j] + bsv[j]) / (asp[j] + bsp[j]))

    def feat(k, s):
        p = P.get(k)
        if p is None or s < 0 or p[5][s] == 0:
            return 0.0, 0.0
        w = p[5][s] / (p[5][s] + 15.0)
        return w * (p[3][s] - p[0]), w * (p[4][s] - p[1])

    for i in range(n):
        d = day[i]
        while pending and pending[0][0] <= d:
            _, j = heapq.heappop(pending)
            apply(j)
        out[i, 0:2] = feat(ka[i], surf[i])
        out[i, 2:4] = feat(kb[i], surf[i])
        if ok[i]:
            heapq.heappush(pending, (known[i], i))
    return pd.DataFrame(out, columns=["a_sv_dev", "a_rt_dev", "b_sv_dev", "b_rt_dev"])


def build():
    t0 = time.time()
    t = V.load_table()
    X = np.load(PRIVATE / "features.npy")
    fr = pd.read_parquet(PRIVATE / "features_rows.parquet")
    assert (fr.row_id.to_numpy() == t.row_id.to_numpy()).all(), "features.npy order differs from the table"
    S = schedule_features(t, X)
    print("schedule", round(time.time() - t0, 1), "s", flush=True)
    R = surface_sr(t)
    print("surface sr", round(time.time() - t0, 1), "s", flush=True)
    keep = t[["row_id", "tour", "level", "surface", "best_of", "ga", "gb", "day_ord", "known_ord", "date_kind", "pa", "pb",
              "mtid"]].reset_index(drop=True)
    F = pd.concat([keep, S, R], axis=1)
    F["lg"] = t.level.map(V.M.LEVEL_GROUP).fillna(1).astype(int).to_numpy()
    F.to_parquet(EP / "features_edge.parquet")
    fp = pd.read_parquet(PRIVATE / f"fold_pred_{WV}.parquet")
    fr2 = fp.merge(F, on="row_id", how="left")
    assert fr2.ga.notna().all()
    fr2.to_parquet(EP / "frame.parquet")
    print("frame", fr2.shape, round(time.time() - t0, 1), "s", flush=True)
    desc = F[[c for c in F.columns if c.startswith("a_")]].describe().T
    desc.to_csv(RES / "edge_feature_summary.csv")


# ------------------------------------------------------------------------------------------------ correction model
FAT = ["g_prev", "tb_prev", "dec_prev", "g7", "n7", "n14", "lnrest", "layoff", "ret60"]
FORM = ["unk_win", "unk_gs", "n_unk"]
SURFF = ["sv_dev", "rt_dev"]
VARIANTS = {
    "base": dict(cal=False, fat=False, form=False, surf=False),
    "cal": dict(cal=True, fat=False, form=False, surf=False),
    "cal_fat": dict(cal=True, fat=True, form=False, surf=False),
    "cal_form": dict(cal=True, fat=False, form=True, surf=False),
    "cal_surf": dict(cal=True, fat=False, form=False, surf=True),
    "cal_all": dict(cal=True, fat=True, form=True, surf=True),
}
SCALE = {"g_prev": 10.0, "tb_prev": 1.0, "dec_prev": 1.0, "g7": 30.0, "n7": 2.0, "n14": 3.0, "lnrest": 1.0,
         "layoff": 1.0, "ret60": 1.0, "unk_win": 1.0, "unk_gs": 0.2, "n_unk": 2.0, "sv_dev": 0.2, "rt_dev": 0.2}
CLIP = {"g_prev": 70, "g7": 150, "n7": 7, "n14": 10, "n_unk": 10, "unk_win": 4, "unk_gs": 2}  # duplicate/team-event rows


def match_design(fr, market, v):
    """Per-match covariates (no threshold dependence). Margin: antisymmetric a-b; total: symmetric sums."""
    cols, names = [], []
    use = (FAT if v["fat"] else []) + (FORM if v["form"] else []) + (SURFF if v["surf"] else [])
    for c in use:
        lim = CLIP.get(c, np.inf)
        a = np.clip(fr[f"a_{c}"].to_numpy(float), -lim, lim) / SCALE[c]
        b = np.clip(fr[f"b_{c}"].to_numpy(float), -lim, lim) / SCALE[c]
        if market == "m":
            cols.append(a - b)
            names.append(f"d_{c}")
        else:
            if c in ("unk_win", "unk_gs"):
                cols.append(np.abs(a - b))
                names.append(f"absd_{c}")
            elif c == "sv_dev":
                cols.append(a + b)
                names.append("s_sv_dev")
            elif c == "rt_dev":
                cols.append(-(a + b))  # better returners -> fewer holds -> fewer games; sign kept as dominance
                names.append("s_rtneg_dev")
            else:
                cols.append(a + b)
                names.append(f"s_{c}")
    Z = np.column_stack(cols) if cols else np.zeros((len(fr), 0))
    return Z, names


def stack(fr, market, near=(0.1, 0.9)):
    """Long format: one row per (match, threshold) with base p in the near-the-line band."""
    bo = fr.best_of.to_numpy()
    if market == "m":
        y_val = (fr.ga - fr.gb).to_numpy(float)
        P = np.column_stack([fr[f"{WV}_pm_{k}"].to_numpy() for k in MGRID])
        K = np.tile(np.array(MGRID), (len(fr), 1))
    else:
        y_val = (fr.ga + fr.gb).to_numpy(float)
        P = np.column_stack([fr[f"{WV}_pt_{j}"].to_numpy() for j in range(14)])
        K = np.full(P.shape, np.nan)
        for b_, grid in TGRID.items():
            r = bo == b_
            K[np.ix_(r, np.arange(len(grid)))] = grid
    ok = np.isfinite(P) & (P > near[0]) & (P < near[1])
    mi, kj = np.nonzero(ok)
    y = (y_val[mi] > K[mi, kj]).astype(float)
    return mi, P[mi, kj], y, K[mi, kj]


def design(fr, market, v, mi, p):
    off = logit(p)
    lg = fr.lg.to_numpy()[mi]
    cols, names = [], []
    if v["cal"]:
        for g in range(4):
            cols.append(off * (lg == g))
            names.append(f"slope_{GROUPS[g]}")
        if market == "t":
            for g in range(4):
                cols.append((lg == g).astype(float))
                names.append(f"icpt_{GROUPS[g]}")
    Z, zn = match_design(fr, market, v)
    if Z.shape[1]:
        cols.append(Z[mi])
        names += zn
    D = np.column_stack(cols) if cols else np.zeros((len(mi), 0))
    return off, D, names


def fit_logit(off, D, y, l2=1e-4):
    from scipy.optimize import minimize
    if D.shape[1] == 0:
        return np.zeros(0)
    n = len(y)

    def f(b):
        z = off + D @ b
        ll = np.logaddexp(0, z) - y * z
        g = D.T @ (sig(z) - y) / n + 2 * l2 * b
        return ll.mean() + l2 * b @ b, g

    r = minimize(f, np.zeros(D.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 500})
    return r.x


def predict_logit(off, D, b):
    return sig(off + D @ b) if len(b) else sig(off)


def scores(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p)), (p - y) ** 2


def load_frame():
    fr = pd.read_parquet(EP / "frame.parquet")
    return fr


def run_variant(fr, tr_mask, te_mask, market, vname):
    v = VARIANTS[vname]
    tr = fr[tr_mask].reset_index(drop=True)
    te = fr[te_mask].reset_index(drop=True)
    mi, p, y, _ = stack(tr, market)
    off, D, names = design(tr, market, v, mi, p)
    b = fit_logit(off, D, y)
    mi2, p2, y2, k2 = stack(te, market)
    off2, D2, _ = design(te, market, v, mi2, p2)
    q = predict_logit(off2, D2, b)
    return dict(beta=dict(zip(names, map(float, b))), mi=mi2, p_base=p2, p=q, y=y2, k=k2, te=te)


def summarise(r, label):
    llb, brb = scores(r["p_base"], r["y"])
    ll, br = scores(r["p"], r["y"])
    return {**label, "rows": len(r["y"]), "matches": int(len(np.unique(r["mi"]))), "ll_base": llb.mean(), "ll": ll.mean(),
            "d_ll": ll.mean() - llb.mean(), "brier_base": brb.mean(), "brier": br.mean(), "d_brier": br.mean() - brb.mean()}


def boot_delta(r, B=2000, seed=1):
    llb, _ = scores(r["p_base"], r["y"])
    ll, _ = scores(r["p"], r["y"])
    d = ll - llb
    m = np.bincount(r["mi"], weights=d)
    c = np.bincount(r["mi"])
    keep = c > 0
    m, c = m[keep], c[keep]
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for i in range(B):
        s = rng.integers(0, len(m), len(m))
        out[i] = m[s].sum() / c[s].sum()
    return float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975)), B * len(m)


def dev():
    fr = load_frame()
    yr = fr.year.to_numpy()
    rows, betas = [], []
    for market in ("m", "t"):
        for vname in VARIANTS:
            for y in range(2018, 2023):
                r = run_variant(fr, (yr >= 2016) & (yr < y), yr == y, market, vname)
                rows.append(summarise(r, {"market": market, "variant": vname, "year": y}))
                if y == 2022:
                    betas.append({"market": market, "variant": vname, **r["beta"]})
                print(market, vname, y, round(rows[-1]["d_ll"], 5), flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(RES / "edge_dev_by_year.csv", index=False)
    agg = df.groupby(["market", "variant"]).apply(
        lambda g: pd.Series({"rows": g.rows.sum(), "ll_base": np.average(g.ll_base, weights=g.rows),
                             "ll": np.average(g.ll, weights=g.rows), "brier": np.average(g.brier, weights=g.rows),
                             "brier_base": np.average(g.brier_base, weights=g.rows),
                             "years_better": int((g.d_ll < 0).sum())})).reset_index()
    agg["d_ll"] = agg.ll - agg.ll_base
    agg["d_brier"] = agg.brier - agg.brier_base
    agg.to_csv(RES / "edge_dev_summary.csv", index=False)
    pd.DataFrame(betas).to_csv(RES / "edge_dev_betas_2022fit.csv", index=False)
    print(agg.to_string())


def choose():
    agg = pd.read_csv(RES / "edge_dev_summary.csv")
    pick = {}
    for market in ("m", "t"):
        a = agg[agg.market == market].sort_values("ll")
        best = a.iloc[0]
        # rule fixed before looking: lowest pooled dev log loss, and better than base in at least 4 of 5 dev years
        pick[market] = best.variant if (best.years_better >= 4 and best.variant != "base") else "base"
    return pick


def freeze():
    fr = load_frame()
    yr = fr.year.to_numpy()
    pick = choose()
    out = {"rule": "dev 2018-2022 walk-forward; lowest pooled log loss on thresholds with base p in (0.1,0.9) and "
                   "better than base in >=4 of 5 dev years; refit on 2016-2022 held-out predictions",
           "variants_tried": list(VARIANTS), "pick": pick, "scale": SCALE, "near": [0.1, 0.9]}
    for market, vname in pick.items():
        tr = fr[(yr >= 2016) & (yr <= 2022)].reset_index(drop=True)
        mi, p, y, _ = stack(tr, market)
        off, D, names = design(tr, market, VARIANTS[vname], mi, p)
        b = fit_logit(off, D, y)
        out[f"beta_{market}"] = dict(zip(names, map(float, b)))
    (RES / "edge_frozen.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def apply_frozen(fr, market, js, mi, p):
    vname = js["pick"][market]
    off, D, names = design(fr, market, VARIANTS[vname], mi, p)
    b = np.array([js[f"beta_{market}"][n] for n in names]) if names else np.zeros(0)
    return predict_logit(off, D, b)


def test():
    js = json.loads((RES / "edge_frozen.json").read_text())
    fr = load_frame()
    te_mask = (fr.year.to_numpy() >= 2023) & (fr.day_ord.to_numpy() <= TEST_END)
    te = fr[te_mask].reset_index(drop=True)
    rows = []
    draws = 0
    for market in ("m", "t"):
        mi, p, y, k = stack(te, market)
        q = apply_frozen(te, market, js, mi, p)
        r = dict(mi=mi, p_base=p, p=q, y=y)
        lo, hi, nd = boot_delta(r)
        draws += nd
        rows.append({**summarise(r, {"market": market, "variant": js["pick"][market], "slice": "all"}),
                     "d_ll_lo": lo, "d_ll_hi": hi})
        lg = te.lg.to_numpy()[mi]
        for g in range(4):
            s = lg == g
            rg = dict(mi=mi[s], p_base=p[s], p=q[s], y=y[s])
            lo, hi, nd = boot_delta(rg, B=1000)
            draws += nd
            rows.append({**summarise(rg, {"market": market, "variant": js["pick"][market], "slice": GROUPS[g]}),
                         "d_ll_lo": lo, "d_ll_hi": hi})
        yrs = te.year.to_numpy()[mi]
        for yv in sorted(set(yrs)):
            s = yrs == yv
            rows.append(summarise(dict(mi=mi[s], p_base=p[s], p=q[s], y=y[s]),
                                  {"market": market, "variant": js["pick"][market], "slice": str(yv)}))
        # "line" proxy: the one threshold per match whose base p is closest to 0.5 (books hang lines near 50%)
        dist = np.abs(p - 0.5)
        o = np.lexsort((dist, mi))
        first = np.r_[True, mi[o][1:] != mi[o][:-1]]
        sel = o[first]
        rl = dict(mi=mi[sel], p_base=p[sel], p=q[sel], y=y[sel])
        lo, hi, nd = boot_delta(rl)
        draws += nd
        rows.append({**summarise(rl, {"market": market, "variant": js["pick"][market], "slice": "line proxy (p_base nearest 0.5)"}),
                     "d_ll_lo": lo, "d_ll_hi": hi})
        # calibration of the corrected p near the line, deciles
        cal = pd.DataFrame({"p": q, "pb": p, "y": y})
        cal["dec"] = pd.qcut(cal.p, 10, labels=False, duplicates="drop")
        cc = cal.groupby("dec").agg(n=("y", "size"), mean_p=("p", "mean"), mean_p_base=("pb", "mean"), obs=("y", "mean"))
        cc.insert(0, "market", market)
        cc.to_csv(RES / f"edge_test_calibration_{market}.csv")
    df = pd.DataFrame(rows)
    df.to_csv(RES / "edge_test.csv", index=False)
    print(df.to_string())
    sim = RES / "edge_simulation.json"
    prev = json.loads(sim.read_text()) if sim.exists() else {}
    prev["test_bootstrap_draws"] = int(draws)
    prev["draws"] = int(sum(v for k, v in prev.items() if k.endswith("_draws")))
    sim.write_text(json.dumps(prev, indent=1))


# ------------------------------------------------------------------------------------------------ book lines
def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def booklines():
    """Final exam: the frozen correction applied to the boosted model's book-line probabilities (variant full_ixcal,
    results/booklines_rows.csv). Features come from query rows at each card's evaluation day: only matches played on
    earlier days enter; the card's own match never does."""
    js = json.loads((RES / "edge_frozen.json").read_text())
    rows = pd.read_csv(BASE / "results/booklines_rows.csv")
    rows = rows[rows.variant == WV].reset_index(drop=True)
    cards = pd.read_csv(BASE / "results/booklines_cards.csv")
    t = V.load_table()
    X = np.load(PRIVATE / "features.npy")
    q = cards.dropna(subset=["key_home", "key_away"]).reset_index(drop=True)
    n0 = len(t)
    ps = pd.DataFrame({
        "tour": q.tour, "pa": q.key_home.str.split("|").str[1], "pb": q.key_away.str.split("|").str[1],
        "day_ord": pd.to_datetime(q.eval_day).map(pd.Timestamp.toordinal).astype(int),
        "known_ord": 10 ** 7, "round": "Q0", "ga": 0, "gb": 0, "n_tb": 0, "nsets": 0, "best_of": q.best_of,
        "a_won": 0, "status": "QUERY", "complete": False, "winner_conflict": False, "surface": q.surface,
        "level": q.level, "row_id": -1 - np.arange(len(q))})
    for c in ["a_1stWon", "a_2ndWon", "b_1stWon", "b_2ndWon", "a_svpt", "b_svpt"]:
        ps[c] = np.nan
    ta = pd.concat([t[ps.columns], ps], ignore_index=True)
    Xa = np.vstack([X, np.zeros((len(ps), X.shape[1]))])
    rr = ta["round"].map(ROUND_RANK).fillna(6).to_numpy().copy()
    rr[n0:] = -1  # query rows sort before every real match of their day
    order = np.lexsort((ta.row_id.to_numpy(), rr, ta.day_ord.to_numpy()))
    ta = ta.iloc[order].reset_index(drop=True)
    Xa = Xa[order]
    pseudo = (ta.row_id.to_numpy() < 0)
    S = schedule_features(ta, Xa, pseudo=pseudo)
    R = surface_sr(ta)
    Fq = pd.concat([ta[["row_id"]], S, R], axis=1)[pseudo].copy()
    Fq["card_id"] = q.card_id.to_numpy()[-1 - Fq.row_id.to_numpy()]
    Fq.to_parquet(EP / "booklines_query_features.parquet")
    lgmap = dict(zip(q.card_id, q.level.map(V.M.LEVEL_GROUP).fillna(1).astype(int)))
    out = []
    for r in rows.itertuples(index=False):
        f = Fq[Fq.card_id == r.card_id]
        pdec = r.p_decided
        p2 = pdec
        covered = False
        if len(f) and r.family in ("HANDICAP", "TOTAL") and np.isfinite(pdec):
            f = f.iloc[0]
            if r.family == "HANDICAP":
                a, b = ("a", "b") if r.side == "HOME" else ("b", "a")
                d = {f"a_{c}": [f[f"{a}_{c}"]] for c in SCHED}
                d.update({f"b_{c}": [f[f"{b}_{c}"]] for c in SCHED})
                d["lg"] = [lgmap[r.card_id]]
                fr1 = pd.DataFrame(d)
                p2 = float(apply_frozen(fr1, "m", js, np.array([0]), np.array([pdec]))[0])
            else:
                d = {f"{s_}_{c}": [f[f"{s_}_{c}"]] for c in SCHED for s_ in ("a", "b")}
                d["lg"] = [lgmap[r.card_id]]
                fr1 = pd.DataFrame(d)
                pover = pdec if r.side == "OVER" else 1 - pdec
                qo = float(apply_frozen(fr1, "t", js, np.array([0]), np.array([pover]))[0])
                p2 = qo if r.side == "OVER" else 1 - qo
            covered = True
        out.append({"card_id": r.card_id, "game_key": r.game_key, "family": r.family, "side": r.side, "line": r.line,
                    "synthetic_side": r.synthetic_side, "result": r.result, "p_base": pdec, "p_v2": p2,
                    "covered": covered, "level": r.level})
    o = pd.DataFrame(out)
    o.to_csv(EP / "booklines_v2_rows.csv", index=False)  # private: per-row
    dec = o[o.result.isin(["WIN", "LOSS"])].copy()
    dec["y"] = (dec.result == "WIN").astype(float)
    summ = []
    rng = np.random.default_rng(7)
    B = 20000
    draws = 0
    for setname, d0 in (("logged sides", dec[dec.synthetic_side == 0]), ("all rows", dec)):
        for fam in ("all", "HANDICAP", "TOTAL"):
            d1 = d0 if fam == "all" else d0[d0.family == fam]
            d1 = d1[d1.family.isin(["HANDICAP", "TOTAL"])]
            for col in ("p_base", "p_v2"):
                for thr in (0.0, 0.03, 0.05, 0.08):
                    pk = d1[np.abs(d1[col] - 0.5) >= thr]
                    pk = pk[pk[col] != 0.5]
                    hit = np.where(pk[col] > 0.5, pk.y, 1 - pk.y)
                    lo, hi = wilson(hit.sum(), len(hit))
                    # game-level bootstrap of the hit rate
                    g = pk.game_key.to_numpy()
                    ug, gi = np.unique(g, return_inverse=True)
                    hs = np.bincount(gi, weights=hit, minlength=len(ug))
                    cs = np.bincount(gi, minlength=len(ug))
                    if len(ug):
                        s = rng.integers(0, len(ug), (B, len(ug)))
                        bt = hs[s].sum(1) / np.maximum(cs[s].sum(1), 1)
                        blo, bhi = np.quantile(bt, [0.025, 0.975])
                        draws += B * len(ug)
                    else:
                        blo = bhi = float("nan")
                    summ.append({"set": setname, "family": fam, "model": "v2 (frozen edge rule)" if col == "p_v2" else "boosted (full_ixcal)",
                                 "min_edge": thr, "n": len(hit), "games": len(ug), "hit": hit.mean() if len(hit) else np.nan,
                                 "wilson_lo": lo, "wilson_hi": hi, "boot_lo": blo, "boot_hi": bhi,
                                 "brier": float(((d1[col] - d1.y) ** 2).mean()), "brier_line_as_0.5": 0.25,
                                 "rows_decided": len(d1), "rows_covered": int(d1.covered.sum())})
    sm = pd.DataFrame(summ)
    sm.to_csv(RES / "edge_booklines.csv", index=False)
    print(sm[sm.min_edge.isin([0.0, 0.05])].to_string())
    sim = RES / "edge_simulation.json"
    prev = json.loads(sim.read_text()) if sim.exists() else {}
    prev["booklines_bootstrap_draws"] = int(draws)
    prev["draws"] = int(sum(v for k, v in prev.items() if k.endswith("_draws")))
    sim.write_text(json.dumps(prev, indent=1))


# ------------------------------------------------------------------------------------------------ export for predict_v2
def surface_snapshots(t, days):
    """Surface-relative serve/return state (same online rule as surface_sr) captured at the given day ordinals."""
    n = len(t)
    day = t.day_ord.to_numpy()
    known = t.known_ord.to_numpy()
    surf = t.surface.map(V.M.SURF).fillna(-1).astype(int).to_numpy()
    tour = t.tour.to_numpy()
    ka = (t.tour + "|" + t.pa).to_numpy()
    kb = (t.tour + "|" + t.pb).to_numpy()
    asv = (t.a_1stWon + t.a_2ndWon).to_numpy()
    bsv = (t.b_1stWon + t.b_2ndWon).to_numpy()
    asp, bsp = t.a_svpt.to_numpy(), t.b_svpt.to_numpy()
    comp = t.complete.to_numpy() & ~t.winner_conflict.fillna(False).to_numpy().astype(bool)
    ok = comp & np.isfinite(asv) & np.isfinite(bsv) & (asp >= 20) & (bsp >= 20) & (asv <= asp) & (bsv <= bsp) & (surf >= 0)
    order = np.argsort(known, kind="stable")
    ctx, P = {}, {}
    snaps = {}

    def ew(old, x, cnt, floor=0.04):
        return old + max(1.0 / (cnt + 1), floor) * (x - old)

    j = 0
    for D in sorted(days):
        while j < n and known[order[j]] <= D:
            i = order[j]
            j += 1
            if not ok[i] or day[i] > D:
                continue
            s = surf[i]
            c = (tour[i], s)
            m = ctx.get(c, 0.6)
            ml = math.log(m / (1 - m))
            ra = math.log((asv[i] + 0.5) / (asp[i] - asv[i] + 0.5)) - ml
            rb = math.log((bsv[i] + 0.5) / (bsp[i] - bsv[i] + 0.5)) - ml
            for k, rsv, rrt in ((ka[i], ra, -rb), (kb[i], rb, -ra)):
                p = P.setdefault(k, [0.0, 0.0, 0, [0.0] * 4, [0.0] * 4, [0] * 4])
                p[0] = ew(p[0], rsv, p[2])
                p[1] = ew(p[1], rrt, p[2])
                p[2] += 1
                p[3][s] = ew(p[3][s], rsv, p[5][s])
                p[4][s] = ew(p[4][s], rrt, p[5][s])
                p[5][s] += 1
            ctx[c] = 0.999 * m + 0.001 * ((asv[i] + bsv[i]) / (asp[i] + bsp[i]))
        rows = []
        for k, p in P.items():
            devs = []
            for s in range(4):
                w = p[5][s] / (p[5][s] + 15.0) if p[5][s] else 0.0
                devs += [round(w * (p[3][s] - p[0]), 4), round(w * (p[4][s] - p[1]), 4)]
            if any(devs):
                rows.append([k, *devs])
        snaps[D] = rows
    return snaps


def export():
    """Committed inputs for predict_v2.py (< 5 MB): recent per-player match log, surface-dev snapshots, frozen rule."""
    import gzip
    js = json.loads((RES / "edge_frozen.json").read_text())
    t = V.load_table()
    X = np.load(PRIVATE / "features.npy")
    n = len(t)
    elo_d = X[:, V.M.FEATURES.index("elo_diff")]
    gelo_d = X[:, V.M.FEATURES.index("gelo_diff")]
    ga, gb = t.ga.to_numpy(), t.gb.to_numpy()
    st = t.status.to_numpy()
    won_a = t.a_won.to_numpy()
    comp = t.complete.to_numpy() & ~t.winner_conflict.fillna(False).to_numpy().astype(bool)
    dec = (t.nsets.to_numpy() == t.best_of.to_numpy()).astype(int)
    keep = t.day_ord.to_numpy() >= date(2026, 8, 1).toordinal()
    src = t.src_list.to_numpy()  # provenance of each row (sackmann / tml / espn / wiki / scores24)
    recs = []
    for side in (0, 1):
        k = (t.tour + "|" + (t.pa if side == 0 else t.pb)).to_numpy()
        o = (t.tour + "|" + (t.pb if side == 0 else t.pa)).to_numpy()
        won = won_a if side == 0 else 1 - won_a
        my = ga if side == 0 else gb
        ed = elo_d if side == 0 else -elo_d
        gd = gelo_d if side == 0 else -gelo_d
        g = ga + gb
        for i in np.flatnonzero(keep):
            ew_ = 1 / (1 + 10 ** (-ed[i] / 400))
            eg_ = 1 / (1 + 10 ** (-gd[i] / 400))
            gs = my[i] / g[i] if g[i] > 0 else 0.5
            recs.append((k[i], o[i], date.fromordinal(int(t.day_ord.iat[i])).isoformat(),
                         date.fromordinal(int(t.known_ord.iat[i])).isoformat(), int(g[i]), int(t.n_tb.iat[i]), int(dec[i]),
                         round(float(won[i] - ew_), 4), round(float(gs - eg_), 4), int(st[i] == "WO"), int(comp[i]),
                         int(st[i] in ("RET", "WO", "DEF") and won[i] == 0), src[i]))
    cols = ["key", "opp", "day", "known", "games", "n_tb", "decider", "res_win", "res_gs", "wo", "complete", "gave_up",
            "source"]
    rec = pd.DataFrame(recs, columns=cols).sort_values(["key", "day"])
    with gzip.open(HERE / "recent_matches.csv.gz", "wt", encoding="utf8") as fp:
        rec.to_csv(fp, index=False)
    prm = json.loads((BASE / "params.json").read_text())
    sdays = [date.fromisoformat(s_["date"]).toordinal() for s_ in prm["snapshots"]]
    snaps = surface_snapshots(t, sdays)
    srows = []
    for D, rows in snaps.items():
        for r in rows:
            srows.append([date.fromordinal(D).isoformat(), *r])
    scol = ["snapshot", "key"] + [f"{a}{s_}" for s_ in range(4) for a in ("sv", "rt")]
    with gzip.open(HERE / "surface_dev.csv.gz", "wt", encoding="utf8") as fp:
        pd.DataFrame(srows, columns=scol).to_csv(fp, index=False)
    # coverage end per tour and level group (staleness guard) and neutral feature values (dev-years means)
    F = pd.read_parquet(EP / "features_edge.parquet")
    cov = F[F.day_ord <= TEST_END].groupby(["tour", "lg"]).day_ord.max()
    fr = load_frame()
    dv = fr[fr.year <= 2022]
    neutral = {c: float(np.clip(dv[f"a_{c}"], -CLIP.get(c, np.inf), CLIP.get(c, np.inf)).mean()) for c in SCHED[:12]}
    out = {**js, "clip": CLIP, "sched": SCHED, "neutral_means_2016_2022": neutral,
           "coverage_end": {f"{tr}|{lg}": date.fromordinal(int(d)).isoformat() for (tr, lg), d in cov.items()},
           "data_note": "recent_matches.csv.gz: per-player entries of matches played from 1 Aug 2026 to the data end; "
                        "surface_dev.csv.gz: surface-relative serve/return state at each rating snapshot date"}
    (HERE / "params_v2.json").write_text(json.dumps(out, indent=1))
    for f in ("recent_matches.csv.gz", "surface_dev.csv.gz", "params_v2.json"):
        print(f, (HERE / f).stat().st_size)


if __name__ == "__main__":
    EP.mkdir(parents=True, exist_ok=True)
    RES.mkdir(parents=True, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    {"build": build, "dev": dev, "freeze": freeze, "test": test, "booklines": booklines, "export": export}[cmd]()
