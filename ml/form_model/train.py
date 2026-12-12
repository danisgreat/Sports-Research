"""Validation-selected winner models for historical research. JSON inference uses no pickle."""

import json
import math
from datetime import date

import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import t
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

from .games import FEATURES, NEUTRAL, ROOT, SCALES, digest, load, replay, sources


def scores(y, p):
    p = np.clip(p, 1e-10, 1 - 1e-10)
    return {
        "n": len(y),
        "brier": np.mean((p - y) ** 2),
        "log_loss": -np.mean(y * np.log(p) + (1 - y) * np.log1p(-p)),
        "accuracy": np.mean(np.where(p == 0.5, 0.5, (p > 0.5) == y)),
    }


def interval(delta, days):
    # Cluster paired contributions by calendar week, retaining game weights.
    means = np.mean(delta)
    weeks = (np.asarray(days) - 1) // 7
    totals = pd.Series(delta - means).groupby(weeks).sum()
    n = len(totals)
    if n < 2:
        return {"delta": means, "weeks": n, "low": None, "high": None}
    se = math.sqrt(n / (n - 1) * (totals**2).sum()) / len(delta)
    radius = t.ppf(0.975, n - 1) * se
    return {"delta": means, "weeks": n, "low": means - radius, "high": means + radius}


def dump_trees(clf):
    trees = []
    for (tree,) in clf._predictors:
        trees.append(
            [
                [
                    int(r["feature_idx"]),
                    float(r["num_threshold"]),
                    int(r["left"]),
                    int(r["right"]),
                    float(r["value"]),
                ]
                for r in tree.nodes
            ]
        )
    return {"offset": float(clf._baseline_prediction[0, 0]), "trees": trees}


def predict(model, x):
    """Predict P(first wins | decisive) from one row. Average both orders on neutral ground."""

    def one(row):
        name = model["name"]
        if name == "elo":
            return float(expit(row[1] + 0.25 * row[0]))
        if name in ("linear", "blend", "fitted_elo"):
            linear = expit(np.dot(row, model["coef"]))
            if name != "blend":
                return float(linear)
        total = model["offset"]
        for tree in model["trees"]:
            i = 0
            while True:
                j, cut, left, right, val = tree[i]
                if left == 0:
                    total += val
                    break
                i = left if row[j] <= cut else right
        tree_p = expit(total)
        return float(tree_p if name == "trees" else 0.65 * linear + 0.35 * tree_p)

    return one(x) if x[0] else 0.5 * (one(x) + 1 - one(-np.asarray(x)))


def fit(x, y, test, only=None):
    # Mirror neutral games with half weight to avoid a spurious first-listed advantage.
    neutral = x[:, 0] == 0
    weights = np.r_[np.where(neutral, 0.5, 1.0), np.full(neutral.sum(), 0.5)]
    x, y = np.vstack((x, -x[neutral])), np.r_[y, 1 - y[neutral]]
    p = {"elo": expit(test[:, 1] + 0.25 * test[:, 0])}
    exports = {"elo": {"name": "elo"}}
    for name, width in [("fitted_elo", 2), ("linear", len(FEATURES))]:
        if only and only != name and not (only == "blend" and name == "linear"):
            continue
        reg = LogisticRegression(C=0.05, fit_intercept=False, max_iter=500, tol=1e-8)
        reg.fit(x[:, :width], y, sample_weight=weights)
        coef = np.zeros(x.shape[1])
        coef[:width] = reg.coef_[0]
        p[name] = expit(test @ coef)
        exports[name] = {"name": name, "coef": coef.tolist()}
    if only in (None, "trees", "blend"):
        clf = HistGradientBoostingClassifier(
            max_iter=85,
            max_leaf_nodes=9,
            learning_rate=0.055,
            min_samples_leaf=85,
            l2_regularization=7,
            early_stopping=False,
            random_state=17,
        )
        clf.fit(x, y, sample_weight=weights)
        raw = clf.predict_proba(test)[:, 1]
        mask = test[:, 0] == 0
        if mask.any():
            raw[mask] = 0.5 * (raw[mask] + 1 - clf.predict_proba(-test[mask])[:, 1])
        p["trees"] = raw
        exports["trees"] = dict(name="trees", **dump_trees(clf))
        if "linear" in p:
            p["blend"] = 0.65 * p["linear"] + 0.35 * raw
            exports["blend"] = dict(exports["trees"], name="blend", coef=exports["linear"]["coef"])
    for name, model in exports.items():
        replayed = [predict(model, row) for row in test[:100]]
        np.testing.assert_allclose(replayed, p[name][:100], atol=1e-10, rtol=0)
    return p, exports


def split(d, year):
    start, stop = date(year, 1, 1).toordinal(), date(year + 1, 1, 1).toordinal()
    decisive = d.y.ne(0.5)
    return (decisive & (d.known <= start)).to_numpy(), (decisive & d.day.ge(start) & d.day.lt(stop)).to_numpy()


def run_games(out, through):
    reports, predictions, competitions, validation, inputs = [], [], [], [], {}
    for sport in SCALES:
        for path in sources(sport):
            inputs[path.relative_to(ROOT).as_posix()] = digest(path)
        d, raw = load(sport, through)
        x, elo, state = replay(d, sport)
        y = d.y.to_numpy()
        wins = d.y.ne(0.5).to_numpy()
        losses = {}
        for year in (2024, 2025):
            train, test = split(d, year)
            test = test & (d.known.to_numpy() <= date(2026, 1, 1).toordinal())
            p, _ = fit(x[train], y[train], x[test])
            for name, values in p.items():
                losses.setdefault(name, []).extend((values - y[test]) ** 2)
                validation.append(
                    dict(sport=sport, year=year, model=name, train=int(train.sum()), **scores(y[test], values))
                )
        chosen = min(losses, key=lambda k: np.mean(losses[k]))
        train, test = split(d, 2026)
        p, _ = fit(x[train], y[train], x[test], chosen)
        pred = p[chosen]
        ref = elo[test]
        base = np.full(len(pred), 0.5 if sport in NEUTRAL else y[train].mean())
        delta = (pred - y[test]) ** 2 - (ref - y[test]) ** 2
        report = dict(
            sport=sport,
            source_games=raw,
            history=len(d),
            final_fit=int(wins.sum()),
            model=chosen,
            test_train=int(train.sum()),
            **scores(y[test], pred),
            base_brier=scores(y[test], base)["brier"],
            elo_brier=scores(y[test], ref)["brier"],
            **interval(delta, d.day.to_numpy()[test]),
        )
        reports.append(report)
        print(sport, chosen, report["n"], round(report["brier"], 5), flush=True)
        detail = d.loc[test, ["competition", "date", "game_id", "y"]].copy()
        detail["p"], detail["elo"], detail["base"] = pred, ref, base
        predictions.append(detail)
        for comp, part in detail.groupby("competition"):
            competitions.append(
                dict(competition=comp, **scores(part.y, part.p), elo_brier=scores(part.y, part.elo)["brier"])
            )
        # Deployment copy is fit after the test predictions have been computed.
        sample = x[wins][-50:]
        check, models = fit(x[wins], y[wins], sample, chosen)
        path = out / (sport + ".json")
        blob = {
            "through": str(through),
            "features": FEATURES,
            "sport": sport,
            "model": models[chosen],
            "state": state,
            "competitions": d.groupby("competition").date.max().to_dict(),
            "surfaces": sorted(set(d.surface) - {""}),
        }
        path.write_text(
            json.dumps(blob, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8"
        )
        read = json.loads(path.read_text(encoding="utf-8"))
        np.testing.assert_allclose([predict(read["model"], row) for row in sample], check[chosen], atol=1e-10)
    for filename, rows in [("scores", reports), ("competitions", competitions), ("validation", validation)]:
        pd.DataFrame(rows).to_csv(out / f"{filename}.csv", index=False, float_format="%.9g")
    pd.concat(predictions).to_csv(
        out / "games_2026.csv.gz", index=False, float_format="%.12g", compression={"method": "gzip", "mtime": 0}
    )
    return inputs
