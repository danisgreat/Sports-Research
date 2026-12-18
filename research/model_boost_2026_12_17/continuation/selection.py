"""Price-free selection and time-separated calibration on original supplied sides."""

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
FREEZE = "2026-11-01"
PENALTY = 16.0


def masses(w, x, y):
    return {
        "p_either": min(1.0, float(w @ (x | y))),
        "p_both": min(1.0, float(w @ (x & y))),
    }


def adjust(p, shift):
    odds_factor = np.exp(shift)
    return p * odds_factor / (1 - p + p * odds_factor)


def fit_shift(p, y):
    # Ridge-penalized Bernoulli likelihood with the model log odds as offset.
    delta = 0.0
    for _ in range(30):
        q = adjust(p, delta)
        step = ((y - q).sum() - PENALTY * delta) / ((q * (1 - q)).sum() + PENALTY)
        delta += step
        if abs(step) < 1e-10:
            break
    return float(delta)


def smooth(either, both):
    # A finite empirical sample can miss real outcomes. Mix in 1% probability
    # from two independent even chances before the reliability correction.
    return 0.99 * either + 0.0075, 0.99 * both + 0.0025


def fit_offsets(frame, as_of):
    limit = min(as_of, FREEZE)
    through = str(date.fromisoformat(limit) - timedelta(days=21))
    q = frame[frame.settled & (frame.date <= through)]
    hits = q.either.eq(1)
    either, both = smooth(q.p_either, q.p_both)
    wins = q[hits]
    return {
        "as_of": limit,
        "through": through,
        "games": len(q),
        "hits": len(wins),
        "any_shift": fit_shift(either, q.either),
        "conditional_shift": fit_shift(both[hits] / either[hits], wins.both),
    }


def calibrated(either, both, offset):
    either, both = smooth(either, both)
    hit = adjust(either, offset["any_shift"])
    double = hit * adjust(both / either if either else 0.0, offset["conditional_shift"])
    return {"calibrated_either": float(hit), "calibrated_both": float(double)}


def month(day):
    return min(str(day)[:7] + "-01", FREEZE)


def live(pair, day):
    as_of = month(day)
    if as_of < "2026-07-01":
        return {
            **pair,
            "calibrated_either": pair["p_either"],
            "calibrated_both": pair["p_both"],
            "calibration_games": 0,
        }
    offsets = json.loads((ROOT / "offsets.json").read_text(encoding="utf8"))["either"][
        as_of
    ]
    return {
        **pair,
        **calibrated(pair["p_either"], pair["p_both"], offsets),
        "calibration_games": offsets["games"],
        "calibration_through": offsets["through"],
    }


def apply(frame):
    offsets = {
        f"2026-{m:02d}-01": fit_offsets(frame, f"2026-{m:02d}-01") for m in range(7, 12)
    }
    vals = [
        calibrated(r.p_either, r.p_both, offsets[month(r.date)])
        for r in frame.itertuples()
    ]
    return frame.join(pd.DataFrame(vals, index=frame.index)), offsets


def comparisons(new, old, product):
    all_offsets = {}
    rows = []
    for key, frame in (("either", new), ("both", old), ("product", product)):
        q, all_offsets[key] = apply(frame)
        q.to_csv(
            ROOT
            / {
                "either": "either_pairs.csv",
                "both": "pairs.csv",
                "product": "independent_pairs.csv",
            }[key],
            lineterminator="\n",
        )
        for scope, d in [
            ("ALL", q),
            ("NOVEMBER_ONWARD", q[q.date >= FREEZE]),
            *q.groupby("sport"),
        ]:
            matched = (
                d.settled
                & old.loc[d.index].settled
                & new.loc[d.index].settled
                & product.loc[d.index].settled
            )
            x = d[matched]
            rec = {
                "objective": key,
                "scope": scope,
                "candidates": len(d),
                "settled": int(d.settled.sum()),
                "matched": len(x),
                "decided": int(x.decided.sum()),
                "decided_either": int(x.loc[x.decided, "either"].sum()),
                "decided_both": int(x.loc[x.decided, "both"].sum()),
            }
            for goal in ("either", "both"):
                y = x[goal]
                rec[goal + "_wins"] = int(y.sum())
                rec[goal + "_rate"] = y.mean()
                for label in ("p_", "calibrated_"):
                    f = x[label + goal]
                    rec[label + goal] = f.mean()
                    rec[label + goal + "_brier"] = ((f - y) ** 2).mean()
                delta = (y - old.loc[x.index, goal]).to_numpy(int)
                if len(delta):
                    counts = np.bincount(delta + 1, minlength=3)
                    boot = np.random.default_rng(1218).multinomial(
                        len(x), counts / len(x), size=100000
                    )
                    rec[goal + "_gain"], rec[goal + "_loss"] = (
                        int(counts[2]),
                        int(counts[0]),
                    )
                    rec[goal + "_low"], rec[goal + "_high"] = np.quantile(
                        (boot[:, 2] - boot[:, 0]) / len(x), [0.025, 0.975]
                    )
            rows.append(rec)
    (ROOT / "offsets.json").write_bytes(
        (json.dumps(all_offsets, indent=2, allow_nan=False) + "\n").encode()
    )
    out = pd.DataFrame(rows)
    out.to_csv(ROOT / "either_comparison.csv", lineterminator="\n", index=False)
    print(out[out.scope.isin(["ALL", "NOVEMBER_ONWARD"])].to_string(index=False))
