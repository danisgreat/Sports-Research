"""Join outcomes and prices only to previously saved projections."""

import hashlib

import numpy as np
import pandas as pd

from .projection import HERE, OUT, A, read


def lookup():
    outcomes = {}
    for x in read(A / "logs/markets.csv"):
        label = {
            "TOTAL_POINTS": "TOTAL",
            "TOTAL_GOALS": "TOTAL",
            "TOTAL_CORNERS": "CORNERS",
            "FIRST_HALF_GOALS": "HALF",
            "HANDICAP": "MARGIN",
        }[x["family"]]
        outcomes[x["fixture_id"], label, x["side"]] = (
            x["sporting_outcome"],
            x["market_id"],
        )
    homes = {
        r["fixture_id"]: r["home_team"] for r in read(A / "logs/supplemental_games.csv")
    }
    for x in read(A / "logs/supplemental_markets.csv"):
        if x["model_variant"] != "primary":
            continue
        k = x["fixture_id"]
        side = {"O": "OVER", "U": "UNDER"}.get(
            x["side"], "HOME" if x["participant_as_requested"] == homes[k] else "AWAY"
        )
        outcomes[k, x["label"], side] = (x["recomputed_grade"], x["outcome_id"])
    for x in read(HERE / "original/onechat_sides.csv"):
        outcomes[x["card_key"], x["label"], x["side"]] = (x["grade"], x["game_id"])
    for x in read(A / "settlement/nba_research_settlement.csv"):
        outcomes[
            x["event_id"], "L1", "HOME" if x["spread_team"] == "SAC" else "AWAY"
        ] = (x["spread_grade"], x["event_id"])
        outcomes[x["event_id"], "L2", x["total_direction"]] = (
            x["total_grade"],
            x["event_id"],
        )
    return outcomes


def grade():
    outcomes = lookup()
    x = pd.read_csv(HERE / "forecasts.csv", dtype={"card": str})
    y = pd.read_csv(HERE / "pairs.csv", dtype={"card": str})
    x["grade"], x["outcome_id"] = zip(
        *(outcomes[r.card, r.label, r.side] for r in x.itertuples()), strict=True
    )
    assert not x.duplicated(["card", "label", "side"]).any()
    for i in "12":
        y["grade" + i] = [
            outcomes[k, l, s][0]
            for k, l, s in zip(y.card, y["label" + i], y["side" + i], strict=True)
        ]
    y["hits"] = y[["grade1", "grade2"]].eq("WIN").sum(axis=1)
    y["decisive"] = y[["grade1", "grade2"]].isin(["WIN", "LOSS"]).all(axis=1)
    y["both"] = y.hits.eq(2).astype(int)
    y["joint_brier"] = (y.both_p - y.both) ** 2
    y["fitted"] = y.method.isin(["DEC15", "JAN_REBUILT", "JAN_REPLAY"])
    x.to_csv(HERE / "graded_sides.csv", index=False)
    y.to_csv(HERE / "graded_pairs.csv", index=False)
    rows = []
    for (cohort, rule), part in y.groupby(["cohort", "rule"]):
        for scope, df in [
            ("ALL", part),
            ("FITTED", part[part.fitted]),
            ("PRIOR", part[~part.fitted]),
            ("NON_CRICKET_FITTED", part[part.fitted & part.lane.ne("cricket")]),
        ]:
            if len(df):
                rows.append(
                    {
                        "cohort": cohort,
                        "rule": rule,
                        "scope": scope,
                        "n": len(df),
                        "both": df.both.sum(),
                        "one": ((df.hits == 1) & df.decisive).sum(),
                        "neither": ((df.hits == 0) & df.decisive).sum(),
                        "nonbinary": (~df.decisive).sum(),
                        "hit_rate": df.both.mean(),
                        "expected": df.both_p.mean(),
                        "brier": df.joint_brier.mean(),
                    }
                )
    print(pd.DataFrame(rows).query('rule=="TOP_TWO"').round(4).to_string(index=False))
    pd.DataFrame(rows).to_csv(HERE / "summary.csv", index=False)
    return x, y


def compare(x, y):
    prices = pd.read_csv(OUT.parents[1] / "actual/market/prices.csv")
    prices = prices[
        prices.p_normalized.notna() & prices.timing.ne("INTERMEDIATE")
    ].copy()
    p = prices.merge(
        x[x.cohort.eq("ZIP")][
            ["outcome_id", "label", "p", "push", "grade", "side", "card", "contract"]
        ],
        on="outcome_id",
        validate="m:1",
    )
    assert (
        (p.grade_x == p.grade_y).all()
        and (p.side_x == p.side_y).all()
        and (p.card == p.fixture_id).all()
    )
    p["model"] = p.p / (1 - p.push)
    p["won"] = p.grade_y.eq("WIN").astype(int)
    assert p.grade_y.isin(["WIN", "LOSS"]).all()
    timed = p[p.timing.ne("UNTIMED_COMPARISON")]
    assert (
        pd.to_datetime(timed.timestamp, utc=True)
        < pd.to_datetime(timed.scheduled, utc=True)
    ).all()
    z = p.groupby(
        ["card", "timing", "label", "side_y", "contract", "family"], as_index=False
    ).agg(
        books=("book", "nunique"),
        market=("p_normalized", "mean"),
        model=("model", "first"),
        won=("won", "first"),
        source=("source", "first"),
    )
    z["model_brier"] = (z.model - z.won) ** 2
    z["market_brier"] = (z.market - z.won) ** 2
    z.to_csv(HERE / "benchmark_sides.csv", index=False)
    stats = []
    selected = y[y.rule.eq("TOP_TWO")].set_index("card")
    for (card, timing, label), part in z.groupby(["card", "timing", "label"]):
        assert (
            len(part) == 2
            and np.isclose(part.market.sum(), 1)
            and np.isclose(part.model.sum(), 1)
        )
        pair = selected.loc[card]
        choice = pair.side1 if pair.label1 == label else pair.side2
        r = part[part.side_y.eq(choice)].iloc[0]
        m = part.loc[part.market.idxmax()]
        stats.append(
            {
                "card": card,
                "timing": timing,
                "label": label,
                "books": r.books,
                "selected": r.contract,
                "model_win": r.won,
                "market_pick": m.contract if m.market > 0.5000001 else "TIE",
                "market_win": m.won if m.market > 0.5000001 else np.nan,
                "model_brier": r.model_brier,
                "market_brier": r.market_brier,
            }
        )
    df = pd.DataFrame(stats)
    df.to_csv(HERE / "benchmark.csv", index=False)
    for k, d in df.groupby("timing"):
        print(
            k,
            len(d),
            d.card.nunique(),
            d.model_win.sum(),
            d.market_win.sum(),
            d.market_win.count(),
            d.model_brier.mean(),
            d.market_brier.mean(),
        )
        pairs = (
            d.groupby("card")
            .filter(lambda g: len(g) == 2 and g.market_win.notna().all())
            .groupby("card")
        )
        print(
            "two comparable",
            len(pairs),
            pairs.model_win.min().sum(),
            pairs.market_win.min().sum(),
        )
    # Keep prices in private storage. One unit on each selected pre-schedule side.
    t = timed.merge(
        df,
        left_on=["card", "timing", "contract"],
        right_on=["card", "timing", "selected"],
    )
    t["units"] = np.where(
        t.won.eq(0), -1, np.where(t.price > 0, t.price / 100, -100 / t.price)
    )
    print(t.groupby("timing").units.agg(["sum", "mean", "size"]))
    t.to_csv(OUT.parents[1] / "actual/market/returns.csv", index=False)


if __name__ == "__main__":
    for file in ("forecasts.csv", "pairs.csv"):
        print(file, hashlib.sha256((HERE / file).read_bytes()).hexdigest())
    compare(*grade())
