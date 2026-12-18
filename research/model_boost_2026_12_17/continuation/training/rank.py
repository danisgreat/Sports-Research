"""Price-free pair training using grouped observations and embargoed time folds."""

import json
from collections import Counter
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from .. import evaluate as ev
from ..refit import CUT, STORE
from ..selection import FREEZE, adjust, fit_shift, smooth

ROOT = Path(__file__).resolve().parent
PRIVATE = STORE.parent / "training"
EMBARGO = 21
START = "2026-07-01"
MONTHS = [f"2026-{n:02d}-01" for n in range(7, 12)]
RIDGE = 12.0


@lru_cache(None)
def ensemble_table(lane):
    d = pd.read_parquet(PRIVATE / f"{lane}.parquet")
    if not (d.day.lt(d.known) & d.known.le(CUT.toordinal())).all():
        raise ValueError("Illegal availability in ensemble history")
    return d


def attributes(sport, basis, a, b, side_a, side_b, p1, p2):
    return {
        "sport": sport,
        "basis": basis,
        "axis1": a,
        "axis2": b,
        "side1": side_a,
        "side2": side_b,
        "p1": p1,
        "p2": p2,
    }


def extract():
    # An explicit allowlist separates grading from every feature calculation.
    book = pd.read_csv(
        ev.ROOT.parent / "book_lines/BOOK_LINES.csv", dtype=str, keep_default_na=False
    )
    ledger = (
        pd.read_csv(ev.OLD / "improve/ledger.csv", dtype=str, keep_default_na=False)
        .set_index("card")
        .to_dict("index")
    )
    keep = [
        "card_id",
        "sport",
        "game_key",
        "date",
        "date_basis",
        "home",
        "away",
        "competition",
        "endpoint",
        "family",
        "line",
        "side",
        "subject",
        "period",
        "contract",
        "synthetic_side",
    ]
    lines, pairs = [], []
    for card, q in book[keep].groupby("card_id"):
        rows, candidates = ev.run_card(
            q, ledger.get(card, {}), history_table=ensemble_table
        )
        lines.extend(rows)
        by_id = {x["row_id"]: x for x in rows}
        for pair in candidates:
            x, y = (by_id[pair[k]] for k in ("first", "second"))
            if x["last_known"] > pair["date"] or y["last_known"] > pair["date"]:
                raise ValueError("Future observation")
            pair.update(
                attributes(
                    x["sport"],
                    x["status"],
                    x["axis"],
                    y["axis"],
                    x["side"],
                    y["side"],
                    x["p"],
                    y["p"],
                )
            )
            pair["last_known"] = x["last_known"]
            pairs.append(pair)
    replay = pd.DataFrame(lines).set_index("row_id").sort_index()
    if not replay.index.equals(book.index):
        raise ValueError("Incomplete replay")
    replay.to_csv(ROOT / "lines.csv", lineterminator="\n")
    graded = ev.grade(pd.DataFrame(pairs), book).reset_index()
    graded.to_csv(PRIVATE / "candidates.csv", index=False, lineterminator="\n")
    return graded


def features(r):
    # Symmetric features. Selecting the same pair in either order has identical utility.
    sport = r.sport
    prior = float(r.basis not in {"TEAM_REPLAY", "TEAM_REFIT"})
    mean = r.p1 + r.p2 - 1
    dependence = 4 * (r.p_both - r.p1 * r.p2)
    vals = Counter(
        {
            "bias": 1.0,
            "prior": prior,
            "strength": mean,
            "difference": abs(r.p1 - r.p2),
            "dependence": dependence,
            "high": max(0.0, r.p_either - 0.85) * 5,
            "sport/" + sport: 0.65,
            "strength/" + sport: 0.75 * mean,
            "prior_strength": prior * mean,
        }
    )
    for axis, side in ((r.axis1, r.side1), (r.axis2, r.side2)):
        direction = {"HOME": 1, "AWAY": -1, "OVER": 1, "UNDER": -1}[side]
        vals["axis/" + axis] += 0.4
        vals["direction/" + axis] += 0.5 * direction
        vals[f"direction/{sport}/{axis}"] += 0.5 * direction
    return dict(vals)


def design(frame, names=None):
    rows = [features(r) for r in frame.itertuples()]
    if names is None:
        names = sorted(set().union(*(r.keys() for r in rows)))
    return np.asarray([[r.get(k, 0.0) for k in names] for r in rows], float).reshape(
        len(rows), len(names)
    ), names


def raw(frame):
    either, both = smooth(frame.p_either.to_numpy(float), frame.p_both.to_numpy(float))
    return either, both / either


def train_offset(x, p, y, weights):
    # Penalized logistic residuals relative to the score distribution.
    b = np.zeros(x.shape[1])
    for _ in range(25):
        estimate = adjust(p, x @ b)
        gradient = x.T @ (weights * (y - estimate)) - RIDGE * b
        info = (x.T * (weights * estimate * (1 - estimate))) @ x + RIDGE * np.eye(
            len(b)
        )
        delta = np.linalg.solve(info, gradient)
        b += delta
        if np.linalg.norm(delta) < 1e-9:
            break
    return b.tolist()


def matured(frame, cut):
    limit = str(date.fromisoformat(cut) - timedelta(days=EMBARGO))
    return frame[frame.date.le(limit) & frame.settled].copy()


def mix_weights(candidates, cut):
    # Shrink each sport toward a pooled estimate of out-of-period performance.
    # Each fixture receives the same total weight, across all its candidate pairs.
    if candidates.empty:
        return {"pooled": 0.0}
    past = matured(candidates, cut)
    if past.empty:
        return {"pooled": 0.0}
    p, _ = raw(past)
    delta = past.learned.to_numpy() - p
    weight = 1 / past.groupby("game_key").game_key.transform("size").to_numpy()
    past["cross"] = weight * delta * (past.either.to_numpy() - p)
    past["norm"] = weight * delta**2
    pooled = float(np.clip(past.cross.sum() / (past.norm.sum() + 0.01), 0, 1))
    return {
        "pooled": pooled,
        **{
            key: float(
                np.clip((q.cross.sum() + 0.1 * pooled) / (q.norm.sum() + 0.1), 0, 1)
            )
            for key, q in past.groupby("sport")
        },
    }


def reliability(p, y):
    # Shrink log odds relative to the neutral 75% reference for two fair
    # independent decisions. The fitted correction must preserve ordering.
    z = np.log(p / (1 - p)) - np.log(3.0)
    x = np.column_stack([np.ones(len(p)), z])
    intercept, delta = train_offset(x, p.to_numpy(), y.to_numpy(), np.ones(len(p)))
    return intercept, max(-0.95, min(0.0, delta))


def fit(frame, cut, previous, prior_candidates=None):
    if cut > str(CUT):
        raise ValueError("cutoff")
    q = matured(frame, cut)
    x, names = design(q)
    # Each game contributes one unit, even if many pair permutations are logged.
    w = 1 / q.groupby("game_key").game_key.transform("size").to_numpy(float)
    p, c = raw(q)
    hit = q.either.to_numpy(float)
    # Calibrate selection bias using predictions made before each previous label.
    old = matured(previous, cut) if len(previous) else None
    a = b = delta = 0.0
    if old is not None and len(old):
        a, delta = reliability(old.model_either, old.either)
        wins = old[old.either.eq(1)]
        b = fit_shift(wins.model_conditional, wins.both)
    beta = train_offset(x, p, hit, w)
    expected = adjust(p, x @ beta)
    precision = (x.T * (w * expected * (1 - expected))) @ x + RIDGE * np.eye(len(names))
    return {
        "covariance": np.linalg.inv(precision).tolist(),
        "as_of": cut,
        "through": str(date.fromisoformat(cut) - timedelta(days=EMBARGO)),
        "training_games": q.game_key.nunique(),
        "training_pairs": len(q),
        "calibration_games": 0 if old is None else len(old),
        "mix": mix_weights(prior_candidates, cut)
        if prior_candidates is not None
        else {"pooled": 1.0},
        "features": names,
        "either": beta,
        "conditional": train_offset(x, c, q.both.to_numpy(float), w * hit),
        "bias_either": a,
        "slope_adjustment": delta,
        "bias_conditional": b,
    }


def score(q, spec):
    x, _ = design(q, spec["features"])
    p, c = raw(q)
    a = adjust(p, x @ np.asarray(spec["either"], float))
    b = adjust(c, x @ np.asarray(spec["conditional"], float))
    weight = q.sport.map(spec["mix"]).fillna(spec["mix"]["pooled"]).to_numpy(float)
    blended = (1 - weight) * p + weight * a
    b = ((1 - weight) * p * c + weight * a * b) / blended
    z = np.log(blended / (1 - blended)) - np.log(3.0)
    e = adjust(blended, spec["bias_either"] + spec["slope_adjustment"] * z)
    return q.assign(
        learned=a,
        mix=weight,
        model_either=blended,
        model_conditional=b,
        calibrated_either=e,
        calibrated_both=e * adjust(b, spec["bias_conditional"]),
        calibration_games=spec["calibration_games"],
        training_games=spec["training_games"],
        trained_through=spec["through"],
        fit_date=spec["as_of"],
    )


def choose(s, spec):
    # Use stable input order to break exact ties, including at live inference.
    d = s.reset_index(drop=True)

    def top(a, b):
        return (
            d.sort_values([a, b], ascending=False, kind="stable")
            .drop_duplicates("game_key")
            .set_index("game_key", drop=False)
        )

    raw_top = top("p_either", "p_both")
    learned = top("calibrated_either", "calibrated_both").loc[raw_top.index]
    if spec["policy"] == "raw":
        return raw_top.reset_index(drop=True)
    if spec["policy"] != "guarded" or not spec["features"]:
        return learned.reset_index(drop=True)
    x, _ = design(learned, spec["features"])
    y, _ = design(raw_top, spec["features"])
    # Approximate posterior SD of the difference in corrected log odds.
    delta = x - y
    sd = np.sqrt(
        np.maximum(
            0.0, np.sum((delta @ np.asarray(spec["covariance"])) * delta, axis=1)
        )
    )

    def logit(p):
        return np.log(p) - np.log1p(-p)

    gap = logit(learned.model_either) - logit(raw_top.model_either)
    keep = gap.to_numpy() > sd
    out = (
        pd.concat([learned[keep], raw_top[~keep]])
        .loc[raw_top.index]
        .reset_index(drop=True)
    )
    return out.assign(override=keep, logit_gap=gap.to_numpy(), logit_sd=sd)


def train(frame, *, policy="guarded"):
    adaptive = policy == "adaptive"
    if (
        not frame.date.between(START, str(CUT), inclusive="left").all()
        or frame.groupby("game_key").date.nunique().max() != 1
    ):
        raise ValueError("Unexpected game window")
    prev = pd.DataFrame()
    fits = {}
    prior = pd.DataFrame() if adaptive else None
    for cut in MONTHS:
        fits[cut] = fit(frame, cut, prev, prior)
        fits[cut]["policy"] = policy
        q = frame[
            frame.date.ge(cut) & ((frame.date.str[:7] == cut[:7]) | (cut == FREEZE))
        ]
        if q.empty:
            continue
        scored = score(q, fits[cut])
        if adaptive:
            prior = pd.concat([prior, scored], ignore_index=True)
        chosen = choose(scored, fits[cut])
        prev = pd.concat([prev, chosen], ignore_index=True)
    if (
        prev.game_key.nunique() != frame.game_key.nunique()
        or prev.game_key.duplicated().any()
    ):
        raise ValueError("Missing or repeated games")
    # Only usable on and after the cutoff, never applied to this replay.
    fits[str(CUT)] = fit(frame, str(CUT), prev, prior)
    fits[str(CUT)]["policy"] = policy
    return prev, fits


def live(candidates, day):
    if not candidates:
        return None
    dt = str(day)
    if dt < START:
        # Before any training pairs, use the uncorrected score ensemble.
        top = max(candidates, key=lambda r: (r["p_either"], r["p_both"]))
        return {
            **top,
            "calibrated_either": top["p_either"],
            "calibrated_both": top["p_both"],
            "training_games": 0,
            "calibration_games": 0,
            "trained_through": None,
            "fit_date": None,
        }
    specs = json.loads((ROOT / "ranker.json").read_text(encoding="utf8"))
    spec = specs[max(dt0 for dt0 in specs if dt0 <= dt)]
    d = score(pd.DataFrame(candidates).assign(game_key="request"), spec)
    top = choose(d, spec).iloc[0]
    return {
        k: top[k].item() if isinstance(top[k], np.generic) else top[k]
        for k in (
            "first",
            "second",
            "p_either",
            "p_both",
            "calibrated_either",
            "calibrated_both",
            "calibration_games",
            "training_games",
            "trained_through",
            "fit_date",
        )
    }


def comparison(frame):
    rows = []
    for policy in ("raw", "learned", "adaptive", "guarded"):
        q, _ = train(frame, policy=policy)
        for name, x in (("ALL", q), ("NOVEMBER_ONWARD", q[q.date >= FREEZE])):
            x = x[x.settled]
            rows.append(
                {
                    "policy": policy,
                    "scope": name,
                    "games": len(x),
                    "either": int(x.either.sum()),
                    "both": int(x.both.sum()),
                    "brier": ((x.calibrated_either - x.either) ** 2).mean(),
                    "average_probability": x.calibrated_either.mean(),
                }
            )
    pd.DataFrame(rows).to_csv(ROOT / "comparison.csv", index=False, lineterminator="\n")
    return pd.DataFrame(rows)


def main():
    with threadpool_limits(1):
        frame = extract()
        comparison(frame)
        prev, fits = train(frame)
    prev.to_csv(ROOT / "predictions.csv", index=False, lineterminator="\n")
    (ROOT / "ranker.json").write_bytes(
        (json.dumps(fits, indent=2, allow_nan=False) + "\n").encode()
    )
    print("Candidate pairs", len(frame), "games", len(prev))
    print(
        prev[prev.settled]
        .groupby("fit_date")
        .agg(
            games=("card", "size"),
            either=("either", "sum"),
            both=("both", "sum"),
            probability=("calibrated_either", "mean"),
        )
    )
    print("Future training games", fits[str(CUT)]["training_games"])


if __name__ == "__main__":
    main()
