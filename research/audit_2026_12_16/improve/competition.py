"""Calibrate score means by competition using strictly earlier observations."""

import json
from datetime import date

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models import engine
from ml.sport_models.refresh.fit import fit

from .train import CUT, DATES, GROUPS, HERE, OUT, SPORTS, STORE, sport

RELEASE = HERE / "competition_fit"
METHODS = ("pooled", "offset", "affine", "recent")
DEVELOPMENT = (2023, 2024, 2025)


def weights(known, cutoff, half_life):
    return np.exp2((known - cutoff) / half_life)


def adjustments(groups, pred, y, known, cutoff, tennis):
    """Shrink group bias to zero and the forecast slope to one."""
    result = {}
    for group, indices in groups.groupby(groups, sort=False).indices.items():
        p, target = pred[indices], y[indices]
        variants = {}
        for name, days in [("offset", 730), ("affine", 730), ("recent", 365)]:
            w = weights(known[indices], cutoff, days)
            n = w.sum()
            center = np.average(p, axis=0, weights=w)
            bias = (w @ (target - p)) / (n + 75)
            slope = np.ones(2)
            if name != "offset":
                x = p - center
                variance = w @ x**2
                # Express the prior in weighted games at the local predictor variance.
                cov = w @ (x * (target - p))
                slope += np.divide(
                    cov * n / (n + 150),
                    variance,
                    out=np.zeros(2),
                    where=variance > 1e-5,
                ).clip(-0.65, 0.65)
            intercept = bias + center * (1 - slope)
            if tennis:
                intercept[0] = 0
            variants[name] = {"offset": intercept.tolist(), "slope": slope.tolist()}
        result[group] = variants
    return result


def corrected(pred, group, model):
    if group not in model:
        return np.asarray(pred)
    row = model[group]
    return np.asarray(pred) * row["slope"] + row["offset"]


def select(adjustment, choice):
    result = {}
    for g, variants in adjustment.items():
        result[g] = {
            k: [
                variants[m][k][i] if m != "pooled" else null
                for i, m in enumerate(choice)
            ]
            for k, null in [("offset", 0.0), ("slope", 1.0)]
        }
    return result


def apply(prediction, groups, adjustment):
    result = prediction.copy()
    for group, positions in groups.groupby(groups, sort=False).indices.items():
        result[positions] = corrected(result[positions], group, adjustment)
    return result


def model_at(lane, x, y, known, cut, mask):
    path = HERE / "coefficients" / f"{lane}_{cut}.json"
    if path.is_file():
        return json.loads(path.read_bytes())
    return fit(sport(lane), x[mask], y[mask], known[mask], cut.toordinal())


def data(lane):
    frame = pd.read_parquet(OUT / f"{lane}_observations.parquet")
    with np.load(OUT / f"{lane}_design.npz") as arrays:
        x = arrays["x"]
    if lane in GROUPS:
        x = np.column_stack((x, np.load(STORE / f"{lane}.npy")))
    assert len(frame) == len(x) and (frame.day < frame.known).all()
    assert frame.known.max() <= CUT.toordinal()
    return frame, x


def run_lane(lane):
    d, x = data(lane)
    y, known = d[["u", "v"]].to_numpy(float), d.known.to_numpy()
    ready = d.ready.to_numpy()
    years = [date(year, 1, 1) for year in DEVELOPMENT]
    loss = np.zeros((len(METHODS), 2))
    dev_count = 0
    rows = []
    fit_rows = {}
    choice = ["pooled", "pooled"]
    for dt, nxt in zip(years + DATES, (years + DATES)[1:] + [CUT], strict=True):
        cut = dt.toordinal()
        train = ready & (known <= cut)
        if train.sum() < 80:
            continue
        test = ready & d.day.ge(cut).to_numpy() & d.day.lt(nxt.toordinal()).to_numpy()
        base = model_at(lane, x, y, known, dt, train)
        adj = adjustments(
            d.group[train].reset_index(drop=True),
            engine.predict(base, x[train]),
            y[train],
            known[train],
            cut,
            lane == "tennis",
        )
        if dt.year == 2026:
            # Require a material reduction on earlier out-of-sample scores.
            if dev_count >= 80:
                indices = loss.argmin(axis=0)
                choice = [
                    METHODS[j] if loss[j, i] < 0.998 * loss[0, i] else "pooled"
                    for i, j in enumerate(indices)
                ]
            fit_rows[str(dt)] = select(adj, choice)
        if not test.any():
            continue
        assert not (train & test).any()
        pred = engine.predict(base, x[test])
        group = d.group[test].reset_index(drop=True)
        if dt.year < 2026:
            # Normalise within each competition using only its earlier scores.
            scales = d.loc[train].groupby("group")[["u", "v"]].std()
            scale = scales.reindex(group).fillna(d.loc[train, ["u", "v"]].std())
            for i, method in enumerate(METHODS):
                mu = apply(pred, group, select(adj, [method, method]))
                loss[i] += (((mu - y[test]) / scale.to_numpy().clip(1)) ** 2).sum(
                    axis=0
                )
            dev_count += int(test.sum())
        else:
            mu = apply(pred, group, fit_rows[str(dt)])
            for i, metric in enumerate(("u", "v")):
                rows.append(
                    {
                        "lane": lane,
                        "period": str(dt),
                        "target": metric,
                        "count": int(test.sum()),
                        "method": choice[i],
                        "sse_base": float(np.square(pred[:, i] - y[test, i]).sum()),
                        "sse_new": float(np.square(mu[:, i] - y[test, i]).sum()),
                    }
                )
    spec = {
        "development_n": dev_count,
        "choice": choice,
        "cutoff": str(CUT),
        "fits": fit_rows,
    }
    (RELEASE / f"{lane}.json").write_text(
        json.dumps(spec, sort_keys=True, allow_nan=False)
    )
    print(lane, dev_count, choice, sum(r["count"] for r in rows) // 2, flush=True)
    return rows


def main():
    RELEASE.mkdir(exist_ok=True)
    rows = []
    with threadpool_limits(1):
        for lane in SPORTS:
            rows.extend(run_lane(lane))
    pd.DataFrame(rows).to_csv(RELEASE / "score_validation.csv", index=False)


if __name__ == "__main__":
    main()
