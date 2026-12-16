"""Cross-fit a regularized joint probability correction on earlier actual lines."""

import json

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit

from ..actual import score
from ..actual.projection import HERE as OLD
from ..actual.projection import read
from .train import CUT, HERE, STORE


def encode(d):
    p = d.both_p.to_numpy()
    a, b = d.p1.to_numpy(), d.p2.to_numpy()
    z = logit(np.clip(p, 0.001, 0.999))
    X = np.column_stack(
        [
            np.ones(len(p)),
            z + 0.8,
            4 * (p - a * b),
            abs(a - b),
            d.method.str.endswith("PRIOR"),
            d.lane.eq("baseball"),
            d.lane.eq("soccer"),
            d.lane.eq("basketball"),
        ]
    )
    return z, X


def fit(d):
    if d.empty:
        return np.zeros(8)
    z, x = encode(d)
    w = 1 / d.groupby("card").card.transform("size").to_numpy()
    y = d.both.to_numpy()
    penalty = np.array([4, 12, 12, 12, 16, 16, 16, 16])

    def f(t):
        h = z + x @ t
        return w @ (np.logaddexp(0, h) - h * y) + 0.5 * (penalty * t) @ t, x.T @ (
            w * (expit(h) - y)
        ) + penalty * t

    result = minimize(f, np.zeros(8), jac=True, method="L-BFGS-B")
    assert result.success
    return result.x


def apply(d, beta):
    z, x = encode(d)
    return np.clip(
        expit(z + x @ beta), np.maximum(0, d.p1 + d.p2 - 1), np.minimum(d.p1, d.p2)
    )


def correction(d):
    # Earlier monthly winners only. Select before checking that both legs settled.
    if d.empty:
        return 0.0
    picked = d.loc[d.groupby("card").adjusted.idxmax()]
    t = picked[picked.settled]
    if t.empty:
        return 0.0
    x = logit(t.adjusted.clip(0.001, 0.999).to_numpy())
    y = t.both.to_numpy()
    from scipy.optimize import brentq

    return brentq(lambda b: (expit(x + b) - y).sum() + 8 * b, -12, 12)


def shrink(p, a, b, offset):
    return np.clip(
        expit(logit(np.clip(p, 0.000001, 0.999999)) + offset),
        np.maximum(0, a + b - 1),
        np.minimum(a, b),
    )


def choose(pairs, *, directory=STORE):
    if not pairs:
        raise ValueError("No separate eligible axes")
    spec = json.loads((directory / "joint.json").read_text())
    beta = spec["coef"]
    prob = np.asarray(apply(pd.DataFrame(pairs), beta))
    ix = int(prob.argmax())
    return dict(
        pairs[ix],
        raw=pairs[ix]["both_p"],
        both_p=float(shrink(prob[ix], pairs[ix]["p1"], pairs[ix]["p2"], spec["shift"])),
    )


def grades(d):
    out = score.lookup()
    hist = {r["row_id"]: r["grade"] for r in read(OLD / "history/lines.csv")}
    for i in "12":
        d["grade" + i] = [
            hist[l] if k.startswith("P-") else out[k, l, s][0]
            for k, l, s in zip(d.card, d["label" + i], d["side" + i], strict=True)
        ]
    g = d[["grade1", "grade2"]]
    d["decisive"] = g.isin(["WIN", "LOSS"]).all(axis=1)
    d["settled"] = g.isin(["WIN", "LOSS", "PUSH"]).all(axis=1)
    d["both"] = g.eq("WIN").all(axis=1).astype(int).where(d.settled)
    return d


def run():
    d = pd.read_csv(HERE / "candidates.csv", dtype={"card": str})
    dup = set(pd.read_csv(OLD / "overlap.csv").register)
    d = d[~d.card.isin(dup)].copy()
    seen = {}
    drops = []
    for r in (
        d.drop_duplicates("card").sort_values("cohort", ascending=False).itertuples()
    ):
        key = (r.group, r.date, *sorted([r.a, r.b]))
        if key in seen:
            drops.append((r.card, seen[key]))
        else:
            seen[key] = r.card
    pd.DataFrame(drops, columns=["drop", "keep"]).to_csv(
        HERE / "duplicates.csv", index=False
    )
    d = grades(d[~d.card.isin([k for k, v in drops])].copy())
    d["available"] = pd.to_datetime(d.date) + pd.to_timedelta(
        np.where(d.lane == "tennis", 21, 3), unit="D"
    )

    # Hold November onward out of all calibration. Freeze before the evaluation period.
    def training(cut):
        return d[d.cohort.eq("HISTORICAL") & d.settled & (d.available < cut)]

    def earlier(cut):
        return d[d.cohort.eq("HISTORICAL") & (d.available < cut)]

    d["adjusted"] = np.nan
    fits = []
    for month, q in d.groupby(d.date.str[:7]):
        cut = min(month + "-01", "2026-11-01")
        tr = training(cut)
        assert not set(tr.card) & set(q.card)
        beta = fit(tr)
        shift = correction(earlier(cut))
        d.loc[q.index, "shift"] = shift
        fits.append(
            {
                "month": month,
                "cut": cut,
                "cards": tr.card.nunique(),
                "shift": shift,
                "coef": beta.tolist(),
            }
        )
        d.loc[q.index, "adjusted"] = apply(q, beta)
    (HERE / "calibration.json").write_text(json.dumps(fits, indent=2))
    (STORE / "joint.json").write_text(
        json.dumps(
            {
                "cut": str(CUT),
                "calibration_before": "2026-11-01",
                "shift": correction(earlier("2026-11-01")),
                "coef": fit(training("2026-11-01")).tolist(),
            }
        )
    )
    d["sum"] = d.p1 + d.p2
    d.to_csv(HERE / "graded_candidates.csv", index=False)
    rows = []
    old = pd.read_csv(OLD / "max_joint_unique.csv")
    for rule, field in [
        ("INDIVIDUAL", "sum"),
        ("JOINT", "both_p"),
        ("CALIBRATED", "adjusted"),
    ]:
        q = d.loc[d.groupby("card")[field].idxmax()].copy()
        q["prob"] = q.adjusted if field == "adjusted" else q.both_p
        if rule == "CALIBRATED":
            q["prob"] = shrink(q.adjusted, q.p1, q.p2, q["shift"])
        q["brier"] = (q.prob - q.both) ** 2
        q["rule"] = rule
        rows.append(q)
    allp = pd.concat(rows)
    allp.to_csv(HERE / "selections.csv", index=False)
    stats = []
    for scope, sub in [
        ("ALL", allp),
        ("LATE", allp[allp.date >= "2026-11-01"]),
        ("ORIGINAL", allp[allp.card.isin(old.card)]),
        ("NEW", allp[~allp.card.isin(old.card)]),
        *allp.groupby("lane"),
        *allp.groupby("cohort"),
        *allp.groupby("method"),
    ]:
        for rule, x in sub.groupby("rule"):
            y = x[x.settled]
            n = int(y.decisive.sum())
            h = int(y.both.sum())
            stats.append(
                {
                    "scope": scope,
                    "rule": rule,
                    "cards": len(x),
                    "settled": len(y),
                    "binary": n,
                    "both": h,
                    "rate": h / n if n else None,
                    "all_rate": y.both.mean(),
                    "mean_p": y.prob.mean(),
                    "brier": y.brier.mean(),
                }
            )
    report = pd.DataFrame(stats)
    report.to_csv(HERE / "summary.csv", index=False)
    print(report.head(12).to_string(index=False))
    print("missing", set(old.card) - set(d.card), "dups", drops)


if __name__ == "__main__":
    run()
