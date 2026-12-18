"""Past-only score stacking. Run from the repository root as a Python module."""

import json
import zipfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from ml.sport_models import engine

from .. import diagnostics, refit
from ..refit import CUT, SPORTS, sport

ROOT = Path(__file__).resolve().parent
STORE = refit.PRIVATE / "training"
YEARS = (2, 0.5, 8, np.inf)
LABELS = ("two_year", "six_month", "eight_year", "uniform")


def experts(s, x, y, known, cut):
    # Use the original baseline's imputation, scales and clipping for all
    # experts. This makes coefficient pooling exact even for missing features.
    base = refit.fit(s, x, y, known, cut)
    if s == "tennis":
        x = np.vstack([x, engine.reverse(x)])
        y = np.vstack([y, y * [-1, 1]])
        known = np.tile(known, 2)
    z = np.nan_to_num((x - base["avg"]) / base["scale"]).clip(-5, 5)
    models = [base]
    for years in YEARS[1:]:
        w = np.exp2((known - cut) / (365.25 * years))
        reg = Ridge(alpha=120).fit(z, y, sample_weight=w / w.mean())
        models.append(
            dict(base, coef=reg.coef_.tolist(), offset=reg.intercept_.tolist())
        )
    return models


def simplex(errors):
    """Exact nonnegative least squares on the simplex, enumerating its 15 faces."""
    n, m = errors.shape
    best = np.eye(m)[0]
    if n < 200 or np.all(errors == errors[:, :1]):
        return best
    gram = errors.T @ errors
    # Penalize deviation from the original fit by one baseline mean
    # squared error per unit of squared distance. On the simplex
    # (I - e0 1^T)w = w - e0.
    delta = np.eye(m) - best[:, None]
    gram += gram[0, 0] / n * (delta.T @ delta)
    score = gram[0, 0]
    for size in range(1, m + 1):
        for face in combinations(range(m), size):
            idx = list(face)
            sub = gram[np.ix_(idx, idx)]
            v = np.linalg.lstsq(sub, np.ones(size), rcond=None)[0]
            if v.sum() <= 0 or v.min() < 0:
                continue
            w = np.zeros(m)
            w[idx] = v / v.sum()
            loss = w @ gram @ w
            if loss < score:
                best, score = w, loss
    return best


def combine(models, weights):
    coef = np.array([model["coef"] for model in models])
    offsets = np.array([model["offset"] for model in models])
    return dict(
        models[0],
        coef=np.einsum("tm,mtk->tk", weights, coef).tolist(),
        offset=(weights * offsets.T).sum(1).tolist(),
    )


def prior_errors(day, known, residuals, dt):
    mask = (
        (day < date(dt.year, 1, 1).toordinal())
        & (known <= dt.toordinal())
        & np.isfinite(residuals).all(axis=(1, 2))
    )
    weights = np.stack([simplex(residuals[mask, i]) for i in range(2)])
    return mask, weights


def train(lane, verified):
    with threadpool_limits(1):
        return build(lane, verified)


def build(lane, verified):
    d = verified
    original = d[["p", "q"]].to_numpy(float)
    d = d[refit.COLS].copy()
    x, ready, state = engine.design(sport(lane), d, [])
    day = d.day.to_numpy()
    known = d.known.to_numpy()
    if (
        not ((day < known) & (known <= CUT.toordinal())).all()
        or (np.diff(day) < 0).any()
    ):
        raise ValueError("Availability or ordering changed")
    y = d[["u", "v"]].to_numpy(float)
    residuals = np.full((*y.shape, len(YEARS)), np.nan)
    pred = np.full_like(y, np.nan)
    records = []
    for dt in [date(year, 1, 1) for year in range(2014, CUT.year + 1)] + [CUT]:
        cut = dt.toordinal()
        tr = ready & (known <= cut)
        test = ready & (day >= cut) & (day < date(dt.year + 1, 1, 1).toordinal())
        if tr.sum() < 80 or (dt != CUT and not test.any()):
            continue
        models = experts(sport(lane), x[tr], y[tr], known[tr], cut)
        past, w = prior_errors(day, known, residuals, dt)
        model = combine(models, w)
        if dt == CUT:
            payload = {"cut": str(dt), "lane": lane, "model": model, "fields": []}
            (ROOT / "coefficients" / f"{lane}.json").write_text(
                json.dumps(payload, allow_nan=False), encoding="utf8"
            )
            (STORE / f"{lane}_state.json").write_text(
                json.dumps(state, allow_nan=False, default=lambda v: v.item()),
                encoding="utf8",
            )
        else:
            forecasts = np.stack([engine.predict(m, x[test]) for m in models], axis=-1)
            np.testing.assert_allclose(
                forecasts[:, :, 0], original[test], atol=1e-8, rtol=1e-9
            )
            pred[test] = engine.predict(model, x[test])
            np.testing.assert_allclose(pred[test], (w * forecasts).sum(-1), atol=1e-9)
            residuals[test] = forecasts - y[test, :, None]
        for i, target in enumerate(("u", "v")):
            records.append(
                dict(
                    lane=lane,
                    cut=str(dt),
                    target=target,
                    train=int(tr.sum()),
                    tested=int(test.sum()),
                    prior_oof=int(past.sum()),
                    latest_prior_known=str(date.fromordinal(int(known[past].max())))
                    if past.any()
                    else "",
                    **dict(zip(LABELS, w[i], strict=True)),
                )
            )
    np.testing.assert_array_equal(np.isnan(pred), np.isnan(original))
    d[["p", "q"]] = pred
    d.to_parquet(STORE / f"{lane}.parquet", index=False)
    return records, list(diagnostics.compare(lane, d))


def gated_inputs():
    archive = Path.home() / "Downloads" / "gap-fill-private-data-2026-12-17.zip"
    if sha256(archive.read_bytes()).hexdigest() != refit.EXPORT:
        raise ValueError("Wrong export")
    with zipfile.ZipFile(archive) as z:
        if (
            sha256(z.read("gap_fill_data/combined.csv")).digest()
            != sha256(refit.SOURCE.read_bytes()).digest()
        ):
            raise ValueError("Changed export data")
    raw = refit.recovered(pd.read_csv(refit.SOURCE, dtype=str, keep_default_na=False))
    fits = pd.read_csv(refit.ROOT / "fits.csv")
    # The existing source loader writes admissions reports. Redirect them
    # only during this private rebuild and verify against the frozen reports.
    with TemporaryDirectory() as tmp:
        for lane in SPORTS:
            with patch.object(refit, "ROOT", Path(tmp)):
                d, added, digest = refit.source_data(lane, raw)
            pins = fits[fits.lane.eq(lane)]
            if (
                pins.empty
                or not (
                    pins.local_sha256.eq(digest) & pins.added_observations.eq(added)
                ).all()
            ):
                raise ValueError(f"Inputs changed for {lane}")
            report = f"admitted_{lane}.csv"
            if (refit.ROOT / report).exists() or (Path(tmp) / report).exists():
                pd.testing.assert_frame_equal(
                    pd.read_csv(refit.ROOT / report), pd.read_csv(Path(tmp) / report)
                )
            saved = pd.read_parquet(
                refit.STORE / f"{lane}.parquet", columns=[*refit.COLS, "p", "q"]
            )
            pd.testing.assert_frame_equal(saved[refit.COLS], d, check_exact=True)
            yield lane, saved


def main():
    STORE.mkdir(parents=True, exist_ok=True)
    (ROOT / "coefficients").mkdir(exist_ok=True)
    records, annual = [], []
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs = {lane: pool.submit(train, lane, saved) for lane, saved in gated_inputs()}
        for lane, job in jobs.items():
            rows, metrics = job.result()
            print(lane, rows[-1], flush=True)
            records.extend(rows)
            annual.extend(metrics)
    pd.DataFrame(records).to_csv(
        ROOT / "ensemble_weights.csv", index=False, lineterminator="\n"
    )
    old = pd.read_csv(refit.ROOT / "annual.csv").rename(
        columns={"model_sse": "original_sse"}
    )
    annual = pd.DataFrame(annual)
    keys = ["lane", "year", "target", "n"]
    pd.testing.assert_frame_equal(old[keys], annual[keys])
    np.testing.assert_allclose(old.baseline_sse, annual.baseline_sse)
    annual["original_sse"] = old.original_sse
    annual.to_csv(ROOT / "ensemble_annual.csv", index=False, lineterminator="\n")
    stats = annual.groupby(["lane", "target"])[
        ["n", "original_sse", "model_sse", "baseline_sse"]
    ].sum()
    for method in ("original", "model", "baseline"):
        stats[method + "_rmse"] = np.sqrt(stats.pop(method + "_sse") / stats.n)
    stats["delta"] = stats.model_rmse - stats.original_rmse
    stats.to_csv(ROOT / "ensemble_comparison.csv", lineterminator="\n")
    print(stats.to_string())


if __name__ == "__main__":
    main()
