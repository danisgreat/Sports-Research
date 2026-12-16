"""Reconcile overlapping identifiers and summarize matched populations."""

import math

import pandas as pd

from .projection import HERE, read


def summary():
    ids = read(HERE / "history/cards.csv")
    cards = {r["card"]: r for r in ids if r["card"] == r["record"]}
    x = pd.read_csv(HERE / "graded_pairs.csv", dtype={"card": str})
    y = pd.read_csv(HERE / "history_graded.csv")
    one = x[x.cohort.eq("ONECHAT")].card.unique()
    assert len(one) == 44 and len(cards) == 716
    original = {
        r["card_key"]: r
        for r in read(HERE / "original/pairs.csv")
        if r["cohort"] == "ONECHAT"
    }
    overlaps = {
        key: r["card"] for key in one for r in cards.values() if key in r["view"]
    }
    assert set(original) <= set(overlaps)
    for k, r in original.items():
        assert (
            cards[overlaps[k]]["pair"]
            == {"2": "BOTH", "1": "SPLIT", "0": "NEITHER"}[r["legs_won"]]
        )
    pd.DataFrame([{"card": k, "register": v} for k, v in overlaps.items()]).to_csv(
        HERE / "overlap.csv", index=False
    )
    rows = []
    for rule in ("TOP_TWO", "MAX_JOINT"):
        a = x[x.rule.eq(rule)].copy()
        b = y[y.rule.eq(rule)].copy()
        b["recorded"] = b.card.map(lambda k: cards[k]["pair"])
        b["fitted"] = b.method.str.startswith("JAN")
        b["hits"] = b[["grade1", "grade2"]].eq("WIN").sum(axis=1)
        b["same_sample"] = b.recorded.isin(["BOTH", "SPLIT", "NEITHER"]) & b.decisive
        a["recorded"] = a.card.map(
            lambda k: cards[overlaps[k]]["pair"] if k in original else ""
        )
        a["same_sample"] = a.card.isin(original)
        c = a[a.cohort.isin(["ZIP", "ONECHAT"])]
        merged = pd.concat([c, b[~b.card.isin(overlaps.values())]], ignore_index=True)
        assert not merged.duplicated(["a", "b", "date"]).any()
        merged["joint_brier"] = (merged.both.astype(float) - merged.both_p) ** 2
        merged.to_csv(HERE / (rule.lower() + "_unique.csv"), index=False)
        by = merged.groupby(["lane", "fitted"]).agg(
            n=("card", "size"),
            binary=("decisive", "sum"),
            wins=("both", "sum"),
            expected=("both_p", "mean"),
            brier=("joint_brier", "mean"),
        )
        by.to_csv(HERE / (rule.lower() + "_sports.csv"))
        for scope, frame in [
            ("DEDUPLICATED", merged),
            ("DEDUPLICATED_FITTED", merged[merged.fitted]),
            ("DEDUPLICATED_PRIOR", merged[~merged.fitted]),
            ("ZIP_AND_ONECHAT", c),
            ("FITTED_ZIP_AND_ONECHAT", c[c.fitted]),
            ("ZIP", a[a.cohort.eq("ZIP")]),
            ("ONECHAT", a[a.cohort.eq("ONECHAT")]),
            ("ONECHAT_ORIGINAL_PAIRS", a[a.same_sample]),
            ("HISTORY", b),
            ("HISTORY_FITTED", b[b.fitted]),
            ("HISTORY_MATCHED", b[b.same_sample]),
        ]:
            d = frame[frame.decisive]
            n = len(d)
            rate = d.both.mean()
            q = 1.96
            centre = (rate + q * q / (2 * n)) / (1 + q * q / n)
            half = (
                q
                * math.sqrt(rate * (1 - rate) / n + q * q / (4 * n * n))
                / (1 + q * q / n)
            )
            rows.append(
                {
                    "rule": rule,
                    "scope": scope,
                    "selected": len(frame),
                    "binary": n,
                    "push_or_other": len(frame) - n,
                    "both": int(d.both.sum()),
                    "split": int(d.hits.eq(1).sum()),
                    "neither": int(d.hits.eq(0).sum()),
                    "both_rate": rate,
                    "lower": centre - half,
                    "upper": centre + half,
                    "original_both": d.recorded.eq("BOTH").sum()
                    if scope in ("HISTORY_MATCHED", "ONECHAT_ORIGINAL_PAIRS")
                    else "",
                    "all_selected_hit_rate": frame.both.mean(),
                    "mean_joint": frame.both_p.mean(),
                    "brier": ((frame.both_p - frame.both.astype(float)) ** 2).mean(),
                }
            )
        if rule == "TOP_TWO":
            assert len(c) == 75 and c.card.is_unique
            segments = c.groupby(["cohort", "lane", "method"]).agg(
                n=("card", "size"),
                both=("both", "sum"),
                frequency=("both", "mean"),
                expected=("both_p", "mean"),
            )
            segments.to_csv(HERE / "segments.csv")
    report = pd.DataFrame(rows)
    report.to_csv(HERE / "comparison.csv", index=False)
    print(report.iloc[:8].round(4).to_string(index=False))
    print(
        "overlap",
        len(overlaps),
        "historical replays also in intake",
        len(set(y.card) & set(overlaps.values())),
    )
    h = pd.read_csv(HERE / "history_coverage.csv")
    h["register_pair"] = h.card.map(lambda k: cards[k]["pair"])
    for tag in ["ONECHAT", "ZIP", "POST_START"]:
        for k in x[x.cohort.eq(tag)].card.unique():
            assert len(x[x.card.eq(k)]) == 2
    z = pd.read_csv(HERE.parent / "settlement/records.csv", keep_default_na=False)
    assert z.record.is_unique and len(z) == 849
    lookup = h.set_index("card").reason.to_dict()
    lookup.update(dict.fromkeys(x.card, "REPLAY"))
    z["review"] = [
        lookup.get(k, "UNRESOLVED_IDENTITY" if t == "ZIP_SPORTING_ONLY" else t)
        for k, t in zip(z.record, z.status, strict=True)
    ]
    z["register_pair"] = z.record.map(h.set_index("card").register_pair)
    z["also_register"] = z.record.map(overlaps)
    z.to_csv(HERE / "index.csv", index=False)


if __name__ == "__main__":
    summary()
