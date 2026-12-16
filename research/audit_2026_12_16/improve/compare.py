"""Post-selection diagnostics. Prices are read only in market()."""

import numpy as np
import pandas as pd
from scipy.stats import binomtest

from ..actual.projection import HERE as OLD
from .train import HERE


def market(selection, *, sides_path=HERE / "sides.csv", output=HERE / "market.csv"):
    bm = pd.read_csv(OLD / "benchmark_sides.csv")
    sides = pd.read_csv(sides_path)
    z = bm.merge(
        sides,
        left_on=["card", "label", "side_y"],
        right_on=["card", "label", "side"],
        validate="many_to_one",
    )
    assert len(z) == len(bm)
    out = []
    for (k, t, l), b in z.groupby(["card", "timing", "label"]):
        m = b.loc[b.market.idxmax()]
        pick = selection.loc[k]
        side = (
            pick.side1 if pick.label1 == l else pick.side2 if pick.label2 == l else None
        )
        if side is None:
            continue
        x = b[b.side == side].iloc[0]
        out.append(
            {
                "card": k,
                "timing": t,
                "label": l,
                "model": x.side,
                "market": m.side if m.market > 0.5000001 else "TIE",
                "model_hit": x.won,
                "market_hit": m.won if m.market > 0.5000001 else np.nan,
                "model_brier": (x.p - x.won) ** 2,
                "market_brier": (x.market - x.won) ** 2,
                "source": m.source,
            }
        )
    o = pd.DataFrame(out)
    o.to_csv(output, index=False)
    print(
        o.groupby("timing").agg(
            n=("model", "size"),
            wins=("model_hit", "sum"),
            market=("market_hit", "sum"),
            comparable=("market_hit", "count"),
            brier=("model_brier", "mean"),
            market_brier=("market_brier", "mean"),
        )
    )
    print(
        o.dropna()
        .groupby(["timing", "card"])
        .filter(lambda s: len(s) == 2)
        .groupby(["timing", "card"])[["model_hit", "market_hit"]]
        .min()
        .groupby(level=0)
        .agg(["sum", "size"])
    )


def run():
    q = pd.read_csv(HERE / "selections.csv")
    j = q[q.rule == "JOINT"].set_index("card")
    adjusted = q[q.rule == "CALIBRATED"].set_index("card")
    market(adjusted)
    o = pd.read_csv(OLD / "max_joint_unique.csv").set_index("card")
    base = pd.read_csv(OLD / "history_forecasts.csv")
    d = pd.read_csv(HERE / "graded_candidates.csv")
    pool = d[
        d.card.isin(o.index)
        & (
            (d.label1.isin(base.label) & d.label2.isin(base.label))
            | d.cohort.ne("HISTORICAL")
        )
    ]
    replay = pool.loc[pool.groupby("card").both_p.idxmax()].set_index("card")
    assert set(replay.index) == set(o.index), set(o.index) - set(replay.index)
    replay.to_csv(HERE / "fixed_lines.csv")
    stats = []
    for name, c, t in [
        ("original_fixed", o, replay),
        (
            "original_fixed_adjusted",
            o,
            pool.loc[pool.groupby("card").adjusted.idxmax()].set_index("card"),
        ),
        (
            "adjusted_vs_individual",
            q[q.rule == "INDIVIDUAL"].set_index("card"),
            adjusted,
        ),
        ("original_expanded", o, j),
        ("marginal", q[q.rule == "INDIVIDUAL"].set_index("card"), j),
        ("probability_correction", j, q[q.rule == "CALIBRATED"].set_index("card")),
    ]:
        w = c[c.decisive][["both"]].join(
            t[t.decisive][["both", "date"]], how="inner", rsuffix="_new"
        )
        for scope, v in [("all", w), ("from_nov", w[w.date >= "2026-11-01"])]:
            a = int((v.both_new > v.both).sum())
            b = int((v.both_new < v.both).sum())
            stats.append(
                {
                    "comparison": name,
                    "scope": scope,
                    "n": len(v),
                    "before": v.both.sum(),
                    "after": v.both_new.sum(),
                    "gains": a,
                    "losses": b,
                    "paired_p": binomtest(a, a + b).pvalue if a + b else 1,
                }
            )
    x = pd.DataFrame(stats)
    print(x.to_string(index=False))
    x.to_csv(HERE / "paired.csv", index=False)
    f = pd.read_csv(HERE / "ledger.csv", keep_default_na=False)
    f = f[f.old == "NO_UNIQUE_MODEL_JOIN"].copy()
    f["link"] = np.select(
        [f.status.eq("NO_CONTRACT"), f.game_id.ne(""), f.date.ne("")],
        ["ADMIN", "OBSERVATION", "SCHEDULE"],
        "HOLD",
    )
    assert len(f) == 432 and f.card.is_unique
    print(pd.crosstab(f.link, f.status))
    f.to_csv(HERE / "recovery.csv", index=False)


if __name__ == "__main__":
    run()
