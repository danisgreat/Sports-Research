"""Rebuild supplied pairs and simulate one trillion shared historical score paths.

Aggregate by individual historical row using an exact multinomial draw.
The raw path test is independent of the calibrated three-category simulation.
"""

import json
from functools import partial
from hashlib import sha256
from unittest.mock import patch

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .. import simulate as old
from . import rank
from .trillion import TRIALS

ROOT = rank.ROOT
SEED = 2026121803


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def inputs():
    from research.audit_2026_12_16.source_refresh.forecast import PRIVATE

    paths = [
        old.BOOK,
        old.LEDGER,
        old.ev.STORE / "formats.parquet",
        PRIVATE / "wnba.parquet",
        PRIVATE / "test.parquet",
        ROOT / "predictions.csv",
        ROOT / "ranker.json",
        ROOT / "paths.py",
        ROOT / "rank.py",
        ROOT / "ensemble.py",
        ROOT.parent / "evaluate.py",
        ROOT.parent / "simulate.py",
        ROOT.parent / "selection.py",
        *sorted(rank.PRIVATE.glob("*.parquet")),
    ]
    return {p.name: digest(p) for p in paths}


def draw(cdf, both, either, n, key):
    if (
        len(cdf) == 0
        or cdf[-1] != 1
        or len(cdf) != len(both)
        or len(cdf) != len(either)
        or (both & ~either).any()
    ):
        raise ValueError("Invalid joint masks")
    weights = np.diff(cdf, prepend=0.0)
    if np.any(weights < 0) or not np.isfinite(weights).all() or n <= 0:
        raise ValueError("Invalid masses or count")
    rng = np.random.Generator(np.random.PCG64([SEED, *key]))
    counts = np.zeros(len(cdf), dtype=np.int64)
    left = n
    while left:
        batch = min(left, 2**30)
        counts += rng.multinomial(batch, weights)
        left -= batch
    if counts.sum() != n or counts.min() < 0:
        raise ArithmeticError("Incomplete draw allocation")
    return int(counts[both].sum()), int(counts[either].sum())


def main():
    before = inputs()
    book = pd.read_csv(old.BOOK, keep_default_na=False, dtype=str).drop(
        columns=["result", "observed_value", "card_p", "rank", "result_basis", "notes"]
    )
    ledger = (
        pd.read_csv(old.LEDGER, keep_default_na=False, dtype=str)
        .set_index("card")
        .to_dict("index")
    )
    pairs = pd.read_csv(
        ROOT / "predictions.csv",
        usecols=[
            "game_key",
            "card",
            "sport",
            "date",
            "first",
            "second",
            "p_both",
            "p_either",
            "basis",
        ],
        float_precision="round_trip",
    ).sort_values("game_key")
    if not pairs.game_key.is_unique or not pairs.date.lt(str(rank.CUT)).all():
        raise ValueError("Unverified selection")
    per, extra = divmod(TRIALS, len(pairs))
    results = []
    # Reuse the previous independent fixture, identity, and date validator.
    # Scope this adapter to a single-threaded offline command.
    use_ensemble = partial(old.ev.distribution, history_table=rank.ensemble_table)
    with threadpool_limits(1), patch.object(old.ev, "distribution", use_ensemble):
        for i, pair in enumerate(pairs.itertuples()):
            line, cdf, both, _, either = old.reconstruct(pair, book, ledger)
            n = per + int(i < extra)
            a, b = draw(cdf, both, either, n, (pair.first, pair.second))
            row = {
                "game_key": pair.game_key,
                "first": pair.first,
                "second": pair.second,
                "history": len(cdf),
                "last_known": line["last_known"],
                "trials": n,
            }
            for k, count, target in [
                ("both", a, pair.p_both),
                ("either", b, pair.p_either),
            ]:
                err = abs(count / n - target)
                if (
                    not 0 <= target <= 1
                    or err > 8 * np.sqrt(target * (1 - target) / n) + 32 / n
                ):
                    raise ValueError("Unexpected simulation deviation")
                row[k] = count
                row["p_" + k] = target
                row["error_" + k] = err
            results.append(row)
    d = pd.DataFrame(results)
    if inputs() != before or int(d.trials.sum()) != TRIALS:
        raise ValueError("Training inputs or draw totals changed")
    d.to_csv(ROOT / "paths.csv", index=False, lineterminator="\n")
    report = {
        "seed": SEED,
        "numpy": np.__version__,
        "games": len(d),
        "trials": TRIALS,
        "method": "Multinomial counts over intact historical rows with replacement, PCG64 keyed by seed and supplied row IDs. Both legs use the same score path. Numerical verification only.",
        "max_either_error": float(d.error_either.max()),
        "max_both_error": float(d.error_both.max()),
        "inputs_sha256": before,
        "paths_sha256": digest(ROOT / "paths.csv"),
    }
    (ROOT / "paths.json").write_bytes(
        (json.dumps(report, indent=2, allow_nan=False) + "\n").encode()
    )
    print(report["trials"], report["max_either_error"], report["max_both_error"])


if __name__ == "__main__":
    main()
