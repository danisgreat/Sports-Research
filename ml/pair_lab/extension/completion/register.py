"""All 1,400 inherited grouping keys remain visible, including non-held events."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import PREV, availability, replay, save
from .aggregate import all_data
from .compare import compare

KEY = ["sport", "rank", "year"]


def coverage(prior, series, evidence):
    if prior.duplicated(KEY).any() or evidence.duplicated(KEY).any():
        raise ValueError("ambiguous key")
    s = prior.merge(evidence, on=KEY, how="left", validate="1:1")
    groups = (
        series.groupby(KEY)
        .agg(new_largest_series=("records", "max"), new_series=("records", "size"))
        .reset_index()
    )
    t = s.merge(groups, on=KEY, how="left", validate="1:1")
    if int(t.new_series.sum()) != len(series):
        raise ValueError("out of scope group")
    t["new_largest_series"] = t.new_largest_series.fillna(0).astype(int)
    t["new_series"] = t.new_series.fillna(0).astype(int)
    t["dated_before"] = t.updated_status.eq("dated_fixtures")
    t["dated"] = t.dated_before | t.new_series.gt(0)
    t["gained"] = ~t.dated_before & t.dated
    t["edition"] = t.edition.fillna("")
    for status in ["postponed", "cancelled"]:
        t.loc[t.updated_status == status, "edition"] = status
    if (t.dated & t.edition.ne("")).any():
        raise ValueError(t.loc[t.dated & t.edition.ne(""), KEY])
    t["substitute_evidence"] = (
        t[["alternate_best_series", "alt_sample_max"]]
        .apply(pd.to_numeric, errors="coerce")
        .fillna(0)
        .max(axis=1)
        > 0
    )
    t["current_status"] = np.select(
        [t.dated, t.edition.ne("")],
        ["dated_partial", t.edition],
        default=t.updated_status,
    )
    t["next_action"] = np.select(
        [t.dated, t.edition.ne("") & t.substitute_evidence, t.edition.ne("")],
        [
            "compare with full schedule and verify attributes",
            "verify substitute eligibility and schedule",
            "find and verify replacement competition",
        ],
        default="seek exact game dates and scores",
    )
    return t


def annual(d):
    x = d.copy()
    x["total"] = x.score_a + x.score_b
    x["absolute_margin"] = (x.score_a - x.score_b).abs()
    x["tie"] = x.score_a == x.score_b
    for f in (
        "weather",
        "surface",
        "officials",
        "venue",
        "event",
        "periods",
        "lineup",
        "report_link",
        "player_stats",
    ):
        x[f] = x[f].ne("")
    keys = KEY + ["league", "feed", "score_basis"]
    features = [
        "weather",
        "surface",
        "officials",
        "venue",
        "event",
        "periods",
        "lineup",
        "report_link",
        "player_stats",
    ]
    out = (
        x.groupby(keys)
        .agg(
            records=("date", "size"),
            first=("date", "min"),
            last=("date", "max"),
            sources=("source", "nunique"),
            mean_total=("total", "mean"),
            sd_total=("total", "std"),
            mean_absolute_margin=("absolute_margin", "mean"),
            ties=("tie", "sum"),
            **{f: (f, "sum") for f in features},
        )
        .reset_index()
    )
    top = x.sort_values(["total", "date"], ascending=[False, True]).drop_duplicates(
        keys
    )
    save(
        "highest_totals",
        top[keys + ["date", "a", "b", "score_a", "score_b", "total", "source"]],
    )
    save("phases", x.groupby(keys + ["phase"]).size().reset_index(name="records"))
    return out


def guard(d):
    if not d.year.between(2015, 2021).all():
        raise ValueError("scope")
    for t in d[d.periods.ne("") & d.sport.ne("Tennis")].itertuples():
        pairs = json.loads(t.periods)
        if tuple(map(sum, zip(*pairs))) != (t.score_a, t.score_b):
            raise ValueError("period mismatch")
    if d.loc[d.sport == "Australian rules", "reference"].duplicated().any():
        raise ValueError("repeated footy game")


def build(d, publish=False):
    from .qualify import matched

    extra = matched()
    if len(extra):
        # A dated archive final can already occur in the general results.
        ids = set(zip(extra.source, extra.source_line.astype(int)))
        for game in d[d.feed.eq("observations") & d.sport.eq("Tennis")].itertuples():
            if (game.source, int(float(game.source_line))) in ids:
                d.at[game.Index, "reason"] = "prefer independently matched final"
        d = pd.concat([d, extra], ignore_index=True).fillna("")
    c = compare(d[d.reason.isin(["", "secondary only"])])
    c["resolution"] = ""
    c["adjudication_url"] = ""
    for i, t in c[~c.match].iterrows():
        k = (t.sport, t.date, t.a, t.b, t.x_new, t.y_new)
        if k == ("Ice hockey", "2015-10-12", "amurkhabarovsk", "avangardomsk", 1, 1):
            c.loc[i, ["resolution", "adjudication_url"]] = [
                "1-1 after regulation and 2-1 Omsk after shootout. Disregard older splits.",
                "https://www.championat.ru/hockey/_superleague/tournament/1277/match/497098/",
            ]
        elif k == (
            "Rugby union",
            "2016-10-01",
            "cocacolaredsparks",
            "hondaheat",
            42,
            12,
        ):
            c.loc[i, ["resolution", "adjudication_url"]] = [
                "42-12 confirmed by league detail 13047 and Honda. Exclude secondary 42-14.",
                "https://www.honda-heat.jp/game/result/62/",
            ]
        else:
            raise ValueError(k)
    x = d[d.reason == ""].copy().reset_index(drop=True)
    guard(x)
    prior = pd.read_csv(PREV / "active_coverage.csv")
    evidence = pd.read_csv(Path(__file__).with_name("editions.csv"))
    keys = KEY + ["feed", "league"]
    series = x.groupby(keys).size().reset_index(name="records")
    t = coverage(prior, series, evidence)
    if len(t) != 1400 or t.dated_before.sum() != 899:
        raise ValueError("unexpected parent register")
    counts = (
        t.groupby("sport")
        .agg(
            groups=("rank", "size"),
            previously_dated=("dated_before", "sum"),
            added=("gained", "sum"),
            dated=("dated", "sum"),
            non_edition=("edition", lambda col: (col != "").sum()),
        )
        .reset_index()
    )
    counts["still_unresolved"] = counts.groups - counts.dated - counts.non_edition
    print(counts.to_string(index=False), flush=True)
    print(
        t.current_status.value_counts().to_dict(),
        "records",
        len(x),
        "agreements",
        c.match.sum(),
        len(c),
        flush=True,
    )
    if not publish:
        return
    save("samples", x, True)
    save("excluded", d[d.reason != ""], True)
    save("score_comparisons", c.drop(columns="id_new"))
    save("coverage", t)
    save("by_sport", counts)
    save("remaining", t[~t.dated])
    save("unresolved", t[~t.dated & t.edition.eq("")])
    save("annual", annual(x))
    save(
        "exclusions",
        d[d.reason != ""]
        .groupby(["sport", "feed", "reason"])
        .size()
        .reset_index(name="records"),
    )
    save(
        "source_counts",
        x.groupby(["sport", "feed", "source"]).size().reset_index(name="records"),
    )
    availability.evaluate(x)
    replay.replay(x)


if __name__ == "__main__":
    build(all_data(), True)
