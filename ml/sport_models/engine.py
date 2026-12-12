"""Sport-specific regressions and paired empirical predictive distributions."""

from __future__ import annotations

import heapq
import json
import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from .data import CUTOFF, ENDPOINTS, KEYS, PRIVATE, SPORTS, games, load, source_files

DEFAULT = PRIVATE / "models" / "joint-2026-12-12"
MIN_ARCHIVE = 80
MIN_TEAM = 4
MIN_POOL = 50
WINDOWS = {
    "basketball": 18,
    "baseball": 35,
    "ice_hockey": 20,
    "rugby_league": 10,
    "rugby_union": 10,
    "american_football": 8,
    "tennis": 16,
    "cricket": 12,
    "afl": 13,
    "soccer": 16,
    "corners": 14,
}


def blank(k):
    return {"n": 0, "last": 0, "rating": 0.0, "history": [None] * k, "surface": {}, "recent": []}


def advance(team, values, g, window, increment):
    team["n"] += 1
    team["last"] = g.day
    team["recent"] = team["recent"][-12:] + [g.day]
    team["rating"] += increment
    team["surface"][g.group] = team["surface"].get(g.group, 0.0) + increment
    for i, x in enumerate(values):
        if math.isfinite(x):
            old = team["history"][i]
            team["history"][i] = float(x if old is None else old + (x - old) / min(window, team["n"]))


def keys(s, comp, a, b):
    if s == "cricket":
        return comp, "bat/" + a, "bowl/" + b
    if s == "tennis":
        comp = "ATP" if "ATP" in comp else "WTA"
    return comp, a, b


def row(s, lg, a, b, day, group, neutral):
    def side(t):
        age = day - t["last"] if t["last"] else 30
        decay = 0.5 ** (max(age - 45, 0) / 220)
        return [
            t["rating"] * decay,
            t["surface"].get(group, 0.0) * decay,
            math.log1p(min(100, t["n"])),
            math.log1p(min(age, 30)),
            sum(day - day0 <= 7 for day0 in t["recent"]),
            float(age > 45),
            *[np.nan if v is None else v for v in t["history"]],
        ]

    left, right = side(a), side(b)
    # Strength, rest and all lagged sport statistics enter as sums and differences.
    return [
        float(not neutral),
        *lg["history"],
        abs(left[0] - right[0]),
        *[v - w for v, w in zip(left, right)],
        *[v + w for v, w in zip(left, right)],
    ]


def ready(lg, a, b):
    return lg["n"] >= MIN_POOL and min(a["n"], b["n"]) >= MIN_TEAM


def design(s, d, fields):
    state = {"teams": {}, "groups": {}}
    pending, matrix, valid = [], [], []

    def flush(day):
        while pending and pending[0][0] <= day:
            _, _, g, lg, a, b = heapq.heappop(pending)
            da = [getattr(g, "a_" + k) for k in fields]
            db = [getattr(g, "b_" + k) for k in fields]
            if s == "cricket":
                # Batting and bowling histories are disjoint. Both observe the same innings.
                va = vb = [g.v, g.u, g.v - g.u, *da]
                change = 0.0
            else:
                change = 0.20 * (g.y - expit(a["rating"] - b["rating"] + (0.0 if g.neutral else 0.22)))
                va = [g.pf, g.pa, g.pf - g.pa, abs(g.pf - g.pa), g.y, *da, *db]
                vb = [g.pa, g.pf, g.pa - g.pf, abs(g.pf - g.pa), 1 - g.y, *db, *da]
            advance(a, va, g, WINDOWS[s], change)
            advance(b, vb, g, WINDOWS[s], -change)
            advance(lg, [0 if s == "tennis" else g.u, g.v], g, 200, 0.0)

    for i, g in enumerate(d.itertuples(index=False)):
        flush(g.day)
        pool, ka, kb = keys(s, g.competition, g.a, g.b)
        teams = state["teams"].setdefault(pool, {})
        n = 3 + len(fields) if s == "cricket" else 5 + 2 * len(fields)
        a, b = teams.setdefault(ka, blank(n)), teams.setdefault(kb, blank(n))
        lg = state["groups"].setdefault(g.group, blank(2))
        matrix.append(row(s, lg, a, b, g.day, g.group, g.neutral))
        valid.append(ready(lg, a, b))
        heapq.heappush(pending, (g.known, i, g, lg, a, b))
    flush(math.inf)
    return np.asarray(matrix, float), np.asarray(valid), state


def reverse(x):
    # Neutral tennis side order is arbitrary. Reverse only the difference columns.
    result = x.copy()
    result[..., 4 : 4 + (x.shape[-1] - 4) // 2] *= -1
    return result


def fit(s, x, y):
    if s == "tennis":
        x = np.vstack([x, reverse(x)])
        y = np.vstack([y, y * [-1, 1]])
    count = np.maximum(1, np.isfinite(x).sum(axis=0))
    avg = np.nansum(x, axis=0) / count
    scale = np.sqrt(np.nansum((x - avg) ** 2, axis=0) / count)
    scale[scale < 1e-6] = 1.0
    z = np.nan_to_num((x - avg) / scale).clip(-5, 5)
    reg = Ridge(alpha=120).fit(z, y)
    return {
        "avg": avg.tolist(),
        "scale": scale.tolist(),
        "coef": reg.coef_.tolist(),
        "offset": reg.intercept_.tolist(),
    }


def predict(model, x):
    z = np.nan_to_num((x - np.asarray(model["avg"])) / model["scale"]).clip(-5, 5)
    return z @ np.asarray(model["coef"]).T + model["offset"]


def distribution(s, archive, query):
    # Keep complete outcomes together, including the winner when game count differs from set count.
    if s == "tennis":
        other = archive.copy()
        other[:, [0, 2]] *= -1
        other[:, 4] = 1 - other[:, 4]
        archive = np.vstack([archive, other])
    scale = np.maximum(archive[:, :2].std(axis=0), 0.12 * archive[:, 2:4].std(axis=0)).clip(0.15)
    dist = np.sum(((archive[:, :2] - query) / scale) ** 2, axis=1)
    width = max(0.22, np.partition(dist, 39)[39])
    w = np.exp(-0.5 * (dist - dist.min()) / width)
    w = 0.95 * w / w.sum() + 0.05 / len(w)
    return archive[:, 2:], w


def metrics(s, old, held):
    # Nine joint CDF events, defined entirely by the earlier archive.
    labels, _ = distribution(s, old, old[0, :2])
    quartiles = np.quantile(labels[:, :2], [0.25, 0.5, 0.75], axis=0)
    grid = np.array([(a, b) for a in quartiles[:, 0] for b in quartiles[:, 1]])

    def indicators(y):
        return (y[:, None, :2] <= grid).all(axis=2)

    z = indicators(labels).astype(float)
    actual = indicators(held[:, 2:])
    est = np.array([distribution(s, old, q)[1] @ z for q in held[:, :2]])
    return {
        "test_games": len(held),
        "archive_games": len(old),
        "joint_brier": float(((est - actual) ** 2).mean()),
        "flat_brier": float(((z.mean(axis=0) - actual) ** 2).mean()),
        "mae_1": float(np.abs(held[:, 0] - held[:, 2]).mean()),
        "mae_2": float(np.abs(held[:, 1] - held[:, 3]).mean()),
    }


def train_sport(s, out, cutoff):
    files = source_files(s)
    sources = {str(p): games.digest(p) for p in files}
    d, fields = load(s, cutoff)
    x, ok, state = design(s, d, fields)
    y = d[["u", "v"]].to_numpy(float)
    # The corners table has no usable stats after 2023.
    test_year = 2023 if s == "corners" else 2026
    first = 2022 if s == "corners" else 2023
    projected = np.full_like(y, np.nan)
    for year in range(first, test_year + 1):
        start = date(year, 1, 1).toordinal()
        train = ok & (d.known.to_numpy() <= start)
        test = ok & d.date.str.startswith(str(year)).to_numpy()
        if train.sum() < 100 or not test.any():
            continue
        projected[test] = predict(fit(s, x[train], y[train]), x[test])
    data = np.column_stack([projected, y, d.y.to_numpy()])
    eligible = np.isfinite(projected[:, 0])
    old = d.known.to_numpy() <= date(test_year, 1, 1).toordinal()
    archive, report = {}, []
    for name, ix in d.groupby("group").indices.items():
        ix = ix[eligible[ix]]
        pre = ix[old[ix]]
        test = ix[d.day.to_numpy()[ix] >= date(test_year, 1, 1).toordinal()]
        if len(pre) < MIN_ARCHIVE or not len(test):
            continue
        values = metrics(s, data[pre], data[test])
        report.append({"sport": s, "group": name, "test_year": test_year, **values})
        archive[name] = data[ix].round(7).tolist()
    if not report:
        raise ValueError(f"No tested groups for {s}")
    model = fit(s, x[ok], y[ok])
    path = out / (s + ".json")
    blob = {
        "sport": s,
        "through": str(cutoff),
        "fields": fields,
        "targets": KEYS.get(s, ("margin", "total")),
        "endpoint": ENDPOINTS[s],
        "model": model,
        "state": state,
        "archive": archive,
    }
    path.write_text(json.dumps(blob, allow_nan=False, separators=(",", ":")), encoding="utf8")
    np.testing.assert_allclose(
        predict(json.loads(path.read_text())["model"], x[ok][-20:]), predict(model, x[ok][-20:])
    )
    # Local-only out-of-year predictions for replaying the owner's actual supplied lines.
    if s in {"basketball", "ice_hockey", "soccer", "cricket"}:
        saved = d.loc[eligible, ["competition", "game_id", "date", "a", "b", "neutral", "u", "v", "y"]].copy()
        saved[["pred_u", "pred_v"]] = projected[eligible]
        saved.to_csv(out / (s + "_history.csv.gz"), index=False, compression={"method": "gzip", "mtime": 0})
    if any(games.digest(p) != h for p, h in ((p, sources[str(p)]) for p in files)):
        raise ValueError("Input changed during training")
    stats = {
        "sport": s,
        "history": len(d),
        "fit": int(ok.sum()),
        "groups": len(report),
        "last": d.date.max(),
        "fields": fields,
        "test_year": test_year,
    }
    print(stats, flush=True)
    return report, stats, sources


def train(out=DEFAULT, cutoff=CUTOFF):
    out = Path(out)
    if out.resolve().is_relative_to(games.ROOT.resolve()):
        raise ValueError("Keep the local training artifacts and AFL history outside the repository")
    out.mkdir(parents=True, exist_ok=False)
    reports, summary, inputs = [], [], {}
    with threadpool_limits(1):
        for s in SPORTS:
            report, stats, files = train_sport(s, out, cutoff)
            reports.extend(report)
            summary.append(stats)
            inputs.update(files)
    pd.DataFrame(reports).to_csv(out / "competitions.csv", index=False)
    manifest = {
        "through": str(cutoff),
        "sports": summary,
        "inputs": inputs,
        "outputs": {p.name: games.digest(p) for p in out.iterdir()},
        "code": {
            p.name: games.digest(p)
            for p in (Path(__file__), Path(__file__).with_name("data.py"), Path(games.__file__))
        },
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    return manifest
