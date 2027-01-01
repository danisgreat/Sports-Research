"""Audit selected pair probabilities via independent seeded weighted path draws.

Run python -m research.model_boost_2026_12_17.continuation.simulate.
One draw samples one eligible historical row with replacement. Both outcomes
use that same row. Draws are counted per row in one multinomial step. Pushes count as nonwins in the unconditional probability.
This is numerical verification only. It creates no new observed games.
"""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from unittest.mock import patch

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from . import evaluate as ev

ROOT = ev.ROOT
PAIRS = ROOT / "either_pairs.csv"
BOOK = ROOT.parent / "book_lines/BOOK_LINES.csv"
LEDGER = ev.OLD / "improve/ledger.csv"
SEED = 2026121801
DRAWS = 1_000_000_000


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    from research.audit_2026_12_16.source_refresh.forecast import PRIVATE

    files = [
        PRIVATE / "wnba.parquet",
        PRIVATE / "test.parquet",
        PAIRS,
        BOOK,
        LEDGER,
        ROOT / "simulate.py",
        ROOT / "evaluate.py",
        ROOT / "selection.py",
        *sorted(ev.STORE.glob("*.parquet")),
    ]
    return {path.name: sha(path) for path in files}


def cdf(weights):
    w = np.asarray(weights, dtype=np.float64)
    if (
        w.ndim != 1
        or not np.isfinite(w).all()
        or np.any(w < 0)
        or abs(w.sum() - 1) > 1e-10
    ):
        raise ValueError("Expected normalized path weights")
    out = w.cumsum()
    return out / out[-1]


def sample(cumulative, joint, draws, key, either=None):
    """Use a separate PCG64 stream per pair. Thread scheduling cannot change results.

    How often each historical path is drawn in ``draws`` picks with replacement is exactly one multinomial draw, so the
    hit counts have the same distribution as picking one path at a time, at a cost set by the history, not the draws.
    """
    weights = np.diff(cumulative, prepend=0.0)
    drawn = weights > 0  # A path of zero weight must never collect a rounding remainder
    rng = np.random.Generator(np.random.PCG64([SEED, *key]))
    counts = rng.multinomial(draws, weights[drawn])
    hits = int(counts[joint[drawn]].sum())
    return hits if either is None else (hits, int(counts[either[drawn]].sum()))


def reconstruct(pair, book, identities):
    block = book.loc[[pair.first, pair.second]]
    if not (
        block.card_id.eq(pair.card)
        & block.game_key.eq(pair.game_key)
        & block.sport.eq(pair.sport)
        & block.date.eq(pair.date)
    ).all():
        raise ValueError(f"Pair identity mismatch {pair.card}")
    captured = {}
    original = ev.distribution

    def remember(lane, *args):
        captured[lane] = original(lane, *args)
        return captured[lane]

    # Only on the main thread. The simulation workers use arrays and never run the evaluator.
    with patch.object(ev, "distribution", remember):
        lines, rebuilt = ev.run_card(
            book[book.card_id.eq(pair.card)], identities.get(pair.card, {})
        )
    rebuilt = [
        x for x in rebuilt if (x["first"], x["second"]) == (pair.first, pair.second)
    ]
    lines = [x for x in lines if x["row_id"] in (pair.first, pair.second)]
    if (
        len(rebuilt) != 1
        or rebuilt[0]["basis"] != pair.basis
        or abs(rebuilt[0]["p_both"] - pair.p_both) > 1e-12
    ):
        raise ValueError(f"Stale or unreproducible selected pair {pair.card}")
    lane = lines[0]["lane"]
    history, w, _ = captured[lane]
    as_of = date.fromisoformat(lines[0]["as_of"]).toordinal()
    played = (
        history.day
        if "day" in history
        else pd.to_datetime(history.date).map(date.toordinal)
    )
    if not (history.known.le(as_of) & played.lt(history.known)).all():
        raise ValueError(f"Unavailable history {pair.card}")
    wins = []
    for row in block.itertuples():
        _, v = ev.outcome(row, lane, history)
        wins.append(ev.masks(row.side, float(row.line or 0), v)[0])
    joint = wins[0] & wins[1]
    p = float(w @ joint)
    if not np.isfinite(p) or abs(p - pair.p_both) > 1e-12:
        raise ValueError(f"Path probability mismatch {pair.card}")
    either = wins[0] | wins[1]
    if not np.isfinite(pair.p_either) or abs(float(w @ either) - pair.p_either) > 1e-12:
        raise ValueError(f"Either probability mismatch {pair.card}")
    return lines[0], cdf(w), joint, p, either


def simulate(job):
    pair, draws, (line, cumulative, joint, p, either) = job
    hits, any_hits = sample(cumulative, joint, draws, (pair.first, pair.second), either)
    error = abs(hits / draws - pair.p_both)
    se = np.sqrt(max(0.0, p * (1 - p)) / draws)
    return {
        "sport": pair.sport,
        "card": pair.card,
        "game_key": pair.game_key,
        "date": pair.date,
        "first": pair.first,
        "second": pair.second,
        "basis": pair.basis,
        "as_of": line["as_of"],
        "last_known": line["last_known"],
        "history": len(joint),
        "draws": draws,
        "both_win_draws": hits,
        "either_win_draws": any_hits,
        "p_either": pair.p_either,
        "either_error": abs(any_hits / draws - pair.p_either),
        "p_both": pair.p_both,
        "path_mass": p,
        "simulated": hits / draws,
        "abs_error": error,
        "mc_se": se,
        "abs_z": error / se if se else 0.0,
    }


def stats(frame):
    return {
        "pairs": len(frame),
        "either_win_draws": int(frame.either_win_draws.sum()),
        "max_either_error": float(frame.either_error.max()),
        "draws": int(frame.draws.sum()),
        "both_win_draws": int(frame.both_win_draws.sum()),
        "max_abs_error": float(frame.abs_error.max()),
        "mean_abs_error": float(frame.abs_error.mean()),
        "max_abs_z": float(frame.abs_z.max()),
        "max_reconstruction_error": float((frame.path_mass - frame.p_both).abs().max()),
    }


def main():
    before = inputs()
    pairs = pd.read_csv(
        PAIRS,
        usecols=[
            "game_key",
            "card",
            "sport",
            "date",
            "first",
            "second",
            "basis",
            "p_both",
            "p_either",
        ],
        float_precision="round_trip",
    )
    if (
        pairs.game_key.duplicated().any()
        or set(pairs.sport) != set(ev.FOLDER)
        or not pairs.p_both.between(0, 1).all()
    ):
        raise ValueError(
            "Expect unique selected games, all ten sports and valid probabilities"
        )
    book = pd.read_csv(BOOK, keep_default_na=False, dtype=str).drop(
        columns=["result", "observed_value", "card_p", "rank", "result_basis", "notes"]
    )
    identities = (
        pd.read_csv(LEDGER, keep_default_na=False, dtype=str)
        .set_index("card")
        .to_dict("index")
    )
    n, extra = divmod(DRAWS, len(pairs))
    with threadpool_limits(1):
        jobs = [
            (pair, n + int(i < extra), reconstruct(pair, book, identities))
            for i, pair in enumerate(pairs.itertuples(index=False))
        ]
    print(f"Rebuilt {len(jobs)} selected pairs. Drawing {DRAWS:,} paths.", flush=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        result = pd.DataFrame(pool.map(simulate, jobs))
    if int(result.draws.sum()) != DRAWS or inputs() != before:
        raise ValueError("Incomplete draw count or changed inputs")
    report = {
        "purpose": "Numerical agreement with unconditional selected-pair probabilities. No new game outcomes or predictive evidence.",
        "method": "Multinomial counts over historical paths, one shared path per draw with replacement. Pushes are nonwins.",
        "rng": "NumPy PCG64([seed, first, second])",
        "seed": SEED,
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "allocation": "Equal integer allocation plus one draw to earliest rows in either_pairs.csv for the remainder.",
        "inputs_sha256": before,
        "all": stats(result),
        "sports": {sport: stats(frame) for sport, frame in result.groupby("sport")},
    }
    result.to_csv(ROOT / "simulation.csv", index=False, lineterminator="\n")
    report["simulation_csv_sha256"] = sha(ROOT / "simulation.csv")
    (ROOT / "simulation.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
    print(report["all"])


if __name__ == "__main__":
    main()
