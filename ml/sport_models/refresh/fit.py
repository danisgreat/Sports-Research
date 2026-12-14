"""Annual cross-fitting and paired probability stacking. No live selection writes."""

import hashlib
import json
import sys
from datetime import date

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from ml.pair_lab.conditional import COMPONENTS, ConditionalPool
from ml.pair_lab.history import CACHE, LANES, history
from ml.pair_lab.mixture import Pool, learn
from ml.pair_lab.train import grade, grid, interval

from .. import cricket, engine
from . import REPORT, STORE
from .intake import INPUTS, expand, normalize

NAMES = (*COMPONENTS, "recent_residual")


def digest(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


class Paths(ConditionalPool):
    def __init__(self, s, values, known, cutoff):
        super().__init__(s, values)
        age = cutoff - np.asarray(known)
        if age.shape != (len(values),) or not np.isfinite(age).all() or (age < 0).any():
            raise ValueError("Invalid outcome availability")
        recency = np.exp2(-age / 365.25)
        self.recency = np.tile(recency, 2 if s == "tennis" else 1)

    def components(self, queries):
        parts = super().components(queries)
        recent = parts[-2] * self.recency
        return (*parts, recent / recent.sum(axis=1, keepdims=True))

    def weights(self, query, alpha):
        a = np.asarray(alpha)
        if (
            a.shape != (len(NAMES),)
            or not np.isfinite(a).all()
            or min(a) < 0
            or abs(a.sum() - 1) > 1e-9
        ):
            raise ValueError("Invalid fitted mixture")
        parts = self.components(query)
        w = sum(p[0] * f for p, f in zip(parts, a, strict=True))
        if not np.isfinite(w).all() or (w < 0).any():
            raise ValueError("Invalid probabilities")
        return w / w.sum(), np.array([p[0] for p in parts])


def fit(s, x, y, known, cut):
    if (known > cut).any() or not np.isfinite(y).all():
        raise ValueError("Invalid training slice")
    w = np.exp2((known - cut) / (2 * 365.25))
    w /= w.mean()
    if s == "tennis":
        x = np.vstack([x, engine.reverse(x)])
        y = np.vstack([y, y * [-1, 1]])
        w = np.tile(w, 2)
    mask = np.isfinite(x)
    count = np.maximum(1e-9, w @ mask)
    mean = w @ np.where(mask, x, 0) / count
    scale = np.sqrt(w @ np.where(mask, (x - mean) ** 2, 0) / count)
    scale[scale < 1e-6] = 1
    z = np.nan_to_num((x - mean) / scale).clip(-5, 5)
    reg = Ridge(alpha=120).fit(z, y, sample_weight=w)
    return {
        "avg": mean.tolist(),
        "scale": scale.tolist(),
        "coef": reg.coef_.tolist(),
        "offset": reg.intercept_.tolist(),
    }


def observations(s):
    if s == "cricket":
        d, x, ok, state, y = cricket.observations(engine.CUTOFF)
        return d, x, ok, state, y, 0
    d, fields = engine.load(s)
    n = len(d)
    d = expand(s, d)
    # Canonical names update team states. Retain source names for matching the previous forecasts.
    x, ok, state = engine.design(s, normalize(d), fields)
    return d, x, ok, state, d[["u", "v"]].to_numpy(float), len(d) - n


def forecast_rows(s, d, x, ok, y):
    day = d.day.to_numpy()
    known = d.known.to_numpy()
    if (day >= known).any() or known.max() > engine.CUTOFF.toordinal():
        raise ValueError("Check result dates")
    pred = np.full_like(y, np.nan)
    for year in range(2023, 2027):
        start = date(year, 1, 1).toordinal()
        train = ok & (known <= start)
        held = ok & (day >= start) & (day < date(year + 1, 1, 1).toordinal())
        if train.sum() >= 100 and held.any():
            model = fit(s, x[train], y[train], known[train], start)
            pred[held] = engine.predict(model, x[held])
    raw = np.column_stack([pred, y] if s == "cricket" else [pred, y, d.y])
    # Keep the exact comparison population. Historical predictions stay separate.
    base = history(s)
    keys = ["group", "game_id", "day", "a", "b", "known"]
    join = base[keys].merge(
        d[keys].assign(index=np.arange(len(d))),
        how="left",
        on=keys,
        validate="1:1",
        sort=False,
    )
    if join["index"].isna().any():
        raise ValueError("Unmatched prior projections")
    values = raw[join["index"].to_numpy()]
    old = base.filter(regex=r"^v\d+$").to_numpy(float)
    if not np.isfinite(values).all() or not np.array_equal(
        values[:, y.shape[1] :], old[:, y.shape[1] :]
    ):
        raise ValueError("Changed labels")
    return base, values, old


def yearly(s, base, values, old, year):
    start = date(year, 1, 1).toordinal()
    day = base.day.to_numpy()
    known = base.known.to_numpy()
    eligible = (
        (day >= start)
        & (day < date(year + 1, 1, 1).toordinal())
        & (known <= date(year + 1, 1, 1).toordinal())
    )
    for group, ix in base.groupby("group").indices.items():
        a = ix[known[ix] <= start]
        b = ix[eligible[ix]]
        if len(a) < 80 or not len(b):
            continue
        pool = Paths(s, values[a], known[a], start)
        p, t = grid(pool, values[b], NAMES)
        ref = None
        if year == 2026:
            baseline = Pool(s, old[a])
            # Same labels, grid and comparisons, without fitting a new baseline.
            ref, target = grid(baseline, old[b])
            if not np.array_equal(target, t):
                raise ValueError("Mismatched outcome grid")
            ref = ref[..., 0]
        yield group, day[b], p, t, ref


def evaluate(s, base, values, old):
    train = [r for year in [2024, 2025] for r in yearly(s, base, values, old, year)]
    p, t = [np.concatenate([r[k] for r in train]) for k in [2, 3]]
    alpha = learn(p, t)
    groups = []
    pieces = []
    for group, day, p, t, ref in yearly(s, base, values, old, 2026):
        pred = p @ alpha
        if not np.allclose(pred.sum(2), 1):
            raise ValueError("Probability mass")
        loss, hit, confidence = grade(pred, t)
        orig = grade(ref, t)[0]
        comp = grade(p[..., 0], t)[0]
        log = -np.log((pred * t).sum(axis=2).clip(1e-15)).mean(axis=1)
        oldlog = -np.log((ref * t).sum(axis=2).clip(1e-15)).mean(axis=1)
        pieces.append(
            pd.DataFrame(
                {
                    "day": day,
                    "baseline": orig,
                    "new": loss,
                    "refit_kernel": comp,
                    "logloss": log,
                    "prior_logloss": oldlog,
                    "hit": hit.mean(1),
                    "confidence": confidence.mean(1),
                }
            )
        )
        groups.append(
            {
                "sport": s,
                "group": group,
                "games": len(day),
                "baseline": orig.mean(),
                "new": loss.mean(),
            }
        )
    scores = pd.concat(pieces)
    delta = scores.new - scores.baseline
    lo, hi = interval(delta.to_numpy(), scores.day.to_numpy())
    summary = dict(
        sport=s,
        validation=sum(len(r[1]) for r in train),
        tests=len(scores),
        **scores.drop(columns="day").mean().to_dict(),
        delta=delta.mean(),
        low=lo,
        high=hi,
    )
    return alpha, summary, groups


def inputs(s):
    files = [
        *engine.source_files(s),
        *INPUTS.get(s, []),
        CACHE / (s + ".csv.gz"),
        CACHE / "index.csv",
    ]
    if s == "cricket":
        files.append(cricket.DIR / "MATCHES.csv")
    return {str(f): digest(f) for f in files}


def build(s):
    sources = inputs(s)
    d, x, ok, state, y, extra = observations(s)
    base, values, old = forecast_rows(s, d, x, ok, y)
    print(s, "projections", len(base), "added", extra, flush=True)
    alpha, summary, groups = evaluate(s, base, values, old)
    cutoff = engine.CUTOFF
    model = fit(s, x[ok], y[ok], d.known.to_numpy()[ok], cutoff.toordinal())
    archive = {
        g: {"paths": values[ix].tolist(), "known": base.known.to_numpy()[ix].tolist()}
        for g, ix in base.groupby("group").indices.items()
        if len(ix) >= 80
    }
    summary.update(
        added=extra,
        history=len(d),
        fit=int(ok.sum()),
        groups=len(archive),
        last=d.date.max(),
    )
    blob = {
        "sport": s,
        "through": str(cutoff),
        "endpoint": engine.ENDPOINTS[s],
        "state": state,
        "archive": archive,
        "model": model,
        "weights": alpha.tolist(),
        "components": NAMES,
        "summary": summary,
        "tests": groups,
        "inputs": sources,
    }
    if inputs(s) != sources:
        raise ValueError("Changed training files")
    payload = json.dumps(blob, allow_nan=False, separators=(",", ":")).encode()
    dest = STORE / (s + ".json")
    if dest.exists() and dest.read_bytes() != payload:
        raise ValueError("Different snapshot: " + s)
    if not dest.exists():
        with dest.open("xb") as f:
            f.write(payload)
    print(s, summary["tests"], summary["baseline"], summary["new"], flush=True)


def publish():
    rows = []
    groups = []
    metrics = []
    weights = []
    for s in LANES:
        file = STORE / (s + ".json")
        b = json.loads(file.read_bytes())
        if b["sport"] != s or inputs(s) != b["inputs"]:
            raise ValueError("Changed model inputs")
        rows.append({"sport": s, "sha256": digest(file)})
        metrics.append(b["summary"])
        weights.append(dict(sport=s, **dict(zip(NAMES, b["weights"], strict=True))))
        groups.extend(b["tests"])
    REPORT.mkdir(exist_ok=True, parents=True)
    for name, data in [
        ("models", rows),
        ("sports", metrics),
        ("groups", groups),
        ("weights", weights),
    ]:
        p = REPORT / (name + ".csv")
        raw = pd.DataFrame(data).to_csv(index=False, lineterminator="\n").encode()
        if p.exists() and p.read_bytes() != raw:
            raise ValueError("Changed report " + name)
        if not p.exists():
            p.write_bytes(raw)


if __name__ == "__main__":
    STORE.mkdir(exist_ok=True, parents=True)
    with threadpool_limits(1):
        for s in sys.argv[1:] or LANES:
            if s == "publish":
                publish()
            elif s in LANES:
                build(s)
            else:
                raise ValueError(s)
