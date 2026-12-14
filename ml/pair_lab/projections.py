"""Rolling projection candidates. Private native model files and date-aligned scores."""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from threadpoolctl import threadpool_limits

from ml.sport_models import cricket, engine, forecast
from ml.sport_models.data import CUTOFF, PRIVATE, games, load

from .history import LANES, prior_and_test

FOLDER = PRIVATE / "models" / "projection-research-20261213"
METHODS = ("ridge", "additive", "catboost", "lightgbm")


def vector(x, reference):
    z = np.nan_to_num((x - reference["avg"]) / reference["scale"]).clip(-5, 5)
    return np.column_stack([z, *(np.maximum(z - k, 0) for k in (-1, 0, 1))])


def candidates(s, x, y, test, out=None):
    import catboost as cb
    import lightgbm as lgb
    from sklearn.linear_model import Ridge

    reference = engine.fit(s, x, y)
    baseline = engine.predict(reference, test)
    if s == "tennis":
        x = np.vstack([x, engine.reverse(x)])
        y = np.vstack([y, y * [-1, 1]])
    additive = Ridge(alpha=350).fit(vector(x, reference), y)
    a = additive.predict(vector(test, reference))
    cat = cb.CatBoostRegressor(
        iterations=85,
        depth=5,
        learning_rate=0.065,
        loss_function="MultiRMSE",
        allow_writing_files=False,
        verbose=False,
        thread_count=2,
        random_seed=771,
    )
    cat.fit(x, y)
    c = cat.predict(test, thread_count=2)
    trees = []
    for k in range(y.shape[1]):
        trees.append(
            lgb.train(
                {
                    "objective": "regression",
                    "learning_rate": 0.055,
                    "num_leaves": 12,
                    "min_data_in_leaf": 65,
                    "lambda_l2": 30,
                    "verbosity": -1,
                    "num_threads": 2,
                    "seed": 771,
                    "deterministic": True,
                    "force_col_wise": True,
                },
                lgb.Dataset(x, label=y[:, k]),
                num_boost_round=80,
            )
        )

    def tree(q):
        return np.column_stack([m.predict(q, num_threads=2) for m in trees])

    b = tree(test)
    if s == "tennis":
        rev = engine.reverse(test)
        a = (a + additive.predict(vector(rev, reference)) * [-1, 1]) / 2
        c = (c + cat.predict(rev, thread_count=2) * [-1, 1]) / 2
        b = (b + tree(rev) * [-1, 1]) / 2
    if out:
        cat.save_model(str(out / "cat.cbm"))
        for k, m in enumerate(trees):
            m.save_model(str(out / f"lgb{k}.txt"))
        (out / "linear.json").write_text(
            json.dumps(
                {
                    "reference": reference,
                    "coef": additive.coef_.tolist(),
                    "intercept": additive.intercept_.tolist(),
                },
                allow_nan=False,
            )
        )
    return np.stack([baseline, a, c, b], axis=2)


def optimize(pred, y, prior, penalty):
    # Common weights over standardised targets, with partial pooling for small leagues.
    scale = np.maximum(y.std(axis=0), 0.5)
    err = ((pred - y[:, :, None]) / scale[None, :, None]).reshape(-1, len(prior))
    gram = err.T @ err / y.shape[1] + penalty * np.eye(len(prior))
    answer = minimize(
        lambda w: (
            w @ gram @ w - 2 * penalty * w @ prior,
            2 * gram @ w - 2 * penalty * prior,
        ),
        prior,
        method="SLSQP",
        jac=True,
        bounds=[(0, 1)] * len(prior),
        constraints={"type": "eq", "fun": lambda w: w.sum() - 1},
    )
    if not answer.success:
        raise ValueError(answer.message)
    return answer.x / answer.x.sum()


def mix(s, groups, pred, y, valid):
    prior = np.array([1.0, 0, 0, 0])
    pooled = optimize(pred[valid], y[valid], prior, 8)
    weights = {"_pooled": pooled.tolist()}
    for group in np.unique(groups):
        ix = valid & (groups == group)
        if ix.sum() >= 80:
            weights[group] = optimize(pred[ix], y[ix], pooled, 120).tolist()
    return weights


def train_one(s, out):
    if out.exists():
        raise FileExistsError("Choose an unused fit destination")
    if s == "cricket":
        d, x, ok, _, y = cricket.observations(CUTOFF)
    else:
        d, fields = load(s)
        x, ok, _ = engine.design(s, d, fields)
        y = d[["u", "v"]].to_numpy(float)
    pred = np.full((*y.shape, len(METHODS)), np.nan)
    for year in range(2023, 2027):
        before, held = prior_and_test(d, year)
        train = ok & before
        ix = ok & held
        if train.sum() >= 100 and ix.any():
            pred[ix] = candidates(s, x[train], y[train], x[ix])
    known, test = prior_and_test(d, 2026)
    done = np.isfinite(pred).all(axis=(1, 2))
    valid = done & known & (d.date.to_numpy() >= "2024")
    weights = mix(s, d.group.to_numpy(), pred, y, valid)
    out.mkdir(exist_ok=False)
    fitted = candidates(s, x[ok], y[ok], x[ok][-8:], out)
    (out / "weights.json").write_text(json.dumps(weights, allow_nan=False))
    np.testing.assert_allclose(fitted, from_files(s, x[ok][-8:], out), atol=1e-6)
    np.savez_compressed(
        out / "folds.npz",
        pred=pred[done],
        y=y[done],
        valid=valid[done],
        test=test[done],
    )
    d.loc[
        done, ["competition", "group", "game_id", "day", "known", "a", "b", "date"]
    ].to_csv(out / "games.csv", index=False)
    (out / "hashes.json").write_text(
        json.dumps({p.name: games.digest(p) for p in out.iterdir()})
    )
    print(
        s,
        int(valid.sum()),
        int((test & done).sum()),
        np.round(weights["_pooled"], 3),
        flush=True,
    )


def from_files(s, x, out):
    import catboost as cb
    import lightgbm as lgb

    record = json.loads((out / "linear.json").read_text())
    cat = cb.CatBoostRegressor().load_model(str(out / "cat.cbm"))
    trees = [
        lgb.Booster(model_file=str(out / f"lgb{k}.txt"))
        for k in range(len(record["coef"]))
    ]

    def infer(q):
        baseline = engine.predict(record["reference"], q)
        a = (
            vector(q, record["reference"]) @ np.array(record["coef"]).T
            + record["intercept"]
        )
        c = cat.predict(q, thread_count=2)
        b = np.column_stack([m.predict(q, num_threads=2) for m in trees])
        return np.stack([baseline, a, c, b], axis=2)

    ans = infer(x)
    if s == "tennis":
        ans = (ans + infer(engine.reverse(x)) * np.array([-1, 1])[None, :, None]) / 2
    return ans


def checked(directory):
    hashes = json.loads((directory / "hashes.json").read_text())
    expected = {
        "games.csv",
        "weights.json",
        "folds.npz",
        "cat.cbm",
        "linear.json",
        "lgb0.txt",
        "lgb1.txt",
    }
    if directory.name == "cricket":
        expected.update(["lgb2.txt", "lgb3.txt"])
    if set(hashes) != expected:
        raise ValueError("Incomplete or unexpected fitted artifacts")
    for name, digest in hashes.items():
        if games.digest(directory / name) != digest:
            raise ValueError(f"Changed artifact {name}")
    for weights in json.loads((directory / "weights.json").read_text()).values():
        w = np.asarray(weights, float)
        if (
            w.shape != (len(METHODS),)
            or not np.isfinite(w).all()
            or w.min() < 0
            or abs(w.sum() - 1) > 1e-8
        ):
            raise ValueError("Invalid projection weights")


def train(folder, sports):
    if folder.resolve().is_relative_to(games.ROOT.resolve()):
        raise ValueError("Store private fits outside the repository")
    folder.mkdir(parents=True, exist_ok=True)
    forecast.verify(engine.DEFAULT)
    with threadpool_limits(1):
        for s in sports:
            train_one(s, folder / s)
    forecast.verify(engine.DEFAULT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=FOLDER)
    parser.add_argument("sports", nargs="*")
    args = parser.parse_args()
    if not set(args.sports) <= set(LANES):
        parser.error("Unknown sport")
    train(args.out, args.sports or LANES)
