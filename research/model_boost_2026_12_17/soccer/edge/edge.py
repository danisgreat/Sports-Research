"""Beat-the-book round for soccer (18 December 2026). Re-runnable; evaluation of prices only.

Owner standing rule: bookmaker lines/prices are for EVALUATION only. Nothing in this file feeds a price, line or
price-derived number into any model fit, feature, prior or calibration. Prices are read only in the `test*` steps,
after the model variant and the bet rules have been fixed on development years.

Protocol (EDGE_SPEC.md): every choice (model variant, features, calibration, bet rule, threshold, subset) is made on
games dated up to 31 Dec 2022 ("dev"). Games 2023-01-01 .. 2026-12-15 ("test") are scored once with the frozen rules.

Steps (private outputs in ~/sports_private_data/model_boost_2026_12_17/soccer/edge/):
  python edge.py prices    parse football-data.co.uk CSVs already fetched by ../closing.py (pre-match and closing
                           over/under 2.5 and Asian-handicap prices) and attach the games-table id   -> prices.parquet
  python edge.py sched     rest / congestion / European-midweek fields per game from the games table -> sched.parquet
  python edge.py margin    walk-forward home/away goal models (margin model for Asian handicaps)   -> margin.parquet
  python edge.py dev       choose model variants, calibration and bet rules on dev years only    -> results/edge_dev_*.csv
  python edge.py test      score the frozen rules once on the test years                         -> results/edge_test_*.csv
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
import pandas as pd
from scipy import special, stats

HERE = Path(__file__).resolve().parent
SOC = HERE.parent
PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
PRIV = PRIV0 / "edge"
RAW = PRIV0 / "closing/raw"
RES = HERE / "results"
sys.path.insert(0, str(SOC))

DEV_END = pd.Timestamp("2022-12-31")
TEST_START, TEST_END = pd.Timestamp("2023-01-01"), pd.Timestamp("2026-12-15")
LOWER = ("E2", "E3", "EC", "SC1", "SC2", "SC3", "I2", "SP2")       # divisions named in the task
LOWER_WIDE = LOWER + ("E1", "D2", "F2")
BREAK_EVEN = 1 / 1.91

MAIN_DIVS = ("E0", "E1", "E2", "E3", "EC", "SC0", "SC1", "SC2", "SC3", "D1", "D2", "I1", "I2", "SP1", "SP2",
             "F1", "F2", "N1", "B1", "P1", "T1", "G1")
SEASONS = tuple("%02d%02d" % (y % 100, (y + 1) % 100) for y in range(2015, 2027))

# price columns: (over, under) and (home, away)
OU = {"pre": {"pin": ("P>2.5", "P<2.5"), "avg": ("Avg>2.5", "Avg<2.5"), "max": ("Max>2.5", "Max<2.5"),
              "b365": ("B365>2.5", "B365<2.5"), "bfe": ("BFE>2.5", "BFE<2.5"),
              "bbav": ("BbAv>2.5", "BbAv<2.5"), "bbmx": ("BbMx>2.5", "BbMx<2.5")},
      "c": {"pin": ("PC>2.5", "PC<2.5"), "avg": ("AvgC>2.5", "AvgC<2.5"), "max": ("MaxC>2.5", "MaxC<2.5"),
            "b365": ("B365C>2.5", "B365C<2.5"), "bfe": ("BFEC>2.5", "BFEC<2.5")}}
AH = {"pre": {"line": ("AHh", "BbAHh"), "pin": ("PAHH", "PAHA"), "avg": ("AvgAHH", "AvgAHA"),
              "max": ("MaxAHH", "MaxAHA"), "b365": ("B365AHH", "B365AHA"), "bfe": ("BFEAHH", "BFEAHA"),
              "bbav": ("BbAvAHH", "BbAvAHA"), "bbmx": ("BbMxAHH", "BbMxAHA")},
      "c": {"line": ("AHCh", None), "pin": ("PCAHH", "PCAHA"), "avg": ("AvgCAHH", "AvgCAHA"),
            "max": ("MaxCAHH", "MaxCAHA"), "b365": ("B365CAHH", "B365CAHA"), "bfe": ("BFECAHH", "BFECAHA")}}


def _read_raw(path: Path) -> pd.DataFrame:
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig") if raw[:3] == b"\xef\xbb\xbf" else raw.decode("latin-1")
    rows = list(csv.reader(io.StringIO(text)))
    head = [h.strip().lstrip("\ufeff") for h in rows[0]]
    body = [r + [""] * (len(head) - len(r)) for r in rows[1:] if any(c.strip() for c in r)]
    d = pd.DataFrame([r[:len(head)] for r in body], columns=head)
    return d.loc[:, ~pd.Index(head).duplicated()]


def _num(d, c):
    return pd.to_numeric(d[c], errors="coerce") if (c and c in d) else pd.Series(np.nan, index=d.index)


# ============================================================================================ prices
def prices():
    out = []
    for s in SEASONS:
        for div in MAIN_DIVS:
            p = RAW / f"mmz4281_{s}_{div}.csv"
            if not p.exists():
                continue
            d = _read_raw(p)
            if "HomeTeam" not in d or d.empty:
                continue
            r = pd.DataFrame({"div": div, "season": s,
                              "date": pd.to_datetime(d.Date.str.strip(), dayfirst=True, errors="coerce", format="mixed"),
                              "home": d.HomeTeam.str.strip(), "away": d.AwayTeam.str.strip(),
                              "time": d["Time"].str.strip() if "Time" in d else ""})
            for kind, books in OU.items():
                for b, (o, u) in books.items():
                    r[f"ou_{kind}_{b}_o"], r[f"ou_{kind}_{b}_u"] = _num(d, o), _num(d, u)
            for kind, books in AH.items():
                for b, (h, a) in books.items():
                    if b == "line":
                        ln = _num(d, h)
                        if a:
                            ln = ln.fillna(_num(d, a))
                        r[f"ah_{kind}_line"] = ln
                    else:
                        r[f"ah_{kind}_{b}_h"], r[f"ah_{kind}_{b}_a"] = _num(d, h), _num(d, a)
            out.append(r)
    X = pd.concat(out, ignore_index=True)
    X = X[X.date.notna() & X.home.ne("") & X.away.ne("")].reset_index(drop=True)
    J = pd.read_parquet(PRIV0 / "closing/joined.parquet", columns=["div", "season", "date", "home", "away", "gid"])
    J = J.drop_duplicates(["div", "season", "date", "home", "away"])
    X = X.merge(J, on=["div", "season", "date", "home", "away"], how="left")
    X["gid"] = X.gid.fillna(-1).astype(int)
    PRIV.mkdir(parents=True, exist_ok=True)
    X.to_parquet(PRIV / "prices.parquet", index=False)
    print("price rows", len(X), "with gid", int((X.gid >= 0).sum()), flush=True)


# ============================================================================================ schedule fields
def sched():
    """Per game and side: days since the team's previous game (any competition in the games table, strictly earlier
    date), games in the previous 7 / 14 / 28 days, days since its last continental club game (UEFA / CONMEBOL / AFC ...
    club competitions, intl_club flag) and since its last domestic cup game, and days to its next continental club
    game. Pre-game timing: past games are results already played; the NEXT continental fixture is taken from the
    published fixture list (UEFA/CONMEBOL fixtures are fixed at the draw, weeks ahead); it is flagged separately
    (nx_*) and reported on its own, because a rescheduled fixture could leak."""
    g = pd.read_parquet(PRIV0 / "tables/games.parquet", columns=["date", "kh", "ka", "intl_club", "cup", "comp"])
    g["gid"] = np.arange(len(g))
    friendly = g.comp.str.contains("friendly", case=False)
    euro = g.intl_club & ~friendly
    cupd = g.cup & ~g.intl_club & ~friendly
    L = pd.concat([pd.DataFrame({"gid": g.gid, "team": g.kh, "side": "h", "date": g.date, "euro": euro, "cup": cupd,
                                 "fr": friendly}),
                   pd.DataFrame({"gid": g.gid, "team": g.ka, "side": "a", "date": g.date, "euro": euro, "cup": cupd,
                                 "fr": friendly})])
    L = L.sort_values(["team", "date", "gid"]).reset_index(drop=True)
    d = L.date.values.astype("datetime64[D]").astype(np.int64)
    team = L.team.values
    out = {}
    # previous distinct earlier dates (lags over rows; skip same-date rows)
    def lagdays(k):
        sh = np.roll(d, k)
        same = np.roll(team, k) == team
        same[:k] = False
        return np.where(same, d - sh, np.nan)
    lags = [lagdays(k) for k in range(1, 9)]
    # days since previous game on a strictly earlier date
    prev = np.full(len(L), np.nan)
    for lg in lags[::-1]:
        prev = np.where(np.isfinite(lg) & (lg > 0), lg, prev)
    out["rest"] = np.minimum(prev, 60)
    for w in (7, 14, 28):
        out[f"n{w}"] = sum(((lg > 0) & (lg <= w)).astype(float) for lg in lags)
    # last continental / cup game before this date
    def last_flag(flag):
        s = pd.Series(np.where(flag, d, np.nan)).groupby(team).shift(1)
        s = s.groupby(team).ffill()
        v = d - s.to_numpy()
        return np.where(v > 0, np.minimum(v, 60), 60)
    out["pe"] = last_flag(L.euro.values)
    out["pc"] = last_flag(L.cup.values)
    # next continental game after this date (fixture list)
    s = pd.Series(np.where(L.euro.values, d, np.nan)).groupby(team).shift(-1)
    s = s.groupby(team).bfill()
    v = s.to_numpy() - d
    out["nx"] = np.where(v > 0, np.minimum(v, 60), 60)
    # next game of any kind (fixture list): days to next
    s = pd.Series(d.astype(float)).groupby(team).shift(-1).to_numpy() - d
    out["nxa"] = np.where(s > 0, np.minimum(s, 60), 60)
    S = pd.DataFrame({"gid": L.gid, "side": L.side, **out})
    W = S[S.side == "h"].drop(columns="side").set_index("gid").add_prefix("h_").join(
        S[S.side == "a"].drop(columns="side").set_index("gid").add_prefix("a_"))
    W = W.reset_index().sort_values("gid")
    W.to_parquet(PRIV / "sched.parquet", index=False)
    print("sched rows", len(W), W.describe().T[["mean", "50%"]].to_string(), flush=True)


# ============================================================================================ margin model
HGB = dict(loss="poisson", learning_rate=0.1, max_iter=120, max_leaf_nodes=31, min_samples_leaf=300,
           l2_regularization=1.0, max_bins=63)
SCHED_COLS = ["h_rest", "a_rest", "h_n14", "a_n14", "h_pe", "a_pe", "h_pc", "a_pc"]


def margin(first=2016, last=2026, warm=2007, which="both"):
    """Walk-forward home-goal and away-goal models. Stage 1 (team ratings, walk-forward) gives lh, la. Stage 2: a
    HistGradientBoosting Poisson model per side on the same stage-1 feature table used for totals, with and without the
    backward-looking schedule fields, refit each 1 January on games whose result was known by then."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    g = pd.read_parquet(PRIV0 / "tables/games.parquet", columns=["date", "ft_h", "ft_a"])
    F = pd.read_parquet(PRIV0 / "folds/features.parquet")
    S = pd.read_parquet(PRIV / "sched.parquet")
    assert (F.gid.to_numpy() == np.arange(len(g))).all() and (S.gid.to_numpy() == np.arange(len(g))).all()
    X0 = F.drop(columns="gid")
    X1 = pd.concat([X0, S[SCHED_COLS]], axis=1)
    yr = g.date.dt.year.to_numpy()
    jan = g.date.values.astype("datetime64[D]")
    ready = (np.expm1(F.ngh.to_numpy()) >= 2.5) & (np.expm1(F.nga.to_numpy()) >= 2.5)
    out = pd.DataFrame({"gid": np.arange(len(g)), "lh1": np.exp(F.llh), "la1": np.exp(F.lla)})
    variants = {"gbm": X0, "gbms": X1} if which == "both" else {which: (X0 if which == "gbm" else X1)}
    for v in variants:
        out[f"lh_{v}"] = np.nan
        out[f"la_{v}"] = np.nan
    for year in range(first, last + 1):
        start = np.datetime64(f"{year}-01-01")
        te = (yr == year) & ready
        tr = ready & (yr >= warm) & ((jan + np.timedelta64(1, "D")) <= start)
        idx = np.flatnonzero(tr)[-160_000:]
        for v, X in variants.items():
            for side, y in (("h", g.ft_h.to_numpy(float)), ("a", g.ft_a.to_numpy(float))):
                t = time.time()
                reg = HistGradientBoostingRegressor(**HGB, random_state=year)
                reg.fit(X.iloc[idx], y[idx])
                out.loc[te, f"l{side}_{v}"] = reg.predict(X[te])
                print(year, v, side, len(idx), round(time.time() - t), "s", flush=True)
    out.to_parquet(PRIV / f"margin_{which}.parquet", index=False)
    print("margin saved", flush=True)


def totals_sched(first=2016, last=2026, warm=2007):
    """Stage-2 totals (first-half goals, 90-minute goals, corners) refit exactly as ../experiments.py folds() does, plus
    the backward-looking schedule fields. Output m2s_<family> beside the original m2_<family>."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    M0 = pd.read_parquet(PRIV0 / "folds/model.parquet")
    F = pd.read_parquet(PRIV0 / "folds/features.parquet")
    S = pd.read_parquet(PRIV / "sched.parquet")
    X = pd.concat([F.drop(columns="gid"), S[SCHED_COLS]], axis=1)
    yr = M0.date.dt.year.to_numpy()
    jan = M0.date.values.astype("datetime64[D]")
    ready = (M0.ngh.to_numpy() >= 3) & (M0.nga.to_numpy() >= 3)
    cready = (M0.cngh.to_numpy() >= 3) & (M0.cnga.to_numpy() >= 3)
    out = M0[["gid"]].copy()
    for f in ("ft", "fh", "corners"):
        Y = M0["y_" + f].to_numpy(float)
        out["m2s_" + f] = np.nan
        for year in range(first, last + 1):
            start = np.datetime64(f"{year}-01-01")
            te = (yr == year) & ready
            ok = np.isfinite(Y) & ready & (yr >= warm) & ((jan + np.timedelta64(1, "D")) <= start)
            if f == "corners":
                ok &= cready
                te &= cready
            idx = np.flatnonzero(ok)[-160_000:]
            reg = HistGradientBoostingRegressor(**HGB, random_state=year)
            reg.fit(X.iloc[idx], Y[idx])
            out.loc[te, "m2s_" + f] = reg.predict(X[te])
            print("totals", f, year, len(idx), flush=True)
    out.to_parquet(PRIV / "totals_sched.parquet", index=False)


# ============================================================================================ shared helpers
def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


class Draws:
    n = 0


def boot_ci(x, rng, B=10000, chunk=250):
    x = np.asarray(x, float)
    if len(x) < 2:
        return (np.nan, np.nan)
    out = []
    chunk = max(1, min(chunk, int(2e7 // len(x))))
    for lo in range(0, B, chunk):
        nb = min(chunk, B - lo)
        idx = rng.integers(0, len(x), size=(nb, len(x)))
        out.append(x[idx].mean(1))
        Draws.n += idx.size
    out = np.concatenate(out)
    return float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))


def demargin(a, b):
    a = np.where(a > 1, a, np.nan)
    b = np.where(b > 1, b, np.nan)
    ia, ib = 1 / a, 1 / b
    return ia / (ia + ib)


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def brier(p, y):
    return float(((p - y) ** 2).mean())


KMAX = 10


def margin_pmf(lh, la, rho=0.0):
    """P(home goals - away goals = k), k = -KMAX..KMAX, independent Poisson with the Dixon-Coles low-score factor."""
    lh = np.clip(np.asarray(lh, float), 0.05, 8)
    la = np.clip(np.asarray(la, float), 0.05, 8)
    k = np.arange(KMAX + 1)
    ph = stats.poisson.pmf(k[None, :], lh[:, None])
    pa = stats.poisson.pmf(k[None, :], la[:, None])
    J = ph[:, :, None] * pa[:, None, :]
    if rho:
        J[:, 0, 0] *= 1 - lh * la * rho
        J[:, 0, 1] *= 1 + lh * rho
        J[:, 1, 0] *= 1 + la * rho
        J[:, 1, 1] *= 1 - rho
        J = np.clip(J, 0, None)
    J /= J.sum((1, 2), keepdims=True)
    M = np.zeros((len(lh), 2 * KMAX + 1))
    for i in range(KMAX + 1):
        for j in range(KMAX + 1):
            M[:, i - j + KMAX] += J[:, i, j]
    return M


def margin_pmf_chunked(lh, la, rho=0.0, chunk=100_000):
    return np.concatenate([margin_pmf(lh[i:i + chunk], la[i:i + chunk], rho) for i in range(0, len(lh), chunk)])


MARG = np.arange(-KMAX, KMAX + 1)


def _sublines(L):
    L = np.asarray(L, float)
    q = np.isclose((L * 4) % 2, 1)       # quarter line
    return np.where(q, L - 0.25, L), np.where(q, L + 0.25, L)


def ah_settle(m, L, side, o, comm=0.0):
    """Realised return per unit stake. m = home margin, L = home handicap, side +1 home / -1 away, o decimal price."""
    r = 0.0
    for l in _sublines(L):
        adj = side * (m + l)
        r = r + np.where(adj > 0, (o - 1) * (1 - comm), np.where(adj < 0, -1.0, 0.0)) / 2
    return r


def ah_expect(M, L, side, o):
    """Expected return per unit stake and P(stake ahead) / P(stake behind) under the margin pmf M."""
    ev = np.zeros(len(L))
    pw = np.zeros(len(L))
    pl = np.zeros(len(L))
    for l in _sublines(L):
        adj = side[:, None] * (MARG[None, :] + l[:, None])
        win = (M * (adj > 0)).sum(1)
        lose = (M * (adj < 0)).sum(1)
        ev += (win * (o - 1) - lose) / 2
        pw += win / 2
        pl += lose / 2
    return ev, pw, pl


def ou_ret(over_pick, y_over, o_over, o_under, comm=0.0):
    price = np.where(over_pick, o_over, o_under)
    win = np.where(over_pick, y_over, ~y_over)
    return np.where(win, (price - 1) * (1 - comm), -1.0), win, price


# ============================================================================================ frame
def frame():
    P = pd.read_parquet(PRIV / "prices.parquet")
    P = P[P.gid >= 0].drop_duplicates("gid")
    g = pd.read_parquet(PRIV0 / "tables/games.parquet", columns=["comp", "date", "ft_h", "ft_a", "ht_h", "ht_a", "c_h", "c_a"])
    g["gid"] = np.arange(len(g))
    D = P.merge(g.drop(columns="date"), on="gid", how="left")
    S = pd.read_parquet(PRIV / "sched.parquet")
    D = D.merge(S, on="gid", how="left")
    Mg = pd.read_parquet(PRIV / "margin_both.parquet")
    D = D.merge(Mg, on="gid", how="left")
    choice = json.loads((SOC / "results/choice.json").read_text())["ft"]["model"]
    MP = pd.read_parquet(PRIV0 / "folds/model_probs.parquet", columns=["gid", "family", f"{choice}_mean", f"{choice}_p2.5"])
    MP = MP[MP.family == "ft"].drop(columns="family").rename(columns={f"{choice}_mean": "ft_mean", f"{choice}_p2.5": "p_ou"})
    D = D.merge(MP, on="gid", how="left")
    M0 = pd.read_parquet(PRIV0 / "folds/model.parquet", columns=["gid", "m1_ft", "m2_ft"])
    D = D.merge(M0, on="gid", how="left")
    D["period"] = np.where(D.date <= DEV_END, "dev", np.where((D.date >= TEST_START) & (D.date <= TEST_END), "test", "out"))
    D["lower"] = D["div"].isin(LOWER)
    D["margin"] = D.ft_h - D.ft_a
    D["y_over"] = (D.ft_h + D.ft_a) >= 3
    return D.sort_values("date").reset_index(drop=True)


# ============================================================================================ totals precision
TLINES = {"fh": (0.5, 1.5, 2.5), "ft": (1.5, 2.5, 3.5, 4.5), "corners": (8.5, 9.5, 10.5, 11.5)}


def totals_probs():
    """Walk-forward probabilities for the three totals families, 2016-2026: the chosen variant as already evaluated
    (../folds/model_probs.parquet) and the same variant with the schedule fields added to stage 2 (NB size + per-line
    Platt fitted on the five earlier years, exactly as ../experiments.py evaluate())."""
    import experiments as X
    choice = json.loads((SOC / "results/choice.json").read_text())
    df = pd.read_parquet(PRIV0 / "folds/model.parquet")
    df = df.merge(pd.read_parquet(PRIV / "totals_sched.parquet"), on="gid")
    for f in ("ft", "fh", "corners"):
        df[f"mb_{f}"] = 0.5 * (df[f"m1_{f}"] + df[f"m2_{f}"])
        df[f"mbs_{f}"] = 0.5 * (df[f"m1_{f}"] + df[f"m2s_{f}"])
    MP = pd.read_parquet(PRIV0 / "folds/model_probs.parquet")
    out = []
    for f in ("fh", "ft", "corners"):
        ch = choice[f]["model"]
        base_col = {"m2": f"m2_{f}", "mb": f"mb_{f}"}[choice[f]["mean"]]
        new_col = {"m2": f"m2s_{f}", "mb": f"mbs_{f}"}[choice[f]["mean"]]
        X.LINES[f] = TLINES[f]
        for year in range(2016, 2027):
            cal = range(max(2013, year - 5), year)
            te = df[(df.date.dt.year == year) & np.isfinite(df["y_" + f]) & np.isfinite(df[base_col]) & np.isfinite(df[new_col])]
            r0, pl0 = X.calibrators(df, f, base_col, cal)
            r1, pl1 = X.calibrators(df, f, new_col, cal)
            p0 = X.probs(te, f, base_col, r0, pl0)
            p1 = X.probs(te, f, new_col, r1, pl1)
            k = pd.DataFrame({"gid": te.gid.to_numpy(), "family": f, "year": year, "comp": te.comp.to_numpy(),
                              "y": te["y_" + f].to_numpy(), "mean_base": te[base_col].to_numpy(),
                              "mean_sched": te[new_col].to_numpy()})
            for ln in TLINES[f]:
                k[f"pb_{ln}"] = p0[ln]
                k[f"ps_{ln}"] = p1[ln]
            out.append(k)
            print("totals_probs", f, year, len(k), flush=True)
    T = pd.concat(out, ignore_index=True)
    T.to_parquet(PRIV / "totals_probs.parquet", index=False)


# ============================================================================================ market evaluation
MARGIN_VARIANT, RHO = "gbms", -0.05      # chosen on dev (see results/edge_dev_margin_models.csv)
THRS = (0.02, 0.04, 0.06, 0.08)
SUBSETS = ("all", "lower")
BFE_COMM = 0.05


def _first(*cols):
    out = cols[0].copy()
    for c in cols[1:]:
        out = np.where(np.isfinite(out), out, c)
    return out


def market_cols(D):
    """Model and market quantities per game. Prices are only read here, after every model choice was fixed."""
    D = D.copy()
    # ---- over/under 2.5
    D["q_ou_open"] = _first(demargin(D.ou_pre_pin_o, D.ou_pre_pin_u), demargin(D.ou_pre_avg_o, D.ou_pre_avg_u),
                            demargin(D.ou_pre_bbav_o, D.ou_pre_bbav_u))
    D["q_ou_close"] = _first(demargin(D.ou_c_pin_o, D.ou_c_pin_u), demargin(D.ou_c_avg_o, D.ou_c_avg_u))
    D["ou_open_avg_o"] = _first(D.ou_pre_avg_o.to_numpy(), D.ou_pre_bbav_o.to_numpy())
    D["ou_open_avg_u"] = _first(D.ou_pre_avg_u.to_numpy(), D.ou_pre_bbav_u.to_numpy())
    D["ou_open_max_o"] = _first(D.ou_pre_max_o.to_numpy(), D.ou_pre_bbmx_o.to_numpy())
    D["ou_open_max_u"] = _first(D.ou_pre_max_u.to_numpy(), D.ou_pre_bbmx_u.to_numpy())
    # ---- Asian handicap: model margin distribution
    ok = D[f"lh_{MARGIN_VARIANT}"].notna().to_numpy()
    M = np.full((len(D), 2 * KMAX + 1), np.nan)
    M[ok] = margin_pmf_chunked(D.loc[ok, f"lh_{MARGIN_VARIANT}"].to_numpy(), D.loc[ok, f"la_{MARGIN_VARIANT}"].to_numpy(), RHO)
    D["ah_open_line"] = D.ah_pre_line
    D["ah_open_pin_h"], D["ah_open_pin_a"] = D.ah_pre_pin_h, D.ah_pre_pin_a
    D["ah_open_avg_h"] = _first(D.ah_pre_avg_h.to_numpy(), D.ah_pre_bbav_h.to_numpy())
    D["ah_open_avg_a"] = _first(D.ah_pre_avg_a.to_numpy(), D.ah_pre_bbav_a.to_numpy())
    D["ah_open_max_h"] = _first(D.ah_pre_max_h.to_numpy(), D.ah_pre_bbmx_h.to_numpy())
    D["ah_open_max_a"] = _first(D.ah_pre_max_a.to_numpy(), D.ah_pre_bbmx_a.to_numpy())
    D["q_ah_open"] = _first(demargin(D.ah_open_pin_h, D.ah_open_pin_a), demargin(D.ah_open_avg_h, D.ah_open_avg_a))
    D["q_ah_close"] = _first(demargin(D.ah_c_pin_h, D.ah_c_pin_a), demargin(D.ah_c_avg_h, D.ah_c_avg_a))
    for when, L, q in (("open", "ah_open_line", "q_ah_open"), ("close", "ah_c_line", "q_ah_close")):
        Lv = D[L].to_numpy(float)
        qv = D[q].to_numpy(float)
        good = ok & np.isfinite(Lv)
        Lz = np.where(good, Lv, 0.0)
        Mz = np.where(good[:, None], M, 0.0)
        for side, sg, qs in (("h", 1, qv), ("a", -1, 1 - qv)):
            fair = 1 / np.clip(qs, 1e-3, 1)
            ev, pw, pl = ah_expect(Mz, Lz, np.full(len(D), sg), np.where(np.isfinite(fair), fair, 2.0))
            D[f"ev_{when}_{side}"] = np.where(good & np.isfinite(qs), ev, np.nan)        # EV at de-margined fair price
            D[f"pw_{when}_{side}"] = np.where(good, pw, np.nan)
            D[f"pl_{when}_{side}"] = np.where(good, pl, np.nan)
    # model P(home covers) for half-ball closing lines (no push), for the Brier comparison
    Lc = D.ah_c_line.to_numpy(float)
    half = np.isfinite(Lc) & np.isclose(np.mod(Lc, 1), 0.5)
    D["ah_c_half"] = half
    D["p_ah_close_h"] = np.where(half & ok, D.pw_close_h, np.nan)
    D["y_ah_close_h"] = np.where(half, (D.margin + np.nan_to_num(Lc)) > 0, np.nan)
    return D


def _ret_block(r, ret, rng, label, boot=True):
    ok = np.isfinite(ret)
    r[f"n_{label}"] = int(ok.sum())
    r[f"roi_{label}"] = float(ret[ok].mean()) if ok.sum() else np.nan
    if boot and ok.sum() >= 30:
        r[f"roi_{label}_lo"], r[f"roi_{label}_hi"] = boot_ci(ret[ok], rng)


def eval_ou(D, subset, thr, rng, boot=True):
    x = D[np.isfinite(D.p_ou) & np.isfinite(D.q_ou_open) & D.y_over.notna()]
    if subset == "lower":
        x = x[x.lower]
    p, q = x.p_ou.to_numpy(), x.q_ou_open.to_numpy()
    over = p > q
    m = np.abs(p - q) >= thr
    x, over = x[m], over[m]
    y = x.y_over.to_numpy(bool)
    r = dict(market="OU2.5", subset=subset, threshold=thr, bets=len(x), games=len(x))
    if not len(x):
        return r
    win = np.where(over, y, ~y)
    k = int(win.sum())
    r["hit"], (r["hit_lo"], r["hit_hi"]) = k / len(x), wilson(k, len(x))
    qo = np.where(over, x.q_ou_open, 1 - x.q_ou_open)
    r["market_open_p_side"] = float(qo.mean())
    for lab, (co, cu, comm) in {"open_avg": ("ou_open_avg_o", "ou_open_avg_u", 0), "open_max": ("ou_open_max_o", "ou_open_max_u", 0),
                                "open_pin": ("ou_pre_pin_o", "ou_pre_pin_u", 0), "open_bfe": ("ou_pre_bfe_o", "ou_pre_bfe_u", BFE_COMM),
                                "close_avg": ("ou_c_avg_o", "ou_c_avg_u", 0), "close_pin": ("ou_c_pin_o", "ou_c_pin_u", 0)}.items():
        price = np.where(over, x[co], x[cu]).astype(float)
        price = np.where(price > 1, price, np.nan)
        ret = np.where(np.isfinite(price), np.where(win, (price - 1) * (1 - comm), -1.0), np.nan)
        _ret_block(r, ret, rng, lab, boot and lab in ("open_avg", "open_max", "open_pin", "open_bfe"))
    qc = np.where(over, x.q_ou_close, 1 - x.q_ou_close)
    okc = np.isfinite(qc)
    r["clv_n"] = int(okc.sum())
    if okc.sum():
        r["clv_share_toward"] = float((qc[okc] > qo[okc]).mean())
        r["clv_share_away"] = float((qc[okc] < qo[okc]).mean())
        r["clv_mean_dq"] = float((qc[okc] - qo[okc]).mean())
        pa = np.where(over, x.ou_open_avg_o, x.ou_open_avg_u).astype(float)
        e = qc * pa - 1          # opening-average bet valued at the de-margined close
        r["clv_ev_open_avg_at_close"] = float(np.nanmean(e[okc]))
        if boot and okc.sum() >= 30:
            r["clv_mean_dq_lo"], r["clv_mean_dq_hi"] = boot_ci((qc - qo)[okc], rng)
    return r


def eval_ah(D, subset, thr, rng, boot=True):
    x = D[np.isfinite(D.ev_open_h) & np.isfinite(D.ev_open_a) & D.margin.notna()]
    if subset == "lower":
        x = x[x.lower]
    home = (x.ev_open_h >= x.ev_open_a).to_numpy()
    ev = np.where(home, x.ev_open_h, x.ev_open_a)
    m = ev >= thr
    x, home = x[m], home[m]
    r = dict(market="AH", subset=subset, threshold=thr, bets=len(x), games=len(x))
    if not len(x):
        return r
    sg = np.where(home, 1, -1)
    L = x.ah_open_line.to_numpy(float)
    mg = x.margin.to_numpy(float)
    r["share_home"] = float(home.mean())
    r["model_ev_fair"] = float(ev[m].mean())
    qo = np.where(home, x.q_ah_open, 1 - x.q_ah_open)
    r["market_open_p_side"] = float(np.nanmean(qo))
    first = True
    for lab, (ch, ca, comm) in {"open_avg": ("ah_open_avg_h", "ah_open_avg_a", 0), "open_max": ("ah_open_max_h", "ah_open_max_a", 0),
                                "open_pin": ("ah_open_pin_h", "ah_open_pin_a", 0), "open_bfe": ("ah_pre_bfe_h", "ah_pre_bfe_a", BFE_COMM)}.items():
        price = np.where(home, x[ch], x[ca]).astype(float)
        price = np.where(price > 1, price, np.nan)
        ret = np.where(np.isfinite(price), ah_settle(mg, L, sg, np.nan_to_num(price, nan=2.0), comm), np.nan)
        if first:
            dec = ret[np.isfinite(ret) & (ret != 0)]
            k = int((dec > 0).sum())
            r["hit_decided"], (r["hit_lo"], r["hit_hi"]) = (k / len(dec) if len(dec) else np.nan), wilson(k, len(dec))
            r["push_share"] = float((ret[np.isfinite(ret)] == 0).mean())
            first = False
        _ret_block(r, ret, rng, lab, boot)
    # same bet (opening line) at closing prices where the closing line equals the opening line
    Lc = x.ah_c_line.to_numpy(float)
    same = np.isclose(Lc, L)
    moved_toward = np.where(home, Lc < L, Lc > L) & np.isfinite(Lc)
    moved_away = np.where(home, Lc > L, Lc < L) & np.isfinite(Lc)
    qc = np.where(home, x.q_ah_close, 1 - x.q_ah_close)
    tow = moved_toward | (same & (qc > qo))
    awy = moved_away | (same & (qc < qo))
    okc = np.isfinite(Lc) & np.isfinite(qc) & np.isfinite(qo)
    r["clv_n"] = int(okc.sum())
    if okc.sum():
        r["clv_share_toward"] = float(tow[okc].mean())
        r["clv_share_away"] = float(awy[okc].mean())
        r["clv_line_moved_toward"] = float(moved_toward[okc].mean())
        r["clv_line_moved_away"] = float(moved_away[okc].mean())
        s2 = okc & same
        r["clv_same_line_mean_dq"] = float((qc - qo)[s2].mean()) if s2.sum() else np.nan
    return r


def logit_fit(y, Z):
    Z = np.column_stack([np.ones(len(y)), Z])
    b = np.zeros(Z.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-Z @ b))
        H = (Z * (p * (1 - p))[:, None]).T @ Z
        step = np.linalg.solve(H, Z.T @ (y - p))
        b += step
        if np.abs(step).max() < 1e-10:
            break
    return b, np.sqrt(np.diag(np.linalg.inv(H)))


def forecast_table(D, period):
    rows = []
    x = D[np.isfinite(D.p_ou) & np.isfinite(D.q_ou_open) & np.isfinite(D.q_ou_close) & D.y_over.notna()]
    for sub in SUBSETS:
        z = x if sub == "all" else x[x.lower]
        y = z.y_over.to_numpy(float)
        for name, p in (("model", z.p_ou), ("market_open", z.q_ou_open), ("market_close", z.q_ou_close)):
            rows.append(dict(period=period, market="OU2.5", subset=sub, forecaster=name, n=len(z), brier=brier(p.to_numpy(), y),
                             logloss=ll(p.to_numpy(), y)))
    x = D[D.ah_c_half & np.isfinite(D.p_ah_close_h) & np.isfinite(D.q_ah_close)]
    for sub in SUBSETS:
        z = x if sub == "all" else x[x.lower]
        y = z.y_ah_close_h.to_numpy(float)
        for name, p in (("model", z.p_ah_close_h), ("market_close", z.q_ah_close)):
            rows.append(dict(period=period, market="AH half-ball close", subset=sub, forecaster=name, n=len(z),
                             brier=brier(p.to_numpy(), y), logloss=ll(p.to_numpy(), y)))
        if len(z) > 100:   # encompassing: logit(y) on logit(market), logit(model)
            Z = np.column_stack([special.logit(np.clip(z.q_ah_close, 1e-4, 1 - 1e-4)), special.logit(np.clip(z.p_ah_close_h, 1e-4, 1 - 1e-4))])
            b, se = logit_fit(y, Z)
            rows.append(dict(period=period, market="AH half-ball close", subset=sub, forecaster="encompassing", n=len(z),
                             coef_market=b[1], se_market=se[1], coef_model=b[2], se_model=se[2]))
    x = D[np.isfinite(D.p_ou) & np.isfinite(D.q_ou_close) & D.y_over.notna()]
    if len(x) > 100:
        Z = np.column_stack([special.logit(np.clip(x.q_ou_close, 1e-4, 1 - 1e-4)), special.logit(np.clip(x.p_ou, 1e-4, 1 - 1e-4))])
        b, se = logit_fit(x.y_over.to_numpy(float), Z)
        rows.append(dict(period=period, market="OU2.5", subset="all", forecaster="encompassing", n=len(x),
                         coef_market=b[1], se_market=se[1], coef_model=b[2], se_model=se[2]))
    return rows


def sched_checks(D, period, rng):
    """Does the closing market miss schedule information? Residual = outcome - de-margined close, by schedule bin.
    The bins were written down before looking: continental game in the last 4 days (home only / away only), rest
    difference of 3+ days, and 2+ more games in the last 14 days."""
    rows = []
    x = D[D.ah_c_half & np.isfinite(D.q_ah_close)]
    xo = D[np.isfinite(D.q_ou_close) & D.y_over.notna()]
    bins = {"home_euro_le4_only": lambda z: (z.h_pe <= 4) & (z.a_pe > 4),
            "away_euro_le4_only": lambda z: (z.a_pe <= 4) & (z.h_pe > 4),
            "home_rest_3plus_more": lambda z: (z.h_rest - z.a_rest) >= 3,
            "away_rest_3plus_more": lambda z: (z.a_rest - z.h_rest) >= 3,
            "home_2plus_more_games14": lambda z: (z.h_n14 - z.a_n14) >= 2,
            "away_2plus_more_games14": lambda z: (z.a_n14 - z.h_n14) >= 2,
            "either_euro_le4": lambda z: (z.h_pe <= 4) | (z.a_pe <= 4),
            "home_euro_next_le4": lambda z: z.h_nx <= 4,
            "away_euro_next_le4": lambda z: z.a_nx <= 4}
    for name, f in bins.items():
        for mk, z, yc, qc in (("AH half-ball close (home cover)", x, "y_ah_close_h", "q_ah_close"),
                              ("OU2.5 close (over)", xo, "y_over", "q_ou_close")):
            m = f(z).fillna(False).to_numpy(bool)
            res = (z[yc].astype(float) - z[qc]).to_numpy()[m]
            r = dict(period=period, market=mk, bin=name, n=int(m.sum()))
            if m.sum() >= 30:
                r["mean_residual"] = float(res.mean())
                r["se"] = float(res.std() / np.sqrt(len(res)))
                r["t"] = r["mean_residual"] / r["se"]
                if name.startswith("home") or name.startswith("away") or mk.startswith("OU"):
                    mm = (z[yc].astype(float) - D.loc[z.index, "p_ah_close_h" if mk.startswith("AH") else "p_ou"]).to_numpy()[m]
                    r["model_mean_residual"] = float(np.nanmean(mm))
            rows.append(r)
    return rows


# ============================================================================================ steps: dev / test
LOWER_COMPS = {"Soccer/" + c for c in ("EFL League One", "EFL League Two", "National League", "Scottish Championship",
                                         "Scottish League One", "Scottish League Two", "Serie B", "Segunda Division")}


def margin_dev():
    """Margin-model choice on dev years only: rho fitted on 2016-2019, variants compared on 2020-2022."""
    g = pd.read_parquet(PRIV0 / "tables/games.parquet", columns=["date", "ft_h", "ft_a"])
    Mg = pd.read_parquet(PRIV / "margin_both.parquet")
    M0 = pd.read_parquet(PRIV0 / "folds/model.parquet", columns=["m2_ft"])
    d = pd.concat([g, Mg, M0], axis=1)
    d["lh_split"] = d.m2_ft * d.lh1 / (d.lh1 + d.la1)
    d["la_split"] = d.m2_ft * d.la1 / (d.lh1 + d.la1)
    d = d.rename(columns={"lh1": "lh_stage1", "la1": "la_stage1"})
    yr = d.date.dt.year
    ok = d.lh_gbm.notna() & d.lh_gbms.notna() & d.m2_ft.notna()
    rows = []
    for per, (a, b) in {"2016-2019": (2016, 2019), "2020-2022": (2020, 2022)}.items():
        x = d[ok & (yr >= a) & (yr <= b)]
        mg = (x.ft_h - x.ft_a).to_numpy()
        y = np.select([mg > 0, mg == 0], [0, 1], 2)
        for v in ("stage1", "split", "gbm", "gbms"):
            for rho in (0.0, -0.05, -0.1):
                M = margin_pmf_chunked(x[f"lh_{v}"].to_numpy(), x[f"la_{v}"].to_numpy(), rho)
                P3 = np.column_stack([M[:, KMAX + 1:].sum(1), M[:, KMAX], M[:, :KMAX].sum(1)])
                rows.append(dict(years=per, variant=v, rho=rho, games=len(x),
                                 logloss_1x2=float(-np.log(np.clip(P3[np.arange(len(y)), y], 1e-9, 1)).mean()),
                                 brier_margin_lines=float(np.mean([brier(M[:, KMAX + int(k + 0.5):].sum(1), (mg > k).astype(float))
                                                                   for k in (-1.5, -0.5, 0.5, 1.5)])),
                                 mae_margin=float(np.abs(mg - (M * MARG).sum(1)).mean())))
    pd.DataFrame(rows).to_csv(RES / "edge_dev_margin_models.csv", index=False)


def precision(B=1000, seed=5):
    """First-half goals and corners (and 90-minute goals for reference): precision and calibration of the existing
    walk-forward probabilities on dev (2016-2022) and the untouched test years (2023-2026), against the naive rate of
    the competition's previous three calendar years. No prices exist for these markets."""
    rng = np.random.default_rng(seed)
    T = pd.read_parquet(PRIV / "totals_probs.parquet")
    T = T[T.year <= 2026]
    g = pd.read_parquet(PRIV0 / "folds/model.parquet", columns=["gid", "date", "comp", "y_ft", "y_fh", "y_corners"])
    g = g[g.date <= TEST_END]
    T = T.merge(g[["gid", "date"]], on="gid")
    T = T[T.date <= TEST_END]
    T["lower"] = T.comp.isin(LOWER_COMPS)
    T["period"] = np.where(T.date <= DEV_END, "dev", "test")
    rows, cal = [], []
    for f, lines in TLINES.items():
        gy = g[["comp", "date", "y_" + f]].dropna()
        gy["year"] = gy.date.dt.year
        for ln in lines:
            gy["o"] = (gy["y_" + f] > ln).astype(float)
            cy = gy.groupby(["comp", "year"]).o.agg(["sum", "count"]).reset_index()
            naive = {}
            cy = cy.set_index(["comp", "year"])
            x = T[T.family == f].copy()
            keys = list(zip(x.comp, x.year))
            nv = []
            for c, yv in keys:
                k = naive.get((c, yv))
                if k is None:
                    s_, n_ = 0.0, 0
                    for yy in (yv - 3, yv - 2, yv - 1):
                        if (c, yy) in cy.index:
                            s_ += cy.loc[(c, yy), "sum"]
                            n_ += cy.loc[(c, yy), "count"]
                    k = (s_ + 5 * 0.5) / (n_ + 5) if n_ else np.nan
                    naive[(c, yv)] = k
                nv.append(k)
            x["naive"] = nv
            x["yb"] = (x.y > ln).astype(float)
            for per in ("dev", "test"):
                for sub in ("all", "lower"):
                    z = x[(x.period == per) & (x.lower | (sub == "all")) & np.isfinite(x.naive)]
                    if len(z) < 50:
                        continue
                    pm, pn, y = z[f"pb_{ln}"].to_numpy(), z.naive.to_numpy(), z.yb.to_numpy()
                    dif = (pm - y) ** 2 - (pn - y) ** 2
                    lo, hi = boot_ci(dif, rng, B=B)
                    near = (pm >= 0.4) & (pm <= 0.6)
                    pick = pm > 0.5
                    hit = np.where(pick, y, 1 - y)
                    rows.append(dict(family=f, line=ln, period=per, subset=sub, games=len(z), base_rate=float(y.mean()),
                                     brier_model=brier(pm, y), brier_naive=brier(pn, y), brier_diff=float(dif.mean()),
                                     brier_diff_lo=lo, brier_diff_hi=hi, logloss_model=ll(pm, y), logloss_naive=ll(pn, y),
                                     near_even_games=int(near.sum()),
                                     near_even_pred=float(pm[near].mean()) if near.sum() else np.nan,
                                     near_even_obs=float(y[near].mean()) if near.sum() else np.nan,
                                     pick_hit=float(hit.mean()), pick_hit_near_even=float(hit[near].mean()) if near.sum() else np.nan,
                                     max_decile_gap=np.nan))
                    if sub == "all":
                        dec = pd.qcut(pm, 10, labels=False, duplicates="drop")
                        gaps = []
                        for dd in np.unique(dec):
                            mm = dec == dd
                            gaps.append(abs(pm[mm].mean() - y[mm].mean()))
                            cal.append(dict(family=f, line=ln, period=per, decile=int(dd), games=int(mm.sum()),
                                            pred=float(pm[mm].mean()), obs=float(y[mm].mean())))
                        rows[-1]["max_decile_gap"] = float(max(gaps))
    pd.DataFrame(rows).to_csv(RES / "edge_precision_softmarkets.csv", index=False)
    pd.DataFrame(cal).to_csv(RES / "edge_precision_calibration.csv", index=False)
    print(pd.DataFrame(rows).to_string(), flush=True)


FROZEN = RES / "edge_frozen.json"


def run_period(period, B=10000, seed=7):
    rng = np.random.default_rng(seed)
    if not (PRIV / "frame.parquet").exists():
        frame().to_parquet(PRIV / "frame.parquet", index=False)
    D = pd.read_parquet(PRIV / "frame.parquet")
    D = market_cols(D[D.period == period])
    rows = []
    for sub in SUBSETS:
        for thr in THRS:
            rows.append(eval_ou(D, sub, thr, rng, boot=True))
            rows.append(eval_ah(D, sub, thr, rng, boot=True))
    R = pd.DataFrame(rows)
    R.insert(0, "period", period)
    R.to_csv(RES / f"edge_{period}_rules.csv", index=False)
    pd.DataFrame(forecast_table(D, period)).to_csv(RES / f"edge_{period}_forecast.csv", index=False)
    pd.DataFrame(sched_checks(D, period, rng)).to_csv(RES / f"edge_{period}_schedule_checks.csv", index=False)
    # per division / per season breakdown for OU at threshold 0.04 and the CLV share (descriptive only)
    br = []
    for (dv, ss), z in D.groupby(["div", "season"]):
        r = eval_ou(z, "all", 0.04, rng, boot=False)
        r.update(div=dv, season=ss)
        br.append(r)
    pd.DataFrame(br).to_csv(RES / f"edge_{period}_ou_by_div_season.csv", index=False)
    return D, R


def dev():
    margin_dev()
    D, R = run_period("dev")
    # frozen rule per market: highest dev return at the best opening price (max over books), >= 300 bets
    fr = {}
    for mk in ("OU2.5", "AH"):
        z = R[(R.market == mk) & (R.n_open_max >= 300)].sort_values("roi_open_max", ascending=False).iloc[0]
        fr[mk] = dict(subset=z.subset, threshold=float(z.threshold), dev_bets=int(z.bets),
                      dev_roi_open_max=float(z.roi_open_max), dev_roi_open_avg=float(z.roi_open_avg))
    fr["clv_hypothesis"] = dict(market="OU2.5", subset="all", threshold=0.02,
                                claim="closing price moves toward the model side more often than away")
    fr["selection_rule"] = "highest dev return at the opening maximum price among 2 subsets x 4 thresholds, >= 300 bets"
    fr["rules_tried"] = dict(margin_models=12, totals_variants=18, bet_rules=16, schedule_checks=18)
    FROZEN.write_text(json.dumps(fr, indent=1))
    print(json.dumps(fr, indent=1), flush=True)


def test():
    fr = json.loads(FROZEN.read_text())
    D, R = run_period("test")
    rng = np.random.default_rng(99)
    # by test season for the frozen rules
    rows = []
    for ss, z in D.groupby("season"):
        r = eval_ou(z, fr["OU2.5"]["subset"], fr["OU2.5"]["threshold"], rng, boot=False)
        r["season"] = ss
        rows.append(r)
        r = eval_ah(z, fr["AH"]["subset"], fr["AH"]["threshold"], rng, boot=False)
        r["season"] = ss
        rows.append(r)
    pd.DataFrame(rows).to_csv(RES / "edge_test_frozen_by_season.csv", index=False)
    (RES / "edge_simulation.json").write_text(json.dumps({"draws": int(Draws.n),
                                                          "what": "game-level bootstrap resamples (returns, CLV) in the test step; dev, precision and sanity steps not counted"}))


def price_sanity():
    """Blanket returns (bet every home / every away side) per season and price source, as a check of the line
    convention and of the 'max' price column; and the frozen AH rule on the test years without season 2025-26, whose
    maximum away AH prices return +12.5% on EVERY away bet (a data anomaly, not a takeable price)."""
    D = pd.read_parquet(PRIV / "frame.parquet")
    D = D[D.margin.notna() & D.ah_pre_line.notna()]
    rows = []
    for ss, z in D.groupby("season"):
        L, mg = z.ah_pre_line.to_numpy(), z.margin.to_numpy()
        r = dict(season=ss, games=len(z), corr_line_margin=float(np.corrcoef(L, mg)[0, 1]))
        for b in ("avg", "max", "pin", "bfe"):
            h, a = z[f"ah_pre_{b}_h"].to_numpy(), z[f"ah_pre_{b}_a"].to_numpy()
            ok = (h > 1) & (a > 1)
            if ok.sum():
                comm = BFE_COMM if b == "bfe" else 0
                r[f"ah_{b}_home_all"] = float(ah_settle(mg[ok], L[ok], np.ones(ok.sum()), h[ok], comm).mean())
                r[f"ah_{b}_away_all"] = float(ah_settle(mg[ok], L[ok], -np.ones(ok.sum()), a[ok], comm).mean())
                r[f"ah_{b}_overround_median"] = float(np.median(1 / h[ok] + 1 / a[ok]))
        rows.append(r)
    pd.DataFrame(rows).to_csv(RES / "edge_price_sanity_by_season.csv", index=False)
    fr = json.loads(FROZEN.read_text())
    T = pd.read_parquet(PRIV / "frame.parquet")
    T = market_cols(T[(T.period == "test") & (T.season != "2526")])
    rng = np.random.default_rng(3)
    r = eval_ah(T, fr["AH"]["subset"], fr["AH"]["threshold"], rng, boot=True)
    r["note"] = "test years without season 2025-26"
    pd.DataFrame([r]).to_csv(RES / "edge_test_ah_frozen_excl_2526.csv", index=False)
    print(pd.DataFrame(rows).round(4).to_string(), "\n", r, flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "prices":
        prices()
    elif cmd == "sched":
        sched()
    elif cmd == "margin":
        margin(which=sys.argv[2] if len(sys.argv) > 2 else "both")
    elif cmd == "dev":
        dev()
    elif cmd == "test":
        test()
    elif cmd == "sanity":
        price_sanity()
    elif cmd == "precision":
        precision()
    elif cmd == "totals_probs":
        totals_probs()
    elif cmd == "totals_sched":
        totals_sched()


def posthoc():
    """POST-HOC (not a frozen rule): Scottish League Two over/under 2.5 at threshold 0.04, flagged by the closing-line
    test and seen in the by-division tables after the test step. Reported only as a hypothesis for a forward test."""
    D = pd.read_parquet(PRIV / "frame.parquet")
    rng = np.random.default_rng(17)
    rows = []
    for per in ("dev", "test"):
        X = market_cols(D[(D.period == per) & (D["div"] == "SC3")])
        for thr in THRS:
            r = eval_ou(X, "all", thr, rng, boot=True)
            r.update(period=per, div="SC3", note="post-hoc; 1 of 22 divisions; not a frozen rule")
            rows.append(r)
    pd.DataFrame(rows).to_csv(RES / "edge_posthoc_sc3.csv", index=False)
    print(pd.DataFrame(rows)[["period", "threshold", "bets", "hit", "hit_lo", "hit_hi", "market_open_p_side", "roi_open_avg",
                              "roi_open_avg_lo", "roi_open_avg_hi", "roi_open_max", "roi_open_max_lo", "roi_open_max_hi",
                              "roi_open_pin", "n_open_pin", "clv_share_toward"]].round(3).to_string(), flush=True)


if __name__ == "__main__" and sys.argv[1] == "posthoc":
    posthoc()
