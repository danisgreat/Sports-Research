"""Check the arithmetic of already calibrated pair probabilities.

Run python -m research.model_boost_2026_12_17.continuation.training.trillion
after predictions.csv has been finalized. "Either" means at least one win.
Each game contributes a multinomial count vector for both, exactly one and
neither. This has the same distribution as tallying independent categorical
trials at fixed per-game probabilities. No individual game paths are generated.
The trial count measures Monte Carlo precision only. It adds no games or
training data and cannot test calibration, future performance or profitability.
"""

import csv
import hashlib
import io
import json
import math
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
TRIALS = 10**12
SEED = 2026121802
IDS = ("game_key", "sport", "date", "first", "second")
PROBS = ("p_either", "p_both", "calibrated_either", "calibrated_both")
OUTCOMES = ("both", "one", "neither", "either")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def masses(either, both):
    if not 0 <= both <= either <= 1:
        raise ValueError("Require 0 <= both <= either <= 1")
    p = (both, either - both, 1 - either)
    if abs(math.fsum(p) - 1) > 1e-15 or abs(math.fsum(p[:2]) - either) > 1e-15:
        raise ArithmeticError("Invalid reconstructed probability mass")
    return p


def load(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    names = reader.fieldnames or []
    if len(names) != len(set(names)) or not set(IDS + PROBS) <= set(names):
        raise ValueError("Missing or repeated prediction columns")
    rows = {}
    for source in reader:
        if None in source or any(
            not source[k] or source[k] != source[k].strip() for k in IDS + PROBS
        ):
            raise ValueError("Incomplete or malformed prediction")
        key = source["game_key"]
        if key in rows or source["first"] == source["second"]:
            raise ValueError(f"Duplicate game or repeated pick in {key}")
        if date.fromisoformat(source["date"]).isoformat() != source["date"]:
            raise ValueError("Expected YYYY-MM-DD")
        row = {k: source[k] for k in IDS}
        row.update({k: float(source[k]) for k in PROBS})
        masses(row["p_either"], row["p_both"])
        masses(row["calibrated_either"], row["calibrated_both"])
        rows[key] = row
    if not 0 < len(rows) <= TRIALS:
        raise ValueError("Expected at least one pair and a trial per pair")
    return [rows[k] for k in sorted(rows)]


def stream_id(row):
    encoded = json.dumps(
        [row[k] for k in IDS], ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return sha(encoded)


def sample(row, n):
    # Avoid platform-dependent integer limits in older multinomial implementations.
    p = masses(row["calibrated_either"], row["calibrated_both"])
    key = stream_id(row)
    rng = np.random.Generator(
        np.random.PCG64(np.random.SeedSequence([SEED, int(key, 16)]))
    )
    counts = np.zeros(3, dtype=np.int64)
    remaining = n
    while remaining:
        size = min(remaining, 2**31 - 1)
        counts += rng.multinomial(size, p)
        remaining -= size
    both, one, neither = map(int, counts)
    result = {
        **row,
        "stream_sha256": key,
        "trials": n,
        "both": both,
        "one": one,
        "neither": neither,
        "either": both + one,
    }
    validate(result)
    return result


def validate(row):
    n = row["trials"]
    if type(n) is not int or not 0 < n <= TRIALS:
        raise ValueError("Invalid allocated trial count")
    if any(type(row[k]) is not int or not 0 <= row[k] <= n for k in OUTCOMES):
        raise ValueError("Invalid outcome counts")
    if row["both"] + row["one"] != row["either"] or row["either"] + row["neither"] != n:
        raise ValueError("Counts fail reconstruction")
    probs = (
        *masses(row["calibrated_either"], row["calibrated_both"]),
        row["calibrated_either"],
    )
    for k, p in zip(OUTCOMES, probs, strict=True):
        hits = row[k]
        if (p == 0 and hits) or (p == 1 and hits != n):
            raise ValueError(f"Impossible {k} count")
        rate = hits / n
        delta = abs(rate - p)
        # Bernstein bound at x=32. The additive term also protects rare outcomes.
        se = math.sqrt(p * (1 - p) / n)
        if delta > 8 * se + 32 / n:
            raise ArithmeticError(f"Sampling deviation outside check for {k}")
        row[f"target_{k}"] = p
        row[f"simulated_{k}"] = rate
        row[f"abs_error_{k}"] = delta
        row[f"mc_se_{k}"] = se


def summarize(rows):
    total = sum(r["trials"] for r in rows)
    summary = {"games": len(rows), "trials": total}
    for k in OUTCOMES:
        hits = sum(r[k] for r in rows)
        target = math.fsum(r["trials"] * r[f"target_{k}"] for r in rows) / total
        summary[k] = {
            "count": hits,
            "target": target,
            "simulated": hits / total,
            "abs_error": abs(hits / total - target),
            "max_game_abs_error": max(r[f"abs_error_{k}"] for r in rows),
        }
    if (
        summary["both"]["count"] + summary["one"]["count"] + summary["neither"]["count"]
        != total
    ):
        raise ArithmeticError("Aggregate counts fail reconstruction")
    return summary


def run(root=ROOT):
    path = root / "predictions.csv"
    raw = path.read_bytes()
    rows = load(raw)
    q, r = divmod(TRIALS, len(rows))
    out = [sample(row, q + int(i < r)) for i, row in enumerate(rows)]
    overall = summarize(out)
    if overall["trials"] != TRIALS or len({x["stream_sha256"] for x in out}) != len(
        out
    ):
        raise ArithmeticError("Allocation or stream identity failure")
    if path.read_bytes() != raw:
        raise ValueError("Predictions changed during simulation")
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=list(out[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(out)
    data = buf.getvalue().encode("utf-8")
    report = {
        "interpretation": "Numerical check of fixed probabilities only. Trials are equivalent categorical counts, not observed games, score paths, training examples or evidence of forecast skill.",
        "method": "Multinomial counts with probabilities [calibrated_both, calibrated_either - calibrated_both, 1 - calibrated_either]. Either includes both wins. No observed grades used.",
        "allocation": "Equal integer trials per game with one extra for the first remainder rows sorted by game_key.",
        "seed": SEED,
        "rng": "PCG64(SeedSequence([seed, int(stream_sha256,16)]))",
        "numpy": np.__version__,
        "stream_identity": "SHA-256 of compact UTF-8 JSON array [game_key, sport, date, first, second] as strings.",
        "check": "For each game and outcome, absolute error <= 8 Monte Carlo standard errors + 32/trials. Degenerate masses must be exact.",
        "predictions_sha256": sha(raw),
        "simulation_sha256": sha(data),
        "script_sha256": sha(Path(__file__).read_bytes()),
        "all": overall,
        "sports": {
            s: summarize([x for x in out if x["sport"] == s])
            for s in sorted({x["sport"] for x in out})
        },
    }
    (root / "trillion.csv").write_bytes(data)
    (root / "trillion.json").write_bytes(
        (json.dumps(report, indent=2, allow_nan=False) + "\n").encode("utf-8")
    )
    return report


if __name__ == "__main__":
    print(json.dumps(run()["all"], indent=2))
