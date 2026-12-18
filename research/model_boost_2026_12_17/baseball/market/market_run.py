"""Development, frozen test and export for the MLB market-anchored models (see market.py for the protocol)."""

from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

import market as M
from market import DEV_END, TEST_START, TEST_END, RES, PRIV, log

FIT_START = 2014  # first season with every model variant (v2 multipliers start 2014; run-line prices start 2014)
DEV_SCORE = range(2016, 2023)  # walk-forward scored development seasons (fit on FIT_START..Y-1)
CELLS = [("WINNER", "o"), ("WINNER", "c"), ("TOTAL", "o"), ("TOTAL", "c"), ("HANDICAP", "c")]
THRESH = (0.0, 0.02, 0.04, 0.06)
TRIED = {"model_specs": 0, "bet_cells": 0, "bias_hypotheses": 0, "opener_cells": 0}


def specs_for(fam):
    return [s for s in M.SPECS if not (s == "blend_x_park" and fam != "TOTAL")]


def frames():
    D = M.load()
    D = D.loc[D.season.ge(FIT_START) & D.date.le(TEST_END)].reset_index(drop=True)
    return {(f, w): M.family_frame(D, f, w) for f, w in CELLS}


def walk_forward(R, spec, fam, when, years, first=FIT_START):
    p = np.full(len(R), np.nan)
    for Y in years:
        tr = R.loc[R.season.between(first, Y - 1)]
        te = np.flatnonzero(R.season.to_numpy() == Y)
        if not len(te) or len(tr) < 1000:
            continue
        p[te], _ = M.predict_spec(tr, R.iloc[te], spec, fam, when)
    return p


# ===================================================================================================== bias hypotheses
def bias_rules():
    """Pre-registered rules from the betting literature (each one rule, no tuning): (family, when, side chooser)."""
    def fav(R):  # side A is favourite?
        return R.p_mkt.to_numpy() > 0.5
    return {
        "H1 FLB: back every moneyline favourite at the close": ("WINNER", "c", lambda R: fav(R)),
        "H2 FLB: back every moneyline longshot (+150 or longer) at the close":
            ("WINNER", "c", lambda R: np.where(R.dec_a.to_numpy() >= 2.5, True, np.where(R.dec_b.to_numpy() >= 2.5, False, np.nan))),
        "H3 heavy favourites (-200 or shorter) at the close":
            ("WINNER", "c", lambda R: np.where(R.dec_a.to_numpy() <= 1.5, True, np.where(R.dec_b.to_numpy() <= 1.5, False, np.nan))),
        "H4 home underdogs at the close": ("WINNER", "c", lambda R: np.where(~fav(R), True, np.nan)),
        "H5 totals shading: every under at the close": ("TOTAL", "c", lambda R: np.zeros(len(R), bool)),
        "H6 unders on high totals (>= 10) at the close":
            ("TOTAL", "c", lambda R: np.where(R.line.to_numpy() >= 10, False, np.nan)),
        "H7 early season (March-April) unders at the opener": ("TOTAL", "o", lambda R: np.where(R.month.to_numpy() <= 4, False, np.nan)),
        "H8 wind blowing out >= 10 mph: overs at the close": ("TOTAL", "c", lambda R: np.where(R.wind_out.to_numpy() >= 1.0, True, np.nan)),
        "H9 wind blowing in >= 10 mph: unders at the close": ("TOTAL", "c", lambda R: np.where(R.wind_in.to_numpy() >= 1.0, False, np.nan)),
        "H10 Coors Field (DEN02): overs at the close": ("TOTAL", "c", lambda R: np.where(R.site.to_numpy() == "DEN02", True, np.nan)),
        "H11 run line: home -1.5 favourites at the close": ("HANDICAP", "c", lambda R: np.where(R.line.to_numpy() == -1.5, True, np.nan)),
        "H12 run line: road underdogs +1.5 at the close": ("HANDICAP", "c", lambda R: np.where(R.line.to_numpy() == -1.5, False, np.nan)),
    }


def bias_bets(R, chooser):
    s = np.asarray(chooser(R), dtype=object)
    ok = np.array([v is not None and not (isinstance(v, float) and np.isnan(v)) for v in s])
    side_a = np.array([bool(v) if o else False for v, o in zip(s, ok)])
    y = R.y_a.to_numpy()
    dec = np.where(side_a, R.dec_a, R.dec_b)
    win = np.where(np.isnan(y), np.nan, np.where(side_a, y, 1 - y))
    ret = np.where(np.isnan(win), 0.0, np.where(win == 1, dec - 1, -1.0))
    B = pd.DataFrame({"gid": R.gid, "season": R.season, "source": R.source, "side_a": side_a, "dec": dec, "win": win,
                      "ret": ret, "ev": 0.0})
    return B.loc[ok].reset_index(drop=True)


# ===================================================================================================== development
def dev():
    FR = frames()
    rows, brier, bet, coefs, opener = [], [], [], [], []
    oos = {}
    for (fam, when), R in FR.items():
        Rd = R.loc[R.date.le(DEV_END)].reset_index(drop=True)
        sc = Rd.season.isin(DEV_SCORE).to_numpy()
        for spec in specs_for(fam):
            TRIED["model_specs"] += 1
            p = Rd.p_mkt.to_numpy() if spec == "market" else walk_forward(Rd, spec, fam, when, DEV_SCORE)
            oos[(fam, when, spec)] = p
            Z = Rd.loc[sc]
            s = M.scores(Z, p[sc])
            lo, hi = M.boot(s.pop("_ll_diff"))
            brier.append({"family": fam, "price": when, "spec": spec, **s, "ll_diff_lo": lo, "ll_diff_hi": hi})
            if spec == "market":
                continue
            push = Z.push_m.to_numpy() if fam == "TOTAL" else None
            for t in THRESH:
                TRIED["bet_cells"] += 1
                B = M.bet_rows(Z, p[sc], t, push)
                sm = M.summarize(B)
                cl, nmv = M.clv_share(B, Z) if when == "o" and len(B) else (np.nan, 0)
                bet.append({"family": fam, "price": when, "spec": spec, "min_ev": t, **sm, "clv_toward": cl,
                            "clv_moved": nmv})
        # dev-fit coefficients (2014-2022) for the record
        for spec in specs_for(fam):
            if spec == "market":
                continue
            _, info = M.predict_spec(Rd, Rd.iloc[:5], spec, fam, when)
            for nm, b, se in zip(info["names"], info["coef"], info["se"]):
                if not nm.startswith("park:"):
                    coefs.append({"family": fam, "price": when, "spec": spec, "term": nm, "coef": b, "se": se,
                                  "z": b / se if se > 0 else np.nan})
        log("dev", fam, when)
    # opening-line model (predict the close from the open; bet the opener)
    for fam in ("WINNER", "TOTAL"):
        R = FR[(fam, "o")]
        Rd = R.loc[R.date.le(DEV_END)].reset_index(drop=True)
        sc = Rd.season.isin(DEV_SCORE).to_numpy()
        pc = np.full(len(Rd), np.nan)
        r2s = []
        for Y in DEV_SCORE:
            tr = Rd.loc[Rd.season.between(FIT_START, Y - 1)]
            te = np.flatnonzero(Rd.season.to_numpy() == Y)
            pc[te], _, r2 = M.opener_move_fit(tr, Rd.iloc[te], fam)
            r2s.append(r2)
        oos[(fam, "o", "opener_move")] = pc
        Z = Rd.loc[sc]
        tgt = Z.p_close_at_open_line if fam == "TOTAL" else Z.p_mkt_c
        mv_true = M.logit(tgt) - M.logit(Z.p_mkt_o)
        mv_pred = M.logit(pc[sc]) - M.logit(Z.p_mkt_o)
        ok = np.isfinite(mv_true) & np.isfinite(mv_pred)
        corr = float(np.corrcoef(mv_true[ok], mv_pred[ok])[0, 1])
        push = Z.push_m.to_numpy() if fam == "TOTAL" else None
        for t in THRESH:
            TRIED["opener_cells"] += 1
            B = M.bet_rows(Z, pc[sc], t, push)
            sm = M.summarize(B)
            cl, nmv = M.clv_share(B, Z) if len(B) else (np.nan, 0)
            opener.append({"family": fam, "min_ev": t, "move_corr_oos": corr, "train_r2_mean": float(np.mean(r2s)),
                           **sm, "clv_toward": cl, "clv_moved": nmv})
        log("opener", fam, corr)
    # bias hypotheses (pre-registered; no fitting)
    for name, (fam, when, ch) in bias_rules().items():
        TRIED["bias_hypotheses"] += 1
        R = FR[(fam, when)]
        Z = R.loc[R.date.le(DEV_END) & R.season.ge(FIT_START)].reset_index(drop=True)
        B = bias_bets(Z, ch)
        rows.append({"hypothesis": name, "family": fam, "price": when, "period": "dev 2014-2022", **M.summarize(B)})
    pd.DataFrame(brier).to_csv(RES / "market_dev_scores.csv", index=False)
    pd.DataFrame(bet).to_csv(RES / "market_dev_rules.csv", index=False)
    pd.DataFrame(coefs).to_csv(RES / "market_dev_coefficients.csv", index=False)
    pd.DataFrame(opener).to_csv(RES / "market_dev_opener.csv", index=False)
    pd.DataFrame(rows).to_csv(RES / "market_dev_bias.csv", index=False)
    pd.to_pickle(oos, PRIV / "dev_oos.pkl")
    json.dump({**TRIED, **M.DRAWS}, open(RES / "market_dev_meta.json", "w"), indent=1)
    pd.set_option("display.width", 250)
    print(pd.DataFrame(brier).to_string())
    print(pd.DataFrame(bet)[["family", "price", "spec", "min_ev", "bets", "hit_rate", "breakeven_hit", "roi", "roi_lo",
                             "roi_hi", "clv_toward"]].to_string())
    print(pd.DataFrame(opener).to_string())
    print(pd.DataFrame(rows)[["hypothesis", "bets", "hit_rate", "roi", "roi_lo", "roi_hi"]].to_string())
    print(TRIED, M.DRAWS)


# ===================================================================================================== frozen choices
# Frozen 18 Dec 2026 ~04:20 UTC after reading results/market_dev_*.csv only (development years), before any test run.
# Pre-declared criterion for a frozen bet rule: development walk-forward return interval (1,000,000-resample game
# bootstrap) above 0 with at least 500 bets. Cells meeting it: TOTAL/open resid_x EV>=0.02 and >=0.06, blend_x
# EV>=0.06, opener_move TOTAL EV>=0.02. blend_x is dropped in favour of resid_x (same family, better dev log loss).
FROZEN_RULES = [
    {"id": "F1 totals at the OPENER: market-residual model (resid_x), EV >= 0.02", "family": "TOTAL", "when": "o",
     "spec": "resid_x", "min_ev": 0.02},
    {"id": "F2 totals at the OPENER: market-residual model (resid_x), EV >= 0.06", "family": "TOTAL", "when": "o",
     "spec": "resid_x", "min_ev": 0.06},
    {"id": "F3 totals at the OPENER: opening-line model (predicted close), EV >= 0.02", "family": "TOTAL", "when": "o",
     "spec": "opener_move", "min_ev": 0.02},
]
# Probability model per family and price time = best development walk-forward log loss (market if nothing beats it).
FROZEN_MODEL = {("WINNER", "o"): "blend", ("WINNER", "c"): "market", ("TOTAL", "o"): "resid_x",
                ("TOTAL", "c"): "blend", ("HANDICAP", "c"): "market"}


def _fit_predict(R, spec, fam, when, train_mask, test_mask):
    tr, te = R.loc[train_mask], R.loc[test_mask]
    if spec == "opener_move":
        p, b, r2 = M.opener_move_fit(tr, te, fam)
        return p, {"coef": b.tolist(), "r2": r2}
    return M.predict_spec(tr, te, spec, fam, when)


def test():
    FR = frames()
    rows, sc_rows, cells, bias, seas, enc = [], [], [], [], [], []
    for (fam, when), R in FR.items():
        trm = R.date.le(DEV_END).to_numpy()
        tem = R.date.between(TEST_START, TEST_END).to_numpy()
        Z = R.loc[tem].reset_index(drop=True)
        push = Z.push_m.to_numpy() if fam == "TOTAL" else None
        for spec in specs_for(fam):
            p, _ = (Z.p_mkt.to_numpy(), None) if spec == "market" else _fit_predict(R, spec, fam, when, trm, tem)
            s = M.scores(Z, p)
            lo, hi = M.boot(s.pop("_ll_diff"))
            sc_rows.append({"family": fam, "price": when, "spec": spec,
                            "frozen_model": FROZEN_MODEL.get((fam, when)) == spec, **s, "ll_diff_lo": lo,
                            "ll_diff_hi": hi})
            if spec == "market":
                continue
            for t in THRESH:  # every development cell re-scored on the test years: transparency, NOT a selection
                B = M.bet_rows(Z, p, t, push)
                cl, nmv = M.clv_share(B, Z) if when == "o" and len(B) else (np.nan, 0)
                cells.append({"family": fam, "price": when, "spec": spec, "min_ev": t, **M.summarize(B),
                              "clv_toward": cl, "clv_moved": nmv})
        # encompassing on the test years (description only): outcome ~ logit(market) + (logit(model) - logit(market))
        mdl = {"o": "v2open", "c": "v2:glm:pregame_all"}[when] if fam != "HANDICAP" else "v1"
        ok = Z.y_a.notna().to_numpy() & np.isfinite(Z[f"pm|{mdl}"].to_numpy())
        Xe = np.column_stack([np.ones(ok.sum()), M.logit(Z.p_mkt[ok]), M.logit(Z[f"pm|{mdl}"][ok]) - M.logit(Z.p_mkt[ok])])
        b, se = M.fit_logit(Xe, Z.y_a.to_numpy()[ok])
        enc.append({"family": fam, "price": when, "n": int(ok.sum()), "model": mdl, "a_market": b[1], "a_se": se[1],
                    "b_model_minus_market": b[2], "b_se": se[2], "b_z": b[2] / se[2]})
        log("test", fam, when)
    for r in FROZEN_RULES:
        fam, when = r["family"], r["when"]
        R = FR[(fam, when)]
        for period, trm, tem in (
                ("dev 2016-2022 (walk-forward)", None, R.season.isin(DEV_SCORE).to_numpy() & R.date.le(DEV_END).to_numpy()),
                ("test 2023-2026 (frozen fit 2014-2022)", R.date.le(DEV_END).to_numpy(),
                 R.date.between(TEST_START, TEST_END).to_numpy())):
            Z = R.loc[tem].reset_index(drop=True)
            if trm is None:  # development walk-forward predictions, as used to freeze the rule
                Rd = R.loc[R.date.le(DEV_END)].reset_index(drop=True)
                if r["spec"] == "opener_move":
                    p = np.full(len(Rd), np.nan)
                    for Y in DEV_SCORE:
                        te = np.flatnonzero(Rd.season.to_numpy() == Y)
                        p[te], _, _ = M.opener_move_fit(Rd.loc[Rd.season.between(FIT_START, Y - 1)], Rd.iloc[te], fam)
                else:
                    p = walk_forward(Rd, r["spec"], fam, when, DEV_SCORE)
                p = p[Rd.season.isin(DEV_SCORE).to_numpy()]
            else:
                p, _ = _fit_predict(R, r["spec"], fam, when, trm, tem)
            push = Z.push_m.to_numpy() if fam == "TOTAL" else None
            B = M.bet_rows(Z, p, r["min_ev"], push)
            cl, nmv = M.clv_share(B, Z)
            # the same bets at the CLOSING price (what the move was worth): close-line return of the same side
            Cz = FR[(fam, "c")].set_index("gid")
            ok = B.gid.isin(Cz.index).to_numpy()
            Bc = B.loc[ok].copy()
            Cc = Cz.loc[Bc.gid]
            sa = Bc.side_a.to_numpy()
            yc = Cc.y_a.to_numpy()
            decc = np.where(sa, Cc.dec_a, Cc.dec_b)
            winc = np.where(np.isnan(yc), np.nan, np.where(sa, yc, 1 - yc))
            retc = np.where(np.isnan(winc), 0.0, np.where(winc == 1, decc - 1, -1.0))
            lo_c, hi_c = M.boot(retc)
            rows.append({"period": period, **r, **M.summarize(B), "clv_toward": cl, "clv_moved": nmv,
                         "same_bets_at_close_n": int(ok.sum()), "same_bets_at_close_roi": float(retc.mean()),
                         "same_bets_at_close_lo": lo_c, "same_bets_at_close_hi": hi_c})
            if period.startswith("test"):
                for (src, y), h in B.groupby(["source", "season"]):
                    seas.append({"rule": r["id"], "source": src, "season": y, **M.summarize(h)})
        log("frozen", r["id"])
    for name, (fam, when, ch) in bias_rules().items():
        R = FR[(fam, when)]
        Z = R.loc[R.date.between(TEST_START, TEST_END)].reset_index(drop=True)
        bias.append({"hypothesis": name, "family": fam, "price": when, "period": "test 2023-2026",
                     **M.summarize(bias_bets(Z, ch))})
    pd.DataFrame(rows).to_csv(RES / "market_frozen_rules.csv", index=False)
    pd.DataFrame(seas).to_csv(RES / "market_test_by_season.csv", index=False)
    pd.DataFrame(sc_rows).to_csv(RES / "market_test_scores.csv", index=False)
    pd.DataFrame(cells).to_csv(RES / "market_test_all_cells.csv", index=False)
    pd.DataFrame(bias).to_csv(RES / "market_test_bias.csv", index=False)
    pd.DataFrame(enc).to_csv(RES / "market_test_encompassing.csv", index=False)
    dm = json.load(open(RES / "market_dev_meta.json"))
    json.dump({"draws": int(dm["bootstrap_game_draws"] + M.DRAWS["bootstrap_game_draws"]),
               "bootstrap_resamples": int(dm["bootstrap_resamples"] + M.DRAWS["bootstrap_resamples"]),
               "resamples_per_interval": M.N_BOOT,
               "what": "game-level Poisson-bootstrap draws (resamples x games) for every reported interval, dev + test",
               "tried": {k: dm[k] for k in ("model_specs", "bet_cells", "bias_hypotheses", "opener_cells")},
               "frozen_rules": len(FROZEN_RULES)}, open(RES / "simulation_market.json", "w"), indent=1)
    pd.set_option("display.width", 250)
    print(pd.DataFrame(rows)[["period", "id", "bets", "hit_rate", "wilson_lo", "wilson_hi", "breakeven_hit", "roi",
                              "roi_lo", "roi_hi", "clv_toward", "same_bets_at_close_roi"]].to_string())
    print(pd.DataFrame(seas)[["rule", "source", "season", "bets", "hit_rate", "roi", "roi_lo", "roi_hi"]].to_string())
    print(pd.DataFrame(sc_rows).to_string())
    print(pd.DataFrame(enc).to_string())
    print(pd.DataFrame(bias)[["hypothesis", "bets", "hit_rate", "roi", "roi_lo", "roi_hi"]].to_string())
    print(pd.DataFrame(cells)[["family", "price", "spec", "min_ev", "bets", "hit_rate", "roi", "roi_lo", "roi_hi"]].to_string())


def export():
    """Committed parameters for predict_market.py: the frozen specifications fitted on 2014-2022 (the fit the test
    used) and refitted with the same specification on 2014-2026-12-15 (deployment). Aggregates only, no prices."""
    FR = frames()
    out = {"created": "2026-12-18", "fit_start": FIT_START, "dev_end": DEV_END, "test_end": TEST_END,
           "frozen_model": {f"{k[0]}|{k[1]}": v for k, v in FROZEN_MODEL.items()},
           "frozen_rules": FROZEN_RULES, "fits": {}, "feature_means": {}}
    for (fam, when), spec in FROZEN_MODEL.items():
        R = FR[(fam, when)]
        for tag, mask in (("dev_2014_2022", R.date.le(DEV_END)), ("deploy_2014_2026", R.date.le(TEST_END))):
            key = f"{fam}|{when}|{tag}"
            if spec == "market":
                out["fits"][key] = {"spec": "market", "names": [], "coef": []}
                continue
            _, info = M.predict_spec(R.loc[mask], R.iloc[:3], spec, fam, when)
            out["fits"][key] = {"spec": spec, "names": info["names"], "coef": info["coef"], "se": info["se"],
                                "n": int(R.loc[mask].y_a.notna().sum())}
        if fam == "TOTAL":
            Rd = R.loc[R.date.le(TEST_END)]
            out["feature_means"][when] = {c: float(np.nanmean(Rd[c])) for c in
                                          ("temp", "dome", "night", "ump", "pen3", "wind_out", "wind_in", "lineup_sum")}
    R = FR[("TOTAL", "o")]
    for tag, mask in (("dev_2014_2022", R.date.le(DEV_END)), ("deploy_2014_2026", R.date.le(TEST_END))):
        _, b, r2 = M.opener_move_fit(R.loc[mask], R.iloc[:3], "TOTAL")
        out["fits"][f"TOTAL|o|opener_move|{tag}"] = {
            "spec": "opener_move", "names": ["const", "model_minus_open", "logit_open", "temp", "dome", "night",
                                             "umpire", "bullpen_fatigue", "line_minus_8.5", "april"],
            "coef": b.tolist(), "train_r2": r2}
    (M.HERE / "params_market.json").write_text(json.dumps(out, indent=1))
    log("export", len(out["fits"]))


def detail():
    """Description of the frozen rules on the test years (no new selection): Bonferroni-adjusted intervals for the
    three frozen rules (98.33%), split by side (over/under) and by source; per-bet rows stay private."""
    FR = frames()
    rows = []
    q = (100 * 0.025 / len(FROZEN_RULES), 100 - 100 * 0.025 / len(FROZEN_RULES))
    for r in FROZEN_RULES:
        R = FR[(r["family"], r["when"])]
        trm, tem = R.date.le(DEV_END).to_numpy(), R.date.between(TEST_START, TEST_END).to_numpy()
        Z = R.loc[tem].reset_index(drop=True)
        p, _ = _fit_predict(R, r["spec"], r["family"], r["when"], trm, tem)
        B = M.bet_rows(Z, p, r["min_ev"], Z.push_m.to_numpy())
        B.to_parquet(PRIV / f"test_bets_{r['id'][:2]}.parquet", index=False)
        lo, hi = M.boot(B.ret.to_numpy(), q=q)
        rows.append({"rule": r["id"], "split": "all, Bonferroni 98.33% (3 frozen rules)", "bets": len(B),
                     "roi": float(B.ret.mean()), "roi_lo": lo, "roi_hi": hi})
        for nm, h in (("over bets", B.loc[B.side_a]), ("under bets", B.loc[~B.side_a]),
                      ("mirror 2023-Aug 2025", B.loc[B.source.eq("mirror_sbr_scrape")]),
                      ("ESPN Aug 2025-2026", B.loc[B.source.eq("espn_core")])):
            rows.append({"rule": r["id"], "split": nm, **M.summarize(h)})
    D = pd.DataFrame(rows)
    D.to_csv(RES / "market_frozen_detail.csv", index=False)
    sim = json.load(open(RES / "simulation_market.json"))
    sim["draws"] += M.DRAWS["bootstrap_game_draws"]
    sim["bootstrap_resamples"] += M.DRAWS["bootstrap_resamples"]
    json.dump(sim, open(RES / "simulation_market.json", "w"), indent=1)
    pd.set_option("display.width", 250)
    print(D[["rule", "split", "bets", "hit_rate", "breakeven_hit", "roi", "roi_lo", "roi_hi"]].to_string())


if __name__ == "__main__":
    globals()[sys.argv[1] if len(sys.argv) > 1 else "dev"]()
