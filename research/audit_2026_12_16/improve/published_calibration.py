"""Update probability estimates while preserving published pair selection."""

import json

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

from .competition import RELEASE
from .train import HERE

KEY = ["card", "label1", "side1", "label2", "side2"]
FREEZE = "2026-11-01"


def logits(x):
    return logit(np.clip(x, 0.001, 0.999))


def features(published, raw, revised):
    return np.stack(
        [
            np.ones_like(published),
            logits(published) + 0.8,
            logits(revised) - logits(raw),
        ],
        axis=-1,
    )


def adjust(pub, raw, rev, p1, p2, beta):
    p = expit(logits(pub) + features(pub, raw, rev) @ beta)
    return np.clip(p, np.maximum(0, p1 + p2 - 1), np.minimum(p1, p2))


def fit(d):
    x = features(d.prob.to_numpy(), d.both_p.to_numpy(), d.both_p_new.to_numpy())
    y = d.both.to_numpy()
    base = logits(d.prob.to_numpy())
    penalty = np.array([28.0, 45.0, 40.0])

    def objective(beta):
        z = base + x @ beta
        return (
            np.sum(np.logaddexp(0, z) - y * z) + 0.5 * np.dot(penalty, beta**2),
            x.T @ (expit(z) - y) + penalty * beta,
        )

    result = minimize(objective, np.zeros(3), jac=True, method="L-BFGS-B")
    if not result.success:
        raise RuntimeError(result.message)
    return result.x


def run():
    old = pd.read_csv(HERE / "top_two.csv")
    new = pd.read_csv(RELEASE / "revised_candidates.csv")
    d = old.merge(
        new[KEY + ["both_p"]], on=KEY, suffixes=("", "_new"), validate="one_to_one"
    )
    assert len(d) == len(old)
    spec = {}
    for month, q in d.groupby(d.date.str[:7]):
        cut = min(month + "-01", FREEZE)
        train = d[d.available.lt(cut) & d.settled & d.cohort.eq("HISTORICAL")]
        assert not set(q.card) & set(train.card)
        beta = fit(train)
        spec[month] = {"coef": beta.tolist(), "cards": len(train), "cut": cut}
        d.loc[q.index, "updated_probability"] = adjust(
            q.prob, q.both_p, q.both_p_new, q.p1, q.p2, beta
        )
    d["updated_brier"] = (d.updated_probability - d.both) ** 2
    d[
        KEY
        + [
            "lane",
            "date",
            "prob",
            "updated_probability",
            "both",
            "settled",
            "decisive",
            "brier",
            "updated_brier",
        ]
    ].to_csv(RELEASE / "published_pair_calibration.csv", index=False)
    (RELEASE / "published_pair_calibration.json").write_text(json.dumps(spec, indent=2))
    for part in (d[d.settled], d[d.settled & d.date.ge(FREEZE)]):
        print(
            len(part),
            part[["brier", "updated_brier", "prob", "updated_probability", "both"]]
            .mean()
            .to_dict(),
        )


if __name__ == "__main__":
    run()
