"""Market-anchored soccer models (18 December 2026). Re-runnable.

Owner decisions (typed, 18 Dec 2026): historical closing lines may be used ("Sure") and bookmaker lines/prices may be
model INPUTS and priors ("Sure"). So here the market's own de-margined probability is the starting point and the models
only learn the residual: where, and by how much, the market tends to be wrong.

Protocol (MARKET_SPEC.md): development = games up to 31 Dec 2022; test = 1 Jan 2023 .. 15 Dec 2026, scored once with
frozen models and frozen bet rules (results/market_frozen.json is written by `dev` before `test` runs).
Caveat: the test years were already used by the closing-line test and the edge round for model-vs-price rules, so they
are untouched only for the new market-anchored models and rules defined here.

Prices: football-data.co.uk main-division CSVs. 2015-16 on were fetched by ../closing.py (private closing/raw); this
file fetches 2005-06 .. 2014-15 (pre-match Betbrain average/maximum prices only) into the private market/raw folder,
with receipts. Raw files and per-game tables stay private; git gets aggregates and fitted parameters only.

  python market.py older      fetch 2005-06..2014-15 CSVs (cached, 1.3 s spacing, stops on 403/429)
  python market.py frame      build the private per-game frame (all seasons, prices + model + schedule fields)
  python market.py dev        fit models and choose rules on development years only -> results/market_dev_*.csv,
                              results/market_frozen.json, params/market_params.json
  python market.py test       score the frozen models/rules once on the test years -> results/market_test_*.csv
  python market.py sc3        the pre-registered Scottish League Two test on pre-2016 data
                              (results/market_preregistration_sc3.json was written before the data were fetched)
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
import pandas as pd
from scipy import special, stats

HERE = Path(__file__).resolve().parent
SOC = HERE.parent
PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
PRIV = PRIV0 / "market"
RAW_OLD = PRIV / "raw"
RES = HERE / "results"
PAR = HERE / "params"
for p in (str(SOC), str(SOC / "edge")):
    if p not in sys.path:
        sys.path.insert(0, p)
import closing as CLS  # noqa: E402
import edge as E  # noqa: E402

DEV_END = pd.Timestamp("2022-12-31")
TEST_START, TEST_END = pd.Timestamp("2023-01-01"), pd.Timestamp("2026-12-15")
OLD_SEASONS = tuple("%02d%02d" % (y % 100, (y + 1) % 100) for y in range(2005, 2015))   # 0506 .. 1415
LOWER = E.LOWER
TIER = {"E0": 1, "SC0": 1, "D1": 1, "I1": 1, "SP1": 1, "F1": 1, "N1": 1, "B1": 1, "P1": 1, "T1": 1, "G1": 1,
        "E1": 2, "SC1": 2, "D2": 2, "I2": 2, "SP2": 2, "F2": 2, "E2": 3, "SC2": 3, "E3": 4, "SC3": 4, "EC": 5}


# ============================================================================================ older prices
def older():
    RAW_OLD.mkdir(parents=True, exist_ok=True)
    rec_path = PRIV / "receipts_older.csv"
    done = set()
    if rec_path.exists():
        done = {r["url"] for r in csv.DictReader(open(rec_path)) if r["status"] in ("200", "404")}
    urls = [f"{CLS.BASE}/mmz4281/{s}/{d}.csv" for s in OLD_SEASONS for d in CLS.MAIN_DIVS]
    new = not rec_path.exists()
    with open(rec_path, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["url", "retrieved_at", "status", "bytes", "sha256", "file"])
        for url in urls:
            if url in done:
                continue
            status, raw = CLS._get(url)
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            name = url.split("football-data.co.uk/")[1].replace("/", "_")
            if status == 200 and raw:
                (RAW_OLD / name).write_bytes(raw)
                w.writerow([url, now, status, len(raw), hashlib.sha256(raw).hexdigest(), name])
            else:
                w.writerow([url, now, status, 0, "", ""])
            fh.flush()
            print(status, url, flush=True)
            if status in (403, 429):
                print("refused -> stop", flush=True)
                break
            time.sleep(1.3)
    print("older done", flush=True)


# ============================================================================================ frame
def _parse_dir(raw_dir: Path, seasons) -> pd.DataFrame:
    out = []
    for s in seasons:
        for div in CLS.MAIN_DIVS:
            p = raw_dir / f"mmz4281_{s}_{div}.csv"
            if not p.exists():
                continue
            d = E._read_raw(p)
            if "HomeTeam" not in d or d.empty:
                continue
            r = pd.DataFrame({"div": div, "season": s, "comp": "Soccer/" + CLS.DIV_COMP[div],
                              "date": pd.to_datetime(d.Date.str.strip(), dayfirst=True, errors="coerce", format="mixed"),
                              "home": d.HomeTeam.str.strip(), "away": d.AwayTeam.str.strip(),
                              "time": d["Time"].str.strip() if "Time" in d else "",
                              "fthg": E._num(d, "FTHG"), "ftag": E._num(d, "FTAG")})
            for kind, books in E.OU.items():
                for b, (o, u) in books.items():
                    r[f"ou_{kind}_{b}_o"], r[f"ou_{kind}_{b}_u"] = E._num(d, o), E._num(d, u)
            for kind, books in E.AH.items():
                for b, (h, a) in books.items():
                    if b == "line":
                        ln = E._num(d, h)
                        if a:
                            ln = ln.fillna(E._num(d, a))
                        r[f"ah_{kind}_line"] = ln
                    else:
                        r[f"ah_{kind}_{b}_h"], r[f"ah_{kind}_{b}_a"] = E._num(d, h), E._num(d, a)
            out.append(r)
    X = pd.concat(out, ignore_index=True)
    return X[X.date.notna() & X.home.ne("") & X.away.ne("")].reset_index(drop=True)


def _join_old(X: pd.DataFrame, g: pd.DataFrame) -> pd.DataFrame:
    table, alias = CLS.build_aliases(X, g)
    alias.to_csv(PRIV / "alias_table_older.csv", index=False)
    X = X.copy()
    X["kh"] = [table.get((d, n), "") for d, n in zip(X["div"], X.home)]
    X["ka"] = [table.get((d, n), "") for d, n in zip(X["div"], X.away)]
    gg = g[["gid", "date", "kh", "ka", "ft_h", "ft_a"]]
    m = X.reset_index().merge(gg, on=["kh", "ka"], how="left", suffixes=("", "_g"))
    m = m[(m.date_g - m.date).abs() <= pd.Timedelta(days=1)]
    m["dd"] = (m.date_g - m.date).abs()
    m = m.sort_values(["index", "dd"]).drop_duplicates("index")
    X["gid"] = -1
    X.loc[m["index"].to_numpy(), "gid"] = m.gid.to_numpy()
    sc = np.full(len(X), np.nan)
    sc[m["index"].to_numpy()] = ((m.ft_h == m.fthg) & (m.ft_a == m.ftag)).astype(float).to_numpy()
    X["score_agrees"] = sc
    print("older rows", len(X), "matched", int((X.gid >= 0).sum()), "score agrees", np.nanmean(sc),
          "unresolved names", int((alias.basis == "UNRESOLVED").sum()), flush=True)
    return X.drop(columns=["kh", "ka"])


def _season_phase(g: pd.DataFrame) -> pd.DataFrame:
    """Games each side had played in the same competition-season before this game (season = Jul..Jun)."""
    d = g[["gid", "comp", "date", "kh", "ka"]].copy()
    d["sea"] = d.date.dt.year - (d.date.dt.month < 7)
    long = pd.concat([d.assign(team=d.kh, side="h")[["gid", "comp", "sea", "date", "team", "side"]],
                      d.assign(team=d.ka, side="a")[["gid", "comp", "sea", "date", "team", "side"]]])
    long = long.sort_values(["comp", "sea", "team", "date", "gid"])
    long["gp"] = long.groupby(["comp", "sea", "team"]).cumcount()
    w = long.pivot_table(index="gid", columns="side", values="gp", aggfunc="first")
    w.columns = [f"{c}_gp" for c in w.columns]
    return w.reset_index()


def _p_stage1(g: pd.DataFrame, M0: pd.DataFrame) -> pd.DataFrame:
    """Stage-1 P(90-min goals >= 3): NB r=60 on m1_ft, Platt refit each 1 January on the three previous calendar
    years of games in the 22 football-data divisions (results only)."""
    import model as MD
    comps = {"Soccer/" + c for c in CLS.DIV_COMP.values()}
    d = M0[["gid", "m1_ft"]].merge(g[["gid", "comp", "date", "ft_h", "ft_a"]], on="gid")
    d = d[d.comp.isin(comps) & d.m1_ft.notna() & d.ft_h.notna()].copy()
    d["y"] = ((d.ft_h + d.ft_a) >= 3).astype(float)
    d["p_nb"] = MD.over_prob(d.m1_ft.to_numpy(), 60.0, 2.5)[0]
    d["yr"] = d.date.dt.year
    d["p_s1"] = np.nan
    for yr in range(2008, 2027):
        tr = d[(d.yr >= yr - 3) & (d.yr < yr)]
        ab = MD.platt_fit(tr.p_nb.to_numpy(), tr.y.to_numpy())
        m = d.yr == yr
        d.loc[m, "p_s1"] = MD.platt_apply(d.loc[m, "p_nb"].to_numpy(), ab)
    return d[["gid", "p_nb", "p_s1"]]


def frame():
    """Private per-game frame: every football-data row 2005-06 .. 2026-27 with a games-table id."""
    g = pd.read_parquet(PRIV0 / "tables/games.parquet", columns=["comp", "date", "kh", "ka", "ft_h", "ft_a", "ht_h",
                                                                  "ht_a", "c_h", "c_a", "src", "home", "away"])
    g["gid"] = np.arange(len(g))
    old = _join_old(_parse_dir(RAW_OLD, OLD_SEASONS), g)
    new = pd.read_parquet(PRIV0 / "edge/prices.parquet")
    P = pd.concat([old.drop(columns=["fthg", "ftag", "score_agrees", "comp"]), new], ignore_index=True)
    P = P[P.gid >= 0].drop_duplicates("gid")
    D = P.merge(g.drop(columns=["date", "kh", "ka", "src", "home", "away"]), on="gid", how="left")
    D = D.merge(pd.read_parquet(PRIV0 / "edge/sched.parquet"), on="gid", how="left")
    D = D.merge(pd.read_parquet(PRIV0 / "edge/margin_both.parquet"), on="gid", how="left")
    choice = json.loads((SOC / "results/choice.json").read_text())["ft"]["model"]
    MP = pd.read_parquet(PRIV0 / "folds/model_probs.parquet", columns=["gid", "family", f"{choice}_mean", f"{choice}_p2.5"])
    MP = MP[MP.family == "ft"].drop(columns="family").rename(columns={f"{choice}_mean": "ft_mean", f"{choice}_p2.5": "p_ou"})
    D = D.merge(MP, on="gid", how="left")
    M0 = pd.read_parquet(PRIV0 / "folds/model.parquet", columns=["gid", "m1_ft", "m2_ft", "m1_fh", "m2_fh", "m1_corners",
                                                                  "m2_corners", "ngh", "nga"])
    D = D.merge(M0, on="gid", how="left")
    D = D.merge(_p_stage1(g, M0), on="gid", how="left")
    D = D.merge(_season_phase(g), on="gid", how="left")
    D["period"] = np.where(D.date <= DEV_END, "dev", np.where((D.date >= TEST_START) & (D.date <= TEST_END), "test", "out"))
    D["lower"] = D["div"].isin(LOWER)
    D["tier"] = D["div"].map(TIER)
    D["margin"] = D.ft_h - D.ft_a
    D["y_over"] = (D.ft_h + D.ft_a) >= 3
    D = D.sort_values("date").reset_index(drop=True)
    D = E.market_cols(D)
    D.to_parquet(PRIV / "frame.parquet", index=False)
    print("frame", D.shape, D.groupby("period").size().to_dict(), flush=True)
    return D


# ============================================================================================ helpers
def lg(p):
    return special.logit(np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4))


def first(*a):
    return E._first(*[np.asarray(x, float) for x in a])


def logit_offset(y, X, off, lam=1.0, w=None):
    """L2-penalised logistic regression with an offset (intercept unpenalised). Returns coefficients [b0, b...]."""
    Z = np.column_stack([np.ones(len(y)), X])
    w = np.ones(len(y)) if w is None else w
    P = np.eye(Z.shape[1]) * lam
    P[0, 0] = 0
    b = np.zeros(Z.shape[1])
    for _ in range(60):
        eta = off + Z @ b
        p = special.expit(eta)
        g = Z.T @ (w * (y - p)) - P @ b
        H = (Z * (w * p * (1 - p))[:, None]).T @ Z + P
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-9:
            break
    cov = np.linalg.inv(H)
    return b, np.sqrt(np.diag(cov))


def ridge(y, X, lam=1.0):
    Z = np.column_stack([np.ones(len(y)), X])
    P = np.eye(Z.shape[1]) * lam
    P[0, 0] = 0
    b = np.linalg.solve(Z.T @ Z + P, Z.T @ y)
    r = y - Z @ b
    s2 = (r @ r) / max(1, len(y) - Z.shape[1])
    se = np.sqrt(np.diag(s2 * np.linalg.inv(Z.T @ Z + P)))
    return b, se


def lin(b, X):
    return b[0] + np.asarray(X, float) @ b[1:]


# ---- implied goal supremacy from an Asian-handicap line and de-margined price (independent Poisson pair, total T)
DGRID = np.round(np.arange(-4.0, 4.0001, 0.02), 4)
TGRID = np.round(np.arange(1.6, 4.01, 0.1), 3)
K = np.arange(-E.KMAX, E.KMAX + 1)


def _cdf_tables():
    C = np.zeros((len(TGRID), len(DGRID), len(K)))
    for i, T in enumerate(TGRID):
        lh = np.clip((T + DGRID) / 2, 0.03, None)
        la = np.clip((T - DGRID) / 2, 0.03, None)
        C[i] = np.cumsum(E.margin_pmf(lh, la, 0.0), axis=1)
    return C


_CT = None


def _cget(ti, pos):
    """cdf value C[T-bin ti, all d, margin position pos] for each game -> (n, nd); pos < 0 gives 0, beyond gives 1."""
    nd = len(DGRID)
    v = _CT[ti[:, None], np.arange(nd)[None, :], np.clip(pos, 0, len(K) - 1)[:, None]]
    v = np.where((pos < 0)[:, None], 0.0, v)
    return np.where((pos >= len(K))[:, None], 1.0, v)


def _winlose(ti, L):
    """P(home stake ahead), P(home stake behind) over the d grid for home handicap L (n,)."""
    W = np.zeros((len(L), len(DGRID)))
    Lo = np.zeros((len(L), len(DGRID)))
    for l in E._sublines(L):
        t = -l                          # home covers if margin > t
        fl = np.floor(t + 1e-9).astype(int)
        integer = np.isclose(t, np.round(t))
        c_fl = _cget(ti, fl + E.KMAX)
        c_fl1 = _cget(ti, fl - 1 + E.KMAX)
        W += (1 - c_fl) / 2
        Lo += np.where(integer[:, None], c_fl1, c_fl) / 2
    return W, Lo


def implied_sup(L, q, T, chunk=20000):
    """Supremacy d at which backing the home side at the fair price 1/q has zero expected return."""
    global _CT
    if _CT is None:
        _CT = _cdf_tables()
    L, q, T = (np.asarray(x, float) for x in (L, q, T))
    out = np.full(len(L), np.nan)
    ok = np.isfinite(L) & np.isfinite(q) & (q > 0.02) & (q < 0.98)
    ti = np.clip(np.round((np.nan_to_num(T, nan=2.6) - TGRID[0]) / 0.1).astype(int), 0, len(TGRID) - 1)
    idx = np.where(ok)[0]
    for s in range(0, len(idx), chunk):
        ii = idx[s:s + chunk]
        W, Lo = _winlose(ti[ii], L[ii])
        ev = W * (1 / q[ii][:, None] - 1) - Lo          # increasing in d
        # first grid point where ev crosses 0
        pos = (ev > 0).argmax(1)
        pos = np.clip(pos, 1, len(DGRID) - 1)
        e0 = ev[np.arange(len(ii)), pos - 1]
        e1 = ev[np.arange(len(ii)), pos]
        with np.errstate(divide="ignore", invalid="ignore"):
            frac = np.where(e1 != e0, -e0 / (e1 - e0), 0.5)
        out[ii] = DGRID[pos - 1] + np.clip(frac, 0, 1) * 0.02
    return out


def ah_ev_at(d, T, L, side, o):
    """Expected return per unit stake of an AH bet (home side=+1 / away -1) at price o if margin ~ Poisson pair(T, d)."""
    T = np.nan_to_num(np.asarray(T, float), nan=2.6)
    d = np.asarray(d, float)
    lh = np.clip((T + d) / 2, 0.03, 8)
    la = np.clip((T - d) / 2, 0.03, 8)
    M = E.margin_pmf_chunked(lh, la, 0.0)
    ev, pw, pl = E.ah_expect(M, np.asarray(L, float), np.asarray(side, float), np.asarray(o, float))
    return ev


def market_fields(D: pd.DataFrame) -> pd.DataFrame:
    D = D.copy()
    D["q_o_avg"] = first(E.demargin(D.ou_pre_avg_o, D.ou_pre_avg_u), E.demargin(D.ou_pre_bbav_o, D.ou_pre_bbav_u))
    D["q_o_pin"] = E.demargin(D.ou_pre_pin_o, D.ou_pre_pin_u)
    D["q_o"] = first(D.q_o_pin, D.q_o_avg)
    D["q_c"] = D.q_ou_close
    D["q_o_max"] = E.demargin(D.ou_open_max_o, D.ou_open_max_u)
    D["ovr_avg"] = 1 / D.ou_open_avg_o + 1 / D.ou_open_avg_u - 1
    D["gp_min"] = np.fmin(D.h_gp, D.a_gp)
    D["early"] = (D.gp_min < 4).astype(float)
    D["late"] = D.date.dt.month.isin([4, 5]).astype(float)
    D["midweek"] = D.date.dt.weekday.isin([1, 2, 3]).astype(float)
    D["cong"] = np.clip(D.h_n14.fillna(2) + D.a_n14.fillna(2) - 4, -4, 6)
    D["has_pin"] = np.isfinite(D.q_o_pin).astype(float)
    D["pva"] = np.where(np.isfinite(D.q_o_pin) & np.isfinite(D.q_o_avg), lg(D.q_o_pin) - lg(D.q_o_avg), 0.0)
    D["msp"] = np.where(np.isfinite(D.q_o_max) & np.isfinite(D.q_o_avg), lg(D.q_o_max) - lg(D.q_o_avg), 0.0)
    for t in (2, 3, 4, 5):
        D[f"tier{t}"] = (D.tier == t).astype(float)
    # implied 90-minute goal mean from the early over/under price (NB r=60), used as the AH total
    qq = np.where(np.isfinite(D.q_o), D.q_o, 0.5)
    D["T_mkt"] = CLS.implied_mean(qq, 60.0)
    # Asian handicap: implied supremacy at early (Pinnacle first, else average) and closing prices
    D["q_ah_o_avg"] = E.demargin(D.ah_open_avg_h, D.ah_open_avg_a)
    D["q_ah_o_pin"] = E.demargin(D.ah_open_pin_h, D.ah_open_pin_a)
    D["s_o"] = implied_sup(D.ah_open_line, D.q_ah_open, D.T_mkt)
    D["s_o_avg"] = implied_sup(D.ah_open_line, D.q_ah_o_avg, D.T_mkt)
    D["s_o_pin"] = implied_sup(D.ah_open_line, D.q_ah_o_pin, D.T_mkt)
    D["s_c"] = implied_sup(D.ah_c_line, D.q_ah_close, D.T_mkt)
    D["s_m"] = D.lh_gbms - D.la_gbms
    D["pva_ah"] = np.where(np.isfinite(D.s_o_pin) & np.isfinite(D.s_o_avg), D.s_o_pin - D.s_o_avg, 0.0)
    return D


def load():
    p = PRIV / "frame_mk.parquet"
    if p.exists():
        return pd.read_parquet(p)
    D = market_fields(pd.read_parquet(PRIV / "frame.parquet"))
    D.to_parquet(p, index=False)
    return D


# ============================================================================================ features
TIERS = ["tier2", "tier3", "tier4", "tier5"]
CTX = TIERS + ["early", "late", "midweek", "cong"]
FEATS = {
    "ou_resid_open": ["gap", "lq", "ovr_c", "pva", "has_pin", "msp", "gap_lower"] + CTX,
    "ou_bias_open": ["lq", "ovr_c", "pva", "has_pin", "msp"] + CTX,
    "ou_move": ["gap", "lq", "ovr_c", "pva", "has_pin", "msp"] + CTX,
    "ou_resid_close": ["gap_c", "lqc", "move"] + CTX,
    "ah_resid_open": ["gap_s", "s_o", "dog_home", "abs_s", "pva_ah", "cong_diff", "rest_diff"] + CTX,
    "ah_bias_open": ["s_o", "dog_home", "abs_s", "pva_ah", "cong_diff", "rest_diff"] + CTX,
    "ah_move": ["gap_s", "s_o", "pva_ah", "cong_diff", "rest_diff"] + CTX,
}


def add_x(D: pd.DataFrame) -> pd.DataFrame:
    D = D.copy()
    D["gap"] = lg(D.p_ou) - lg(D.q_o)
    D["lq"] = lg(D.q_o)
    D["lqc"] = lg(D.q_c)
    D["gap_c"] = lg(D.p_ou) - lg(D.q_c)
    D["move"] = lg(D.q_c) - lg(D.q_o)
    D["ovr_c"] = np.nan_to_num(D.ovr_avg - 0.06, nan=0.0)
    D["gap_lower"] = D.gap * D.lower
    D["gap_s"] = D.s_m - D.s_o
    D["dog_home"] = (D.s_o < 0).astype(float)
    D["abs_s"] = D.s_o.abs()
    D["cong_diff"] = np.clip(D.h_n14.fillna(2) - D.a_n14.fillna(2), -4, 4)
    D["rest_diff"] = np.clip(D.h_rest.fillna(7) - D.a_rest.fillna(7), -10, 10) / 7
    D["d_move_ah"] = D.s_c - D.s_o
    D["res_margin"] = D.margin - D.s_o
    D["yo"] = D.y_over.astype(float)
    D["year"] = D.date.dt.year
    return D


# rows usable by each family (target and inputs present)
def rows(D, fam):
    base = D.ft_h.notna() & D.ft_a.notna()
    if fam in ("ou_resid_open", "ou_move"):
        m = base & np.isfinite(D.p_ou) & np.isfinite(D.q_o)
        if fam == "ou_move":
            m &= np.isfinite(D.q_c)
    elif fam == "ou_bias_open":
        m = base & np.isfinite(D.q_o) & (D.date >= "2010-07-01")
    elif fam == "ou_resid_close":
        m = base & np.isfinite(D.p_ou) & np.isfinite(D.q_c) & np.isfinite(D.q_o)
    elif fam in ("ah_resid_open", "ah_move"):
        m = base & np.isfinite(D.s_m) & np.isfinite(D.s_o) & np.isfinite(D.ah_open_line)
        if fam == "ah_move":
            m &= np.isfinite(D.s_c)
    elif fam == "ah_bias_open":
        m = base & np.isfinite(D.s_o) & np.isfinite(D.ah_open_line) & (D.date >= "2010-07-01")
    else:
        raise KeyError(fam)
    return m.to_numpy()


def fit_family(T, fam, lam):
    X = T[FEATS[fam]].to_numpy(float)
    if fam.startswith("ou_") and fam != "ou_move":
        off = (T.lqc if fam == "ou_resid_close" else T.lq).to_numpy(float)
        b, se = logit_offset(T.yo.to_numpy(float), X, off, lam)
    elif fam == "ou_move":
        b, se = ridge(T.move.to_numpy(float), X, lam)
    elif fam in ("ah_resid_open", "ah_bias_open"):
        b, se = ridge(T.res_margin.to_numpy(float), X, lam)
    else:
        b, se = ridge(T.d_move_ah.to_numpy(float), X, lam)
    return b, se


def predict_family(T, fam, b):
    """OU families -> P(over); ah families -> predicted supremacy."""
    f = lin(b, T[FEATS[fam]].to_numpy(float))
    if fam == "ou_resid_close":
        return special.expit(T.lqc.to_numpy(float) + f)
    if fam.startswith("ou_"):
        return special.expit(T.lq.to_numpy(float) + f)
    return T.s_o.to_numpy(float) + f


def loss_family(T, fam, pred):
    if fam.startswith("ou_"):
        return E.ll(pred, T.yo.to_numpy(float))
    if fam == "ah_move":
        return float(np.mean((T.s_c.to_numpy(float) - pred) ** 2))
    return float(np.mean((T.margin.to_numpy(float) - pred) ** 2))


# ============================================================================================ betting rules
OU_P = {"avg": ("ou_open_avg_o", "ou_open_avg_u", 0.0), "max": ("ou_open_max_o", "ou_open_max_u", 0.0),
        "pin": ("ou_pre_pin_o", "ou_pre_pin_u", 0.0), "b365": ("ou_pre_b365_o", "ou_pre_b365_u", 0.0),
        "bfe": ("ou_pre_bfe_o", "ou_pre_bfe_u", 0.05),
        "cpin": ("ou_c_pin_o", "ou_c_pin_u", 0.0), "cavg": ("ou_c_avg_o", "ou_c_avg_u", 0.0),
        "cmax": ("ou_c_max_o", "ou_c_max_u", 0.0), "cbfe": ("ou_c_bfe_o", "ou_c_bfe_u", 0.05)}
AH_P = {"avg": ("ah_open_avg_h", "ah_open_avg_a", 0.0), "max": ("ah_open_max_h", "ah_open_max_a", 0.0),
        "pin": ("ah_open_pin_h", "ah_open_pin_a", 0.0), "b365": ("ah_pre_b365_h", "ah_pre_b365_a", 0.0),
        "bfe": ("ah_pre_bfe_h", "ah_pre_bfe_a", 0.05)}
MAX_GUARD = 1.15      # a best price more than 15% above the average price for the same side is treated as stale/erroneous
RULES = {   # family -> (price bases tried, thresholds tried); decision value = model expected return at that price
    "ou_resid_open": (("avg", "max", "pin"), (0.0, 0.02, 0.04)),
    "ou_bias_open": (("avg", "max", "pin"), (0.0, 0.02, 0.04)),
    "ou_move": (("avg", "max", "pin"), (0.0, 0.02, 0.04)),
    "ou_resid_close": (("cpin", "cavg", "cmax"), (0.0, 0.02, 0.04)),
    "ou_consensus": (("max",), (0.02, 0.04, 0.06)),
    "ou_sharp": (("avg", "max", "b365"), (0.0, 0.02, 0.04)),
    "ah_resid_open": (("avg", "max", "pin"), (0.0, 0.02, 0.04)),
    "ah_bias_open": (("avg", "max", "pin"), (0.0, 0.02, 0.04)),
    "ah_move": (("avg", "max", "pin"), (0.0, 0.02, 0.04)),
    "ah_consensus": (("max",), (0.02, 0.04, 0.06)),
    "ah_sharp": (("avg", "max", "b365"), (0.0, 0.02, 0.04)),
}
OOS_YEARS = {"ou_resid_open": range(2018, 2023), "ou_bias_open": range(2012, 2023), "ou_move": (2021, 2022),
             "ou_resid_close": (2021, 2022), "ah_resid_open": range(2018, 2023), "ah_bias_open": range(2012, 2023),
             "ah_move": (2021, 2022)}
LAMS = (1.0, 30.0, 1000.0)
MIN_BETS = 300


def _guard(price, avg):
    return np.where(np.isfinite(avg) & (price > MAX_GUARD * avg), np.nan, price)


def ou_prices(T, basis):
    co, cu, comm = OU_P[basis]
    po, pu = T[co].to_numpy(float), T[cu].to_numpy(float)
    if basis in ("max", "cmax"):
        ao, au = (("ou_open_avg_o", "ou_open_avg_u") if basis == "max" else ("ou_c_avg_o", "ou_c_avg_u"))
        po, pu = _guard(po, T[ao].to_numpy(float)), _guard(pu, T[au].to_numpy(float))
    po = np.where(po > 1, po, np.nan)
    pu = np.where(pu > 1, pu, np.nan)
    return po, pu, comm


def ah_prices(T, basis):
    ch, ca, comm = AH_P[basis]
    ph, pa = T[ch].to_numpy(float), T[ca].to_numpy(float)
    if basis == "max":
        ph, pa = _guard(ph, T.ah_open_avg_h.to_numpy(float)), _guard(pa, T.ah_open_avg_a.to_numpy(float))
    ph = np.where(ph > 1, ph, np.nan)
    pa = np.where(pa > 1, pa, np.nan)
    return ph, pa, comm


def ou_bets(T, p_over, basis, thr):
    """Back the side with the larger model expected return at the basis price if it is >= thr."""
    po, pu, comm = ou_prices(T, basis)
    vo = p_over * (1 + (po - 1) * (1 - comm)) - 1
    vu = (1 - p_over) * (1 + (pu - 1) * (1 - comm)) - 1
    over = np.nan_to_num(vo, nan=-9) >= np.nan_to_num(vu, nan=-9)
    v = np.where(over, vo, vu)
    bet = np.isfinite(v) & (v >= thr)
    price = np.where(over, po, pu)
    y = T.yo.to_numpy(float)
    win = np.where(over, y == 1, y == 0)
    ret = np.where(win, (price - 1) * (1 - comm), -1.0)
    qc = T.q_c.to_numpy(float)
    ev_close = np.where(over, qc, 1 - qc) * (1 + (price - 1) * (1 - comm)) - 1
    qo = T.q_o.to_numpy(float)
    return dict(bet=bet, over=over, v=v, ret=ret, win=win, ev_close=ev_close, price=price,
                dq=np.where(over, qc - qo, qo - qc), q_side=np.where(over, qo, 1 - qo))


def ah_bets(T, d_hat, basis, thr):
    ph, pa, comm = ah_prices(T, basis)
    L = T.ah_open_line.to_numpy(float)
    Tm = T.T_mkt.to_numpy(float)
    ok = np.isfinite(L) & np.isfinite(d_hat)
    Lz = np.where(ok, L, 0.0)
    dz = np.where(ok, d_hat, 0.0)
    vh = np.where(ok, ah_ev_at(dz, Tm, Lz, np.ones(len(T)), np.nan_to_num(1 + (ph - 1) * (1 - comm), nan=1.5)), np.nan)
    va = np.where(ok, ah_ev_at(dz, Tm, Lz, -np.ones(len(T)), np.nan_to_num(1 + (pa - 1) * (1 - comm), nan=1.5)), np.nan)
    vh = np.where(np.isfinite(ph), vh, np.nan)
    va = np.where(np.isfinite(pa), va, np.nan)
    home = np.nan_to_num(vh, nan=-9) >= np.nan_to_num(va, nan=-9)
    v = np.where(home, vh, va)
    bet = np.isfinite(v) & (v >= thr)
    price = np.where(home, ph, pa)
    sg = np.where(home, 1.0, -1.0)
    mg = T.margin.to_numpy(float)
    ret = np.where(bet, E.ah_settle(mg, Lz, sg, np.nan_to_num(price, nan=2.0), comm), np.nan)
    sc = T.s_c.to_numpy(float)
    okc = bet & np.isfinite(sc)
    ev_close = np.full(len(T), np.nan)
    if okc.any():
        ev_close[okc] = ah_ev_at(sc[okc], Tm[okc], Lz[okc], sg[okc], np.nan_to_num(1 + (price[okc] - 1) * (1 - comm), nan=2.0))
    so = T.s_o.to_numpy(float)
    return dict(bet=bet, over=home, v=v, ret=ret, win=ret > 0, ev_close=ev_close, price=price,
                dq=np.where(home, sc - so, so - sc), q_side=np.full(len(T), np.nan))


def summarise(T, B, rng=None, boot=False, label=""):
    m = B["bet"]
    r = dict(bets=int(m.sum()))
    if not m.any():
        return r
    ret = B["ret"][m]
    dec = ret[ret != 0]
    k = int((dec > 0).sum())
    r["hit_decided"] = k / len(dec) if len(dec) else np.nan
    r["hit_lo"], r["hit_hi"] = E.wilson(k, len(dec))
    r["push_share"] = float((ret == 0).mean())
    r["share_first_side"] = float(B["over"][m].mean())
    r["mean_price"] = float(np.nanmean(B["price"][m]))
    r["model_ev"] = float(np.nanmean(B["v"][m]))
    r["roi"] = float(ret.mean())
    if boot and rng is not None and m.sum() >= 30:
        r["roi_lo"], r["roi_hi"] = E.boot_ci(ret, rng)
    ec = B["ev_close"][m]
    okc = np.isfinite(ec)
    r["clv_n"] = int(okc.sum())
    if okc.any():
        r["ev_at_close"] = float(ec[okc].mean())
        dq = B["dq"][m][okc]
        r["close_toward"] = float(np.nanmean(dq > 0))
        r["close_away"] = float(np.nanmean(dq < 0))
        if boot and rng is not None and okc.sum() >= 30:
            r["ev_at_close_lo"], r["ev_at_close_hi"] = E.boot_ci(ec[okc], rng)
    if np.isfinite(B["q_side"][m]).any():
        r["market_p_side"] = float(np.nanmean(B["q_side"][m]))
    return r


# ============================================================================================ development
NOFIT = {"ou_consensus": "q_o_avg", "ou_sharp": "q_o_pin", "ah_consensus": "s_o_avg", "ah_sharp": "s_o_pin"}


def nofit_rows(D, fam):
    base = (D.ft_h.notna() & D.ft_a.notna()).to_numpy()
    col = NOFIT[fam]
    m = base & np.isfinite(D[col].to_numpy(float)) & (D.date >= "2010-07-01").to_numpy()
    if fam.startswith("ah"):
        m &= np.isfinite(D.ah_open_line.to_numpy(float))
    return m


def bets_for(T, fam, pred, basis):
    if fam.startswith("ou"):
        return ou_bets(T, pred, basis, -9)
    return ah_bets(T, pred, basis, -9)


def with_thr(B, thr):
    B = dict(B)
    B["bet"] = B["bet"] & (np.nan_to_num(B["v"], nan=-9) >= thr)
    return B


def dev():
    t0 = time.time()
    D = add_x(load())
    dv = D[D.period == "dev"].reset_index(drop=True)
    model_rows, rule_rows, coef_rows = [], [], []
    frozen, params = {}, {}
    for fam in list(FEATS) + list(NOFIT):
        if fam in FEATS:
            T = dv[rows(dv, fam)].reset_index(drop=True)
            best = None
            preds_by = {}
            for lam in LAMS:
                pr = np.full(len(T), np.nan)
                for yr in OOS_YEARS[fam]:
                    tr, te = (T.year < yr).to_numpy(), (T.year == yr).to_numpy()
                    if tr.sum() < 2000 or not te.any():
                        continue
                    b, _ = fit_family(T[tr], fam, lam)
                    pr[te] = predict_family(T[te], fam, b)
                ok = np.isfinite(pr)
                los = loss_family(T[ok], fam, pr[ok])
                preds_by[lam] = pr
                model_rows.append(dict(family=fam, lam=lam, oos_rows=int(ok.sum()), loss=los))
                if best is None or los < best[1]:
                    best = (lam, los)
            lam = best[0]
            pred = preds_by[lam]
            ok = np.isfinite(pred)
            # reference losses on the same out-of-sample rows
            To = T[ok]
            if fam.startswith("ou"):
                ref = {"market_open": E.ll(To.q_o, To.yo), "model_only": E.ll(To.p_ou, To.yo) if To.p_ou.notna().all() else np.nan}
                if fam == "ou_resid_close" or fam == "ou_move":
                    ref["market_close"] = E.ll(To.q_c, To.yo)
                if fam == "ou_move":
                    ref = {"no_move_mse": float(np.mean(To.move ** 2)),
                           "pred_mse": float(np.mean((To.move - (lg(pred[ok]) - To.lq)) ** 2))}
            elif fam == "ah_move":
                ref = {"no_move_mse": float(np.mean((To.s_c - To.s_o) ** 2))}
            else:
                ref = {"market_open_mse": float(np.mean((To.margin - To.s_o) ** 2)),
                       "model_only_mse": float(np.mean((To.margin - To.s_m) ** 2)) if To.s_m.notna().all() else np.nan}
            model_rows.append(dict(family=fam, lam="chosen=%g" % lam, oos_rows=int(ok.sum()), loss=best[1],
                                   **{k: v for k, v in ref.items()}))
            # final fit on all development rows
            b, se = fit_family(T, fam, lam)
            params[fam] = dict(lam=lam, features=FEATS[fam], coef=[float(x) for x in b], se=[float(x) for x in se],
                               fit_rows=len(T), fit_from=str(T.date.min().date()), fit_to=str(T.date.max().date()))
            for nm, bb, ss in zip(["intercept"] + FEATS[fam], b, se):
                coef_rows.append(dict(family=fam, feature=nm, coef=bb, se=ss, t=bb / ss if ss > 0 else np.nan))
            Tsel, psel = T[ok].reset_index(drop=True), pred[ok]
        else:
            T = dv[nofit_rows(dv, fam)].reset_index(drop=True)
            Tsel, psel = T, T[NOFIT[fam]].to_numpy(float)
        bases, thrs = RULES[fam]
        best = None
        for basis in bases:
            B0 = bets_for(Tsel, fam, psel, basis)
            for thr in thrs:
                s = summarise(Tsel, with_thr(B0, thr))
                s.update(family=fam, basis=basis, threshold=thr, period="dev_oos" if fam in FEATS else "dev")
                rule_rows.append(s)
                if s["bets"] >= MIN_BETS and (best is None or s["roi"] > best["roi"]):
                    best = s
        frozen[fam] = dict(basis=best["basis"], threshold=best["threshold"], dev_bets=best["bets"], dev_roi=best["roi"],
                           dev_ev_at_close=best.get("ev_at_close"), lam=params.get(fam, {}).get("lam"))
        print(fam, frozen[fam], round(time.time() - t0), flush=True)
    # deployable blend: logit p = c + a logit(q) + b logit(p_model)
    T = dv[rows(dv, "ou_resid_open")]
    blend = {}
    for nm, sub in (("all", np.ones(len(T), bool)), ("near_even", (T.q_o - 0.5).abs().to_numpy() < 0.08)):
        S = T[sub]
        b, se = logit_offset(S.yo.to_numpy(float), np.column_stack([S.lq, lg(S.p_ou)]), np.zeros(len(S)), 1e-6)
        blend[nm] = dict(c=b[0], a=b[1], b=b[2], se=[float(x) for x in se], rows=int(len(S)))
    Tc = dv[rows(dv, "ou_resid_close")]
    b, se = logit_offset(Tc.yo.to_numpy(float), np.column_stack([Tc.lqc, lg(Tc.p_ou)]), np.zeros(len(Tc)), 1e-6)
    blend["close"] = dict(c=b[0], a=b[1], b=b[2], se=[float(x) for x in se], rows=int(len(Tc)))
    gap = (T.p_ou - T.q_o).abs()
    blend["abs_model_minus_market_quantiles"] = {str(q): float(gap.quantile(q)) for q in (0.5, 0.9, 0.95, 0.99, 0.999)}
    params["blend_ou25"] = blend
    count = sum(len(RULES[f][0]) * len(RULES[f][1]) for f in RULES) + len(FEATS) * len(LAMS)
    frozen["_meta"] = dict(written_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           selection="per family: highest development return (out-of-sample dev years for fitted "
                                     "families) among price bases x thresholds with >= %d bets" % MIN_BETS,
                           max_guard=MAX_GUARD, rules_and_models_tried=count, dev_end=str(DEV_END.date()))
    RES.mkdir(exist_ok=True)
    pd.DataFrame(model_rows).to_csv(RES / "market_dev_models.csv", index=False)
    pd.DataFrame(rule_rows).to_csv(RES / "market_dev_rules.csv", index=False)
    pd.DataFrame(coef_rows).to_csv(RES / "market_dev_coefficients.csv", index=False)
    (RES / "market_frozen.json").write_text(json.dumps(frozen, indent=1, default=float))
    PAR.mkdir(exist_ok=True)
    (PAR / "market_params.json").write_text(json.dumps(params, indent=1, default=float))
    print("dev done", round(time.time() - t0), flush=True)



# ============================================================================================ test (run once)
def _other_prices(T, fam, B):
    """Return of the same frozen bets at every other price basis (descriptive)."""
    out = {}
    m = B["bet"]
    for basis in (OU_P if fam.startswith("ou") else AH_P):
        if fam.startswith("ou"):
            po, pu, comm = ou_prices(T, basis)
            price = np.where(B["over"], po, pu)
            ret = np.where(B["win"], (price - 1) * (1 - comm), -1.0)
        else:
            ph, pa, comm = ah_prices(T, basis)
            price = np.where(B["over"], ph, pa)
            ok = np.isfinite(price)
            ret = np.where(ok, E.ah_settle(T.margin.to_numpy(float), np.nan_to_num(T.ah_open_line.to_numpy(float)),
                                           np.where(B["over"], 1.0, -1.0), np.nan_to_num(price, nan=2.0), comm), np.nan)
        r = ret[m & np.isfinite(price)]
        out[f"roi_{basis}"] = float(r.mean()) if len(r) else np.nan
        out[f"n_{basis}"] = int(len(r))
    return out


def test():
    t0 = time.time()
    frozen = json.loads((RES / "market_frozen.json").read_text())
    params = json.loads((PAR / "market_params.json").read_text())
    D = add_x(load())
    te = D[D.period == "test"].reset_index(drop=True)
    rng = np.random.default_rng(23)
    E.Draws.n = 0
    out, seasons, grid = [], [], []
    preds = {}
    for fam, fz in frozen.items():
        if fam.startswith("_"):
            continue
        if fam in FEATS:
            T = te[rows(te, fam)].reset_index(drop=True)
            pred = predict_family(T, fam, np.array(params[fam]["coef"]))
            preds[fam] = (T, pred)
        else:
            T = te[nofit_rows(te, fam)].reset_index(drop=True)
            pred = T[NOFIT[fam]].to_numpy(float)
        B0 = bets_for(T, fam, pred, fz["basis"])
        B = with_thr(B0, fz["threshold"])
        for sub in ("all", "lower", "upper"):
            msk = np.ones(len(T), bool) if sub == "all" else (T.lower.to_numpy() if sub == "lower" else ~T.lower.to_numpy())
            Bs = dict(B, bet=B["bet"] & msk)
            s = summarise(T, Bs, rng, boot=True)
            s.update(family=fam, subset=sub, basis=fz["basis"], threshold=fz["threshold"], dev_roi=fz["dev_roi"],
                     dev_bets=fz["dev_bets"], **(_other_prices(T, fam, Bs) if sub == "all" else {}))
            out.append(s)
        sea = T.season.to_numpy()
        for sv in sorted(set(sea)):
            Bs = dict(B, bet=B["bet"] & (sea == sv))
            s = summarise(T, Bs)
            s.update(family=fam, season=sv)
            seasons.append(s)
        bases, thrs = RULES[fam]
        for basis in bases:
            Bg0 = bets_for(T, fam, pred, basis)
            for thr in thrs:
                s = summarise(T, with_thr(Bg0, thr))
                s.update(family=fam, basis=basis, threshold=thr, frozen=(basis == fz["basis"] and thr == fz["threshold"]))
                grid.append(s)
        print(fam, {k: out[-3][k] for k in ("bets", "roi", "roi_lo", "roi_hi") if k in out[-3]}, round(time.time() - t0), flush=True)
    # forecast quality on test years
    fc = []
    T, p1 = preds["ou_resid_open"]
    _, p2 = preds["ou_bias_open"] if "ou_bias_open" in preds else (None, None)
    bl = params["blend_ou25"]["all"]
    pbl = special.expit(bl["c"] + bl["a"] * T.lq + bl["b"] * lg(T.p_ou))
    y = T.yo.to_numpy(float)
    for sub in ("all", "lower"):
        m = np.ones(len(T), bool) if sub == "all" else T.lower.to_numpy()
        mc = m & np.isfinite(T.q_c.to_numpy(float))
        for nm, p in (("market_early", T.q_o.to_numpy()), ("model_only", T.p_ou.to_numpy()), ("ou_resid_open", p1),
                      ("blend_market_model", pbl.to_numpy())):
            fc.append(dict(subset=sub, forecaster=nm, rows=int(m.sum()), brier=E.brier(p[m], y[m]), logloss=E.ll(p[m], y[m]),
                           rows_with_close=int(mc.sum()), brier_same_rows_as_close=E.brier(p[mc], y[mc]),
                           logloss_same_rows_as_close=E.ll(p[mc], y[mc])))
        fc.append(dict(subset=sub, forecaster="market_close", rows=int(mc.sum()), brier=E.brier(T.q_c.to_numpy()[mc], y[mc]),
                       logloss=E.ll(T.q_c.to_numpy()[mc], y[mc]), rows_with_close=int(mc.sum()),
                       brier_same_rows_as_close=E.brier(T.q_c.to_numpy()[mc], y[mc]),
                       logloss_same_rows_as_close=E.ll(T.q_c.to_numpy()[mc], y[mc])))
        # paired bootstrap: residual model minus early market (Brier)
        dlt = (p1[m] - y[m]) ** 2 - (T.q_o.to_numpy()[m] - y[m]) ** 2
        lo, hi = E.boot_ci(dlt, rng)
        fc.append(dict(subset=sub, forecaster="ou_resid_open minus market_early (Brier)", rows=int(m.sum()),
                       brier=float(dlt.mean()), brier_lo=lo, brier_hi=hi))
    mc = np.isfinite(T.q_c.to_numpy(float))
    b, se = E.logit_fit(y[mc], np.column_stack([lg(T.q_c[mc]), lg(p1[mc]) - lg(T.q_c[mc])]))
    fc.append(dict(subset="all", forecaster="encompassing: y ~ logit(close) + (logit(resid_open) - logit(close))",
                   rows=int(mc.sum()), coef_close=b[1], se_close=se[1], coef_resid_minus_close=b[2], se_resid=se[2]))
    for fam in ("ou_move", "ah_move"):
        if fam in preds:
            Tm, pm = preds[fam]
            if fam == "ou_move":
                yv, base_ = Tm.move.to_numpy(float), np.zeros(len(Tm))
                pv = lg(pm) - Tm.lq.to_numpy(float)
            else:
                yv, base_ = (Tm.s_c - Tm.s_o).to_numpy(float), np.zeros(len(Tm))
                pv = pm - Tm.s_o.to_numpy(float)
            fc.append(dict(subset="all", forecaster=fam + " (move, logit or goals)", rows=len(Tm),
                           mse_no_move=float(np.mean((yv - base_) ** 2)), mse_pred=float(np.mean((yv - pv) ** 2)),
                           corr=float(np.corrcoef(yv, pv)[0, 1]),
                           sign_agree=float(np.mean(np.sign(yv[yv != 0]) == np.sign(pv[yv != 0])))))
    for fam in ("ah_resid_open",):
        Ta, pa = preds[fam]
        mg = Ta.margin.to_numpy(float)
        okc = np.isfinite(Ta.s_c.to_numpy(float))
        fc.append(dict(subset="all", forecaster="AH margin MSE: market early / resid model / model only / market close (close rows)",
                       rows=int(okc.sum()), mse_market_early=float(np.mean((mg[okc] - Ta.s_o.to_numpy()[okc]) ** 2)),
                       mse_resid=float(np.mean((mg[okc] - pa[okc]) ** 2)),
                       mse_model_only=float(np.mean((mg[okc] - Ta.s_m.to_numpy()[okc]) ** 2)),
                       mse_market_close=float(np.mean((mg[okc] - Ta.s_c.to_numpy()[okc]) ** 2))))
    pd.DataFrame(out).to_csv(RES / "market_test_frozen.csv", index=False)
    pd.DataFrame(seasons).to_csv(RES / "market_test_by_season.csv", index=False)
    pd.DataFrame(grid).to_csv(RES / "market_test_grid_descriptive.csv", index=False)
    pd.DataFrame(fc).to_csv(RES / "market_test_forecast.csv", index=False)
    sim = {"draws_test_bootstrap": int(E.Draws.n)}
    p = RES / "market_simulation.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(sim)
    p.write_text(json.dumps(old, indent=1))
    print("test done", round(time.time() - t0), E.Draws.n, flush=True)


# ============================================================================================ SC3 pre-registered test
def sc3():
    pre = json.loads((RES / "market_preregistration_sc3.json").read_text())
    D = add_x(load())
    rng = np.random.default_rng(31)
    E.Draws.n = 0
    D["q_bb"] = E.demargin(D.ou_pre_bbav_o, D.ou_pre_bbav_u)
    base = D[np.isfinite(D.q_bb) & np.isfinite(D.p_s1) & D.ft_h.notna()].copy()
    out = []

    def run(S, thr, price, label, boot=True):
        p, q = S.p_s1.to_numpy(float), S.q_bb.to_numpy(float)
        over = p > q
        m = np.abs(p - q) >= thr
        po, pu = (S.ou_pre_bbav_o, S.ou_pre_bbav_u) if price == "avg" else (S.ou_pre_bbmx_o, S.ou_pre_bbmx_u)
        pr = np.where(over, po, pu).astype(float)
        m &= pr > 1
        y = S.yo.to_numpy(float)
        win = np.where(over, y == 1, y == 0)
        ret = np.where(win, pr - 1, -1.0)[m]
        k = int(win[m].sum())
        r = dict(test=label, threshold=thr, price=price, games=len(S), bets=int(m.sum()),
                 hit=k / max(1, m.sum()), market_p_side=float(np.where(over, q, 1 - q)[m].mean()) if m.any() else np.nan,
                 roi=float(ret.mean()) if m.any() else np.nan, seasons=",".join(sorted(set(S.season))))
        r["hit_lo"], r["hit_hi"] = E.wilson(k, int(m.sum()))
        if boot and m.sum() >= 30:
            r["roi_lo"], r["roi_hi"] = E.boot_ci(ret, rng)
        out.append(r)

    win_ = (base.date >= "2010-07-01") & (base.date <= "2015-12-31")
    S = base[win_ & (base["div"] == "SC3")]
    run(S, 0.04, "avg", "PRIMARY: SC3 Jul 2010 - Dec 2015")
    run(S, 0.04, "max", "secondary: SC3 Jul 2010 - Dec 2015")
    for thr in (0.02, 0.06):
        run(S, thr, "avg", "secondary: SC3 Jul 2010 - Dec 2015")
    run(base[(base.date < "2010-07-01") & (base["div"] == "SC3")], 0.04, "avg", "secondary: SC3 2005-06 to 2009-10 (warm-up ratings)")
    run(base[win_ & (base["div"] != "SC3")], 0.04, "avg", "placebo: other 21 divisions Jul 2010 - Dec 2015")
    for dv in sorted(base["div"].unique()):
        run(base[win_ & (base["div"] == dv)], 0.04, "avg", f"descriptive per division {dv}", boot=False)
    # proxy check on already-used years: stage-1 probability vs the chosen model, SC3 2016-2022
    S2 = base[(base.date >= "2016-01-01") & (base.date <= "2022-12-31") & (base["div"] == "SC3") & np.isfinite(base.p_ou)]
    run(S2, 0.04, "avg", "proxy check (already-used years): SC3 2016-2022 with the stage-1 probability", boot=False)
    allc = base[np.isfinite(base.p_ou)]
    out.append(dict(test="proxy check: corr(stage-1 p, chosen-model p) 2016-2026, 22 divisions", bets=len(allc),
                    roi=float(np.corrcoef(allc.p_s1, allc.p_ou)[0, 1])))
    pd.DataFrame(out).to_csv(RES / "market_sc3_preregistered.csv", index=False)
    p = RES / "market_simulation.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old["draws_sc3_bootstrap"] = int(E.Draws.n)
    p.write_text(json.dumps(old, indent=1))
    print(pd.DataFrame(out).head(7).to_string())



# ============================================================================================ post-test checks
def boot_q(x, rng, qs, B=10000, chunk=250):
    x = np.asarray(x, float)
    out = []
    for lo in range(0, B, chunk):
        nb = min(chunk, B - lo)
        idx = rng.integers(0, len(x), size=(nb, len(x)))
        out.append(x[idx].mean(1))
        E.Draws.n += idx.size
    out = np.concatenate(out)
    return [float(np.quantile(out, q)) for q in qs]


def sanity():
    """Run after `test` (does not change any frozen rule): (1) Bonferroni-level intervals for the frozen rules,
    (2) the same frozen bets at single-book and exchange prices with intervals, (3) are the recorded maximum prices
    believable? (backing every side at the maximum price, arbitrage share, by season)."""
    frozen = json.loads((RES / "market_frozen.json").read_text())
    params = json.loads((PAR / "market_params.json").read_text())
    D = add_x(load())
    rng = np.random.default_rng(41)
    E.Draws.n = 0
    nrules = len([f for f in frozen if not f.startswith("_")])
    a = 0.05 / nrules
    out = []
    te = D[D.period == "test"].reset_index(drop=True)
    for fam, fz in frozen.items():
        if fam.startswith("_"):
            continue
        if fam in FEATS:
            T = te[rows(te, fam)].reset_index(drop=True)
            pred = predict_family(T, fam, np.array(params[fam]["coef"]))
        else:
            T = te[nofit_rows(te, fam)].reset_index(drop=True)
            pred = T[NOFIT[fam]].to_numpy(float)
        B = with_thr(bets_for(T, fam, pred, fz["basis"]), fz["threshold"])
        for basis in (OU_P if fam.startswith("ou") else AH_P):
            if fam.startswith("ou"):
                po, pu, comm = ou_prices(T, basis)
                price = np.where(B["over"], po, pu)
                ret = np.where(B["win"], (price - 1) * (1 - comm), -1.0)
            else:
                ph, pa, comm = ah_prices(T, basis)
                price = np.where(B["over"], ph, pa)
                ret = E.ah_settle(T.margin.to_numpy(float), np.nan_to_num(T.ah_open_line.to_numpy(float)),
                                  np.where(B["over"], 1.0, -1.0), np.nan_to_num(price, nan=2.0), comm)
            m = B["bet"] & np.isfinite(price)
            if m.sum() < 30:
                continue
            q = boot_q(ret[m], rng, (a / 2, 0.025, 0.975, 1 - a / 2))
            out.append(dict(check="frozen bets at price", family=fam, frozen_basis=fz["basis"], price=basis, bets=int(m.sum()),
                            roi=float(ret[m].mean()), roi_lo95=q[1], roi_hi95=q[2], roi_lo_bonferroni=q[0],
                            roi_hi_bonferroni=q[3], bonferroni_level=1 - a))
    # recorded maximum prices: are they believable?
    for when, (mo, mu, ao, au) in {"early": ("ou_open_max_o", "ou_open_max_u", "ou_open_avg_o", "ou_open_avg_u"),
                                   "close": ("ou_c_max_o", "ou_c_max_u", "ou_c_avg_o", "ou_c_avg_u")}.items():
        X = D[np.isfinite(D[mo]) & np.isfinite(D[mu]) & (D[mo] > 1) & (D[mu] > 1) & D.ft_h.notna()]
        for sv, S in X.groupby("season"):
            y = S.yo.to_numpy(float)
            o, u = S[mo].to_numpy(float), S[mu].to_numpy(float)
            go = _guard(o, S[ao].to_numpy(float))
            gu = _guard(u, S[au].to_numpy(float))
            qc = S.q_c.to_numpy(float)
            book = 1 / o + 1 / u
            r_all = np.concatenate([np.where(y == 1, o - 1, -1.0), np.where(y == 0, u - 1, -1.0)])
            okg = np.isfinite(go) & np.isfinite(gu)
            evc = np.concatenate([qc * o - 1, (1 - qc) * u - 1])
            out.append(dict(check=f"OU max price ({when}) by season", season=sv, games=len(S),
                            mean_overround=float(np.mean(book - 1)), share_arbitrage=float(np.mean(book < 1)),
                            share_guarded=float(1 - okg.mean()), roi_back_every_side=float(r_all.mean()),
                            ev_at_close_every_side=float(np.nanmean(evc)) if np.isfinite(evc).any() else np.nan))
    X = D[np.isfinite(D.ah_open_max_h) & np.isfinite(D.ah_open_max_a) & np.isfinite(D.ah_open_line) & D.ft_h.notna()]
    for sv, S in X.groupby("season"):
        L = S.ah_open_line.to_numpy(float)
        mg = S.margin.to_numpy(float)
        rh = E.ah_settle(mg, L, np.ones(len(S)), S.ah_open_max_h.to_numpy(float))
        ra = E.ah_settle(mg, L, -np.ones(len(S)), S.ah_open_max_a.to_numpy(float))
        gh = _guard(S.ah_open_max_h.to_numpy(float), S.ah_open_avg_h.to_numpy(float))
        ga = _guard(S.ah_open_max_a.to_numpy(float), S.ah_open_avg_a.to_numpy(float))
        okg = np.isfinite(gh) & np.isfinite(ga)
        book = 1 / S.ah_open_max_h + 1 / S.ah_open_max_a
        out.append(dict(check="AH max price (early) by season", season=sv, games=len(S), mean_overround=float(np.mean(book - 1)),
                        share_arbitrage=float(np.mean(book < 1)), share_guarded=float(1 - okg.mean()),
                        roi_back_every_side=float(np.concatenate([rh, ra]).mean()),
                        roi_back_every_side_guarded=float(np.concatenate([rh[okg], ra[okg]]).mean())))
    pd.DataFrame(out).to_csv(RES / "market_test_sanity.csv", index=False)
    p = RES / "market_simulation.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old["draws_sanity_bootstrap"] = int(E.Draws.n)
    p.write_text(json.dumps(old, indent=1))
    print("sanity done", E.Draws.n)



def biases():
    """The pre-registered bias features (FEATS['ou_bias_open'], FEATS['ah_bias_open']) as simple bins: mean outcome
    minus the de-margined early price (OU) or margin minus implied supremacy (AH), development and test years.
    Descriptive: the development t-values are in results/market_dev_coefficients.csv; none passed a Bonferroni bar."""
    D = add_x(load())
    D = D[D.ft_h.notna() & (D.date >= "2010-07-01")]
    out = []
    qb = pd.cut(D.q_o, [0, 0.4, 0.5, 0.6, 1], labels=["q<0.40", "0.40-0.50", "0.50-0.60", "q>=0.60"])
    sb = pd.cut(D.s_o, [-9, -1, -0.25, 0.25, 1, 9], labels=["s<-1", "-1..-0.25", "-0.25..0.25", "0.25..1", "s>1"])
    bins = {"late (Apr-May)": D.late == 1, "early season (<4 games)": D.early == 1, "midweek": D.midweek == 1,
            **{f"tier {t}": D.tier == t for t in (1, 2, 3, 4, 5)},
            **{f"early price {b}": qb == b for b in qb.cat.categories},
            **{f"AH supremacy {b}": sb == b for b in sb.cat.categories},
            "home AH underdog": D.dog_home == 1, "Scottish divisions": D["div"].str.startswith("SC")}
    for per in ("dev", "test"):
        P = D.period == per
        for nm, m in bins.items():
            m = (m & P).to_numpy()
            ok = m & np.isfinite(D.q_o.to_numpy(float))
            r = (D.yo - D.q_o).to_numpy(float)[ok]
            okc = ok & np.isfinite(D.q_c.to_numpy(float))
            mv = (D.q_c - D.q_o).to_numpy(float)[okc]
            oka = m & np.isfinite(D.s_o.to_numpy(float))
            ra = (D.margin - D.s_o).to_numpy(float)[oka]
            out.append(dict(period=per, bin=nm, ou_games=int(ok.sum()), ou_over_minus_early=float(r.mean()) if len(r) else np.nan,
                            ou_t=float(r.mean() / (r.std() / math.sqrt(len(r)))) if len(r) > 2 else np.nan,
                            ou_close_minus_early=float(mv.mean()) if len(mv) else np.nan, ou_close_games=int(okc.sum()),
                            ah_games=int(oka.sum()), ah_margin_minus_implied=float(ra.mean()) if len(ra) else np.nan,
                            ah_t=float(ra.mean() / (ra.std() / math.sqrt(len(ra)))) if len(ra) > 2 else np.nan))
    pd.DataFrame(out).to_csv(RES / "market_bias_bins.csv", index=False)
    print(pd.DataFrame(out).to_string())



def posthoc():
    """POST-HOC, written after the test step: back every OVER 2.5 in April-May at the early price (the 'late' bias bin
    that replicated in results/market_bias_bins.csv). Not a frozen rule; a candidate for a forward test only."""
    D = add_x(load())
    D = D[D.ft_h.notna() & (D.date >= "2010-07-01") & (D.late == 1)]
    rng = np.random.default_rng(53)
    out = []
    for per in ("dev", "test"):
        S = D[D.period == per]
        for basis in ("avg", "max", "pin", "b365", "bfe", "cpin", "cavg"):
            po, pu, comm = ou_prices(S, basis)
            ok = np.isfinite(po)
            y = S.yo.to_numpy(float)[ok]
            ret = np.where(y == 1, (po[ok] - 1) * (1 - comm), -1.0)
            r = dict(period=per, price=basis, bets=int(ok.sum()), hit=float(y.mean()) if ok.any() else np.nan,
                     roi=float(ret.mean()) if ok.any() else np.nan)
            if ok.sum() >= 30:
                r["roi_lo"], r["roi_hi"] = E.boot_ci(ret, rng)
            out.append(r)
    pd.DataFrame(out).to_csv(RES / "market_posthoc_late_overs.csv", index=False)
    print(pd.DataFrame(out).to_string())


if __name__ == "__main__":
    step = sys.argv[1] if len(sys.argv) > 1 else "help"
    {"older": older, "frame": frame, "dev": dev, "test": test, "sc3": sc3, "sanity": sanity, "biases": biases, "posthoc": posthoc}.get(step, lambda: print(__doc__))()
