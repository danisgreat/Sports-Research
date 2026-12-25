#!/usr/bin/env python3
"""Australian rules MARKET-ANCHORED models (owner decisions, 18 December 2026: closing lines may be used for testing, and
bookmaker lines may be model INPUTS). Start from the market's own probability and model only the residual.

    python3 market.py ladder   # Betfair AFL/AFLW ladders -> per event market median at 60 / 30 / 1 minute before the start
    python3 market.py build    # join to the games table, walk-forward model projections, pre-game features, Squiggle Punters
    python3 market.py dev      # every candidate model / rule on DEVELOPMENT games only; choose and freeze
    python3 market.py test     # the frozen rules on the TEST games, once
    python3 market.py export   # params/market_params.json for predict_market.py (fitted on development games only)
    python3 market.py all

Data (all private, reused from closing.py's download; nothing new fetched):
- Betfair Data Scientists "Sports and Racing CSV Files", AFL and AFLW 2021-2026: every Handicap and Total Points runner with
  best back / lay 60, 30 and 1 minute before the start; Match Odds.
- Squiggle API source 5 "Punters" (aggregate of bookmaker head-to-head odds; home margin + home win probability), AFL
  2019-2026 (2017-2018 have no margin). Its "updated" stamp is the grading time, after the game, so the time of the last
  pre-game value is not known; it is used as a bookmaker-consensus close only.
- Walk-forward model projections (folds/walk_predictions.csv.gz, the chosen "boost", out of time) and pre-game features from
  model.prep (interstate travel, km, ground familiarity, rest, finals) - all computed from earlier games only.

Split: priced seasons are 2021-2026 (six). Development = the first 60% of priced games in date order (cut date printed and
written to results/market_split.json); test = the rest, touched once with frozen rules. Squiggle Punters 2019-2020 is an
extra development-only sample for the AFL handicap residual slope (no prices).

Returns are at prices one could have taken: the Betfair best back price of the side at the snapshot used (own back if the
runner is two-sided, lay/back <= 1.30; else laying the opposite runner, L/(L-1)), with 5% commission on net winnings.
Lines and prices stay private; only aggregates and fitted parameters are written to the repository.
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import date

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(SPORT, "../../.."))
for p in (SPORT, ROOT):
    if p not in sys.path:
        sys.path.insert(0, p)
import closing as C  # noqa: E402
import validate as V  # noqa: E402

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules/market")
CRAW = C.RAW
RES = os.path.join(HERE, "results")
PARAMS = os.path.join(HERE, "params")
COMM = 0.05
SNAPS = (60, 30, 1)
BOOT = 20_000
SEED = 20261218
DEV_FRAC = 0.60


# ================================================================== 1. ladders at 60 / 30 / 1 minutes
def _two_sided(b, l):
    return pd.notna(b) and pd.notna(l) and b > 1 and l >= b and l / b <= 1.30


def _points(s, home, kind, T):
    pts = []
    for r in s.itertuples():
        b, l = getattr(r, f"BEST_BACK_PRICE_{T}_MIN_PRIOR"), getattr(r, f"BEST_LAY_PRICE_{T}_MIN_PRIOR")
        if not _two_sided(b, l):
            continue
        p = 0.5 * (1 / b + 1 / l)
        w = 1.0 / max(1 / b - 1 / l, 0.005)
        h = float(r.HANDICAP)
        if kind == "HANDICAP":
            if C.club(r.RUNNER_NAME) == home:
                pts.append((-h, p, w))
            else:
                pts.append((h, 1 - p, w))
        else:
            nm = str(r.RUNNER_NAME).strip().lower()
            if nm == "over":
                pts.append((h, p, w))
            elif nm == "under":
                pts.append((h, 1 - p, w))
    return pts


def _mo(s, home, away, T):
    pr = {}
    for r in s.itertuples():
        b, l = getattr(r, f"BEST_BACK_PRICE_{T}_MIN_PRIOR"), getattr(r, f"BEST_LAY_PRICE_{T}_MIN_PRIOR")
        if not (pd.notna(b) and pd.notna(l) and b > 1 and l >= b and l / b <= 1.5):
            continue
        c = C.club(r.RUNNER_NAME)
        pr["H" if c == home else ("A" if c == away else "D")] = 0.5 * (1 / b + 1 / l)
    if "H" not in pr or "A" not in pr:
        return np.nan
    return pr["H"] / (pr["H"] + pr["A"])


def cmd_ladder():
    os.makedirs(PRIV, exist_ok=True)
    cols = ["EVENT_DATE", "PATH", "EVENT_ID", "MARKET_ID", "MARKET_NAME", "RUNNER_NAME", "HANDICAP", "RUNNER_STATUS", "HOME_TEAM",
            "AWAY_TEAM", "HOME_SCORE", "AWAY_SCORE"] + [f"BEST_{k}_PRICE_{T}_MIN_PRIOR" for T in SNAPS for k in ("BACK", "LAY")] + \
           ["MATCHED_VOLUME_60_MIN_PRIOR", "MATCHED_VOLUME_1_MIN_PRIOR", "TOTAL_MATCHED_VOLUME"]
    games, runners = [], []
    for fn in C.BF_FILES:
        d = pd.read_csv(os.path.join(CRAW, fn + "_All_Markets.csv"), encoding="utf-8-sig", low_memory=False, usecols=cols)
        d = d[d.MARKET_NAME.isin(["Handicap", "Total Points", "Match Odds"])]
        comp = "AFLW" if fn.startswith("AFLW") else "AFL"
        for eid, g in d.groupby("EVENT_ID"):
            g0 = g.iloc[0]
            home, away = C.club(g0.HOME_TEAM), C.club(g0.AWAY_TEAM)
            if home is None or away is None:
                continue
            ed = str(g0.EVENT_DATE)
            day = date.fromisoformat(ed[:10]) if ed[:4].isdigit() and ed[4] == "-" else pd.to_datetime(ed, dayfirst=True).date()
            rec = dict(comp=comp, file=fn, event_id=int(eid), bf_date=day.isoformat(), bf_home=home, bf_away=away,
                       bf_hs=g0.HOME_SCORE, bf_as=g0.AWAY_SCORE)
            for mname, kind, tag in (("Handicap", "HANDICAP", "hc"), ("Total Points", "TOTAL", "tot")):
                s_all = g[g.MARKET_NAME == mname]
                if s_all.empty:
                    continue
                # the market (if several) with most two-sided runners at 1 minute, else 60
                best, bestn = None, -1
                for mid, s in s_all.groupby("MARKET_ID"):
                    n = max(len(_points(s, home, kind, 1)), len(_points(s, home, kind, 60)))
                    if n > bestn:
                        best, bestn = s, n
                s = best
                for T in SNAPS:
                    fit = C._fit_median(_points(s, home, kind, T))
                    if fit:
                        m, a, b, npts = fit
                        rec.update({f"{tag}_m{T}": m, f"{tag}_a{T}": a, f"{tag}_b{T}": b, f"{tag}_n{T}": npts})
                rec[f"{tag}_vol"] = float(s.TOTAL_MATCHED_VOLUME.fillna(0).sum())
                for r in s.itertuples():
                    if kind == "HANDICAP":
                        side = "H" if C.club(r.RUNNER_NAME) == home else ("A" if C.club(r.RUNNER_NAME) == away else None)
                    else:
                        nm = str(r.RUNNER_NAME).strip().lower()
                        side = "O" if nm == "over" else ("U" if nm == "under" else None)
                    if side is None:
                        continue
                    runners.append(dict(event_id=int(eid), kind=kind, side=side, h=float(r.HANDICAP),
                                        **{f"{k[0].lower()}{T}": getattr(r, f"BEST_{k}_PRICE_{T}_MIN_PRIOR") for T in SNAPS for k in ("BACK", "LAY")}))
            mo = g[g.MARKET_NAME == "Match Odds"]
            for T in SNAPS:
                rec[f"mo{T}"] = _mo(mo, home, away, T) if not mo.empty else np.nan
            games.append(rec)
        print(fn, len(games), flush=True)
    G = pd.DataFrame(games)
    G.to_csv(os.path.join(PRIV, "ladder_games.csv"), index=False)
    pd.DataFrame(runners).to_csv(os.path.join(PRIV, "ladder_runners.csv.gz"), index=False)
    print(G.groupby("comp")[[f"hc_m{T}" for T in SNAPS] + [f"tot_m{T}" for T in SNAPS]].count().to_string())


# ================================================================== 2. game table
def _orient(G, flip, tag, T):
    """Market median / logistic intercept in the games table's home orientation (P(margin_t > x) = sig(a + b x))."""
    s = np.where(flip, -1.0, 1.0)
    if tag == "hc":
        return s * G[f"hc_m{T}"].to_numpy(), s * G[f"hc_a{T}"].to_numpy(), G[f"hc_b{T}"].to_numpy()
    return G[f"tot_m{T}"].to_numpy(), G[f"tot_a{T}"].to_numpy(), G[f"tot_b{T}"].to_numpy()


def cmd_build():
    d, f = V._fold()
    G = pd.read_csv(os.path.join(PRIV, "ladder_games.csv"))
    gi, flip, basis = C._match(G, d, "bf_date", "bf_home", "bf_away", "comp", score_cols=("bf_hs", "bf_as"))
    G["gi"], G["flip"], G["match_basis"] = gi, flip, basis
    G = G[G.gi >= 0].copy()
    # duplicate events for one game (rare): keep the one with most matched volume
    G["vol"] = G.hc_vol.fillna(0) + G.tot_vol.fillna(0)
    G = G.sort_values("vol").drop_duplicates("gi", keep="last").sort_values("gi")
    flip = G.flip.to_numpy()
    ix = G.gi.to_numpy()
    T = pd.DataFrame(dict(gi=ix, event_id=G.event_id.to_numpy(), flip=flip, comp=d.comp.to_numpy()[ix], year=d.year.to_numpy()[ix],
                          date=d.date.to_numpy()[ix], start_utc=d.start_utc.to_numpy()[ix], round=d["round"].to_numpy()[ix],
                          home=d.home.to_numpy()[ix], away=d.away.to_numpy()[ix], venue=d.venue.to_numpy()[ix],
                          margin=d.margin.to_numpy()[ix], total=d.total.to_numpy()[ix], final=d.final.to_numpy()[ix]))
    for tag in ("hc", "tot"):
        for Tm in SNAPS:
            m, a, b = _orient(G, flip, tag, Tm)
            T[f"{tag}_m{Tm}"], T[f"{tag}_a{Tm}"], T[f"{tag}_b{Tm}"] = m, a, b
            T[f"{tag}_n{Tm}"] = G[f"{tag}_n{Tm}"].to_numpy()
        T[f"{tag}_vol"] = G[f"{tag}_vol"].to_numpy()
    for Tm in SNAPS:
        T[f"mo{Tm}"] = np.where(flip, 1 - G[f"mo{Tm}"].to_numpy(), G[f"mo{Tm}"].to_numpy())
    # model projections (walk-forward, out of time) and pre-game features (earlier games only)
    T["model_m"] = f.boost_m.to_numpy()[ix]
    T["model_t"] = f.boost_t.to_numpy()[ix]
    for c in ("home_inter", "away_inter", "home_km", "away_km", "fam_h", "fam_a", "fam_diff", "rest_h", "rest_a", "rest_diff"):
        T[c] = d[c].to_numpy()[ix]
    T["inter_diff"] = T.away_inter - T.home_inter          # +1: only the away team travelled interstate
    T["km_diff"] = (T.away_km - T.home_km) / 1000.0
    # season phase: games each team had played in the season before this one
    ng = np.zeros(len(d), int)
    seen = {}
    for i, (c, y, h, a) in enumerate(zip(d.comp, d.year, d.home, d.away)):
        ng[i] = min(seen.get((c, y, h), 0), seen.get((c, y, a), 0))
        seen[(c, y, h)] = seen.get((c, y, h), 0) + 1
        seen[(c, y, a)] = seen.get((c, y, a), 0) + 1
    T["season_game"] = ng[ix]
    # Squiggle Punters (AFL): bookmaker-consensus margin / win probability
    S = pd.read_csv(os.path.join(C.PRIV, "squiggle_punters_joined_private.csv"))
    S = S.dropna(subset=["mkt_m"]).drop_duplicates("gi")
    T = T.merge(S[["gi", "mkt_m", "mkt_p"]].rename(columns={"mkt_m": "pun_m", "mkt_p": "pun_p"}), on="gi", how="left")
    T.to_csv(os.path.join(PRIV, "table.csv"), index=False)
    if os.path.exists(os.path.join(PRIV, "rows.csv")):
        os.remove(os.path.join(PRIV, "rows.csv"))    # rebuilt from the new table by the next step
    # extra development sample: Squiggle Punters 2019-2020 (no Betfair)
    S2 = S[(S.year <= 2020)][["gi", "year", "mkt_m", "mkt_p", "margin", "model_m"]].copy()
    S2.to_csv(os.path.join(PRIV, "punters_2019_2020.csv"), index=False)
    print(T.groupby(["comp", "year"]).agg(games=("gi", "size"), hc1=("hc_m1", "count"), hc60=("hc_m60", "count"),
                                            tot1=("tot_m1", "count"), tot60=("tot_m60", "count"), pun=("pun_m", "count")).to_string())
    print("match basis", G.match_basis.value_counts().to_dict(), "punters 2019-2020:", len(S2))


# ================================================================== 3. rows, prices, models, rules
DEV_END = "2024-08-31"        # 60% of the 1,732 priced games in date order (cmd_dev re-derives and checks it)
FEATS = ["inter_diff", "km_diff", "fam_diff", "rest_diff", "final", "early", "aflw"]


def sig(z):
    return 1.0 / (1.0 + np.exp(-z))


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def boot_ci(g, v, B=BOOT, seed=SEED):
    if len(v) == 0:
        return (np.nan, np.nan)
    codes, inv = np.unique(g, return_inverse=True)
    s = np.bincount(inv, weights=v)
    n = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for k in range(0, B, 2000):
        ix = rng.integers(0, len(codes), (min(2000, B - k), len(codes)))
        out[k:k + len(ix)] = s[ix].sum(1) / n[ix].sum(1)
    return (float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975)))


class Prices:
    """Best back price a bettor could take for one side of one line at one snapshot (private runner table)."""

    def __init__(self):
        R = pd.read_csv(os.path.join(PRIV, "ladder_runners.csv.gz"))
        self.k = {}
        cols = [f"{x}{T}" for T in SNAPS for x in ("b", "l")]
        for r in zip(R.event_id, R.kind, R.side, R.h, *[R[c] for c in cols]):
            self.k[(r[0], r[1], r[2], round(r[3], 1))] = dict(zip(cols, r[4:]))

    def price(self, ev, kind, side_bf, h, opp_bf, h_opp, T):
        own = self.k.get((ev, kind, side_bf, round(h, 1)))
        opp = self.k.get((ev, kind, opp_bf, round(h_opp, 1)))
        if own is not None and _two_sided(own[f"b{T}"], own[f"l{T}"]):
            return float(own[f"b{T}"])
        if opp is not None and _two_sided(opp[f"b{T}"], opp[f"l{T}"]):
            L = float(opp[f"l{T}"])
            return L / (L - 1)
        return np.nan


def rows(T: pd.DataFrame, prices: Prices) -> pd.DataFrame:
    """One row per (game, family, snapshot in {close, 60}) with the half-point line nearest the market median at that
    snapshot, the market's own P(over/home) at it, both sides' prices at that snapshot, and the outcome."""
    out = []
    for r in T.itertuples():
        for fam, tag, y, proj in (("HANDICAP", "hc", r.margin, r.model_m), ("TOTAL", "tot", r.total, r.model_t)):
            snaps = []
            for Tm in (1, 30, 60):     # close = the latest two-sided ladder
                if pd.notna(getattr(r, f"{tag}_m{Tm}")):
                    snaps.append(("close", Tm))
                    break
            if pd.notna(getattr(r, f"{tag}_m60")):
                snaps.append(("early", 60))
            for snap, Tm in snaps:
                m, a, b = getattr(r, f"{tag}_m{Tm}"), getattr(r, f"{tag}_a{Tm}"), getattr(r, f"{tag}_b{Tm}")
                x = math.floor(m) + 0.5
                if fam == "HANDICAP":   # table-home side at x is runner H (h=-x) unless flipped; away side h=+x
                    H, A = ("A", "H") if r.flip else ("H", "A")
                    p_up = prices.price(r.event_id, "HANDICAP", H, -x, A, x, Tm)
                    p_dn = prices.price(r.event_id, "HANDICAP", A, x, H, -x, Tm)
                else:
                    p_up = prices.price(r.event_id, "TOTAL", "O", x, "U", x, Tm)
                    p_dn = prices.price(r.event_id, "TOTAL", "U", x, "O", x, Tm)
                mc = getattr(r, f"{tag}_m1") if pd.notna(getattr(r, f"{tag}_m1")) else (getattr(r, f"{tag}_m30") if pd.notna(getattr(r, f"{tag}_m30")) else m)
                ac = getattr(r, f"{tag}_a1") if pd.notna(getattr(r, f"{tag}_m1")) else (getattr(r, f"{tag}_a30") if pd.notna(getattr(r, f"{tag}_m30")) else a)
                bc = getattr(r, f"{tag}_b1") if pd.notna(getattr(r, f"{tag}_m1")) else (getattr(r, f"{tag}_b30") if pd.notna(getattr(r, f"{tag}_m30")) else b)
                m60 = getattr(r, f"{tag}_m60")
                out.append(dict(gi=r.gi, comp=r.comp, year=r.year, date=r.date, fam=fam, snap=snap, T=Tm, m=m, a=a, b=b, x=x,
                                mkt_p=float(sig(a + b * x)), price_up=p_up, price_dn=p_dn, y=y, up=float(y > x), proj=proj,
                                gap=proj - m, move=(m - m60) if (snap == "close" and pd.notna(m60) and Tm != 60) else 0.0,
                                move_ok=float(snap == "close" and pd.notna(m60) and Tm != 60),
                                pun_gap=(r.pun_m - m) if (fam == "HANDICAP" and pd.notna(r.pun_m)) else 0.0,
                                pun_ok=float(fam == "HANDICAP" and pd.notna(r.pun_m)),
                                close_m=mc, close_p_at_x=float(sig(ac + bc * x)),
                                inter_diff=r.inter_diff, km_diff=r.km_diff, fam_diff=r.fam_diff, rest_diff=r.rest_diff,
                                final=r.final, early=float(r.season_game < 4), aflw=float(r.comp == "AFLW"),
                                round=r.round, season_game=r.season_game, mo=r.mo1 if pd.notna(r.mo1) else r.mo30))
    R = pd.DataFrame(out)
    R["dev"] = R.date <= DEV_END
    return R


# ---------------------------------------------------------------- residual models (ridge on standardized columns)
def design(R, spec):
    """Signed design: for HANDICAP the home orientation is kept; features are home-minus-away already."""
    cols = {"gap": R.gap.to_numpy()}
    if "aflw_gap" in spec:
        cols["aflw_gap"] = R.gap.to_numpy() * R.aflw.to_numpy()
    if "feats" in spec:
        for c in FEATS:
            cols[c] = R[c].to_numpy(float)
    if "move" in spec:
        cols["move"] = R.move.to_numpy()
    if "pun" in spec:
        cols["pun_gap"] = R.pun_gap.to_numpy()
    return pd.DataFrame(cols)


def fit_ridge(X, y, alpha):
    mu, sd = X.mean(0), X.std(0)
    sd[sd < 1e-9] = 1.0
    Z = (X - mu) / sd
    Za = np.column_stack([Z, np.ones(len(Z))])
    reg = alpha * np.eye(Z.shape[1] + 1)
    reg[-1, -1] = 0
    beta = np.linalg.solve(Za.T @ Za + reg, Za.T @ y)
    return dict(mu=mu.tolist(), sd=sd.tolist(), beta=beta.tolist())


def pred_ridge(m, X):
    Z = (X - np.array(m["mu"])) / np.array(m["sd"])
    return np.column_stack([Z, np.ones(len(Z))]) @ np.array(m["beta"])


MODELS = {  # name: (spec, ridge alpha in units of rows)
    "R1_gap": (("gap",), 0.0),
    "R2_gap_feats": (("gap", "aflw_gap", "feats"), 50.0),
    "R3_gap_feats_move": (("gap", "aflw_gap", "feats", "move"), 50.0),
    "R4_gap_feats_move_punters": (("gap", "aflw_gap", "feats", "move", "pun"), 50.0),
}


def model_shift(Rtr, Rte, name):
    spec, alpha = MODELS[name]
    Xtr, Xte = design(Rtr, spec).to_numpy(float), design(Rte, spec).to_numpy(float)
    m = fit_ridge(Xtr, (Rtr.y - Rtr.m).to_numpy(), alpha)
    return pred_ridge(m, Xte), m


def loso(R, name):
    """Development-only honest predictions: each development season predicted from a fit on the other dev seasons."""
    out = np.full(len(R), np.nan)
    yrs = sorted(R.year.unique())
    for Y in yrs:
        te = (R.year == Y).to_numpy()
        tr = ~te
        if tr.sum() < 50 or not te.any():
            continue
        out[te], _ = model_shift(R[tr], R[te], name)
    return out


def p_up_from_shift(R, shift):
    """The market's own logistic ladder shifted by the predicted residual: P(y > x) = sig(a + b (x - shift))."""
    return sig(R.a.to_numpy() + R.b.to_numpy() * (R.x.to_numpy() - shift))


# ---------------------------------------------------------------- betting
def settle(R, side_up, bet):
    """Flat 1-unit back bets; side_up True = home/over. Net of 5% commission on winnings. Rows without a price are skipped."""
    price = np.where(side_up, R.price_up, R.price_dn)
    won = np.where(side_up, R.up, 1 - R.up)
    ok = bet & np.isfinite(price)
    ret = np.where(won > 0.5, (price - 1) * (1 - COMM), -1.0)
    return ok, ret, won, price


def ev_bets(R, p_up, thr):
    ev_up = p_up * (1 + (R.price_up.to_numpy() - 1) * (1 - COMM)) - 1
    ev_dn = (1 - p_up) * (1 + (R.price_dn.to_numpy() - 1) * (1 - COMM)) - 1
    ev_up, ev_dn = np.nan_to_num(ev_up, nan=-9), np.nan_to_num(ev_dn, nan=-9)
    side_up = ev_up >= ev_dn
    bet = np.maximum(ev_up, ev_dn) >= thr
    return side_up, bet


def summary(R, side_up, bet, label, extra=None):
    ok, ret, won, price = settle(R, side_up, bet)
    n = int(ok.sum())
    rec = dict(rule=label, bets=n)
    if n:
        k = int(won[ok].sum())
        lo, hi = wilson(k, n)
        blo, bhi = boot_ci(R.gi.to_numpy()[ok], ret[ok])
        rec.update(hits=k, hit_rate=k / n, hit_lo=lo, hit_hi=hi, mean_price=float(np.mean(price[ok])),
                   breakeven=float(np.mean(1 / (1 + (price[ok] - 1) * (1 - COMM)))), ret=float(ret[ok].mean()), ret_lo=blo, ret_hi=bhi)
        if (R.snap == "early").all():   # closing-line value of early bets
            su = side_up[ok]
            mv = (R.close_m.to_numpy()[ok] - R.m.to_numpy()[ok]) * np.where(su, 1, -1)
            pc = np.where(su, R.close_p_at_x.to_numpy()[ok], 1 - R.close_p_at_x.to_numpy()[ok])
            rec.update(clv_moved_toward=float((mv > 0).mean()), clv_moved_against=float((mv < 0).mean()),
                       clv_mean_points=float(mv.mean()), close_p_of_side=float(pc.mean()))
    if extra:
        rec.update(extra)
    return rec


def scores(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), float(np.mean((p - y) ** 2))


# ---------------------------------------------------------------- pre-registered bias rules (no fitting)
def bias_rules(R):
    """name -> (selection mask, side_up). Defined before any development result was looked at."""
    hc, to = (R.fam == "HANDICAP").to_numpy(), (R.fam == "TOTAL").to_numpy()
    x, m = R.x.to_numpy(), R.m.to_numpy()
    home_fav = m > 0
    out = {
        "B1_big_line_back_underdog(|line|>=30)": (hc & (np.abs(m) >= 30), ~home_fav),
        "B1b_big_line_back_favourite(|line|>=30)": (hc & (np.abs(m) >= 30), home_fav),
        "B2_home_underdog": (hc & (m < 0), np.ones(len(R), bool)),
        "B3_totals_under": (to, np.zeros(len(R), bool)),
        "B3b_totals_over": (to, np.ones(len(R), bool)),
        "B4_interstate_back_non_traveller": (hc & (R.inter_diff.to_numpy() != 0), R.inter_diff.to_numpy() > 0),
        "B5_early_season_back_model_side": (R.early.to_numpy() > 0, R.gap.to_numpy() > 0),
        "B6_rest_edge>=3d_back_rested": (hc & (np.abs(R.rest_diff.to_numpy()) >= 3), R.rest_diff.to_numpy() > 0),
        "B7_finals_back_underdog": (hc & (R.final.to_numpy() > 0), ~home_fav),
        "B8_aflw_totals_over": (to & (R.aflw.to_numpy() > 0), np.ones(len(R), bool)),
        "B9_follow_late_move(|move|>=2)": ((R.move_ok.to_numpy() > 0) & (np.abs(R.move.to_numpy()) >= 2), R.move.to_numpy() > 0),
        "B9b_fade_late_move(|move|>=2)": ((R.move_ok.to_numpy() > 0) & (np.abs(R.move.to_numpy()) >= 2), R.move.to_numpy() < 0),
        "B10_bookmakers_vs_exchange(|punters-close|>=3)": ((R.pun_ok.to_numpy() > 0) & (np.abs(R.pun_gap.to_numpy()) >= 3), R.pun_gap.to_numpy() > 0),
        "B11_model_side_big_gap(|gap|>=10hc/12tot)": (np.where(hc, np.abs(R.gap) >= 10, np.abs(R.gap) >= 12), R.gap.to_numpy() > 0),
    }
    return out


# ---------------------------------------------------------------- direct-probability candidates (close only)
GBM_COLS = ["gap", "aflw", "inter_diff", "km_diff", "fam_diff", "rest_diff", "final", "early", "move", "lmkt"]
PMODELS = ("R5_gbm_monotone", "R6_logit_blend")


def _lg(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _pmodel_x(R, s):
    from scipy.stats import norm
    sc = np.where(R.aflw.to_numpy() > 0, s["AFLW"], s["AFL"])
    return norm.cdf((R.proj.to_numpy() - R.x.to_numpy()) / sc)


def pm_fit(name, Rtr):
    y = Rtr.up.to_numpy()
    if name == "R5_gbm_monotone":
        from sklearn.ensemble import HistGradientBoostingClassifier
        X = Rtr.assign(lmkt=_lg(Rtr.mkt_p))[GBM_COLS].to_numpy(float)
        g = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.03, max_depth=2, min_samples_leaf=40, l2_regularization=1.0,
                                           monotonic_cst=[1] + [0] * (len(GBM_COLS) - 1), random_state=0).fit(X, y)
        import fitting as FT
        return dict(gbm=FT.hgb_to_json(g), cols=GBM_COLS)
    if name == "R6_logit_blend":
        from sklearn.linear_model import LogisticRegression
        s = {c: float(np.std((Rtr.y - Rtr.proj)[Rtr.comp == c])) if (Rtr.comp == c).sum() > 30 else float(np.std(Rtr.y - Rtr.proj))
             for c in ("AFL", "AFLW")}
        X = np.column_stack([_lg(Rtr.mkt_p), _lg(_pmodel_x(Rtr, s))])
        lr = LogisticRegression(C=1.0).fit(X, y)
        return dict(s=s, coef=lr.coef_[0].tolist(), intercept=float(lr.intercept_[0]))
    raise KeyError(name)


def pm_pred(name, prm, R):
    if name == "R5_gbm_monotone":
        import fitting as FT
        X = R.assign(lmkt=_lg(R.mkt_p))[prm["cols"]].to_numpy(float)
        return sig(FT.hgb_predict(prm["gbm"], X))
    X = np.column_stack([_lg(R.mkt_p), _lg(_pmodel_x(R, prm["s"]))])
    return sig(X @ np.array(prm["coef"]) + prm["intercept"])


def fit_any(name, Rtr):
    if name in PMODELS:
        return pm_fit(name, Rtr)
    return model_shift(Rtr, Rtr.iloc[:1], name)[1]


def p_any(name, prm, R):
    if name in PMODELS:
        return pm_pred(name, prm, R)
    return p_up_from_shift(R, _shift_with(prm, R, name))


def loso_p(R, name):
    out = np.full(len(R), np.nan)
    for Y in sorted(R.year.unique()):
        te = (R.year == Y).to_numpy()
        if (~te).sum() < 50:
            continue
        out[te] = p_any(name, fit_any(name, R[~te]), R[te])
    return out


# ================================================================== 4. development (choose + freeze) and test (once)
THRS = (0.0, 0.02, 0.04)
MIN_DEV_BETS = 100


def _load_rows():
    p = os.path.join(PRIV, "rows.csv")
    if not os.path.exists(p):
        T = pd.read_csv(os.path.join(PRIV, "table.csv"))
        R = rows(T, Prices())
        R.to_csv(p, index=False)
    R = pd.read_csv(p)
    R["dev"] = R.date <= DEV_END
    return R


def _punters_rows():
    """Squiggle Punters 2019-2020 as extra development rows for the AFL handicap residual (no prices, no ladder)."""
    S = pd.read_csv(os.path.join(PRIV, "punters_2019_2020.csv"))
    T = pd.read_csv(os.path.join(PRIV, "table.csv"))
    return pd.DataFrame(dict(gi=S.gi, year=S.year, y=S.margin, m=S.mkt_m, gap=S.model_m - S.mkt_m, aflw=0.0))


def _candidates(Rd_all):
    """Every candidate (model x family x snapshot x threshold, and every bias rule) with its development evaluation.
    Model probabilities on development rows are leave-one-season-out within development."""
    recs, probs = [], []
    for snap in ("close", "early"):
        for fam in ("HANDICAP", "TOTAL"):
            Rd = Rd_all[(Rd_all.snap == snap) & (Rd_all.fam == fam)].reset_index(drop=True)
            names = list(MODELS) if snap == "close" else ["R1_gap", "R2_gap_feats"]
            if fam == "TOTAL" or snap == "early":
                names = [n for n in names if "punters" not in n]
            if snap == "early":
                names = [n for n in names if "move" not in n]
            ll_m, br_m = scores(Rd.up.to_numpy(), Rd.mkt_p.to_numpy())
            probs.append(dict(stage="dev", snap=snap, fam=fam, model="market", n=len(Rd), logloss=ll_m, brier=br_m))
            for name in names:
                shift = loso(Rd, name)
                ok = np.isfinite(shift)
                p_up = p_up_from_shift(Rd, np.nan_to_num(shift))
                ll, br = scores(Rd.up.to_numpy()[ok], p_up[ok])
                llm, brm = scores(Rd.up.to_numpy()[ok], Rd.mkt_p.to_numpy()[ok])
                probs.append(dict(stage="dev", snap=snap, fam=fam, model=name, n=int(ok.sum()), logloss=ll, brier=br,
                                  market_logloss=llm, market_brier=brm))
                for thr in THRS:
                    side_up, bet = ev_bets(Rd, p_up, thr)
                    recs.append(summary(Rd, side_up, bet & ok, f"{name}|{fam}|{snap}|ev>={thr}",
                                        dict(kind="model", model=name, fam=fam, snap=snap, thr=thr)))
            if snap == "close":
                for name in PMODELS:
                    p_up = loso_p(Rd, name)
                    ok = np.isfinite(p_up)
                    ll, br = scores(Rd.up.to_numpy()[ok], p_up[ok])
                    llm, brm = scores(Rd.up.to_numpy()[ok], Rd.mkt_p.to_numpy()[ok])
                    probs.append(dict(stage="dev", snap=snap, fam=fam, model=name, n=int(ok.sum()), logloss=ll, brier=br,
                                      market_logloss=llm, market_brier=brm))
                    for thr in THRS:
                        side_up, bet = ev_bets(Rd, np.nan_to_num(p_up, nan=0.5), thr)
                        recs.append(summary(Rd, side_up, bet & ok, f"{name}|{fam}|{snap}|ev>={thr}",
                                            dict(kind="model", model=name, fam=fam, snap=snap, thr=thr)))
            if snap == "close" and fam == "HANDICAP":
                # R1 with Squiggle Punters 2019-2020 added to every training fold (AFL rows only)
                P = _punters_rows()
                shift = np.full(len(Rd), np.nan)
                for Y in sorted(Rd.year.unique()):
                    te = (Rd.year == Y).to_numpy()
                    tr = pd.concat([Rd[~te][["y", "m", "gap", "aflw"]], P[["y", "m", "gap", "aflw"]]])
                    shift[te], _ = (lambda s: (s[0], s[1]))(model_shift(tr, Rd[te], "R1_gap"))
                p_up = p_up_from_shift(Rd, shift)
                ll, br = scores(Rd.up.to_numpy(), p_up)
                probs.append(dict(stage="dev", snap=snap, fam=fam, model="R1p_gap_plus_punters_2019_2020", n=len(Rd), logloss=ll, brier=br,
                                  market_logloss=ll_m, market_brier=br_m))
                for thr in THRS:
                    side_up, bet = ev_bets(Rd, p_up, thr)
                    recs.append(summary(Rd, side_up, bet, f"R1p_gap_plus_punters_2019_2020|{fam}|{snap}|ev>={thr}",
                                        dict(kind="model", model="R1p_gap_plus_punters_2019_2020", fam=fam, snap=snap, thr=thr)))
    Rc = Rd_all[Rd_all.snap == "close"].reset_index(drop=True)
    for name, (sel, side_up) in bias_rules(Rc).items():
        recs.append(summary(Rc, side_up, sel, name, dict(kind="bias", model=name, fam="", snap="close", thr=np.nan)))
    return pd.DataFrame(recs), pd.DataFrame(probs)


def _fit_frozen(Rd_all, model, fam, snap):
    Rd = Rd_all[(Rd_all.snap == snap) & (Rd_all.fam == fam)]
    if model == "R1p_gap_plus_punters_2019_2020":
        P = _punters_rows()
        tr = pd.concat([Rd[["y", "m", "gap", "aflw"]], P[["y", "m", "gap", "aflw"]]])
        _, m = model_shift(tr, Rd.iloc[:1], "R1_gap")
        return m
    return fit_any(model, Rd)


def _shift_with(m, R, model):
    spec = MODELS["R1_gap" if model.startswith("R1p") else model][0]
    return pred_ridge(m, design(R, spec).to_numpy(float))


def cmd_dev():
    os.makedirs(RES, exist_ok=True)
    R = _load_rows()
    # split check: 60% of priced games in date order
    g = R.groupby("gi").date.first().sort_values()
    cut = g.iloc[int(DEV_FRAC * len(g)) - 1]
    assert cut == DEV_END, (cut, DEV_END)
    split = dict(priced_games=int(len(g)), dev_games=int((g <= DEV_END).sum()), test_games=int((g > DEV_END).sum()),
                 dev_end=DEV_END, rule="first 60% of priced games (Betfair 2021-2026) in date order")
    json.dump(split, open(os.path.join(RES, "market_split.json"), "w"), indent=1)
    Rd = R[R.dev].reset_index(drop=True)
    C_, P_ = _candidates(Rd)
    C_.to_csv(os.path.join(RES, "market_dev_candidates.csv"), index=False)
    P_.to_csv(os.path.join(RES, "market_dev_probability.csv"), index=False)
    # pre-registered selection: dev return > 0 with >= MIN_DEV_BETS bets; at most one threshold per model x family x snapshot
    # (the best dev return); primary = the frozen rule with the highest dev lower bound.
    ok = C_[(C_.bets >= MIN_DEV_BETS) & (C_.ret > 0)].copy()
    ok["key"] = ok.model + "|" + ok.fam.fillna("") + "|" + ok.snap
    ok = ok.sort_values("ret", ascending=False).drop_duplicates("key")
    frozen = []
    for r in ok.itertuples():
        rec = dict(rule=r.rule, kind=r.kind, model=r.model, fam=r.fam, snap=r.snap, thr=None if pd.isna(r.thr) else float(r.thr),
                   dev_bets=int(r.bets), dev_ret=float(r.ret), dev_ret_lo=float(r.ret_lo), dev_ret_hi=float(r.ret_hi))
        if r.kind == "model":
            rec["params"] = _fit_frozen(Rd, r.model, r.fam, r.snap)
        frozen.append(rec)
    primary = max(frozen, key=lambda z: z["dev_ret_lo"])["rule"] if frozen else None
    # deployable residual models: lowest dev LOSO log loss per family at the close (market alone if none beats it)
    deploy = {}
    for fam in ("HANDICAP", "TOTAL"):
        pp = P_[(P_.snap == "close") & (P_.fam == fam)]
        mk = float(pp[pp.model == "market"].logloss.iloc[0])
        best = pp[pp.model != "market"].sort_values("logloss").iloc[0]
        better = bool(best.logloss < best.market_logloss)
        deploy[fam] = dict(model=best.model if better else "market", dev_logloss=float(best.logloss), market_dev_logloss=float(best.market_logloss),
                           params=_fit_frozen(Rd, best.model, fam, "close") if better else None)
    # typical market ladder slope (for requests without prices): dev median by competition x family
    slope = {f"{c}|{fam}": float(Rd[(Rd.comp == c) & (Rd.fam == fam) & (Rd.snap == "close")].b.median())
             for c in ("AFL", "AFLW") for fam in ("HANDICAP", "TOTAL")}
    out = dict(split=split, n_candidates=int(len(C_)), n_probability_models=int((P_.model != "market").sum()),
               selection_rule=f"dev return after 5% commission > 0 with >= {MIN_DEV_BETS} bets; best threshold per model/family/snapshot",
               frozen=frozen, primary=primary, deploy=deploy, slope=slope, feats=FEATS, models={k: list(v[0]) for k, v in MODELS.items()})
    json.dump(out, open(os.path.join(RES, "market_frozen.json"), "w"), indent=1, default=float)
    print(json.dumps(split))
    with pd.option_context("display.width", 250, "display.max_rows", 200):
        print(C_[["rule", "bets", "hit_rate", "ret", "ret_lo", "ret_hi"] + [c for c in ("clv_moved_toward", "clv_mean_points") if c in C_]].round(4).to_string())
        print(P_.round(4).to_string())
    print("frozen:", [z["rule"] for z in frozen], "primary:", primary)
    print("deploy:", {k: (v["model"], round(v["dev_logloss"], 4), round(v["market_dev_logloss"], 4)) for k, v in deploy.items()})


def cmd_test():
    R = _load_rows()
    Fz = json.load(open(os.path.join(RES, "market_frozen.json")))
    Rt = R[~R.dev].reset_index(drop=True)
    Rd = R[R.dev].reset_index(drop=True)
    recs = []

    def eval_rule(rule, kind, model, fam, snap, thr, params, frozen_flag):
        if kind == "model":
            S = Rt[(Rt.snap == snap) & (Rt.fam == fam)].reset_index(drop=True)
            if params is None:
                params = _fit_frozen(Rd, model, fam, snap)
            p_up = p_any(model, params, S)
            side_up, bet = ev_bets(S, p_up, thr)
        else:
            S = Rt[Rt.snap == "close"].reset_index(drop=True)
            bet, side_up = bias_rules(S)[model]
        return summary(S, side_up, bet, rule, dict(kind=kind, frozen=frozen_flag))

    frozen_rules = {z["rule"] for z in Fz["frozen"]}
    for z in Fz["frozen"]:
        rec = eval_rule(z["rule"], z["kind"], z["model"], z["fam"], z["snap"], z["thr"] or 0.0, z.get("params"), 1)
        rec["primary"] = int(z["rule"] == Fz["primary"])
        recs.append(rec)
    # secondary (all candidates, frozen before the test; not selected) for transparency
    C_ = pd.read_csv(os.path.join(RES, "market_dev_candidates.csv"))
    for r in C_.itertuples():
        if r.rule in frozen_rules:
            continue
        recs.append(eval_rule(r.rule, r.kind, r.model, r.fam if isinstance(r.fam, str) else "", r.snap, 0.0 if pd.isna(r.thr) else r.thr, None, 0))
    out = pd.DataFrame(recs)
    out.to_csv(os.path.join(RES, "market_test.csv"), index=False)
    # probability quality on test rows (dev-fitted models vs the market's own probability at the line)
    probs = []
    for snap in ("close", "early"):
        for fam in ("HANDICAP", "TOTAL"):
            S = Rt[(Rt.snap == snap) & (Rt.fam == fam)].reset_index(drop=True)
            for comp in ("ALL", "AFL", "AFLW"):
                SS = S if comp == "ALL" else S[S.comp == comp].reset_index(drop=True)
                if not len(SS):
                    continue
                ll, br = scores(SS.up.to_numpy(), SS.mkt_p.to_numpy())
                probs.append(dict(stage="test", snap=snap, fam=fam, comp=comp, model="market", n=len(SS), logloss=ll, brier=br))
                names = list(MODELS) + (list(PMODELS) if snap == "close" else []) + \
                    (["R1p_gap_plus_punters_2019_2020"] if (fam == "HANDICAP" and snap == "close") else [])
                for name in names:
                    if (snap == "early" and name not in ("R1_gap", "R2_gap_feats")) or (fam == "TOTAL" and "punters" in name):
                        continue
                    prm = _fit_frozen(Rd, name, fam, snap)
                    p = p_any(name, prm, SS)
                    ll, br = scores(SS.up.to_numpy(), p)
                    probs.append(dict(stage="test", snap=snap, fam=fam, comp=comp, model=name, n=len(SS), logloss=ll, brier=br))
    P_ = pd.DataFrame(probs)
    P_.to_csv(os.path.join(RES, "market_test_probability.csv"), index=False)
    with pd.option_context("display.width", 250, "display.max_rows", 200):
        print(out[["rule", "frozen", "bets", "hit_rate", "hit_lo", "hit_hi", "ret", "ret_lo", "ret_hi"] +
                  [c for c in ("clv_moved_toward", "clv_mean_points") if c in out]].round(4).to_string())
        print(P_.round(4).to_string())



def cmd_export():
    """params/market_params.json for predict_market.py: the deployable residual models chosen on development log loss
    (frozen before the test), the typical market ladder slopes, and the test verdict flags. Fitted on development only."""
    Fz = json.load(open(os.path.join(RES, "market_frozen.json")))
    t = pd.read_csv(os.path.join(RES, "market_test.csv"))
    fr = t[t.frozen == 1]
    beats = fr[fr.ret_lo > 0].rule.tolist()
    os.makedirs(PARAMS, exist_ok=True)
    out = dict(built="2026-12-18", fitted_on=f"development games {Fz['split']['dev_end']} and earlier (Betfair 2021-; AFL handicap "
                                                 f"also Squiggle Punters 2019-2020)",
               deploy=Fz["deploy"], slope=Fz["slope"], models=Fz["models"], feats=Fz["feats"],
               verified_edge=bool(beats), rules_beating_book_on_test=beats,
               note="No frozen rule beat the book on the test years; p is the market's probability moved by a small dev-fitted "
                    "residual and is NOT a verified edge.")
    json.dump(out, open(os.path.join(PARAMS, "market_params.json"), "w"), indent=1, default=float)
    print(json.dumps(out, default=float)[:1500])



def cmd_timing():
    """Descriptive timing signal (not a bet rule): does the exchange line move, between 60 and 1 minute before the start,
    toward the score model's projection (closing-line value of the model side), and does the move predict the result
    beyond the 1-minute line? OLS slopes with standard errors, development and test separately."""
    T = pd.read_csv(os.path.join(PRIV, "table.csv"))
    T["dev"] = T.date <= DEV_END
    recs = []
    for fam, tag, y, proj in (("HANDICAP", "hc", "margin", "model_m"), ("TOTAL", "tot", "total", "model_t")):
        for comp in ("AFL", "AFLW"):
            for stage, sel in (("dev", T.dev), ("test", ~T.dev)):
                S = T[sel & (T.comp == comp)].dropna(subset=[f"{tag}_m60", f"{tag}_m1"])
                if len(S) < 20:
                    continue
                gap60 = (S[proj] - S[f"{tag}_m60"]).to_numpy()
                move = (S[f"{tag}_m1"] - S[f"{tag}_m60"]).to_numpy()
                res1 = (S[y] - S[f"{tag}_m1"]).to_numpy()
                X = np.column_stack([np.ones(len(S)), gap60])
                b, *_ = np.linalg.lstsq(X, move, rcond=None)
                e = move - X @ b
                se = math.sqrt(e.var(ddof=2) / (len(S) * gap60.var()))
                X2 = np.column_stack([np.ones(len(S)), move])
                b2, *_ = np.linalg.lstsq(X2, res1, rcond=None)
                e2 = res1 - X2 @ b2
                se2 = math.sqrt(e2.var(ddof=2) / (len(S) * move.var())) if move.var() > 0 else np.nan
                nz = move != 0
                toward = float(((np.sign(move) == np.sign(gap60)) & nz & (gap60 != 0)).sum() / max((nz & (gap60 != 0)).sum(), 1))
                recs.append(dict(fam=fam, comp=comp, stage=stage, n=len(S), sd_move=float(move.std()), mean_abs_move=float(np.abs(move).mean()),
                                 slope_move_on_gap60=float(b[1]), se=se, share_moves_toward_model=toward,
                                 slope_result_vs_close_on_move=float(b2[1]), se2=se2))
    out = pd.DataFrame(recs)
    out.to_csv(os.path.join(RES, "market_timing.csv"), index=False)
    print(out.round(4).to_string())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    steps = {"ladder": [cmd_ladder], "build": [cmd_build], "dev": [cmd_dev], "test": [cmd_test],
             "export": [cmd_export], "timing": [cmd_timing], "all": [cmd_ladder, cmd_build, cmd_dev, cmd_test, cmd_timing, cmd_export]}
    for f in steps.get(cmd, []):
        f()
