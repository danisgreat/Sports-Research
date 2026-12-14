"""Evidence sufficiency for the existing frozen adaptive vs release trial."""

import json
from collections import defaultdict

import numpy as np
import pandas as pd

from ml.pair_lab import trial

from . import save


def evaluate(events):
    # Every entry is the first eligible freeze for its group and event.
    blocks = defaultdict(list)
    pending = void = 0
    for week, rows in events:
        if rows is None:
            pending += 1
            continue
        pair = {r["policy"]: r for r in rows if r["policy"] in {"adaptive", "release"}}
        if len(pair) != 2 or sum(r["policy"] in pair for r in rows) != 2:
            raise ValueError("Missing or duplicate policy")
        a, b = pair["adaptive"], pair["release"]
        if a["hit"] is None or b["hit"] is None:
            void += 1
            continue
        for r in (a, b):
            if (
                not np.isfinite(r["brier"])
                or not 0 <= r["p"] <= 1
                or r["hit"] not in (0, 1)
                or abs((r["p"] - r["hit"]) ** 2 - r["brier"]) > 1e-10
            ):
                raise ValueError("Invalid probability or score")
        blocks[week].append(
            [a["brier"] - b["brier"], a["hit"] - b["hit"], a["p"] - a["hit"]]
        )
    n = sum(map(len, blocks.values()))
    r = {
        "eligible": len(events),
        "paired": n,
        "pending": pending,
        "void": void,
        "weeks": len(blocks),
        "status": "INSUFFICIENT",
        "promotion": "MANUAL_ONLY",
    }
    if len(blocks) < 2:
        return r
    sums = np.array([np.sum(v, axis=0) for v in blocks.values()])
    sizes = np.array([len(v) for v in blocks.values()])
    rng = np.random.default_rng(781)
    samples = rng.integers(len(sizes), size=(5000, len(sizes)))
    bootstrap = sums[samples].sum(axis=1) / sizes[samples].sum(axis=1)[:, None]
    lo, hi = np.quantile(bootstrap, [0.025, 0.975], axis=0)
    for j, name in enumerate(
        ["brier_difference", "both_rate_difference", "calibration_gap"]
    ):
        r[name] = sums[:, j].sum() / n
        r[name + "_low"] = lo[j]
        r[name + "_high"] = hi[j]
    if n >= 400 and len(blocks) >= 20 and pending == 0:
        r["status"] = (
            "REVIEW_CANDIDATE"
            if hi[0] < 0 and lo[1] >= 0 and lo[2] >= -0.05 and hi[2] <= 0.05
            else "NO_CLEAR_ADVANTAGE"
        )
    return r


def monitor(store):
    now = trial.utc()
    snapshots, settled, _, _ = trial.history(store, now)
    cohorts = defaultdict(list)
    seen = set()
    for key, f in sorted(snapshots.items(), key=lambda kv: kv[1]["frozen"]):
        if trial.stamp(f["frozen"]) > now or f["forecast"]["status"] != "SHADOW_ONLY":
            continue
        event = f["context"]["group"], f["context"]["event_id"]
        if event in seen:
            continue
        seen.add(event)
        version = trial.digest(trial.encode(f["forecast"]["artifacts"]))
        week = (
            trial.stamp(f["game"]["scheduled_start"])
            .astimezone(trial.timezone.utc)
            .strftime("%G-W%V")
        )
        cohorts[event[0], version].append((week, settled.get(key)))
    return [
        dict(group=group, version=version, **evaluate(values))
        for (group, version), values in cohorts.items()
    ] or [dict(group="NONE", version="NONE", **evaluate([]))]


if __name__ == "__main__":
    rows = monitor(trial.STORE)
    print(json.dumps(rows, indent=2))
    print(json.dumps(trial.monitor(trial.STORE), indent=2))
    if rows[0]["group"] == "NONE":
        save("initial_trial", pd.DataFrame(rows))
