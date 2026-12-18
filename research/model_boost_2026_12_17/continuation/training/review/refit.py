"""Nested annual score refit using prior out-of-year errors at both blending levels."""

import json
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models import engine

from .. import ensemble as old
from ..ensemble import CUT, sport

ROOT = Path(__file__).resolve().parent
SPORTS = old.SPORTS
STORE = old.STORE.parent / "review"
HORIZONS = (4, 1, np.inf)
FAMILIES = ("published", "ridge12", "ridge_1pct", "ridge_10pct", "ridge_100pct")
HORIZON_NAMES = ("four_year", "one_year", "uniform")


def regularized(s, x, y, known, cut, base):
    """Reuse each weighted, centred cross-product for four ridge penalties."""
    if (known > cut).any() or not np.isfinite(y).all():
        raise ValueError("Unavailable or invalid outcome")
    if s == "tennis":
        x = np.vstack([x, engine.reverse(x)])
        y = np.vstack([y, y * [-1, 1]])
        known = np.tile(known, 2)
    z = np.nan_to_num((x - base["avg"]) / base["scale"]).clip(-5, 5)
    n, dim = z.shape
    penalties = (12, 0.01 * n, 0.1 * n, n)
    families = [[] for _ in penalties]
    for years in HORIZONS:
        w = np.exp2((known - cut) / (365.25 * years))
        w /= w.mean()
        mx, my = w @ z / n, w @ y / n
        centered = z - mx
        left = (w[:, None] * centered).T
        gram, cross = left @ centered, left @ (y - my)
        for family, alpha in zip(families, penalties, strict=True):
            beta = np.linalg.solve(gram + alpha * np.eye(dim), cross)
            family.append(
                dict(base, coef=beta.T.tolist(), offset=(my - mx @ beta).tolist())
            )
    return families


def stack(day, known, residuals, dt):
    # The inputs are historical predictions of whole families, made with
    # whatever information each family actually had at that earlier cutoff.
    mask, w = old.prior_errors(day, known, residuals, dt)
    w *= 0.5
    w[:, 0] += 0.5
    return mask, w


def build(lane, saved):
    history = pd.read_parquet(old.STORE / f"{lane}.parquet")
    d = saved[old.refit.COLS].copy()
    pd.testing.assert_frame_equal(d, history[old.refit.COLS], check_exact=True)
    reference = history[["p", "q"]].to_numpy(float)
    s = sport(lane)
    x, ready, state = engine.design(s, d, [])
    day, known = d.day.to_numpy(), d.known.to_numpy()
    if (
        not ((day < known) & (known <= CUT.toordinal())).all()
        or (np.diff(day) < 0).any()
    ):
        raise ValueError("Invalid availability")
    y = d[["u", "v"]].to_numpy(float)
    pred = np.full_like(y, np.nan)
    errors = [
        np.full((*y.shape, k), np.nan)
        for k in [len(old.YEARS)] + [len(HORIZONS)] * (len(FAMILIES) - 1)
    ]
    nested = np.full((*y.shape, len(FAMILIES)), np.nan)
    rows = []
    for dt in [date(yr, 1, 1) for yr in range(2014, CUT.year + 1)] + [CUT]:
        cut = dt.toordinal()
        tr = ready & (known <= cut)
        test = ready & (day >= cut) & (day < date(dt.year + 1, 1, 1).toordinal())
        if tr.sum() < 80 or (dt != CUT and not test.any()):
            continue
        args = (s, x[tr], y[tr], known[tr], cut)
        original = old.experts(*args)
        families = [original, *regularized(*args, original[0])]
        past, outer = stack(day, known, nested, dt)
        aggregate, inner = [], []
        for family, residuals in zip(families, errors, strict=True):
            prior, w = old.prior_errors(day, known, residuals, dt)
            np.testing.assert_array_equal(past, prior)
            aggregate.append(old.combine(family, w))
            inner.append(w)
            if dt != CUT:
                forecast = np.stack(
                    [engine.predict(m, x[test]) for m in family], axis=-1
                )
                residuals[test] = forecast - y[test, :, None]
        model = old.combine(aggregate, outer)
        if dt == CUT:
            previous = json.loads(
                (old.ROOT / "coefficients" / f"{lane}.json").read_bytes()
            )
            for k, v in aggregate[0].items():
                np.testing.assert_allclose(
                    v, previous["model"][k], atol=1e-9, rtol=1e-9
                )
            payload = {"cut": str(dt), "lane": lane, "model": model, "fields": []}
            (ROOT / "coefficients" / f"{lane}.json").write_text(
                json.dumps(payload, allow_nan=False), encoding="utf8"
            )
            (STORE / f"{lane}_state.json").write_text(
                json.dumps(state, allow_nan=False, default=lambda v: v.item()),
                encoding="utf8",
            )
        else:
            points = np.stack([engine.predict(m, x[test]) for m in aggregate], axis=-1)
            np.testing.assert_allclose(
                points[:, :, 0], reference[test], atol=1e-8, rtol=1e-9
            )
            pred[test] = engine.predict(model, x[test])
            np.testing.assert_allclose(pred[test], (outer * points).sum(-1), atol=1e-9)
            nested[test] = points - y[test, :, None]
        for i, target in enumerate(("u", "v")):
            record = {
                "lane": lane,
                "cut": str(dt),
                "target": target,
                "train": int(tr.sum()),
                "tested": int(test.sum()),
                "prior_oof": int(past.sum()),
                "latest_prior_known": str(date.fromordinal(int(known[past].max())))
                if past.any()
                else "",
            }
            for j, name in enumerate(FAMILIES):
                record[name] = outer[i, j]
                labels = old.LABELS if j == 0 else HORIZON_NAMES
                for label, w in zip(labels, inner[j][i], strict=True):
                    record[f"{name}_{label}"] = w
            rows.append(record)
    np.testing.assert_array_equal(np.isnan(pred), np.isnan(reference))
    d[["p", "q"]] = pred
    d.to_parquet(STORE / f"{lane}.parquet", index=False)
    return rows, list(old.diagnostics.compare(lane, d))


def train(lane, saved):
    with threadpool_limits(1):
        return build(lane, saved)


def main():
    STORE.mkdir(parents=True, exist_ok=True)
    (ROOT / "coefficients").mkdir(exist_ok=True)
    weights, annual = [], []
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs = {
            lane: pool.submit(train, lane, saved) for lane, saved in old.gated_inputs()
        }
        for lane, job in jobs.items():
            rows, metrics = job.result()
            print(lane, rows[-1]["train"], flush=True)
            weights.extend(rows)
            annual.extend(metrics)
    pd.DataFrame(weights).to_csv(
        ROOT / "refit_weights.csv", index=False, lineterminator="\n"
    )
    published = pd.read_csv(old.ROOT / "ensemble_annual.csv")
    frame = pd.DataFrame(annual)
    keys = ["lane", "year", "target", "n"]
    pd.testing.assert_frame_equal(published[keys], frame[keys])
    np.testing.assert_allclose(published.baseline_sse, frame.baseline_sse)
    frame["published_sse"] = published.model_sse
    frame.to_csv(ROOT / "refit_annual.csv", index=False, lineterminator="\n")
    stats = frame.groupby(["lane", "target"])[
        ["n", "published_sse", "model_sse", "baseline_sse"]
    ].sum()
    for key in ("published", "model", "baseline"):
        stats[key + "_rmse"] = np.sqrt(stats.pop(key + "_sse") / stats.n)
    stats["delta"] = stats.model_rmse - stats.published_rmse
    stats["relative_delta"] = stats.delta / stats.published_rmse
    stats.to_csv(ROOT / "refit_comparison.csv", lineterminator="\n")
    print(stats.to_string())
    print(
        "Improved",
        (stats.delta < -1e-10).sum(),
        "worse",
        (stats.delta > 1e-10).sum(),
        "mean",
        stats.relative_delta.mean(),
    )


if __name__ == "__main__":
    main()
