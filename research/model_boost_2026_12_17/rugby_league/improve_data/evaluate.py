"""Out-of-time value of the new data, on the best model's own walk-forward forecasts (score model) and on the Betfair price.

    PYTHONDONTWRITEBYTECODE=1 python evaluate.py      # results/data_compare.csv, results/weather_agreement.csv

Reads (never writes) the best agent's harness: best/validate_best.py (_walk: results table + walk-forward margin/total
forecasts; _eval: threshold log loss with widths from earlier years; game-day bootstrap), and the private Betfair state
rows best/market_states_private.csv (prices stay private; only log-loss summaries are written here).
Every adjustment is walk-forward: coefficients for year Y are fitted on earlier years only (residual least squares on
the score model; one logit shift on the market, fitted on development events before 11 Aug 2024 only).
Gate used to call a feature useful (as best/REQUIREMENTS.md): >= 0.001 lower log loss on development AND not worse on
test (game-bootstrap interval of the difference includes 0 or is below 0).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
RL = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(RL / "best"))
import features as FX  # noqa: E402
import validate_best as VB  # noqa: E402

RES = HERE / "results"
BPRIV = VB.BPRIV
PRIV = VB.PRIV
ROWS: list = []


def _pool_mask(g, name):
    p = g.pool.to_numpy()
    if name == "SL":
        return (p == "UK") & (g.group.to_numpy() == "SL")
    if name == "NRL+NRLW":
        return np.isin(p, ["NRL", "NRLW"])
    return p == name


def _join(g, T, cols):
    idx = pd.Series(np.arange(len(g)), index=g.match_id.astype(int).to_numpy())
    X = pd.DataFrame(np.nan, index=np.arange(len(g)), columns=cols)
    T = T[T.match_id.astype(int).isin(idx.index)].drop_duplicates("match_id")
    X.loc[idx[T.match_id.astype(int)].to_numpy(), cols] = T[cols].to_numpy(float)
    return X


def walk_adjust(base, resid, X, has, yr, first_fit, first_test, min_fit=150):
    """base + X @ b(Y) for each test year Y, b fitted on has & first_fit <= year < Y (residual OLS with intercept 0
    re-centred: an intercept is fitted and dropped, so only the feature contrast moves the forecast)."""
    out, cs = base.copy(), []
    Xn = np.nan_to_num(X)
    for Y in range(first_test, 2027):
        tr = has & (yr >= first_fit) & (yr < Y)
        te = has & (yr == Y)
        if tr.sum() < min_fit or not te.any():
            continue
        A = np.column_stack([Xn[tr], np.ones(tr.sum())])
        b = np.linalg.lstsq(A, resid[tr], rcond=None)[0]
        out[te] = base[te] + Xn[te] @ b[:-1]
        cs.append(dict(year=Y, n_fit=int(tr.sum()), coef=[round(float(v), 3) for v in b[:-1]]))
    return out, cs


def score_block(g, V, m, t, has, yr, parts, info, cands, family):
    """cands: {name: (m_adj, t_adj, coefs)}; rows per part with deltas against the score model."""
    for part, lo, hi in parts:
        msk = has & (yr >= lo) & (yr <= hi)
        if msk.sum() < 30:
            continue
        base, ref = VB._eval(g, V, m, t, msk, "score model (best)", info)
        base.update(part=part, family=family)
        ROWS.append(base)
        for name, (m2, t2, cs) in cands.items():
            fitted = {c["year"] for c in cs if lo <= c["year"] <= hi}
            if not set(np.unique(yr[msk])) <= fitted:   # a year with too few earlier games to fit: no row
                continue
            r, _ = VB._eval(g, V, m2, t2, msk, name, info, ref)
            r.update(part=part, family=family, coefs=json.dumps(cs[-1] if cs else {}))
            ROWS.append(r)


def market_block(g, R, x, info, name, family, snaps=(60, 1)):
    """logit p = logit(p_mkt) + c * x, c fitted on development rows only; log loss vs the market alone."""
    R = R.copy()
    R["x"] = x[R.g_index.astype(int)]
    R = R[np.isfinite(R.x) & np.isfinite(R.p_mkt)]
    for snap in snaps:
        S = R[R.snap == snap]
        dv, te = S[S.part == "dev"], S[S.part == "test"]
        if len(dv) < 50:
            continue
        off = VB.logit(dv.p_mkt)
        c = 0.0
        for _ in range(60):
            p = 1 / (1 + np.exp(-(off + c * dv.x)))
            c -= ((p - dv.y) * dv.x).sum() / ((p * (1 - p) * dv.x ** 2).sum() + 1e-9)
        for part, P in (("market dev (in-sample)", dv), ("market test", te)):
            pm = P.p_mkt.to_numpy()
            pa = 1 / (1 + np.exp(-(VB.logit(pm) + c * P.x.to_numpy())))
            d, lo, hi = VB.boot_diff(VB.ll(pa, P.y), VB.ll(pm, P.y))
            ROWS.append(dict(info=info, candidate=f"{name} vs Betfair {snap}-min price", family=family, part=part,
                             games=len(P), market_logloss=float(VB.ll(pm, P.y).mean()),
                             adjusted_logloss=float(VB.ll(pa, P.y).mean()), d_market_logloss=d, d_market_lo=lo,
                             d_market_hi=hi, coefs=json.dumps(dict(c=round(float(c), 4), share=float(P.x.mean())))))


def weather(g, F, V):
    yr = g.year.to_numpy()
    m, t = F["m"].copy(), F["t"].copy()
    W = FX.weather_table()
    cols = ["pre_wet", "game_wet", "pre24_prcp", "game_prcp", "ko_wspd", "ko_temp"]
    X = _join(g, W, cols)
    rt = g.total.to_numpy(float) - t
    fin = np.isfinite(m) & np.isfinite(t)
    for pool, first_fit, first_test, parts in (
            ("NRL", 2014, 2016, (("dev 2016-2021", 2016, 2021), ("test 2022-2026", 2022, 2026))),
            ("SL", 2014, 2016, (("dev 2016-2021", 2016, 2021), ("test 2022-2026", 2022, 2026))),
            ("NRLW", 2018, 2021, (("dev 2021-2023", 2021, 2023), ("test 2024-2026", 2024, 2026)))):
        pm = _pool_mask(g, pool) & fin
        has = pm & X.game_wet.notna().to_numpy() & X.pre_wet.notna().to_numpy()
        cands = {}
        for nm, cc in (("+ rain in the 24 h before kick-off (pre_wet, known before)", ["pre_wet"]),
                       ("+ rain during the game (game_wet, observed)", ["game_wet"]),
                       ("+ pre_wet + game_wet", ["pre_wet", "game_wet"]),
                       ("+ continuous: rain mm (capped 10), wind, temperature", ["game_prcp_c", "ko_wspd_c", "ko_temp_c"])):
            Xc = X.copy()
            Xc["game_prcp_c"] = np.clip(Xc.game_prcp, 0, 10) / 5
            Xc["ko_wspd_c"] = (Xc.ko_wspd.fillna(Xc.ko_wspd.median()) - 15) / 10
            Xc["ko_temp_c"] = (Xc.ko_temp.fillna(Xc.ko_temp.median()) - 18) / 10
            t2, cs = walk_adjust(t, rt, Xc[cc].to_numpy(float), has, yr, first_fit, first_test,
                                 min_fit=60 if pool == "NRLW" else 150)
            cands[nm] = (m, t2, cs)
        score_block(g, V, m, t, has, yr, parts, f"weather (NOAA ISD), {pool}", cands, "TOTAL")
    # NRL.com wet flag (best model's source) against Meteostat on the same NRL 2021-2026 games
    Wn = VB.nrlcom_frame(g)
    xn = np.clip(np.nan_to_num(Wn.rain.to_numpy(), nan=0) + np.nan_to_num(Wn.wet_ground.to_numpy(), nan=0), 0, 1)
    hn = (Wn.rain.notna() | Wn.wet_ground.notna()).to_numpy()
    has = _pool_mask(g, "NRL") & fin & hn & X.game_wet.notna().to_numpy()
    xm, xp = X.game_wet.to_numpy(float), X.pre_wet.to_numpy(float)
    ag = pd.crosstab(pd.Series(xn[has], name="nrlcom_wet"), pd.Series(xm[has], name="isd_game_wet"))
    ag.to_csv(RES / "weather_agreement.csv")
    print(ag)
    cands = {}
    for nm, x in (("+ NRL.com rain or wet ground (best model's input)", xn), ("+ ISD game_wet (observed)", xm),
                  ("+ ISD pre_wet (known before kick-off)", xp)):
        t2, cs = walk_adjust(t, rt, x[:, None], has, yr, 2021, 2022, min_fit=100)
        cands[nm] = (m, t2, cs)
    score_block(g, V, m, t, has, yr, (("dev 2022-2023", 2022, 2023), ("test 2024-2026", 2024, 2026)),
                "weather: NRL.com vs ISD, NRL", cands, "TOTAL")
    # against the Betfair total price
    T = pd.read_csv(PRIV / "market" / "events_private.csv")[["event_id", "g_index"]]
    R = pd.read_csv(BPRIV / "market_states_private.csv")
    R = R[R.family == "TOTAL"].merge(T, on="event_id")
    for nm, x in (("pre_wet (ISD, known before)", xp), ("game_wet (ISD, observed)", xm),
                  ("NRL.com rain or wet ground", np.where(hn, xn, np.nan))):
        market_block(g, R, x, "weather vs market (NRL+NRLW)", nm, "TOTAL")


def lineups(g, F, V):
    yr = g.year.to_numpy()
    m, t = F["m"].copy(), F["t"].copy()
    L = FX.lineup_table()
    L = L[(L.home_n_hist >= 3) & (L.away_n_hist >= 3)]
    cols = ["d_out", "d_spine", "d_new_spine", "d_exp", "d_cont"]
    X = _join(g, L, cols)
    rm = g.margin.to_numpy(float) - m
    fin = np.isfinite(m) & np.isfinite(t)
    for pool, first_fit, first_test, parts in (
            ("NRL", 2015, 2017, (("dev 2017-2022", 2017, 2022), ("test 2023-2026", 2023, 2026))),
            ("SL", 2016, 2018, (("dev 2018-2022", 2018, 2022), ("test 2023-2026", 2023, 2026))),
            ("NRLW", 2018, 2022, (("dev 2022-2023", 2022, 2023), ("test 2024-2026", 2024, 2026)))):
        has = _pool_mask(g, pool) & fin & X.d_out.notna().to_numpy()
        cands = {}
        for nm, cc in (("+ regulars out (d_out)", ["d_out"]), ("+ continuity of the 17 (d_cont)", ["d_cont"]),
                       ("+ all five list features", cols)):
            m2, cs = walk_adjust(m, rm, X[cc].to_numpy(float), has, yr, first_fit, first_test,
                                 min_fit=60 if pool == "NRLW" else 150)
            cands[nm] = (m2, t, cs)
        score_block(g, V, m, t, has, yr, parts, f"final-17 team lists (RLP), {pool}", cands, "HANDICAP")
    T = pd.read_csv(PRIV / "market" / "events_private.csv")[["event_id", "g_index", "swap"]]
    R = pd.read_csv(BPRIV / "market_states_private.csv")
    R = R[R.family == "HANDICAP"].merge(T, on="event_id")
    sgn = np.where(R.swap.astype(bool), -1.0, 1.0)      # Betfair 'home' may be the table's away team
    for c in ("d_cont", "d_out"):
        xs = X[c].to_numpy(float)[R.g_index.astype(int).to_numpy()] * sgn
        market_block_rows(R.assign(_x=xs), f"{c} (final 17)", "lineups vs market (NRL+NRLW)", "HANDICAP")


def market_block_rows(R, name, info, family, snaps=(60, 1)):
    R = R[np.isfinite(R._x) & np.isfinite(R.p_mkt)]
    for snap in snaps:
        S = R[R.snap == snap]
        dv, te = S[S.part == "dev"], S[S.part == "test"]
        off = VB.logit(dv.p_mkt)
        c = 0.0
        for _ in range(60):
            p = 1 / (1 + np.exp(-(off + c * dv._x)))
            c -= ((p - dv.y) * dv._x).sum() / ((p * (1 - p) * dv._x ** 2).sum() + 1e-9)
        for part, P in (("market dev (in-sample)", dv), ("market test", te)):
            pm = P.p_mkt.to_numpy()
            pa = 1 / (1 + np.exp(-(VB.logit(pm) + c * P._x.to_numpy())))
            d, lo, hi = VB.boot_diff(VB.ll(pa, P.y), VB.ll(pm, P.y))
            ROWS.append(dict(info=info, candidate=f"{name} vs Betfair {snap}-min price", family=family, part=part,
                             games=len(P), market_logloss=float(VB.ll(pm, P.y).mean()),
                             adjusted_logloss=float(VB.ll(pa, P.y).mean()), d_market_logloss=d, d_market_lo=lo,
                             d_market_hi=hi, coefs=json.dumps(dict(c=round(float(c), 4)))))


def main():
    g, F, V, model = VB._walk()
    weather(g, F, V)
    lineups(g, F, V)
    D = pd.DataFrame(ROWS)
    D.to_csv(RES / "data_compare.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_colwidth", 60):
        keep = [c for c in ["info", "family", "part", "candidate", "games", "margin_logloss", "total_logloss",
                            "d_margin_logloss", "d_margin_lo", "d_margin_hi", "d_total_logloss", "d_total_lo",
                            "d_total_hi", "market_logloss", "d_market_logloss", "d_market_lo", "d_market_hi"] if c in D]
        print(D[keep].to_string())


if __name__ == "__main__":
    main()
