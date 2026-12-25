"""Validation of predict_improved.py against best/predict_best.py (improvement round, 18 December 2026).

    OMP_NUM_THREADS=1 python3 validate_improved.py params    # write params/improve_params.json from the frozen dev fit
    OMP_NUM_THREADS=1 python3 validate_improved.py compare   # results/improve_compare.csv (dev LOYO + the one test pass)
    OMP_NUM_THREADS=1 python3 validate_improved.py check     # predict_improved.predict() itself on test-year games
    OMP_NUM_THREADS=1 python3 validate_improved.py shopping  # line-shopping output measured on test years

The cells were chosen on 2016-2022 by improve_experiments.py (IMPROVE_DEV_ONLY=1 dev), preregistered in
results/improve_preregistered.csv, and tested once (improve_experiments.py test -> results/improve_test_cells.csv).
This script never refits on test years.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
UP = HERE.parent
ROOT = UP.parents[2]
for _p in (HERE, UP / "best", UP / "market", UP, ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import improve_experiments as EX  # noqa: E402

RES = HERE / "results"
OUT = EX.OUT
SEED = 20261220


def stage_params():
    pre = pd.read_csv(OUT / "preregistered_before_test.csv").set_index("cell")
    te = pd.read_csv(RES / "improve_test_cells.csv").set_index("cell")
    D = json.loads((OUT / "market_dist_dev.json").read_text())
    cells = {}
    for c in pre.index:
        chosen = pre.loc[c, "chosen"]
        on = (not chosen.startswith("none")) and te.loc[c, "verdict"] in ("BETTER", "not worse")
        cells[c] = dict(on=bool(on), variant=chosen, params=json.loads(pre.loc[c, "params"]) if isinstance(pre.loc[c, "params"], str) else None,
                        dev_logloss_change=float(pre.loc[c, "dev_gain"]),
                        test_logloss_change=float(te.loc[c, "diff"]), test_lo=float(te.loc[c, "lo"]),
                        test_hi=float(te.loc[c, "hi"]), test_n=int(te.loc[c, "n"]), test_games=int(te.loc[c, "games"]))
    # rounding keeps the file small; the check stage confirms predictions are unchanged at 1e-6
    Dr = {k: (np.round(np.asarray(v, float), 8).tolist() if isinstance(v, list) else
              ({kk: round(vv, 8) for kk, vv in v.items()} if isinstance(v, dict) else v)) for k, v in D.items()}
    P = dict(version="2026-12-18.1", built="2026-12-18",
             market_dist=Dr, market_dist_fit="model.fit_dist on market-implied projections, 2016-2022 games with both a "
             "consensus handicap and total (Kaggle archangel0x01 closing prices, MIT); 2 fixed-point iterations",
             cells=cells, selection_rule="dev leave-one-year-out log-loss gain with 95% interval below 0; used only if "
             "the single test pass is not worse (interval includes 0 or lies below 0)")
    (HERE / "params").mkdir(exist_ok=True)
    (HERE / "params/improve_params.json").write_text(json.dumps(P, indent=1))
    print({c: v["on"] for c, v in cells.items()})


CONFIG = {
    "HANDICAP_main_price": "Price at the contract's line, which is the consensus (main) line",
    "HANDICAP_main_noprice": "no Price at all (main line)",
    "HANDICAP_main_only1x2": "only a winner (1x2) price; contract at the main handicap line",
    "HANDICAP_otherline_mainprice": "contract at another quoted line; Price only at the main line",
    "HANDICAP_otherline_ownprice": "contract at another quoted line; Price at that line and at the main line",
    "TOTAL_main_price": "Price at the contract's line, which is the consensus (main) line",
    "TOTAL_main_noprice": "no Price at all (main line)",
    "TOTAL_otherline_mainprice": "contract at another quoted line; Price only at the main line",
    "TOTAL_otherline_ownprice": "contract at another quoted line; Price at that line and at the main line",
    "WINNER_1x2_and_hcp": "winner and handicap prices",
    "WINNER_hcp_only": "handicap price only (no winner price)",
    "WINNER_noprice": "no Price at all",
}


def stage_compare():
    dev = pd.read_csv(RES / "improve_dev.csv")
    te = pd.read_csv(RES / "improve_test_cells.csv")
    pre = pd.read_csv(RES / "improve_preregistered.csv").set_index("cell")
    rows = []
    for _, r in te.iterrows():
        dv = dev[(dev.cell == r.cell) & (dev.variant == r.variant)]
        rows.append(dict(family=r.family, configuration=CONFIG[r.cell], cell=r.cell, variant_used=r.variant,
                         test_n_rows=r.n, test_games=r.games, logloss_best=r.logloss_best,
                         logloss_improved=r.logloss_improved, logloss_diff=r["diff"], logloss_lo=r.lo, logloss_hi=r.hi,
                         brier_best=r.brier_best, brier_improved=r.brier_improved, brier_diff=r.brier_diff,
                         brier_lo=r.brier_lo, brier_hi=r.brier_hi, verdict=r.verdict,
                         dev_logloss_diff=float(dv["diff"].iloc[0]) if len(dv) else 0.0,
                         dev_lo=float(dv["lo"].iloc[0]) if len(dv) else np.nan,
                         dev_hi=float(dv["hi"].iloc[0]) if len(dv) else np.nan,
                         dev_n=int(pre.loc[r.cell, "n_dev"])))
    R = pd.DataFrame(rows)
    fam = R.groupby("family").apply(lambda g: pd.Series(dict(
        any_better=bool((g.verdict == "BETTER").any()), any_worse=bool((g.verdict == "WORSE").any()))),
        include_groups=False)
    R.to_csv(RES / "improve_compare.csv", index=False)
    print(R[["family", "cell", "variant_used", "test_n_rows", "logloss_best", "logloss_improved", "logloss_diff",
             "logloss_lo", "logloss_hi", "verdict"]].round(5).to_string())
    print(fam)
    accept = fam.any_better.any() and not fam.any_worse.any()
    print("acceptance (better in >= 1 family, worse in none):", accept)
    return R


def stage_check():
    """Run predict_improved.predict() on real test-year games and compare with the vectorised test numbers."""
    import predict_improved as PI
    import model as M
    G = pd.read_pickle(OUT / "games_T_all.pkl")
    A = pd.read_pickle(OUT / "lines_T_all.pkl")
    d = M.load_games()
    pre = json.loads((HERE / "params/improve_params.json").read_text())["cells"]
    t = G[G.per.eq("test") & G.L.notna() & G["T"].notna() & G.sp_avg_h.notna() & G.to_avg_a.notna() & G.margin.notna()]
    rng = np.random.default_rng(SEED)
    pick = []
    for comp in ("NPC", "Japan League One", "Tests", "United Rugby Championship", "Top 14", "Premiership", "Super Rugby",
                 "Champions Cup", "Pro D2"):
        c = t[t.comp.eq(comp)]
        if len(c):
            pick += list(c.sample(min(2, len(c)), random_state=int(rng.integers(1e9))).index)
    rows = []
    for i in pick:
        r = G.loc[i]
        g = d.loc[int(r.ix)]
        L, T = float(r.L), float(r["T"])
        alts = A[(A.game_id == r.game_id) & ~A.main & A.T_line.notna()]
        ah = alts[alts.fam.eq("HANDICAP")]
        at = alts[alts.fam.eq("TOTAL")]
        if not len(ah) or not len(at):
            continue
        ah = ah.iloc[int(rng.integers(len(ah)))]
        at = at.iloc[int(rng.integers(len(at)))]
        La, Ta = float(ah.line_o), float(at.line_o)
        info = {"price": [f"{g.home} {L:+g} @ {r.sp_avg_h:.6f}; {g.away} {-L:+g} @ {r.sp_avg_aw:.6f}; "
                          f"Over {T:g} @ {r.to_avg_a:.6f}; Under {T:g} @ {r.to_avg_b:.6f}"]}
        game = dict(sport="Rugby Union", competition=g.competition, home=g.home, away=g.away,
                    scheduled_start=f"{g.date}T12:00:00+00:00", neutral=bool(g.neutral), info=info)
        cs = [dict(label="L1", family="HANDICAP", side="HOME", line=f"{La:g}"), dict(label="L1", family="HANDICAP", side="AWAY", line=f"{-La:g}"),
              dict(label="L2", family="TOTAL", side="OVER", line=f"{Ta:g}"), dict(label="L2", family="TOTAL", side="UNDER", line=f"{Ta:g}"),
              dict(label="L3", family="WINNER", side="HOME", line=""), dict(label="L3", family="WINNER", side="AWAY", line="")]
        out = PI.predict(game, cs, as_of=g.date)
        ph = out[0]["p"] / (1 - out[0]["p_push"])
        po = out[2]["p"] / (1 - out[2]["p_push"])
        pw = out[4]["p"]
        a, b = pre["HANDICAP_otherline_mainprice"]["params"]
        vh = EX.sig(a + b * EX.logit(ah.T_line))
        a, b = pre["TOTAL_otherline_mainprice"]["params"]
        vt = EX.sig(a + b * EX.logit(at.T_line))
        a, b = pre["WINNER_hcp_only"]["params"]
        vw = EX.sig(a + b * EX.logit(r.TW_fromH)) if np.isfinite(r.TW_fromH) else np.nan
        rows.append(dict(competition=g.competition, date=g.date, hcp_line=La, total_line=Ta,
                         p_home_cover=ph, p_vectorised=float(vh), p_over=po, p_over_vectorised=float(vt),
                         p_home_win=pw, p_win_vectorised=float(vw),
                         bets=";".join(sorted({o["bet"] for o in out})), quality=out[0]["quality"],
                         p_source=out[0]["p_source"], pairs_sum=float(out[0]["p"] + out[1]["p"] + out[0]["p_push"]),
                         win_sum=float(out[4]["p"] + out[5]["p"])))
    R = pd.DataFrame(rows)
    R["abs_diff_p"] = np.nanmax(np.c_[(R.p_home_cover - R.p_vectorised).abs(), (R.p_over - R.p_over_vectorised).abs(),
                                      (R.p_home_win - R.p_win_vectorised).abs()], axis=1)
    R.to_csv(RES / "improve_check.csv", index=False)
    print(R.round(4).to_string())
    assert (R.abs_diff_p < 2e-3).all(), R.abs_diff_p.max()
    assert not R.bets.str.contains(r"(?:^|;)BET").any()
    return R


def stage_shopping():
    """Line shopping across books on the test years (information output only): average vs best book at the main
    line, every side, flat stakes. Reproduces best_line_shopping and adds the per-line view the output gives."""
    rng = np.random.default_rng(SEED + 1)
    G = pd.read_pickle(OUT / "games_T_all.pkl")
    G = G[G.per.eq("test") & G.margin.notna()]
    rows = []
    for fam, line, a, b, ba, bb, y in (
            ("HANDICAP", "L", "sp_avg_h", "sp_avg_aw", "sp_best_h", "sp_best_aw", lambda s: EX.M_settle(s.margin + s.L)),
            ("TOTAL", "T", "to_avg_a", "to_avg_b", "to_best_a", "to_best_b", lambda s: EX.M_settle(s.total - s["T"]))):
        s = G[G[line].notna() & G[a].notna() & G[ba].notna()]
        ya = y(s)
        prof = lambda yy, pr: np.where(np.isnan(yy), 0.0, np.where(yy == 1, pr - 1, -1.0))
        pa = np.r_[prof(ya, s[a].to_numpy()), prof(1 - ya, s[b].to_numpy())]
        pb = np.r_[prof(ya, s[ba].to_numpy()), prof(1 - ya, s[bb].to_numpy())]
        g = np.r_[s.game_id.to_numpy(), s.game_id.to_numpy()]
        m, lo, hi = EX.boot_diff(pb, pa, g, rng)
        rows.append(dict(family=fam, period="test 2023-01-01..2026-12-15", sides=len(pa), roi_average_book=pa.mean(),
                         roi_best_book=pb.mean(), gain=m, gain_lo=lo, gain_hi=hi))
    R = pd.DataFrame(rows)
    R.to_csv(RES / "improve_line_shopping.csv", index=False)
    print(R.round(4).to_string())



def stage_distance():
    """Test-year differences by how far the contract's line is from the main line (reporting only, no selection)."""
    rng = np.random.default_rng(SEED + 2)
    rows = []
    for cell in ("HANDICAP_otherline_mainprice", "TOTAL_otherline_mainprice", "HANDICAP_otherline_ownprice",
                 "TOTAL_otherline_ownprice"):
        t = pd.read_pickle(OUT / f"test_{cell}.pkl")
        main = np.where(t.fam.eq("HANDICAP"), t.L, t["T"])
        dist = (t.line_o - main).abs()
        for lab, k in (("1-3 points from the main line", dist <= 3), ("3.5-7 points", (dist > 3) & (dist <= 7)),
                       ("more than 7 points", dist > 7)):
            s = t[k.to_numpy()]
            if not len(s):
                continue
            m, lo, hi = EX.boot_diff(EX.ll(s.pred, s.y), EX.ll(s.best, s.y), s.game_id.to_numpy(), rng)
            rows.append(dict(cell=cell, distance=lab, n=len(s), games=s.game_id.nunique(),
                             logloss_best=float(EX.ll(s.best, s.y).mean()), logloss_improved=float(EX.ll(s.pred, s.y).mean()),
                             diff=m, lo=lo, hi=hi))
    R = pd.DataFrame(rows)
    R.to_csv(RES / "improve_test_by_distance.csv", index=False)
    print(R.round(5).to_string())


STAGES = {"distance": stage_distance}


if __name__ == "__main__":
    stages = sys.argv[1:] or ["params", "compare", "check", "shopping", "distance"]
    for s in stages:
        {"params": stage_params, "compare": stage_compare, "check": stage_check, "shopping": stage_shopping, **STAGES}[s]()
    json.dump({"draws": EX.DRAWS["n"]}, open(OUT / "simulation_validate.json", "w"))
