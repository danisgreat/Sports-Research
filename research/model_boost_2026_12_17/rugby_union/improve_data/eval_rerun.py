"""Re-run the score model's own walk-forward (model.predict_points, params/config.json, unchanged) with the new data
in place, and compare on the same held-out games (test 2023-01-01..2026-12-15, 15s, no extra time):
  base     : games.csv as used by the best model (must reproduce fold_predictions.npz)
  neutral  : neutral := features.neutral_fix (World Rugby venue countries)
  extra    : + Pro D2 2020-21..2026-27 and League One 2021-22 rows (Kaggle v4)
  both     : extra + neutral
Writes results/improve_rerun.csv (aggregates) and private tables/rerun_preds.parquet.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
UP = HERE.parent
for p in (HERE, UP):
    sys.path.insert(0, str(p))
import model as M  # noqa: E402
import features as F  # noqa: E402

ROOT = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union"
PRIV = ROOT / "improve_data"
SEED = 20261219
B = 2000


def boot(diff, rng):
    diff = np.asarray(diff, float)
    if len(diff) == 0:
        return np.nan, np.nan, np.nan
    idx = rng.integers(0, len(diff), size=(B, len(diff)))
    m = diff[idx].mean(axis=1)
    return float(diff.mean()), float(np.quantile(m, 0.025)), float(np.quantile(m, 0.975))


def run(path, neutral_fix=False):
    P = json.loads((UP / "params/config.json").read_text())
    d = M.load_games(path)
    if neutral_fix:
        G = F.load_game_features()
        nf = d.source_ref.map(G.set_index("source_ref").neutral_fix)
        d["neutral"] = np.where(nf.notna(), nf, d.neutral).astype(float)
    pm, pt, _ = M.predict_points(d, P)
    return pd.DataFrame(dict(source_ref=d.source_ref, date=d.date, competition=d.competition, lane=d.lane,
                             margin=d.margin, total=d.total, extra_time=d.extra_time.fillna(0), pm=pm, pt=pt))


def main():
    rng = np.random.default_rng(SEED)
    g = pd.read_csv(ROOT / "games.csv", low_memory=False)
    E = F.load_extra_games()
    comb = PRIV / "tables/games_plus_extra.csv"
    pd.concat([g, E[[c for c in g.columns if c in E.columns]]], ignore_index=True).to_csv(comb, index=False)
    V = {"base": run(ROOT / "games.csv"), "neutral": run(ROOT / "games.csv", True), "extra": run(comb),
         "both": run(comb, True)}
    fp = np.load(ROOT / "fold_predictions.npz")
    b = V["base"]
    repro = float(np.nanmax(np.abs(b.pm.to_numpy() - fp["pm"])))
    allp = None
    for k, v in V.items():
        v = v[["source_ref", "pm", "pt"]].rename(columns={"pm": f"pm_{k}", "pt": f"pt_{k}"})
        allp = v if allp is None else allp.merge(v, on="source_ref", how="outer")
    meta = pd.concat([V["extra"][["source_ref", "date", "competition", "lane", "margin", "total", "extra_time"]]]).drop_duplicates("source_ref")
    A = meta.merge(allp, on="source_ref")
    A.to_parquet(PRIV / "tables/rerun_preds.parquet", index=False)
    test = A.date.between("2023-01-01", "2026-12-15") & A.lane.eq("15s") & A.extra_time.eq(0)
    rows = []
    common = test & A.pm_base.notna() & np.isfinite(A.pm_base)
    for k in ("neutral", "extra", "both"):
        for tgt, c in (("margin", "pm"), ("total", "pt")):
            s = A[common & np.isfinite(A[f"{c}_{k}"])]
            e0 = np.abs(s[tgt] - s[f"{c}_base"]).to_numpy()
            e1 = np.abs(s[tgt] - s[f"{c}_{k}"]).to_numpy()
            m, lo, hi = boot(e1 - e0, rng)
            rows.append(dict(variant=k, target=f"{tgt} MAE", games="common test games (in games.csv)", n=len(s),
                             base=e0.mean(), new=e1.mean(), diff=m, lo=lo, hi=hi))
            for sub, mask in (("Tests+RWC+6N+TRC", s.competition.isin(["Tests", "Rugby World Cup", "Six Nations", "The Rugby Championship"])),
                              ("Top 14", s.competition.eq("Top 14")), ("Pro D2 (games.csv rows)", s.competition.eq("Pro D2"))):
                mk = mask.to_numpy()
                if mk.sum():
                    m, lo, hi = boot((e1 - e0)[mk], rng)
                    rows.append(dict(variant=k, target=f"{tgt} MAE", games=sub, n=int(mk.sum()), base=e0[mk].mean(),
                                     new=e1[mk].mean(), diff=m, lo=lo, hi=hi))
    new = A[test & A.source_ref.str.startswith("kaggle:") & np.isfinite(A.pm_extra)]
    for tgt, c in (("margin", "pm"), ("total", "pt")):
        rows.append(dict(variant="extra", target=f"{tgt} MAE", games="new Pro D2 / League One test games (not predictable before)",
                         n=len(new), base=np.nan, new=float(np.abs(new[tgt] - new[f"{c}_extra"]).mean()), diff=np.nan,
                         lo=np.nan, hi=np.nan))
    # the same new games against the closing consensus line (market round's table; Kaggle orientation = extra rows')
    g = pd.read_pickle(ROOT / "market/games_market.pkl")[["game_id", "sp_line", "to_line"]]
    x = new.assign(game_id=new.source_ref.str[7:].astype(int)).merge(g, on="game_id")
    s_ = x[x.sp_line.notna()]
    rows.append(dict(variant="extra", target="margin MAE: model vs closing handicap line as the forecast",
                     games="new Pro D2 test games with a closing handicap", n=len(s_),
                     base=float(np.abs(s_.margin + s_.sp_line).mean()), new=float(np.abs(s_.margin - s_.pm_extra).mean()),
                     diff=np.nan, lo=np.nan, hi=np.nan))
    t_ = x[x.to_line.notna()]
    rows.append(dict(variant="extra", target="total MAE: model vs closing total line as the forecast",
                     games="new Pro D2 test games with a closing total", n=len(t_),
                     base=float(np.abs(t_.total - t_.to_line).mean()), new=float(np.abs(t_.total - t_.pt_extra).mean()),
                     diff=np.nan, lo=np.nan, hi=np.nan))
    R = pd.DataFrame(rows)
    R["base_reproduces_fold_predictions_max_abs"] = repro
    R.to_csv(HERE / "results/improve_rerun.csv", index=False)
    pd.set_option("display.width", 250)
    print(R.to_string())


if __name__ == "__main__":
    main()
