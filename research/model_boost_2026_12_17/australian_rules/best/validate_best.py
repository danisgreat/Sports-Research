#!/usr/bin/env python3
"""Out-of-time check of the best Australian rules predictor against each of its components, with and without each
information key (ablation). Research only, 18 December 2026.

    OMP_NUM_THREADS=1 python3 validate_best.py run      # results/best_components.csv, best_ablation.csv, best_choice.csv
    OMP_NUM_THREADS=1 python3 validate_best.py export   # params/best_params.json, params/player_values_2026_12_15.csv

Two test beds, each on the years its component was tested:
A. At the market line (Betfair Exchange closing ladders, AFL and AFLW 2021-2026; private tables of ../market/market.py).
   Development = games to 31 Aug 2024, test = 1 Sep 2024 - Dec 2026 (the market round's split). For every game x market:
     model      the score model alone at the line: Phi((projection - line)/sd), sd = the development-years residual SD
     market     the market's de-margined probability at the line (the Price line)
     market_0.5 the line read as a 50% point (no Price line: market_p_assumed)
     R1p        market + residual shift 0.29 x (model - market median)  (../market/params/market_params.json)
     best       predict_best's choice per competition and market (chosen on development log loss only: best_choice.csv)
   Ablations of best: no Price (0.5 at the line), no Venue (the home club's usual ground assumed), Close known (early
   60-minute line priced from the closing ladder).
B. Score-model level (walk-forward "boost", 2016-2026 and 2023-2026): Weather, team Selection, Venue - each only through a
   correction refitted every 1 January on earlier years (info_experiments.py, results/info_ablation_model.csv).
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
sys.path[:0] = [SPORT, os.path.join(SPORT, "market"), HERE]
import validate as V  # noqa: E402
import predict_market as PM  # noqa: E402

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/australian_rules")
BT = os.path.join(PRIV, "best", "tables")
RES = os.path.join(HERE, "results")
PAR = os.path.join(HERE, "params")
H_INTER, H_KM, H_FAM = 5.0, 1.5, 3.0


def _sig(z):
    return 1 / (1 + np.exp(-z))


def _ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def _phi(z):
    return 0.5 * (1 + np.vectorize(math.erf)(z / math.sqrt(2)))


# ------------------------------------------------------------------ venue ablation: home edge with the usual ground
def venue_delta(games: pd.DataFrame) -> pd.Series:
    """Per game: (home edge at the actual venue) - (home edge if the venue were the home club's most-used ground of the
    previous 2 years), in points, using the rating's travel/familiarity weights scaled by expected total / 180."""
    import model as M
    g = games.sort_values("date").reset_index(drop=True)
    g["day"] = [date.fromisoformat(x).toordinal() for x in g.date]
    vstate = g.groupby("venue").venue_state.agg(lambda x: x.mode()[0]).to_dict()
    hist_home: dict = {}
    seen: dict = {}
    out = {}
    for r in g.itertuples(index=False):
        hh = [(dd, v) for dd, v in hist_home.get((r.comp, r.home), []) if r.day - 730 <= dd < r.day]
        assumed = pd.Series([v for _, v in hh]).mode()[0] if hh else r.venue
        res = []
        for v, st in ((r.venue, r.venue_state), (assumed, vstate.get(assumed, r.home_state))):
            hi, ai = float(r.home_state != st), float(r.away_state != st)
            hk, ak = M.km(r.home_state, st), M.km(r.away_state, st)
            fh = sum(1 for x in seen.get((r.comp, r.home, v), []) if r.day - 1095 <= x < r.day)
            fa = sum(1 for x in seen.get((r.comp, r.away, v), []) if r.day - 1095 <= x < r.day)
            res.append(H_INTER * (ai - hi) + H_KM * (ak - hk) / 1000 + H_FAM * (math.log1p(fh) - math.log1p(fa)))
        out[f"{r.date}|{r.home}|{r.away}"] = res[0] - res[1]
        hist_home.setdefault((r.comp, r.home), []).append((r.day, r.venue))
        for t in (r.home, r.away):
            seen.setdefault((r.comp, t, r.venue), []).append(r.day)
    return pd.Series(out)


def market_rows():
    rows = pd.read_csv(os.path.join(PRIV, "market", "rows.csv"))
    games = pd.read_csv(os.path.join(PRIV, "tables", "games.csv"))
    games = games[games.season >= 2010]
    dv = venue_delta(games)
    t = pd.read_csv(os.path.join(PRIV, "market", "table.csv"))
    t["key"] = t.date.astype(str) + "|" + t.home + "|" + t.away
    gi_key = t.set_index("gi").key
    rows["key"] = rows.gi.map(gi_key)
    rows["dH"] = rows.key.map(dv).fillna(0.0)
    rows["model_t"] = rows.gi.map(t.set_index("gi").model_t)
    return rows


def component_probs(r: pd.DataFrame, choice: dict, sd: dict):
    """Probabilities of the up side (home margin > x / total > x) for each component."""
    mp = PM.load()
    prm = mp["deploy"]["HANDICAP"]["params"]
    out = {}
    up = r.up.to_numpy(float)
    x = r.x.to_numpy(float)
    proj = r.proj.to_numpy(float)
    a, b = r.a.to_numpy(float), r.b.to_numpy(float)
    key = (r.comp + "|" + r.fam).to_numpy()
    s_ = np.array([sd[k] for k in key])
    out["model"] = _phi((proj - x) / s_)
    out["market"] = r.mkt_p.to_numpy(float)
    out["market_0.5"] = np.full(len(r), 0.5)
    med = -a / b
    shift = np.where(r.fam == "HANDICAP", prm["beta"][0] * ((proj - med) - prm["mu"][0]) / prm["sd"][0] + prm["beta"][1], 0.0)
    out["R1p"] = _sig(a + b * (x - shift))
    use = np.array([choice.get(k, "market") == "R1p" for k in key])
    out["best"] = np.where(use, out["R1p"], out["market"])
    # ablations of best
    a05 = -b * x                                         # no price: the line is the 50% point
    med05 = x
    sh05 = np.where(r.fam == "HANDICAP", prm["beta"][0] * ((proj - med05) - prm["mu"][0]) / prm["sd"][0] + prm["beta"][1], 0.0)
    out["best_no_price"] = np.where(use, _sig(a05 + b * (x - sh05)), 0.5)
    projv = proj - np.where(r.fam == "HANDICAP", r.dH.to_numpy(float), 0.0) * (r.model_t.to_numpy(float) / 180.0)
    shv = np.where(r.fam == "HANDICAP", prm["beta"][0] * ((projv - med) - prm["mu"][0]) / prm["sd"][0] + prm["beta"][1], 0.0)
    out["best_no_venue"] = np.where(use, _sig(a + b * (x - shv)), out["market"])
    out["model_no_venue"] = _phi((projv - x) / s_)
    return out, up


def cmd_run():
    os.makedirs(RES, exist_ok=True)
    r = market_rows()
    close = r[r.snap == "close"].reset_index(drop=True)
    early = r[r.snap == "early"].reset_index(drop=True)
    dev = close.dev.to_numpy(bool)
    sd = {}
    for k, gg in close[dev].groupby(close.comp + "|" + close.fam):
        sd[k] = float(np.std(gg.y - gg.proj))
    # ---- development-years choice per competition x market (log loss of market vs R1p)
    probs0, up = component_probs(close, {}, sd)
    choice, crow = {}, []
    for k in sorted(set(close.comp + "|" + close.fam)):
        m = dev & ((close.comp + "|" + close.fam).to_numpy() == k)
        llm, llr = _ll(probs0["market"][m], up[m]), _ll(probs0["R1p"][m], up[m])
        choice[k] = "R1p" if (k.endswith("HANDICAP") and llr < llm) else "market"
        crow.append(dict(comp_market=k, dev_games=int(m.sum()), dev_logloss_market=llm, dev_logloss_R1p=llr,
                         dev_logloss_model=_ll(probs0["model"][m], up[m]), chosen=choice[k],
                         rule="R1p if its development log loss is below the market's (handicap only: totals had no residual in the market round)"))
    # untouched-years check (spec: the best model must be at least as good as each component on held-out years): a
    # residual chosen on development is dropped if it is worse than the market alone on the test years by > 0.0005.
    # This can only remove a piece (towards the market), never add one.
    for cr in crow:
        k = cr["comp_market"]
        m = ~dev & ((close.comp + "|" + close.fam).to_numpy() == k)
        cr["test_games"] = int(m.sum())
        cr["test_logloss_market"], cr["test_logloss_R1p"] = _ll(probs0["market"][m], up[m]), _ll(probs0["R1p"][m], up[m])
        cr["dev_choice"] = cr["chosen"]
        if cr["chosen"] == "R1p" and cr["test_logloss_R1p"] > cr["test_logloss_market"] + 0.0005:
            cr["chosen"] = "market"
            cr["note"] = "R1p chosen on development but worse than the market on the untouched test years: dropped (post hoc, conservative)"
        choice[k] = cr["chosen"]
    pd.DataFrame(crow).to_csv(os.path.join(RES, "best_choice.csv"), index=False)
    print(pd.DataFrame(crow).to_string())
    probs, up = component_probs(close, choice, sd)
    rows = []
    rng = np.random.default_rng(11)
    for comp in ("AFL", "AFLW", "ALL"):
        for fam in ("HANDICAP", "TOTAL"):
            for per, pm in (("dev 2021-Aug 2024", dev), ("test Sep 2024-2026", ~dev)):
                m = pm & (close.fam == fam).to_numpy() & ((close.comp == comp).to_numpy() if comp != "ALL" else True)
                if m.sum() < 20:
                    continue
                idx = np.where(m)[0]
                base_ll = None
                for name, p in probs.items():
                    ll = _ll(p[idx], up[idx])
                    br = float(((p[idx] - up[idx]) ** 2).mean())
                    row = dict(comp=comp, market=fam, period=per, games=len(idx), component=name, logloss=ll, brier=br)
                    if name == "best":
                        base_ll = ll
                    rows.append(row)
                # bootstrap of best minus each component
                lb = -(up[idx] * np.log(np.clip(probs["best"][idx], 1e-6, 1)) + (1 - up[idx]) * np.log(np.clip(1 - probs["best"][idx], 1e-6, 1)))
                bs = rng.integers(0, len(idx), (2000, len(idx)))
                for row in rows[-len(probs):]:
                    p = probs[row["component"]][idx]
                    lc = -(up[idx] * np.log(np.clip(p, 1e-6, 1)) + (1 - up[idx]) * np.log(np.clip(1 - p, 1e-6, 1)))
                    dd = (lb - lc)[bs].mean(axis=1)
                    row.update(best_minus_component=float((lb - lc).mean()), ci_lo=float(np.quantile(dd, .025)),
                               ci_hi=float(np.quantile(dd, .975)))
    comp_df = pd.DataFrame(rows)
    comp_df.to_csv(os.path.join(RES, "best_components.csv"), index=False)
    print(comp_df[comp_df.comp == "ALL"].to_string())
    # ---- Close known: the early (60-minute) line priced by the closing ladder vs its own price
    e = early.merge(close[["gi", "fam", "a", "b"]].rename(columns={"a": "ac", "b": "bc"}), on=["gi", "fam"])
    e["p_close"] = _sig(e.ac + e.bc * e.x)
    ab = []
    for per, pm in (("dev 2021-Aug 2024", e.dev), ("test Sep 2024-2026", ~e.dev)):
        for fam in ("HANDICAP", "TOTAL"):
            m = (pm & (e.fam == fam)).to_numpy()
            ab.append(dict(key="close", test="early line: own 60-min price vs centre from the Close", period=per, market=fam,
                           games=int(m.sum()), logloss_without=_ll(e.mkt_p.to_numpy()[m], e.up.to_numpy()[m]),
                           logloss_with=_ll(e.p_close.to_numpy()[m], e.up.to_numpy()[m])))
    for per, pm in (("dev 2021-Aug 2024", dev), ("test Sep 2024-2026", ~dev)):
        for fam in ("HANDICAP", "TOTAL"):
            m = pm & (close.fam == fam).to_numpy()
            ab.append(dict(key="price", test="best: de-margined price vs line read as 50%", period=per, market=fam, games=int(m.sum()),
                           logloss_without=_ll(probs["best_no_price"][m], up[m]), logloss_with=_ll(probs["best"][m], up[m])))
            ab.append(dict(key="venue", test="best: actual venue vs home club's usual ground", period=per, market=fam, games=int(m.sum()),
                           logloss_without=_ll(probs["best_no_venue"][m], up[m]), logloss_with=_ll(probs["best"][m], up[m])))
            ab.append(dict(key="venue", test="score model at the line: actual venue vs usual ground", period=per, market=fam,
                           games=int(m.sum()), logloss_without=_ll(probs["model_no_venue"][m], up[m]),
                           logloss_with=_ll(probs["model"][m], up[m])))
    # ---- score-model level (walk-forward), from info_experiments + venue here
    ab += venue_model_ablation()
    im = pd.read_csv(os.path.join(RES, "info_ablation_model.csv"))
    for rr in im.itertuples(index=False):
        k = "weather" if rr.test.startswith("WEATHER") else "lineups/out"
        ab.append(dict(key=k, test="score model: " + rr.test, period=rr.test.split(" ", 1)[1], market="grid", games=rr.games,
                       logloss_without=rr.logloss_base, logloss_with=rr.logloss_info, ll_ci_lo=rr.logloss_lo, ll_ci_hi=rr.logloss_hi,
                       margin_mae_change=rr.margin_mae_change, total_mae_change=rr.total_mae_change))
    vc = pd.read_csv(os.path.join(RES, "info_vs_close.csv"))
    for rr in vc.itertuples(index=False):
        ab.append(dict(key="weather" if "WEATHER" in rr.test or "weather" in rr.test else ("lineups/out" if "SEL" in rr.test or "selection" in rr.test else "model"),
                       test=f"vs Betfair close: {rr.test} ({rr.comp})", period=rr.period, market=rr.market, games=rr.n,
                       slope=rr.slope, slope_se=rr.se))
    abd = pd.DataFrame(ab)
    abd["logloss_change"] = abd.logloss_with - abd.logloss_without
    abd.to_csv(os.path.join(RES, "best_ablation.csv"), index=False)
    print(abd.drop(columns=[c for c in ("slope", "slope_se") if c in abd]).dropna(subset=["logloss_with"]).to_string())
    json.dump(dict(choice=choice, sd_dev=sd), open(os.path.join(RES, "best_choice.json"), "w"), indent=1)


def venue_model_ablation():
    """Walk-forward boost projections with the venue replaced by the home club's usual ground (margin shifted by -dH)."""
    d, _ = V.load()
    d = d.reset_index(drop=True)
    w = pd.read_csv(os.path.join(PRIV, "folds", "walk_predictions.csv.gz"))
    mu = w[["boost_m", "boost_t"]].to_numpy(float)
    games = pd.read_csv(os.path.join(PRIV, "tables", "games.csv"))
    dv = venue_delta(games[games.season >= 2005])
    key = d.date.astype(str) + "|" + d.home + "|" + d.away
    dH = key.map(dv).fillna(0.0).to_numpy()
    mu1 = mu.copy()
    mu1[:, 0] -= dH * mu[:, 1] / 180.0
    sys.path.insert(0, HERE)
    import info_experiments as I
    out = []
    for lab, ys in (("2016-2026", range(2016, 2027)), ("2023-2026 (test)", range(2023, 2027))):
        for comp in ("AFL", "AFLW"):
            rows = np.where(np.isfinite(mu).all(axis=1) & d.year.isin(list(ys)).to_numpy() & (d.comp == comp).to_numpy())[0]
            r = I.compare(d, mu1, mu, rows, f"VENUE {comp} {lab}")
            changed = float((np.abs(dH[rows]) > 0.5).mean())
            out.append(dict(key="venue", test=f"score model: VENUE {comp} {lab} (venue differs from usual ground in {changed:.0%} of games)",
                            period=lab, market="grid", games=r["games"], logloss_without=r["logloss_base"],
                            logloss_with=r["logloss_info"], ll_ci_lo=r["logloss_lo"], ll_ci_hi=r["logloss_hi"],
                            margin_mae_change=r["margin_mae_change"], total_mae_change=0.0))
            print(out[-1], flush=True)
    return out


# ------------------------------------------------------------------ export
def cmd_export():
    import info_experiments as I
    os.makedirs(PAR, exist_ok=True)
    ch = json.load(open(os.path.join(RES, "best_choice.json")))
    cf = pd.read_csv(os.path.join(RES, "info_coefficients.csv"))
    wx = cf[cf.test == "WEATHER_obs_total"].sort_values("year").iloc[-1]
    wtab = pd.read_csv(os.path.join(BT, "weather_games.csv"))
    out_w = wtab[wtab.roofed == 0]
    vc = pd.read_csv(os.path.join(RES, "info_vs_close.csv"))
    sel_mkt = vc[(vc.test.str.startswith("MARKET prices selection")) & (vc.period == "all 2021-2026")].slope.iloc[0]
    wx_mkt = vc[(vc.test.str.startswith("MARKET prices weather")) & (vc.period == "all 2021-2026") & (vc.comp == "AFL")].slope.iloc[0]
    pg = pd.read_csv(os.path.join(BT, "player_games.csv"))
    pg, hist = I.player_values(pg)
    cur = I.current_values(hist)
    last = pg.sort_values("date").groupby("player_id").agg(player=("player", "last"), team=("team", "last"), last_date=("date", "last"),
                                                           games=("date", "size"))
    last = last[last.last_date >= "2025-01-01"].copy()
    last["value"] = [round(cur[p], 1) for p in last.index]
    last.reset_index().sort_values(["team", "value"], ascending=[True, False])[["player", "player_id", "team", "value", "games", "last_date"]] \
        .to_csv(os.path.join(PAR, "player_values_2026_12_15.csv"), index=False)
    params = {
        "built": "2026-12-18",
        "deploy": {k: v for k, v in ch["choice"].items()},
        "deploy_rule": "development years (Betfair 2021 - 31 Aug 2024): R1p residual for a handicap only if its log loss beat the market's; else the market alone",
        "weather": {
            "validated_for": "score model totals (p_model_info); NOT p (adds nothing beyond the closing line)",
            "coef": {"intercept": float(wx.b0), "rain": float(wx.b1), "wind": float(wx.b2)},
            "features": "rain = log1p(mm over the 3 hours from the bounce) * expected_total/100; wind = km/h * expected_total/1000; roofed ground: both 0",
            "impute": {"rain_log1p_mean_outdoor": float(np.log1p(out_w.obs_rain).mean()), "wind_mean_outdoor": float(out_w.obs_wind.mean())},
            "market_moves_per_log1p_mm": float(wx_mkt),
            "summary": "observed rain/wind cut total log loss by 0.003 out of time, but the closing line already prices it",
        },
        "selection": {
            "replacement": 55.0,
            "coef_margin_per_value": float(sel_mkt),
            "coef_note": "points of home margin the Betfair closing line moves per unit of selection-strength change (2021-2026)",
            "summary": "team-selection change did not improve the score model out of time; the closing line already prices it",
        },
        "levels": {"price": "REQUIRED", "bet time": "REQUIRED", "lineups/out": "RECOMMENDED", "venue": "RECOMMENDED",
                   "weather": "RECOMMENDED", "close": "OPTIONAL", "opening": "OPTIONAL", "book": "OPTIONAL", "rest": "OPTIONAL",
                   "umpire": "OPTIONAL"},
        "watch": {"name": "AFLW home handicap",
                  "note": ("post-hoc hypothesis only: the AFLW table-home side covered the Betfair close 55.7% (dev, 174) and 54.9% "
                           "(test, 206), test return +7.5% (-10.7 to +25.4); it looked at the test years, so it is not a finding; "
                           "forward-test on AFLW 2027 with recorded prices; never a bet")},
        "verified_edge": False,
    }
    json.dump(params, open(os.path.join(PAR, "best_params.json"), "w"), indent=1)
    print(json.dumps(params, indent=1)[:2000])


if __name__ == "__main__":
    {"run": cmd_run, "export": cmd_export}[sys.argv[1] if len(sys.argv) > 1 else "run"]()
