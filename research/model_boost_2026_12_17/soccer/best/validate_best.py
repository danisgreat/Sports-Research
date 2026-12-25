"""Out-of-time checks of the best soccer model (predict_best.combine_over) and of every information key.

    OMP_NUM_THREADS=1 python validate_best.py          # needs the private folder ~/sports_private_data/...

Writes results/best_components.csv, best_ablation.csv, best_watch_replay.csv, best_simulation.json. Private per-game
work goes to ~/sports_private_data/model_boost_2026_12_17/soccer/best/. Nothing here is fitted on test years: the blend
weights were fitted on games to 31 Dec 2022 (../market), the base model is walk-forward (../experiments.py), and the
referee feature is walk-forward (each game sees only earlier games), with its one coefficient fitted on 2016-2022.

Years each component was tested on, and used here:
- base model (first half, 90-minute goals, corners): walk-forward folds 2016-2026 (folds/model_probs.parquet);
- market blend and close (90-minute over/under 2.5): test years 1 Jan 2023 - 15 Dec 2026 (market/frame_mk.parquet);
- referee: English and Scottish divisions (the only football-data files with a Referee column), test 2023-2026;
- rest/schedule fields: the edge round's walk-forward schedule variant, test 2023-2026 (edge/totals_probs.parquet);
- venue (neutral flag): neutral games 2016-2026 in the folds, stage-1 counterfactual with the home edge restored.
"""
from __future__ import annotations

import glob
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, special

HERE = Path(__file__).resolve().parent
SOC = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(SOC))
import model as M  # noqa: E402
import predict_best as PB  # noqa: E402

PRIV0 = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
PRIV = PRIV0 / "best"
RES = HERE / "results"
TEST0, TEST1, DEV1 = pd.Timestamp("2023-01-01"), pd.Timestamp("2026-12-15"), pd.Timestamp("2022-12-31")
LINES = {"fh": (0.5, 1.5, 2.5), "ft": (1.5, 2.5, 3.5, 4.5), "corners": (7.5, 8.5, 9.5, 10.5, 11.5, 12.5)}
FAM = {"fh": "PERIOD", "ft": "TOTAL", "corners": "CORNERS"}
B = 2000
RNG = np.random.default_rng(20261218)
DRAWS = 0


def ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier(p, y):
    return (np.asarray(p, float) - y) ** 2


def boot(d):
    """Mean and game-bootstrap 95% interval of per-game values d."""
    global DRAWS
    d = np.asarray(d, float)
    d = d[np.isfinite(d)]
    n = len(d)
    if n == 0:
        return np.nan, np.nan, np.nan, 0
    ms = np.empty(B)
    for b in range(B):
        ms[b] = d[RNG.integers(0, n, n)].mean()
    DRAWS += B * n
    return d.mean(), np.percentile(ms, 2.5), np.percentile(ms, 97.5), n


def row(check, subset, what, a, b=None, y=None, metric="log loss", **kw):
    """a, b: per-game losses. Returns a dict with a's mean and the difference a - b with its interval."""
    r = dict(check=check, subset=subset, what=what, metric=metric, n=int(np.isfinite(a).sum()), value=float(np.nanmean(a)))
    if b is not None:
        m, lo, hi, n = boot(a - b)
        r.update(compared_with=kw.pop("vs", ""), diff=m, diff_lo95=lo, diff_hi95=hi, n=n)
    r.update(kw)
    return r


def vcombine(dm, fam, qp=None, qo=None, qc=None):
    n = len(dm)
    qp = np.full(n, np.nan) if qp is None else np.asarray(qp, float)
    qo = np.full(n, np.nan) if qo is None else np.asarray(qo, float)
    qc = np.full(n, np.nan) if qc is None else np.asarray(qc, float)
    f = lambda x: None if not np.isfinite(x) else float(x)  # noqa: E731
    return np.array([PB.combine_over(float(d), fam, f(a), f(b), f(c))["d"] for d, a, b, c in zip(dm, qp, qo, qc)])


# ============================================================================== 1. base families (no information)
def base_families(out):
    ch = json.loads((SOC / "results/choice.json").read_text())
    MP = pd.read_parquet(PRIV0 / "folds/model_probs.parquet")
    for f in ("fh", "ft", "corners"):
        m = ch[f]["model"]
        D = MP[MP.family == f]
        for k in LINES[f]:
            p = D[f"{m}_p{k}"].to_numpy(float)
            y = (D.y.to_numpy(float) > k).astype(float)
            ok = np.isfinite(p) & np.isfinite(D.y.to_numpy(float))
            p, y = p[ok], y[ok]
            idx = RNG.choice(len(p), min(20000, len(p)), replace=False)
            same = np.allclose(vcombine(p[idx], FAM[f]), p[idx])
            for per, mask in (("2016-2025", D.year.to_numpy()[ok] <= 2025), ("2026", D.year.to_numpy()[ok] == 2026)):
                L = ll(p[mask], y[mask])
                out.append(dict(check="components", subset=f"{FAM[f]} {k} {per}", what="best (no information lines)",
                                metric="log loss", n=int(mask.sum()), value=float(L.mean()),
                                compared_with=f"base model {m}", diff=0.0 if same else np.nan,
                                diff_lo95=0.0 if same else np.nan, diff_hi95=0.0 if same else np.nan,
                                note="identical to the base model on a 20,000-row check" if same else "MISMATCH"))
                out.append(dict(check="components", subset=f"{FAM[f]} {k} {per}", what="best (no information lines)",
                                metric="Brier", n=int(mask.sum()), value=float(brier(p[mask], y[mask]).mean())))


# ============================================================================== 2. market inputs, over/under 2.5
def market(out, replay):
    F = pd.read_parquet(PRIV0 / "market/frame_mk.parquet")
    T = F[(F.date >= TEST0) & (F.date <= TEST1) & F.p_ou.notna()].reset_index(drop=True)
    y = T.y_over.to_numpy(float)
    pm = T.p_ou.to_numpy(float)

    def dm(o, u):
        o, u = T[o].to_numpy(float), T[u].to_numpy(float)
        ok = (o > 1) & (u > 1)
        return np.where(ok, (1 / o) / (1 / o + 1 / u), np.nan)
    q_avg, q_pin, q_b365 = dm("ou_pre_avg_o", "ou_pre_avg_u"), dm("ou_pre_pin_o", "ou_pre_pin_u"), \
        dm("ou_pre_b365_o", "ou_pre_b365_u")
    q_open = T.q_o.to_numpy(float)           # early price, Pinnacle first, then the market average
    q_close = T.q_c.to_numpy(float)          # closing price, Pinnacle first, then the market average
    lower = T["div"].isin(("E2", "E3", "EC", "SC1", "SC2", "SC3", "I2", "SP2")).to_numpy()
    p_price = vcombine(pm, "TOTAL", qp=q_open)
    p_avg = vcombine(pm, "TOTAL", qp=q_avg)
    p_pin = vcombine(pm, "TOTAL", qp=q_pin)
    p_b365 = vcombine(pm, "TOTAL", qp=q_b365)
    p_open_only = vcombine(pm, "TOTAL", qo=q_open)
    p_close = vcombine(pm, "TOTAL", qp=q_open, qc=q_close)
    Lm = ll(pm, y)
    for sub, s in (("all 22 divisions", np.ones(len(T), bool)), ("lower divisions", lower)):
        def add(what, p, q=None, qname="", key=""):
            ok = s & np.isfinite(p) & (np.isfinite(q) if q is not None else True)
            L = ll(p, y)
            out.append(row("market inputs (TOTAL 2.5, test 2023-2026)", sub, what, np.where(ok, L, np.nan),
                           np.where(ok, Lm, np.nan), vs="score model alone (no info)", info_key=key))
            out.append(row("market inputs (TOTAL 2.5, test 2023-2026)", sub, what, np.where(ok, brier(p, y), np.nan),
                           np.where(ok, brier(pm, y), np.nan), metric="Brier", vs="score model alone (no info)",
                           info_key=key))
            if q is not None:
                out.append(row("market inputs (TOTAL 2.5, test 2023-2026)", sub, what, np.where(ok, L, np.nan),
                               np.where(ok, ll(q, y), np.nan), vs=f"{qname} alone (de-margined)", info_key=key))
        add("score model alone (no info) = best with no price", pm, key="(none)")
        add("best with Price = early price, Pinnacle first", p_price, q_open, "early price", "price")
        add("best with Price = early market-average price", p_avg, q_avg, "average early price", "price")
        add("best with Price = early Pinnacle price", p_pin, q_pin, "Pinnacle early price", "price")
        add("best with Price = early Bet365 price", p_b365, q_b365, "Bet365 early price", "price")
        add("best with Opening only (football-data early price)", p_open_only, q_open, "early price", "opening")
        add("best with Price + Close (p = de-margined close)", p_close, q_close, "close", "close")
        blend_close = vcombine(pm, "TOTAL", qp=q_close)
        add("not used: blend applied to the close", blend_close, q_close, "close", "close")
        ok = s & np.isfinite(q_pin) & np.isfinite(q_avg)
        out.append(row("market inputs (TOTAL 2.5, test 2023-2026)", sub, "Book: Pinnacle vs market-average early price",
                       np.where(ok, ll(q_pin, y), np.nan), np.where(ok, ll(q_avg, y), np.nan),
                       vs="average early price", info_key="book"))
    # no-price anchor: would assuming market_p 0.5 at a standard price help? (it is NOT used)
    P = json.loads((SOC / "market/params/market_params.json").read_text())["blend_ou25"]["near_even"]
    anch = special.expit(P["c"] + P["a"] * 0 + P["b"] * special.logit(np.clip(pm, 1e-6, 1 - 1e-6)))
    for sub, s in (("model within 0.12 of 0.5", np.abs(pm - 0.5) <= 0.12),
                   ("early price within 0.05 of 0.5", np.abs(q_open - 0.5) < 0.05)):
        out.append(row("no price: assume market_p 0.5 (rejected)", sub, "anchored to an assumed 0.5 price",
                       np.where(s, ll(anch, y), np.nan), np.where(s, Lm, np.nan), vs="score model alone",
                       info_key="(none)"))


def watch_replay(replay):
    """Descriptive replay of the WATCH triggers at one bookmaker's price, development (2016-2022) and test years."""
    F = pd.read_parquet(PRIV0 / "market/frame_mk.parquet")
    for period, a, b in (("dev 2016-01-01..2022-12-31", pd.Timestamp("2016-01-01"), DEV1), ("test 2023-01-01..2026-12-15",
                                                                                           TEST0, TEST1)):
        T = F[(F.date >= a) & (F.date <= b) & F.p_ou.notna()].reset_index(drop=True)
        y = T.y_over.to_numpy(float)
        pm = T.p_ou.to_numpy(float)

        def dm(o, u):
            o, u = T[o].to_numpy(float), T[u].to_numpy(float)
            ok = (o > 1) & (u > 1)
            with np.errstate(divide="ignore", invalid="ignore"):
                return np.where(ok, (1 / o) / (1 / o + 1 / u), np.nan)
        q_pin_open, q_pin_close = dm("ou_pre_pin_o", "ou_pre_pin_u"), dm("ou_c_pin_o", "ou_c_pin_u")
        for name, price_o, price_u, ref in (
                ("ou_resid_open (dropped): Price = Bet365 early, Opening = Pinnacle early", "ou_pre_b365_o",
                 "ou_pre_b365_u", "open"),
                ("ou_resid_open (dropped): Price = market-average early, Opening = Pinnacle early", "ou_pre_avg_o",
                 "ou_pre_avg_u", "open"),
                ("ou_resid_close (WATCH): Price = Bet365 close, Close = Pinnacle close", "ou_c_b365_o", "ou_c_b365_u",
                 "close"),
                ("ou_resid_close (WATCH): Price = market-average close, Close = Pinnacle close", "ou_c_avg_o",
                 "ou_c_avg_u", "close"),
                ("ou_resid_close (WATCH): Price = Betfair exchange close after 5% commission, Close = Pinnacle close",
                 "ou_c_bfe_o", "ou_c_bfe_u", "close")):
            po, pu = T[price_o].to_numpy(float), T[price_u].to_numpy(float)
            comm = 0.05 if "bfe" in price_o else 0.0
            dref = vcombine(pm, "TOTAL", qo=q_pin_open) if ref == "open" else q_pin_close
            with np.errstate(invalid="ignore"):
                ev_o = dref * (1 + (po - 1) * (1 - comm)) - 1
                ev_u = (1 - dref) * (1 + (pu - 1) * (1 - comm)) - 1
            bet_o = np.isfinite(ev_o) & (ev_o >= PB.WATCH_THRESHOLD) & (ev_o >= np.nan_to_num(ev_u, nan=-9))
            bet_u = np.isfinite(ev_u) & (ev_u >= PB.WATCH_THRESHOLD) & ~bet_o
            ret = np.where(bet_o, np.where(y == 1, (po - 1) * (1 - comm), -1.0),
                           np.where(bet_u, np.where(y == 0, (pu - 1) * (1 - comm), -1.0), np.nan))
            m, lo, hi, n = boot(ret) if np.isfinite(ret).sum() else (np.nan, np.nan, np.nan, 0)
            replay.append(dict(rule=name, period=period, bets=n, return_mean=m, return_lo95=lo, return_hi95=hi,
                               hit=float(np.nanmean(np.where(bet_o, y == 1, np.where(bet_u, y == 0, np.nan))))
                               if n else np.nan, note="descriptive replay of the trigger at one bookmaker's price"))
        sc3 = (T["div"] == "SC3").to_numpy()
        gap = pm - T.q_o.to_numpy(float)
        po, pu = T.ou_open_avg_o.to_numpy(float), T.ou_open_avg_u.to_numpy(float)   # average early (Betbrain before 2019)
        has = (po > 1) & (pu > 1)
        bo, bu = sc3 & has & (gap >= 0.04), sc3 & has & (gap <= -0.04)
        ret = np.where(bo, np.where(y == 1, po - 1, -1.0), np.where(bu, np.where(y == 0, pu - 1, -1.0), np.nan))
        m, lo, hi, n = boot(ret)
        replay.append(dict(rule="sc3_forward_test (WATCH) at the average early price", period=period, bets=n,
                           return_mean=m, return_lo95=lo, return_hi95=hi,
                           hit=float(np.nanmean(np.where(bo, y == 1, np.where(bu, y == 0, np.nan)))),
                           note="post-hoc find of the edge round (test years); pre-registered retest on 2010-2015 failed"))


# ============================================================================== 3. referee (walk-forward)
def referee(out):
    DIVS = ("E0", "E1", "E2", "E3", "EC", "SC0", "SC1", "SC2", "SC3")
    rows = []
    for d in (PRIV0 / "closing/raw", PRIV0 / "market/raw"):
        for f in sorted(glob.glob(str(d / "mmz4281_*_*.csv"))):
            div = os.path.basename(f).split("_")[2][:-4]
            if div not in DIVS:
                continue
            # only date, teams and referee are read; every price column is dropped at read time
            x = pd.read_csv(f, usecols=lambda c: c.lstrip("\ufeff") in ("Date", "HomeTeam", "AwayTeam", "Referee"),
                            encoding="utf-8-sig", encoding_errors="replace", on_bad_lines="skip")
            if "Referee" not in x:
                continue
            x["div"] = div
            rows.append(x)
    R = pd.concat(rows).dropna(subset=["HomeTeam", "Referee"])
    d1 = pd.to_datetime(R.Date, format="%d/%m/%Y", errors="coerce")
    R["date"] = d1.fillna(pd.to_datetime(R.Date, format="%d/%m/%y", errors="coerce"))
    R = R.rename(columns={"HomeTeam": "home", "AwayTeam": "away", "Referee": "ref"})
    R["ref"] = R.ref.astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
    Fk = pd.read_parquet(PRIV0 / "market/frame_mk.parquet", columns=["div", "date", "home", "away", "gid"])
    J = R.merge(Fk, on=["div", "date", "home", "away"], how="inner").drop_duplicates("gid")
    G = pd.read_parquet(PRIV0 / "tables/games.parquet", columns=["ft_h", "ft_a", "ht_h", "ht_a", "c_h", "c_a"])
    G["gid"] = np.arange(len(G))
    M0 = pd.read_parquet(PRIV0 / "folds/model.parquet", columns=["gid", "m1_ft", "m1_fh", "m1_corners"])
    J = J.merge(G, on="gid").merge(M0, on="gid").sort_values("date").reset_index(drop=True)
    J["y_ft"], J["y_fh"], J["y_corners"] = J.ft_h + J.ft_a, J.ht_h + J.ht_a, J.c_h + J.c_a
    PRIV.mkdir(parents=True, exist_ok=True)
    J[["gid", "div", "date", "ref"]].to_parquet(PRIV / "referee_join.parquet", index=False)
    ch = json.loads((SOC / "results/choice.json").read_text())
    MP = pd.read_parquet(PRIV0 / "folds/model_probs.parquet")
    lines = {"ft": (1.5, 2.5, 3.5), "fh": (0.5, 1.5), "corners": (8.5, 9.5, 10.5, 11.5)}
    for fam in ("ft", "fh", "corners"):
        y = J["y_" + fam].to_numpy(float)
        r = y - J["m1_" + fam].to_numpy(float)
        for k in (20, 50):
            feat = np.full(len(J), np.nan)
            acc = {}
            for _, grp in J.assign(r=r).groupby("date", sort=True):      # same-day games do not see each other
                for i, rf in zip(grp.index, grp.ref):
                    a = acc.get(rf, (0.0, 0))
                    feat[i] = a[0] / (a[1] + k)
                for rf, rr in zip(grp.ref, grp.r):
                    if np.isfinite(rr):
                        a = acc.get(rf, (0.0, 0))
                        acc[rf] = (a[0] + rr, a[1] + 1)
            m = ch[fam]["model"]
            X = J[["gid", "date"]].assign(f=feat, y=y).merge(
                MP[MP.family == fam][["gid"] + [f"{m}_p{l}" for l in lines[fam]]], on="gid")
            X = X[np.isfinite(X.y)]

            def stack(D):
                Y, P_, Fe, Gi = [], [], [], []
                for l in lines[fam]:
                    p = D[f"{m}_p{l}"].to_numpy(float)
                    ok = np.isfinite(p)
                    Y.append((D.y.to_numpy() > l)[ok]); P_.append(p[ok]); Fe.append(D.f.to_numpy()[ok])
                    Gi.append(np.arange(len(D))[ok])
                return (np.concatenate(Y).astype(float), np.concatenate(P_), np.concatenate(Fe), np.concatenate(Gi))
            dev, te = X[X.date <= DEV1], X[(X.date >= TEST0) & (X.date <= TEST1)]
            yd, pdv, fd, _ = stack(dev)
            off = special.logit(np.clip(pdv, 1e-6, 1 - 1e-6))
            beta = optimize.minimize_scalar(lambda b: -np.mean(yd * (off + b * fd) - np.logaddexp(0, off + b * fd)),
                                            bounds=(-5, 5), method="bounded").x
            yt, pt, ft, gt = stack(te)
            ot = special.logit(np.clip(pt, 1e-6, 1 - 1e-6))
            L0 = -(yt * ot - np.logaddexp(0, ot))
            L1 = -(yt * (ot + beta * ft) - np.logaddexp(0, ot + beta * ft))
            per_game = pd.Series(L1 - L0).groupby(gt).sum().to_numpy() / len(lines[fam])
            mm, lo, hi, n = boot(per_game)
            out.append(dict(check="referee (walk-forward, English + Scottish divisions)",
                            subset=f"{FAM[fam]} lines {lines[fam]}, test 2023-2026", what=f"+ referee feature (k={k})",
                            metric="log loss per line", n=n, value=float(L1.mean()),
                            compared_with="base model without referee", diff=mm, diff_lo95=lo, diff_hi95=hi,
                            info_key="referee", note=f"beta fitted on 2016-2022 = {beta:.3f}; {len(dev)} dev games"))


# ============================================================================== 4. rest / schedule fields
def rest(out):
    TP = pd.read_parquet(PRIV0 / "edge/totals_probs.parquet")
    G = pd.read_parquet(PRIV0 / "tables/games.parquet", columns=["date"])
    G["gid"] = np.arange(len(G))
    TP = TP.merge(G, on="gid")
    lines = {"fh": (0.5, 1.5), "ft": (1.5, 2.5, 3.5, 4.5), "corners": (8.5, 9.5, 10.5, 11.5)}
    for fam in ("fh", "ft", "corners"):
        D = TP[(TP.family == fam) & (TP.date >= TEST0) & (TP.date <= TEST1)]
        y = D.y.to_numpy(float)
        Lb = np.zeros(len(D)); Ls = np.zeros(len(D))
        for k in lines[fam]:
            yk = (y > k).astype(float)
            Lb += ll(D[f"pb_{k}"].to_numpy(float), yk) / len(lines[fam])
            Ls += ll(D[f"ps_{k}"].to_numpy(float), yk) / len(lines[fam])
        out.append(row("rest and fixture congestion (edge-round schedule variant, walk-forward)",
                       f"{FAM[fam]} lines {lines[fam]}, test 2023-2026", "+ rest days, games in 7/14/28 days, "
                       "days since/to continental and cup games", Ls, Lb, metric="log loss per line",
                       vs="base model", info_key="rest",
                       note="the base model already uses rest days computed from results; the Rest line adds nothing"))


# ============================================================================== 5. venue (neutral flag)
def venue(out):
    G = pd.read_parquet(PRIV0 / "tables/games.parquet", columns=["comp", "neutral"])
    G["gid"] = np.arange(len(G))
    N = G[G.neutral == 1]
    Fe = pd.read_parquet(PRIV0 / "folds/features.parquet", columns=["gid", "llh", "lla", "llch", "llca"])
    M0 = pd.read_parquet(PRIV0 / "folds/model.parquet", columns=["gid", "date", "y_ft", "y_fh", "y_corners", "m1_ft",
                                                                 "m1_fh", "m1_corners"])
    SC = pd.read_csv(SOC / "params/state_comps.csv")
    X = N.merge(Fe, on="gid").merge(M0, on="gid").merge(SC[["comp", "home", "chome"]], on="comp", how="left")
    X = X[(X.date >= "2016-01-01") & (X.date <= TEST1)]
    ch = json.loads((SOC / "results/choice.json").read_text())
    gh, ga = np.exp(X.llh), np.exp(X.lla)
    rg = ((gh * np.exp(X.home.fillna(0)) + ga) / (gh + ga)).to_numpy()
    ch_, ca_ = np.exp(X.llch), np.exp(X.llca)
    rc = ((ch_ * np.exp(X.chome.fillna(0)) + ca_) / (ch_ + ca_)).to_numpy()
    for fam, ratio in (("ft", rg), ("fh", rg), ("corners", rc)):
        y = X["y_" + fam].to_numpy(float)
        mean = X["m1_" + fam].to_numpy(float)
        ok = np.isfinite(y) & np.isfinite(mean)
        La = np.zeros(ok.sum()); Lb = np.zeros(ok.sum())
        r = ch[fam]["r"]
        for k in LINES[fam]:
            yk = (y[ok] > k).astype(float)
            pa, _ = M.over_prob(mean[ok], r, k)
            pb, _ = M.over_prob(mean[ok] * ratio[ok], r, k)
            La += ll(pa, yk) / len(LINES[fam]); Lb += ll(pb, yk) / len(LINES[fam])
        out.append(row("venue: neutral flag (stage-1 ratings, neutral games 2016-2026)", f"{FAM[fam]} lines {LINES[fam]}",
                       "neutral flag on (as the model does)", La, Lb, metric="log loss per line",
                       vs="same games with the home edge restored (flag off)", info_key="venue",
                       note="counterfactual uses the competition home edges of 15 Dec 2026 (approximation)"))


def main():
    out, replay = [], []
    RES.mkdir(exist_ok=True)
    print("base families", flush=True); base_families(out)
    print("market", flush=True); market(out, replay)
    print("watch replay", flush=True); watch_replay(replay)
    print("referee", flush=True); referee(out)
    print("rest", flush=True); rest(out)
    print("venue", flush=True); venue(out)
    D = pd.DataFrame(out)
    D[D.check == "components"].to_csv(RES / "best_components.csv", index=False)
    D[D.check != "components"].to_csv(RES / "best_ablation.csv", index=False)
    pd.DataFrame(replay).to_csv(RES / "best_watch_replay.csv", index=False)
    (RES / "best_simulation.json").write_text(json.dumps({"draws": int(DRAWS), "bootstrap_resamples_per_check": B,
                                                          "kind": "game-level bootstrap draws"}, indent=1))
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 70)
    print(D[D.check != "components"][["check", "subset", "what", "metric", "n", "value", "diff", "diff_lo95",
                                      "diff_hi95"]].to_string())
    print(pd.DataFrame(replay).to_string())
    print("draws", DRAWS)


if __name__ == "__main__":
    main()
