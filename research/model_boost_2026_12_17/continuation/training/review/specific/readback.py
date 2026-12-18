"""Fixed-pick comparison, transition report, and hashes of all replay inputs."""

import json
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from ... import trillion
from . import model as joint
from .extract import PRIVATE, ROOT

KEY = ["game_key", "card", "date", "first", "second"]


def compare():
    prior = pd.read_csv(ROOT.parent / "predictions.csv", float_precision="round_trip")
    new = pd.read_csv(ROOT / "predictions.csv", float_precision="round_trip")
    pool = pd.read_csv(PRIVATE / "candidates.csv", float_precision="round_trip")
    specs = json.loads((ROOT / "specific.json").read_text(encoding="utf8"))
    menus = pool.merge(
        prior[["game_key", "fit_date"]],
        on="game_key",
        validate="many_to_one",
        how="left",
    )
    rescored = pd.concat(
        [joint.score(q, specs[dt]) for dt, q in menus.groupby("fit_date")]
    )
    scored = prior[KEY].merge(rescored, on=KEY, validate="one_to_one", how="left")
    for field in ["calibrated_either", "calibrated_both"]:
        check = new[KEY].merge(rescored, on=KEY, validate="one_to_one", how="left")
        np.testing.assert_allclose(check[field], new[field], rtol=0, atol=1e-12)
    if not (
        scored[KEY + ["either", "both", "settled"]].equals(
            prior[KEY + ["either", "both", "settled"]]
        )
    ):
        raise ValueError("Historical selection or grade changed")
    rows = []
    for label, df in [("published", prior), ("fixed_refit", scored), ("new", new)]:
        q = df[df.settled]
        for scope, x in [
            ("ALL", q),
            ("NOVEMBER_ONWARD", q[q.date.ge(joint.FREEZE)]),
            *q.groupby("sport"),
        ]:
            p = x.calibrated_either
            y = x.either
            rows.append(
                {
                    "selection": label,
                    "scope": scope,
                    "games": len(x),
                    "wins": int(y.sum()),
                    "forecast": p.mean(),
                    "actual": y.mean(),
                    "bias": (p - y).mean(),
                    "weighted_abs_sport_gap": (p - y).groupby(x.sport).sum().abs().sum()
                    / len(x),
                    "brier": ((p - y) ** 2).mean(),
                }
            )
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "fixed_pairs.csv", index=False, lineterminator="\n")
    print(out[out.scope.isin(["ALL", "NOVEMBER_ONWARD"])].to_string(index=False))


def receipt():
    from research.audit_2026_12_16.source_refresh.forecast import PRIVATE as fmt

    from .... import evaluate

    files = [
        ROOT / "predictions.csv",
        ROOT / "lines.csv",
        ROOT / "specific.json",
        ROOT.parent / "predictions.csv",
        evaluate.ROOT.parent / "book_lines/BOOK_LINES.csv",
        evaluate.OLD / "improve/ledger.csv",
        *sorted((ROOT / "coefficients").glob("*.json")),
        *sorted(PRIVATE.glob("*.parquet")),
        *sorted(PRIVATE.glob("*_state.json")),
        PRIVATE / "candidates.csv",
        PRIVATE.parent / "review/candidates.csv",
        evaluate.STORE / "formats.parquet",
        fmt / "wnba.parquet",
        fmt / "test.parquet",
    ]
    if len(files) != 50:
        raise ValueError(f"Expected all training artifacts, found {len(files)}")

    def key(p):
        if p.is_relative_to(Path.home() / "sports_private_data"):
            return (
                "private/"
                + p.relative_to(Path.home() / "sports_private_data").as_posix()
            )
        return p.relative_to(evaluate.ROOT.parents[2]).as_posix()

    receipt = {key(f): sha256(f.read_bytes()).hexdigest() for f in files}
    if len(files) != len(receipt):
        raise ValueError("Duplicate digest keys")
    (ROOT / "receipts.json").write_bytes(
        (json.dumps(receipt, indent=2) + "\n").encode()
    )


if __name__ == "__main__":
    compare()
    receipt()
    print(trillion.run(ROOT)["all"])
