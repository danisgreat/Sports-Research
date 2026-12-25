"""Inputs and a plain numpy evaluator for the boosted-tree step, so serving needs no tree library."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

import free_core as C

DIFF = ["elo_diff", "gelo_diff", "elo_all_diff", "sr_diff"]
SUM = ["sr_sum", "gps_sum", "tbr_sum", "ctx_sv", "ctx_gps", "ctx_tbr"]
PAIR = ["ln_n", "ln_nst", "ln_ns", "rest"]


def columns(f, swap=False):
    """One float32 row per match; swap=True gives the same match seen from the other player."""
    g = lambda c: np.asarray(f[c], float)  # noqa: E731
    a, b = ("b", "a") if swap else ("a", "b")
    sg = -1.0 if swap else 1.0
    X = [sg * g(c) for c in DIFF] + [g(c) for c in SUM]
    for c in PAIR:
        X += [g(f"{c}_{a}"), g(f"{c}_{b}")]
    for c in list(C.EXT) + list(C.SCHED) + ["rank"]:
        X += [g(f"{a}_{c}"), g(f"{b}_{c}")]
    # Ages only as a gap and a mean. A missing birth date is filled in later for players who go on to matter, so WHICH
    # player lacks an age says who will do worse (up to 2.7 games in the older seasons): the gap is then exactly 0.
    x, y = g(f"{a}_age"), g(f"{b}_age")
    x, y = np.where(np.isfinite(x), x, y), np.where(np.isfinite(y), y, x)
    X += [np.where(np.isfinite(x), x - y, 0.0), np.where(np.isfinite(x), (x + y) / 2, 24.0)]
    X += [g("W"), g("lg"), g("surf"), g("bo5")]
    return np.column_stack(X).astype(np.float32)


def pack(booster):
    """LightGBM model -> flat arrays. A child >= 0 is a split, a child < 0 is leaf -child-1 (LightGBM's own coding)."""
    feat, thr, left, right, leaf, s0, l0 = [], [], [], [], [], [0], [0]
    for tree in booster.dump_model()["tree_info"]:
        n0, v0 = s0[-1], l0[-1]
        nodes, leaves = {}, {}
        todo = [tree["tree_structure"]]
        while todo:
            q = todo.pop()
            if "split_index" not in q:
                leaves[q.get("leaf_index", 0)] = q["leaf_value"]
                continue
            assert q["decision_type"] == "<="
            kid = [c["split_index"] if "split_index" in c else -c["leaf_index"] - 1 for c in (q["left_child"], q["right_child"])]
            nodes[q["split_index"]] = (q["split_feature"], q["threshold"], *kid)
            todo += [q["left_child"], q["right_child"]]
        for i in range(len(nodes)):
            a, b, c, d = nodes[i]
            feat.append(a), thr.append(b), left.append(c), right.append(d)
        leaf += [leaves[i] for i in range(len(leaves))]
        s0.append(n0 + len(nodes)), l0.append(v0 + len(leaves))
    return dict(feat=np.array(feat, np.int16), thr=np.array(thr), left=np.array(left, np.int16), right=np.array(right, np.int16),
                leaf=np.array(leaf, np.float32), s0=np.array(s0, np.int32), l0=np.array(l0, np.int32))


def evaluate(T, X):
    s0, l0 = T["s0"][:-1], T["l0"][:-1]
    out = np.zeros(len(X))
    for i, x in enumerate(X.astype(float)):
        node = np.where(np.diff(T["s0"]) > 0, 0, -1)
        while True:
            live = np.flatnonzero(node >= 0)
            if not len(live):
                break
            k = s0[live] + node[live]
            node[live] = np.where(x[T["feat"][k]] <= T["thr"][k], T["left"][k], T["right"][k])
        out[i] = T["leaf"][l0 - node - 1].astype(float).sum()
    return out


@lru_cache(maxsize=2)
def _load(path):
    z = np.load(path)
    return {t: {k[2:]: z[k] for k in z.files if k[0] == t} for t in "mt"}


def serve_inputs(f, folder):
    T, A, B = _load(Path(folder) / "free_trees.npz"), columns(f), columns(f, True)
    return {"gbm_m": (evaluate(T["m"], A) - evaluate(T["m"], B)) / 2 / 10, "gbm_t": (evaluate(T["t"], A) + evaluate(T["t"], B)) / 2 / 5}
