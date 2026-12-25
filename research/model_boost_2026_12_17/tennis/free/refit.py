"""The whole refit in one command, in parts that are not repeated when their file is there.

    python refit.py BEFORE_DIR GAP_DIR [--no-private] [--until table|feats|trees|folds|params]
    python refit.py FINAL_TRAINING_DIR [--no-private] [--until ...]           (starts from the finished table of that folder)

--no-private is the one switch for the rows that may never be shared (column private_only): the same refit without them and without the name
joins that only that site proves.  FINAL_TRAINING_DIR keeps them apart in private_umpiry/; deleting that folder does the same.  Use an own private
folder (another HOME) for each of the two versions.
Everything is written to ~/sports_private_data/model_boost_2026_12_17/tennis/free, the serving files to --params (default: params/ there; copy them
over free/params by hand).  Settings: variant D1 and the constants in elo.json; nothing is searched."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis/free"
PARTS = ["table", "feats", "trees", "folds", "params"]


def run(*a):
    t0 = time.time()
    print(">", *a, flush=True)
    subprocess.run([sys.executable, str(HERE / a[0]), *map(str, a[1:])], check=True)
    print(f"  {round(time.time() - t0)} s", flush=True)


def table(dirs, private):
    f = OUT / "table.parquet"
    if len(dirs) == 2:
        posts = Path(dirs[1]) / "posts.csv"
        run("checks/gap_fill.py", dirs[0], dirs[1], OUT, *([posts] if posts.exists() else []), *([] if private else ["--no-private"]))
    else:
        d = Path(dirs[0])
        more = d / "private_umpiry"
        for n in ("table.parquet", "alias.csv", "end.txt", "elo.json", "births.parquet", "nations.csv", "fits_D1_exact.json"):
            shutil.copy2(more / n if private and (more / n).exists() else d / n, OUT / n)
    n = int(pd.read_parquet(f, columns=["private_only"]).private_only.sum())
    assert private or n == 0
    print("private rows in the table:", n)


def folds():
    """2018-2022 and 2023-2026 apart, each saved as it ends, then joined.  Not repeated when the folder already gave the yearly fits."""
    if (OUT / "fits_D1_exact.json").exists():
        print("yearly fits are there")
        return
    for y, tag in (((2018, 2022), "D1_a"), ((2023, 2026), "D1_b")):
        if not (OUT / f"fits_{tag}.json").exists():
            run("train_free.py", "folds", "D1", "exact", *y, f"tag={tag}")
    p, q = (dict(np.load(OUT / f"pred_D1_{k}.npz")) for k in "ab")
    np.savez(OUT / "pred_D1_exact.npz", **{k: np.concatenate([p[k], q[k]]) for k in p})
    a, b = (json.loads((OUT / f"fits_D1_{k}.json").read_text()) for k in "ab")
    a["years"].update(b["years"])
    (OUT / "fits_D1_exact.json").write_text(json.dumps(a))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("dirs", nargs="+")
    a.add_argument("--no-private", action="store_true")
    a.add_argument("--until", choices=PARTS, default="params")
    a.add_argument("--params", default=None)
    v = a.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    done = lambda k: OUT / f"refit_{k}.done"  # noqa: E731
    steps = {"table": lambda: table(v.dirs, not v.no_private),
             "feats": lambda: run("train_free.py", "feats", "exact"),
             "trees": lambda: (run("gbm_free.py", "exact", 2014, 2026), run("derived.py")),
             "folds": folds,
             "params": lambda: run("live_free.py", "D1", "exact", *(["--params", v.params or OUT / "params"]))}
    for k in PARTS[:PARTS.index(v.until) + 1]:
        if done(k).exists():
            print(k, "is there")
            continue
        steps[k]()
        done(k).write_text(time.strftime("%Y-%m-%d %H:%M:%S"))


if __name__ == "__main__":
    main()
