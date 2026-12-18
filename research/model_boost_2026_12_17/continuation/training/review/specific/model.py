"""Fit joint outcomes and recalibrate the selected pair with earlier games only."""

import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit, softmax
from threadpoolctl import threadpool_limits

from ...rank import FREEZE, MONTHS, START
from .. import joint as base
from .extract import CUT, PRIVATE, ROOT

PROFILES = (
    "joint",
    "direction",
    "local",
    "pooled",
    "binary",
    "brier",
    "hybrid",
    "binary_joint",
)
PRIMARY = "binary"


def covariates(q, sports, conditional):
    # A uniform draw over the supplied eligible pairs provides a game-specific
    # reference. Overlapping contracts can have a much higher floor than 75%.
    raw = q.model_conditional if conditional else q.model_either
    center = q.menu_conditional if conditional else q.menu_either
    edge = logit(raw.to_numpy(float)) - logit(center.to_numpy(float))
    edge = np.clip(edge, -2, 2)
    structural = logit(center.to_numpy(float)) - logit(1 / 3 if conditional else 0.75)
    offset = logit(raw.to_numpy(float))
    if not conditional:
        offset = offset - 0.4 * edge
    local = (
        np.column_stack([q.sport.eq(s).to_numpy(float) for s in sports])
        if sports
        else np.empty((len(q), 0))
    )
    return offset, np.column_stack(
        [
            np.ones(len(q)),
            edge,
            np.clip(structural, -2, 2),
            local,
            local * edge[:, None],
        ]
    )


def calibrate(q, conditional=False):
    if conditional and len(q):
        q = q[q.either.eq(1)]
    sports = sorted(q.sport.unique())
    ridge = np.array([5.0, 8.0, 5.0] + [2.0] * len(sports) + [6.0] * len(sports))
    beta = np.zeros(len(ridge))
    if len(q):
        offset, x = covariates(q, sports, conditional)
        y = (q.both if conditional else q.either).to_numpy(float)
        for _ in range(30):
            f = expit(offset + x @ beta)
            step = np.linalg.solve(
                (x.T * (f * (1 - f))) @ x + np.diag(ridge), x.T @ (y - f) - ridge * beta
            )
            beta += step
            if np.linalg.norm(step) < 1e-10:
                break
        else:
            raise ArithmeticError("Calibration did not converge")
    return {
        "sports": sports,
        "counts": q.sport.value_counts().to_dict(),
        "beta": beta.tolist(),
    }


def train(q, common, profile):
    if q.empty or profile in ("joint", "direction", "local", "pooled"):
        return base.coefficients(q, common)
    logits, x = base.design(q, common)
    target = 1 - q.either.to_numpy(float)
    w = 1 / q.groupby("game_key").game_key.transform("size").to_numpy(float)

    def objective(b):
        p = softmax(logits + x @ b, axis=1)
        miss = p[:, 0]
        # Gradient of log odds of 00 vs all cells with at least one winner.
        d = x[:, 0, :] - np.einsum("nc,nck->nk", p[:, 1:], x[:, 1:, :]) / (
            1 - miss[:, None]
        )
        residual = miss - target
        if profile == "brier":
            loss = 2 * residual**2
            grad = 4 * residual * miss * (1 - miss)
        else:
            loss = -np.log(np.where(target, miss, 1 - miss))
            grad = residual
        return w @ loss + 0.5 * base.PENALTY * (b @ b), (
            w * grad
        ) @ d + base.PENALTY * b

    result = minimize(
        objective,
        np.zeros(x.shape[-1]),
        jac=True,
        method="L-BFGS-B",
        options={"ftol": 1e-13},
    )
    if not result.success or not np.isfinite(result.x).all():
        raise ArithmeticError(result.message)
    if profile == "hybrid":
        return ((result.x + base.coefficients(q, common)) / 2).tolist()
    return result.x.tolist()


def fit(frame, history, cut, profile=PRIMARY):
    if profile not in PROFILES:
        raise ValueError("Unknown profile")
    q = base.past(frame, cut)
    prev = base.past(history, cut) if len(history) else history
    common = "joint" if profile in ("joint", "binary_joint") else "direction"
    return {
        "profile": profile,
        "common": common,
        "as_of": cut,
        "through": str(date.fromisoformat(cut) - timedelta(days=base.EMBARGO)),
        "games": q.game_key.nunique(),
        "pairs": len(q),
        "calibration_games": len(prev),
        "beta": train(q, common, profile),
        "local": {s: base.coefficients(z, common) for s, z in q.groupby("sport")}
        if profile in ("local", "pooled")
        else {},
        "any": calibrate(prev),
        "conditional": calibrate(prev, True),
    }


def score(q, spec):
    logits, x = base.design(q, spec["common"])
    common = np.array(spec["beta"])
    coeff = np.tile(common, (len(q), 1))
    for sport, local in spec["local"].items():
        coeff[q.sport.eq(sport)] = (
            local if spec["profile"] == "local" else (common + local) / 2
        )
    prob = softmax(logits + np.einsum("nck,nk->nc", x, coeff), axis=1)
    hit = 1 - prob[:, 0]
    z = q.assign(model_either=hit, model_conditional=prob[:, 3] / hit)
    z["menu_either"] = z.groupby("game_key").model_either.transform("mean")
    z["menu_conditional"] = (
        z.assign(joint_mass=prob[:, 3]).groupby("game_key").joint_mass.transform("mean")
        / z.menu_either
    )

    def adjust(k):
        spec_k = spec[k]
        offset, x = covariates(z, spec_k["sports"], k == "conditional")
        return expit(offset + x @ np.array(spec_k["beta"]))

    either = adjust("any")
    both = either * adjust("conditional")
    if not ((both >= 0) & (both <= either) & (either <= 1)).all():
        raise ArithmeticError("Invalid adjusted probabilities")
    return z.assign(
        calibrated_either=either,
        calibrated_both=both,
        training_games=spec["games"],
        calibration_games=spec["calibration_games"],
        sport_games=z.sport.map(spec["any"]["counts"]).fillna(0).astype(int),
        fit_date=spec["as_of"],
        trained_through=spec["through"],
    )


def choose(q, spec):
    return (
        score(q, spec)
        .sort_values(
            ["calibrated_either", "calibrated_both"], ascending=False, kind="stable"
        )
        .drop_duplicates("game_key")
    )


def walk(frame, profile=PRIMARY):
    if (
        not frame.date.between(START, str(CUT), inclusive="left").all()
        or frame.groupby("game_key").date.nunique().max() != 1
    ):
        raise ValueError("Invalid game dates")
    selected = frame.iloc[:0].copy()
    fits = {}
    for cut in MONTHS:
        fits[cut] = fit(frame, selected, cut, profile)
        block = frame[
            frame.date.ge(cut) & ((frame.date.str[:7] == cut[:7]) | (cut == FREEZE))
        ]
        if len(block):
            picks = choose(block, fits[cut])
            selected = (
                pd.concat([selected, picks], ignore_index=True)
                if len(selected)
                else picks
            )
    if (
        selected.game_key.duplicated().any()
        or len(selected) != frame.game_key.nunique()
    ):
        raise ValueError("Missing or repeated fixture")
    fits[str(CUT)] = fit(frame, selected, str(CUT), profile)
    return selected, fits


def live(candidates, day):
    if not candidates:
        return None
    fits = json.loads((ROOT / "specific.json").read_text(encoding="utf8"))
    day = min(str(day), str(CUT))
    # The initial fit has no labels. It is also suitable for earlier replays.
    spec = fits[max((dt for dt in fits if dt <= day), default=START)]
    if day < START:
        spec = {**spec, "as_of": day, "through": None}
    row = choose(pd.DataFrame(candidates).assign(game_key="request"), spec).iloc[0]
    return {
        k: row[k].item() if isinstance(row[k], np.generic) else row[k]
        for k in (
            "first",
            "second",
            "p_either",
            "p_both",
            "calibrated_either",
            "calibrated_both",
            "training_games",
            "calibration_games",
            "sport_games",
            "fit_date",
            "trained_through",
        )
    }


def main():
    frame = pd.read_csv(
        PRIVATE / "candidates.csv", float_precision="round_trip", keep_default_na=False
    )
    results = []
    with threadpool_limits(1):
        for profile in PROFILES:
            picks, fits = walk(frame, profile)
            if profile == PRIMARY:
                picks.to_csv(ROOT / "predictions.csv", index=False, lineterminator="\n")
                (ROOT / "specific.json").write_bytes(
                    (json.dumps(fits, indent=2, allow_nan=False) + "\n").encode()
                )
            for scope, q in [
                ("ALL", picks),
                ("NOVEMBER_ONWARD", picks[picks.date >= FREEZE]),
            ]:
                z = q[q.settled]
                results.append(
                    {
                        "profile": profile,
                        "scope": scope,
                        "games": len(z),
                        "wins": z.either.sum(),
                        "both": z.both.sum(),
                        "misses": len(z) - z.either.sum(),
                        "forecast": z.calibrated_either.mean(),
                        "actual": z.either.mean(),
                        "sport_gap": (z.calibrated_either - z.either)
                        .groupby(z.sport)
                        .sum()
                        .abs()
                        .sum()
                        / len(z),
                        "brier": ((z.either - z.calibrated_either) ** 2).mean(),
                    }
                )
    out = pd.DataFrame(results)
    out.to_csv(ROOT / "profiles.csv", index=False, lineterminator="\n")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
