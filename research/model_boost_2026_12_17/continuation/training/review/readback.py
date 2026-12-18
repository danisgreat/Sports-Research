"""Fixed-pick comparison, transition report, and hashes of all replay inputs."""

import json
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from .. import trillion
from . import joint
from .extract import PRIVATE, ROOT

KEY = ["game_key", "card", "date", "first", "second"]


def compare():
    prior = pd.read_csv(ROOT.parent / "predictions.csv", float_precision="round_trip")
    new = pd.read_csv(ROOT / "predictions.csv", float_precision="round_trip")
    pool = pd.read_csv(PRIVATE / "candidates.csv", float_precision="round_trip")
    specs = json.loads((ROOT / "joint.json").read_text(encoding="utf8"))
    fixed = prior[KEY + ["fit_date"]].merge(
        pool, on=KEY, validate="one_to_one", how="left"
    )
    if fixed.isna().any().any():
        raise ValueError("Incomplete prior match")
    scored = pd.concat(
        [joint.score(q, specs[dt]) for dt, q in fixed.groupby("fit_date")]
    ).sort_index()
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
                    "brier": ((p - y) ** 2).mean(),
                }
            )
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "fixed_pairs.csv", index=False, lineterminator="\n")
    print(out[out.scope.isin(["ALL", "NOVEMBER_ONWARD"])].to_string(index=False))
    f = prior[prior.settled].set_index("game_key")
    fixed = scored.set_index("game_key").loc[f.index]
    g = new.set_index("game_key").loc[f.index]
    details = pd.read_csv(ROOT / "diagnosis_all.csv").set_index("game_key").loc[f.index]
    if not details.card.equals(g.card) or not g.settled.all():
        raise ValueError("Unexpected candidate alignment")
    view = details[
        [
            "card",
            "date",
            "sport",
            "competition",
            "basis",
            "warnings",
            "settled_alternatives",
            "alt_either",
            "gap",
        ]
    ].copy()
    view["status"] = np.select(
        [f.either.gt(g.either), f.either.lt(g.either), f.either.eq(0)],
        ["NEW_MISS", "RECOVERED", "STILL_MISSED"],
        default="HIT_BOTH_VERSIONS",
    )
    view["changed"] = (f["first"] != g["first"]) | (f["second"] != g["second"])
    view["original_forecast"] = f.calibrated_either
    view["updated_on_original_picks"] = fixed.calibrated_either
    view["new_forecast"] = g.calibrated_either
    for prefix, d in [("old", f), ("new", g)]:
        for k in (
            "first",
            "second",
            "first_contract",
            "second_contract",
            "first_grade",
            "second_grade",
        ):
            view[prefix + "_" + k] = d[k]
    failures = view[view.status.ne("HIT_BOTH_VERSIONS")]
    failures.to_csv(ROOT / "miss_followup.csv", lineterminator="\n")
    print(failures.status.value_counts().to_dict())


def receipt():
    from research.audit_2026_12_16.source_refresh.forecast import PRIVATE as fmt

    from ... import evaluate

    files = [
        ROOT / "predictions.csv",
        ROOT / "lines.csv",
        ROOT / "joint.json",
        ROOT.parent / "predictions.csv",
        evaluate.ROOT.parent / "book_lines/BOOK_LINES.csv",
        evaluate.OLD / "improve/ledger.csv",
        *sorted((ROOT / "coefficients").glob("*.json")),
        *sorted(PRIVATE.glob("*.parquet")),
        *sorted(PRIVATE.glob("*_state.json")),
        PRIVATE / "candidates.csv",
        PRIVATE.parent / "training/candidates.csv",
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
