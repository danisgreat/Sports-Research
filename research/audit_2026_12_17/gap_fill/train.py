"""Walk-forward score fits and a Monte Carlo joint test on the gap-fill rows only.

Run from the repository root after merge:  python -m research.audit_2026_12_17.gap_fill.train
Uses the repository's own design (ml.sport_models.engine.design, no box-score fields) and the
two-year half-life ridge (ml.sport_models.refresh.fit.fit).  Research diagnostic only: no production
model, release, routing or prior is changed, and nothing here uses a price.
"""

import json
import os
import re
import sys
import zlib
from datetime import date
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models import engine
from ml.sport_models.refresh.fit import fit

HERE = Path(__file__).parent
PRIVATE = Path.home() / "sports_private_data/audit_20261217/gap_fill"
OUT = PRIVATE / "models"
R = HERE / "results"
CUT = date(2026, 12, 16)
DRAWS_TARGET = int(os.environ.get("GAPFILL_DRAWS", 1_000_000_000))
LANES = {
    "Soccer": "soccer",
    "Basketball": "basketball",
    "Ice Hockey": "ice_hockey",
    "Baseball": "baseball",
    "American Football": "american_football",
    "Australian Football": "afl",
    "Rugby League": "rugby_league",
    "Rugby Union": "rugby_union",
    "Tennis": "tennis",
}
OK_ENDPOINT = {
    "soccer": ("FT_90",),
    "tennis": ("MATCH_DATE", "TOURNEY_DATE"),
}
SET = re.compile(r"(\d+)-(\d+)(?:\(\d+\))?")


def one_source_per_year(d):
    """Sources name clubs differently, so each competition-year uses a single source: the first, in
    order of original before secondary before workaround and then of rows held, that has the year."""
    kinds = {}
    for p in HERE.glob("*/sources.csv"):
        s = pd.read_csv(p, dtype=str, keep_default_na=False)
        if {"source_id", "source_type"} <= set(s.columns):
            kinds.update(dict(zip(s.source_id, s.source_type)))
    rank = {"original": 0, "secondary": 1}
    size = d.groupby(["scope", "source_id"]).size().rename("n").reset_index()
    size["kind"] = size.source_id.map(lambda v: rank.get(kinds.get(v, "workaround"), 2))
    size = size.sort_values(["scope", "kind", "n"], ascending=[True, True, False])
    size["order"] = size.groupby("scope").cumcount()
    d = d.merge(size[["scope", "source_id", "order"]], on=["scope", "source_id"])
    best = d.groupby(["scope", "year"]).order.transform("min")
    return d[d.order.eq(best)].drop(columns="order")


def games(text):
    sets = SET.findall(text.split(" | ")[-1])
    if len(sets) < 2 or re.search(r"RET|W/O|DEF|ABN|UNP", text.upper()):
        return None
    a, b = sum(int(x) for x, _ in sets), sum(int(y) for _, y in sets)
    return a, b


def frame(sport, d):
    s = LANES[sport]
    d = d[d.sport.eq(sport)].copy()
    if s in OK_ENDPOINT:
        d = d[d.endpoint.isin(OK_ENDPOINT[s])]
    d = one_source_per_year(d)
    d["pf"], d["pa"] = d.home_score.astype(float), d.away_score.astype(float)
    d["a"], d["b"] = d.home, d.away
    d["day"] = pd.to_datetime(d.date).map(date.toordinal)
    d["known"] = d.day + 1
    if s == "tennis":
        g = d.source_ref.map(games)
        d = d[g.notna()].copy()
        d["pf"], d["pa"] = [float(x[0]) for x in g.dropna()], [float(x[1]) for x in g.dropna()]
        d["known"] = d.day + np.where(d.endpoint.eq("TOURNEY_DATE"), 21, 1)
        # The source lists the winner first. Side order is fixed by a hash so it carries no result.
        flip = np.array([zlib.crc32(f"{a}|{b}|{t}".encode()) & 1 for a, b, t in zip(d.a, d.b, d.date)], bool)
        d.loc[flip, ["a", "b", "pf", "pa"]] = d.loc[flip, ["b", "a", "pa", "pf"]].to_numpy()
        d["pf"], d["pa"] = d.pf.astype(float), d.pa.astype(float)
        d["y"] = (~flip).astype(float)
        d["neutral"] = True
    else:
        if s in ("basketball", "ice_hockey", "baseball"):
            d = d[d.pf.ne(d.pa)].copy()
        d["y"] = 0.5 + np.sign(d.pf - d.pa) * 0.5
        d["neutral"] = d.neutral.astype(str).isin(["1", "1.0", "True", "true"])
    d["u"], d["v"] = d.pf - d.pa, d.pf + d.pa
    d["competition"] = d["group"] = d.scope
    if s != "baseball":
        d = d.drop_duplicates(["scope", "day", "a", "b"], keep=False)
    d = d.sort_values(["day", "scope", "a", "b"], kind="stable").reset_index(drop=True)
    d["year"] = d.date.str[:4].astype(int)
    return s, d


def simulate(pred, rng, draws):
    """Joint chance of both targets beating their thresholds, by Monte Carlo over the previous
    fold's out-of-sample residual pairs added to this forecast.  Thresholds: the group's mean over
    the previous calendar year's held games, rounded down plus 0.5.  Reference: that group's
    observed joint rate over the same previous year.  Both use only earlier games."""
    rows, used = [], 0
    for yr in sorted(pred.year.unique())[1:]:
        old, new = pred[pred.year.eq(yr - 1)], pred[pred.year.eq(yr)]
        for group, cur in new.groupby("competition"):
            prev = old[old.competition.eq(group)]
            if len(prev) < 50:
                continue
            t = np.floor(prev[["u", "v"]].mean().to_numpy()) + 0.5
            res = (prev[["u", "v"]].to_numpy() - prev[["p", "q"]].to_numpy()).astype(np.float32)
            base = float(((prev.u > t[0]) & (prev.v > t[1])).mean())
            f = cur[["p", "q"]].to_numpy(np.float32)
            hit = np.zeros(len(cur))
            left = draws
            while left:
                k = min(left, max(1, 4_000_000 // len(cur)))
                pick = res[rng.integers(0, len(res), (len(cur), k))]
                hit += ((f[:, None, 0] + pick[..., 0] > t[0]) & (f[:, None, 1] + pick[..., 1] > t[1])).sum(1)
                left -= k
            p = hit / draws
            exact = ((f[:, None, 0] + res[None, :, 0] > t[0]) & (f[:, None, 1] + res[None, :, 1] > t[1])).mean(1)
            actual = ((cur.u > t[0]) & (cur.v > t[1])).to_numpy(float)
            used += draws * len(cur)
            rows.append({"competition": group, "year": yr, "games": len(cur), "previous_games": len(prev),
                         "threshold_1": t[0], "threshold_2": t[1], "draws_per_game": draws,
                         "brier": ((p - actual) ** 2).mean(), "exact_brier": ((exact - actual) ** 2).mean(),
                         "reference_brier": ((base - actual) ** 2).mean(), "actual_rate": actual.mean(),
                         "mean_forecast": p.mean(), "max_mc_error": np.abs(p - exact).max()})
    return rows, used


def train(sport, d, draws):
    s, d = frame(sport, d)
    if len(d) < 200:
        return None, [], [], 0
    x, ok, state = engine.design(s, d, [])
    y = d[["u", "v"]].to_numpy(float)
    known = d.known.to_numpy()
    d["ready"] = ok
    folds = []
    for yr in range(2014, 2027):
        cut = date(yr, 1, 1).toordinal()
        tr = ok & (known <= cut)
        test = ok & d.year.eq(yr).to_numpy()
        if tr.sum() < 80 or not test.any():
            continue
        assert known[tr].max() <= d.day[test].min() and not (tr & test).any()
        model = fit(s, x[tr], y[tr], known[tr], cut)
        z = d.loc[test, ["competition", "date", "a", "b", "year", "u", "v"]].copy()
        z[["p", "q"]] = engine.predict(model, x[test])
        base = d.loc[tr].groupby("group")[["u", "v"]].mean()
        if s == "tennis":
            base["u"] = 0.0
        z[["b0", "c0"]] = base.reindex(z.competition).to_numpy()
        z["train_n"] = int(tr.sum())
        folds.append(z)
    if not folds:
        return None, [], [], 0
    pred = pd.concat(folds, ignore_index=True)
    assert np.isfinite(pred[["p", "q"]]).all().all()
    metrics = []
    for yr, fold in pred.groupby("year"):
        for group, part in [("ALL", fold), *fold.groupby("competition")]:
            c = part.dropna(subset=["b0", "c0"])
            if not len(c):
                continue
            for label, t, p, b in zip(("margin", "total"), "uv", "pq", ("b0", "c0")):
                e, n0 = c[t] - c[p], c[t] - c[b]
                metrics.append({"sport": s, "year": yr, "competition": group, "target": label, "held": len(part),
                                "compared": len(c), "train": int(part.train_n.iloc[0]), "mae": e.abs().mean(),
                                "baseline_mae": n0.abs().mean(), "rmse": np.sqrt((e**2).mean()),
                                "baseline_rmse": np.sqrt((n0**2).mean())})
    rng = np.random.default_rng(zlib.crc32(s.encode()))
    joint, used = simulate(pred, rng, draws)
    for r in joint:
        r["sport"] = s
    last = ok & (known <= CUT.toordinal())
    final = fit(s, x[last], y[last], known[last], CUT.toordinal())
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / (s + "_model.json")
    path.write_text(json.dumps({"sport": s, "through": CUT.isoformat(), "endpoint": ["margin", "total"], "fields": [],
                                "model": final, "state": state}, allow_nan=False, default=lambda v: v.item()), encoding="utf8")
    pred.to_parquet(OUT / (s + "_replay.parquet"), index=False)
    summary = {"sport": s, "rows": len(d), "ready": int(ok.sum()), "competitions": d.scope.nunique(), "held": len(pred),
               "first": d.date.min(), "last": d.date.max(), "model_sha256": sha256(path.read_bytes()).hexdigest()}
    (R / "coefficients").mkdir(parents=True, exist_ok=True)
    (R / "coefficients" / (s + ".json")).write_text(json.dumps({"sport": s, "through": CUT.isoformat(), "fields": [], "model": final}, allow_nan=False))
    return summary, metrics, joint, used


def main():
    d = pd.read_csv(PRIVATE / "combined.csv", dtype=str, keep_default_na=False)
    d = d[d.fit_allowed.eq("1")].copy()
    sports = sys.argv[1:] or list(LANES)
    # First pass counts held games so the draws per game can be set to reach the target in total.
    dry = {sp: train(sp, d, 1) for sp in sports}
    eligible = sum(sum(r["games"] for r in v[2]) for v in dry.values())
    draws = max(1000, -(-DRAWS_TARGET // max(1, eligible)))
    summaries, metrics, joint, total = [], [], [], 0
    for sp in sports:
        if dry[sp][0] is None:
            continue
        s, m, j, used = train(sp, d, draws)
        summaries.append(s), metrics.extend(m), joint.extend(j)
        total += used
        print(s, used, flush=True)
    R.mkdir(exist_ok=True)
    pd.DataFrame(summaries).to_csv(R / "fits.csv", index=False)
    pd.DataFrame(metrics).to_csv(R / "metrics.csv", index=False)
    pd.DataFrame(joint).to_csv(R / "joint_simulation.csv", index=False)
    (R / "simulation.json").write_text(json.dumps({"monte_carlo_draws": total, "draws_per_game": draws, "games_simulated": eligible}))
    print("draws", total)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
