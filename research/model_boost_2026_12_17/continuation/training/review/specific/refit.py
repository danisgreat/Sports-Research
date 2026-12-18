"""Annual reliability shrinkage of sport-specific score forecasts."""

import json
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models import engine

from .. import refit as review
from ..refit import CUT, old, sport

ROOT = Path(__file__).resolve().parent
STORE = old.STORE.parent / "specific"
SPORTS = review.SPORTS


def group_anchor(model):
    """The engine's first two lagged group score features on the common scale."""
    coef = np.zeros_like(model["coef"])
    coef[0, 1], coef[1, 2] = model["scale"][1:3]
    return dict(model, coef=coef.tolist(), offset=model["avg"][1:3])


def reliability(year, known, dt, y, forecast, alternative):
    """Lower the estimated blend share by one year-cluster standard error."""
    mask = (year < dt.year) & (known <= dt.toordinal())
    mask &= np.isfinite(forecast).all(1) & np.isfinite(alternative).all(1)
    yrs, index = np.unique(year[mask], return_inverse=True)
    weight = np.zeros(2)
    if len(yrs) < 3 or mask.sum() < 200:
        return weight, mask
    change = alternative[mask] - forecast[mask]
    residual = y[mask] - forecast[mask]
    for k in range(2):
        den = np.bincount(index, weights=change[:, k] ** 2)
        num = np.bincount(index, weights=change[:, k] * residual[:, k])
        if den.sum() < 1e-10:
            continue
        slope = num.sum() / den.sum()
        se = (
            np.linalg.norm(num - slope * den)
            * np.sqrt(len(yrs) / (len(yrs) - 1))
            / den.sum()
        )
        weight[k] = np.clip(slope - se, 0, 1)
    return weight, mask


def train(lane, saved):
    with threadpool_limits(1):
        return build(lane, saved)


def build(lane, saved):
    d = saved[old.refit.COLS].copy()
    previous = []
    for store in (old.STORE, review.STORE):
        hist = pd.read_parquet(store / f"{lane}.parquet")
        pd.testing.assert_frame_equal(d, hist[old.refit.COLS], check_exact=True)
        previous.append(hist[["p", "q"]].to_numpy(float))
    s = sport(lane)
    x, ready, state = engine.design(s, d, [])
    day, known = d.day.to_numpy(), d.known.to_numpy()
    year = d.date.str[:4].astype(int).to_numpy()
    if (
        not ((day < known) & (known <= CUT.toordinal())).all()
        or (np.diff(day) < 0).any()
    ):
        raise ValueError("Invalid availability")
    y = d[["u", "v"]].to_numpy(float)
    errors = [
        np.full((*y.shape, k), np.nan)
        for k in [len(old.YEARS)] + [len(review.HORIZONS)] * (len(review.FAMILIES) - 1)
    ]
    nested = np.full((*y.shape, len(review.FAMILIES)), np.nan)
    published, reviewed, mixed, anchor, pred = [
        np.full_like(y, np.nan) for _ in range(5)
    ]
    rows = []
    for dt in [date(yr, 1, 1) for yr in range(2014, CUT.year + 1)] + [CUT]:
        cut = dt.toordinal()
        tr = ready & (known <= cut)
        test = ready & (day >= cut) & (day < date(dt.year + 1, 1, 1).toordinal())
        if tr.sum() < 80 or (dt != CUT and not test.any()):
            continue
        args = (s, x[tr], y[tr], known[tr], cut)
        original = old.experts(*args)
        families = [original, *review.regularized(*args, original[0])]
        past, outer = review.stack(day, known, nested, dt)
        aggregate = []
        for family, residuals in zip(families, errors, strict=True):
            prior, w = old.prior_errors(day, known, residuals, dt)
            np.testing.assert_array_equal(past, prior)
            aggregate.append(old.combine(family, w))
            if dt != CUT:
                forecasts = np.stack(
                    [engine.predict(m, x[test]) for m in family], axis=-1
                )
                residuals[test] = forecasts - y[test, :, None]
        base = aggregate[0]
        revised = old.combine(aggregate, outer)
        group = group_anchor(base)
        r, mask = reliability(year, known, dt, y, published, reviewed)
        g, eligible = reliability(year, known, dt, y, mixed, anchor)
        np.testing.assert_array_equal(mask, past)
        np.testing.assert_array_equal(eligible, past)
        weights = np.column_stack(((1 - g) * (1 - r), (1 - g) * r, g))
        model = old.combine([base, revised, group], weights)
        if dt == CUT:
            for root, m in ((old.ROOT, base), (review.ROOT, revised)):
                control = json.loads(
                    (root / "coefficients" / f"{lane}.json").read_bytes()
                )
                for k, v in m.items():
                    np.testing.assert_allclose(
                        v, control["model"][k], atol=1e-9, rtol=1e-9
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
            nested[test] = points - y[test, :, None]
            published[test] = points[:, :, 0]
            reviewed[test] = engine.predict(revised, x[test])
            mixed[test] = (1 - r) * published[test] + r * reviewed[test]
            anchor[test] = engine.predict(group, x[test])
            pred[test] = engine.predict(model, x[test])
            np.testing.assert_allclose(
                pred[test], (1 - g) * mixed[test] + g * anchor[test], atol=1e-9
            )
        for i, target in enumerate(("u", "v")):
            rows.append(
                {
                    "lane": lane,
                    "cut": str(dt),
                    "target": target,
                    "train": int(tr.sum()),
                    "tested": int(test.sum()),
                    "prior_oof": int(past.sum()),
                    "prior_years": len(np.unique(year[past])),
                    "latest_prior_known": str(date.fromordinal(int(known[past].max())))
                    if past.any()
                    else "",
                    "published": weights[i, 0],
                    "review": weights[i, 1],
                    "group": weights[i, 2],
                }
            )
    for control, rebuilt in zip(previous, (published, reviewed), strict=True):
        np.testing.assert_allclose(control, rebuilt, atol=1e-8, rtol=1e-9)
        np.testing.assert_array_equal(np.isnan(pred), np.isnan(control))
    d[["p", "q"]] = pred
    d.to_parquet(STORE / f"{lane}.parquet", index=False)
    return rows, list(old.diagnostics.compare(lane, d))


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
    frame = pd.DataFrame(annual)
    keys = ["lane", "year", "target", "n"]
    for name, path in (
        ("published", old.ROOT / "ensemble_annual.csv"),
        ("review", review.ROOT / "refit_annual.csv"),
    ):
        previous = pd.read_csv(path)
        pd.testing.assert_frame_equal(frame[keys], previous[keys])
        np.testing.assert_allclose(frame.baseline_sse, previous.baseline_sse)
        frame[name + "_sse"] = previous.model_sse
    frame.to_csv(ROOT / "refit_annual.csv", index=False, lineterminator="\n")
    stats = frame.groupby(["lane", "target"])[
        ["n", "published_sse", "review_sse", "model_sse", "baseline_sse"]
    ].sum()
    for key in ("published", "review", "model", "baseline"):
        stats[key + "_rmse"] = np.sqrt(stats.pop(key + "_sse") / stats.n)
    for name in ("published", "review"):
        delta = stats.model_rmse - stats[name + "_rmse"]
        stats[name + "_delta"] = delta
        stats[name + "_relative_delta"] = delta / stats[name + "_rmse"]
        print(
            name,
            "improved",
            (delta < -1e-10).sum(),
            "worse",
            (delta > 1e-10).sum(),
            "mean",
            stats[name + "_relative_delta"].mean(),
        )
    stats.to_csv(ROOT / "refit_comparison.csv", lineterminator="\n")
    print(stats.to_string())


if __name__ == "__main__":
    main()
