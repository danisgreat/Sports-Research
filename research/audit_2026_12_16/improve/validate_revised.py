"""Replay the same contracts under the revised distributions and compare choices."""

import json
from hashlib import sha256

import numpy as np
import pandas as pd
from scipy.stats import binomtest
from threadpoolctl import threadpool_limits

from ..actual.projection import HERE as OLD
from . import joint, revised
from .competition import RELEASE
from .train import HERE

KEY = ["card", "label1", "side1", "label2", "side2"]
SIDES = ["card", "label", "side"]
PROBS = ["p1", "p2", "both_p"]
FREEZE = "2026-11-01"
MODEL = RELEASE / "joint.json"


def rescore(sides):
    for card, g in sides.groupby("card", sort=False):
        r = g.iloc[0]
        lines = list(
            g[["label", "metric", "side", "line", "contract"]].itertuples(
                index=False, name=None
            )
        )
        yield revised.forecast(card, r.cohort, r.lane, r.group, r.a, r.b, r.date, lines)


def mix_weights(earlier):
    """Score paired forecasts on earlier fixtures, weighting each fixture equally."""
    past = earlier[earlier.settled]
    w = 1 / past.groupby("card").card.transform("size").to_numpy()
    p = past.both_p.to_numpy()
    delta = past.both_p_new.to_numpy() - p
    residual = past.both.to_numpy() - p
    # Eight equivalent observations centred on the equal-weight forecast.
    penalty = 8 * 0.10**2
    return float(
        np.clip(
            (np.dot(w * delta, residual) + 0.5 * penalty)
            / (np.dot(w, delta**2) + penalty),
            0,
            1,
        )
    )


def blend(d):
    d = d.copy()
    weights = {}
    for month, part in d.groupby(d.date.str[:7]):
        cutoff = min(month + "-01", FREEZE)
        earlier = d[d.cohort.eq("HISTORICAL") & d.available.lt(cutoff)]
        # Earlier months have already been visited. Work with original inputs.
        weight = mix_weights(earlier.assign(**{p: earlier[p + "_base"] for p in PROBS}))
        weights[month] = weight
        for p in PROBS:
            d.loc[part.index, p] = part[p] + weight * (part[p + "_new"] - part[p])
    return d.drop(
        columns=[p + version for p in PROBS for version in ["_base", "_new"]]
    ), weights


def calibrated(d):
    d = d.copy()
    d["adjusted"] = np.nan
    monthly = {}
    for month, part in d.groupby(d.date.str[:7]):
        cutoff = min(month + "-01", FREEZE)
        prev = d[d.cohort.eq("HISTORICAL") & d.available.lt(cutoff)]
        assert not set(prev.card) & set(part.card)
        coef = joint.fit(prev[prev.settled])
        shift = joint.correction(prev)
        d.loc[part.index, "adjusted"] = joint.apply(part, coef)
        d.loc[part.index, "shift"] = shift
        monthly[month] = {
            "coef": coef.tolist(),
            "shift": shift,
            "cards": prev.card.nunique(),
        }
    return d, monthly


def select(d):
    p = d.loc[d.groupby("card").adjusted.idxmax()].copy()
    p["prob"] = joint.shrink(p.adjusted, p.p1, p.p2, p["shift"])
    p["brier"] = (p.prob - p.both) ** 2
    return p


def summarize(a, b):
    rows = []
    for scope, q in [
        ("ALL", b),
        ("NOVEMBER_ONWARD", b[b.date >= FREEZE]),
        *b.groupby("lane"),
    ]:
        s = a.set_index("card").reindex(q.card)
        q = q.set_index("card")
        m = s.decisive & q.decisive
        diff = q.loc[m, "both"] - s.loc[m, "both"]
        gains, losses = int(diff.gt(0).sum()), int(diff.lt(0).sum())
        settled = s.settled & q.settled
        rows.append(
            {
                "scope": scope,
                "cards": len(q),
                "matched_binary": int(m.sum()),
                "before_both": int(s.loc[m, "both"].sum()),
                "after_both": int(q.loc[m, "both"].sum()),
                "matched_settled": int(settled.sum()),
                "before_brier": s.loc[settled, "brier"].mean(),
                "after_brier": q.loc[settled, "brier"].mean(),
                "gains": gains,
                "losses": losses,
                "paired_p": binomtest(gains, gains + losses).pvalue
                if gains + losses
                else 1,
            }
        )
    return pd.DataFrame(rows)


def compare_market(selections, weights):
    from .compare import market

    prior = pd.read_csv(HERE / "sides.csv")
    latest = pd.read_csv(RELEASE / "revised_sides.csv")
    sides = latest.merge(
        prior[SIDES + ["p", "push"]],
        on=SIDES,
        suffixes=("", "_base"),
        validate="one_to_one",
    )
    assert len(sides) == len(latest)
    weight = sides.date.str[:7].map(weights)
    for col in ["p", "push"]:
        sides[col] = sides[col + "_base"] + weight * (sides[col] - sides[col + "_base"])
    blended = RELEASE / "blended_sides.csv"
    sides.drop(columns=["p_base", "push_base"]).to_csv(blended, index=False)
    for name, group in selections.groupby("model"):
        market(
            group.set_index("card"),
            sides_path=blended if name == "blend" else RELEASE / "revised_sides.csv",
            output=RELEASE / f"{name}_market.csv",
        )


def load_new(sides):
    all_pairs, all_sides = [], []
    for i, (s, p) in enumerate(rescore(sides)):
        if i % 100 == 0:
            print(i, flush=True)
        all_pairs.extend(p)
        all_sides.extend(s)
    pd.DataFrame(all_sides).to_csv(RELEASE / "revised_sides.csv", index=False)
    pd.DataFrame(all_pairs).to_csv(RELEASE / "revised_candidates.csv", index=False)


def run(refresh=True):
    baseline = pd.read_csv(HERE / "graded_candidates.csv")
    if refresh:
        sides = pd.read_csv(HERE / "sides.csv")
        load_new(sides[sides.card.isin(baseline.card)])
    after = pd.read_csv(RELEASE / "revised_candidates.csv")
    d = baseline.drop(columns=["adjusted", "shift", "sum"]).merge(
        after[KEY + PROBS],
        on=KEY,
        how="outer",
        suffixes=("", "_new"),
        validate="one_to_one",
        indicator=True,
    )
    assert d._merge.eq("both").all(), d.loc[d._merge.ne("both"), KEY]
    d = d.drop(columns="_merge")
    for p in PROBS:
        d[p + "_base"] = d[p]
    blended, weights = blend(d)
    revised_rows = d.assign(**{p: d[p + "_new"] for p in PROBS}).drop(
        columns=[p + version for p in PROBS for version in ["_base", "_new"]]
    )
    old = pd.read_csv(HERE / "top_two.csv")
    fixed = pd.read_csv(OLD / "history_forecasts.csv")
    original = pd.read_csv(OLD / "max_joint_unique.csv")
    original["settled"] = (
        original[["grade1", "grade2"]].isin(["WIN", "LOSS", "PUSH"]).all(axis=1)
    )
    original["brier"] = (original.both_p - original.both) ** 2
    all_results, all_fixed, selections = [], [], []
    model_specs = {}
    for name, forecasts in [("competition", revised_rows), ("blend", blended)]:
        forecasts, specs = calibrated(forecasts)
        for month in specs:
            specs[month]["weight"] = weights[month] if name == "blend" else 1.0
        model_specs[name] = specs
        picked = select(forecasts)
        selections.append(picked.assign(model=name))
        all_results.append(summarize(old, picked).assign(model=name))
        # Restrict the revised selector to exactly the original eligible contracts.
        on_original = forecasts[
            forecasts.card.isin(original.card)
            & (
                forecasts.cohort.ne("HISTORICAL")
                | (
                    forecasts.label1.isin(fixed.label)
                    & forecasts.label2.isin(fixed.label)
                )
            )
        ]
        all_fixed.append(summarize(original, select(on_original)).assign(model=name))
    pd.concat(all_fixed).to_csv(RELEASE / "original_fixed_lines.csv", index=False)
    result = pd.concat(all_results)
    result.to_csv(RELEASE / "actual_line_validation.csv", index=False)
    picks = pd.concat(selections)
    picks.to_csv(RELEASE / "top_two.csv", index=False)
    compare_market(picks, weights)
    MODEL.write_text(json.dumps(model_specs, sort_keys=True, indent=2))
    print(result.to_string(index=False))
    print(
        "published forecast hashes",
        {
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in [
                MODEL,
                RELEASE / "revised_candidates.csv",
                RELEASE / "top_two.csv",
            ]
        },
    )


if __name__ == "__main__":
    import sys

    with threadpool_limits(1):
        run("--reuse" not in sys.argv)
