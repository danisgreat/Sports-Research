"""Maintain separate direct calendar, alternative event, and evidence-depth columns."""

import sys
from pathlib import Path

import pandas as pd

from . import BASE, PREV, save

KEY = ["sport", "rank", "year"]
HERE = Path(__file__).parent


def read(n):
    return pd.read_csv(BASE / (n + ".csv.gz"), low_memory=False)


def pool(review):
    r = read("league")
    # Draw categories for international friendlies and generic tours are not stable competitions.
    r = r[r.code.isin([115, 134, 145, 156, 167, 169])].copy()
    r.loc[r.code == 115, "league"] = "NRL State Championship"
    r.loc[r.code == 134, "league"] = "World Club Challenge / Series"
    c = read("cricket")
    mask = c.league.fillna("").str.fullmatch(
        r"Plunket Shield|Cricket Ireland Inter-Provincial (Limited Over Cup|Twenty20 Trophy)|Women's T20 (Challenge|Blaze)|ICC World Cricket League (Championship|Division (Two|Three|Four|Five|Six))"
    )
    c = c[mask & (c.winner.notna() | c.result.isin(["draw", "tie"]))].copy()
    x = read("secondary")
    x = x[
        ~x.a.isin(
            ["New Zealand Heartland XV", "Queensland Country Heelers", "Perth Gold"]
        )
    ].copy()
    for k in ["a", "b"]:
        x[k] = x[k].str.replace(r"^BP | BP$", "", regex=True)
    # Keep mixed doubles draws distinct from the men's/women's doubles and singles draws.
    t = read("tennis")
    d = []
    for name, v in [
        ("milb", read("milb")),
        ("draw", r.assign(sport="Rugby league")),
        ("annual", c.assign(sport="Cricket")),
        ("tennis", t),
        ("secondary", x),
        ("reviewed", review.iloc[1:]),
    ]:
        d.append(
            v.assign(series_source=name, input_row=v.index)[
                [
                    "sport",
                    "league",
                    "year",
                    "date",
                    "a",
                    "b",
                    "series_source",
                    "input_row",
                    "source",
                ]
            ]
        )
    p = pd.concat(d, ignore_index=True)
    assert pd.to_datetime(p.date).dt.year.eq(p.year).all() and p.a.ne(p.b).all()
    return p


def assign(s, p):
    counts = (
        p.groupby(["sport", "year", "league", "series_source"])
        .size()
        .reset_index(name="games")
    )
    counts["nested"] = counts.league.str.endswith(
        "mixed-doubles"
    ) | counts.league.str.contains("Women’s State of Origin")
    counts = counts.sort_values(
        ["sport", "year", "nested", "games", "league"],
        ascending=[True, True, True, False, True],
    )
    assert not counts.duplicated(["sport", "year", "league"]).any()
    group = ["sport", "year"]
    s = s.copy()
    open_rows = (
        ~s.now_dated & ~s.still_unresolved & ~s.substitute_evidence & s.candidate.isna()
    )
    idx = s[open_rows].sort_values(KEY).copy()
    idx["slot"] = idx.groupby(group).cumcount()
    counts["slot"] = counts.groupby(group).cumcount()
    match = (
        idx[KEY + ["slot"]]
        .merge(counts, on=group + ["slot"], validate="1:1")
        .drop(columns="slot")
    )
    out = s.merge(
        match.rename(columns={"league": "proposed", "games": "proposed_games"}),
        on=KEY,
        how="left",
        validate="1:1",
    )
    out["remaining"] = (
        ~out.now_dated
        & ~out.still_unresolved
        & ~out.substitute_evidence
        & out.candidate.isna()
        & out.proposed.isna()
    )
    out["action"] = out.action_now
    out.loc[out.proposed.notna(), "action"] = (
        "Review alternative identity, ranking and fixture completeness"
    )
    out.loc[out.now_dated, "action"] = "Audit schedule, phase and player coverage"
    return out, counts.drop(columns="slot")


def main():
    d = pd.read_csv(PREV / "coverage.csv")
    review = pd.read_csv(HERE / "reviewed.csv")
    review["year"] = review.date.str[:4].astype(int)
    a = review.iloc[0]
    g = pd.read_csv(PREV / "geelong_undated.csv").query("year==2019").iloc[0]
    assert (g.winner, g.runner_up, g.score_a, g.score_b) == (
        a.a,
        a.b,
        a.score_a,
        a.score_b,
    )
    k = d.sport.eq(a.sport) & d.competition.eq(a.league) & d.year.eq(a.year)
    assert k.sum() == 1 and d.loc[k, "still_unresolved"].all()
    d.loc[k, ["now_dated", "still_unresolved", "status_now"]] = [
        True,
        False,
        "dated_final",
    ]
    d.loc[k, "date_source"] = a.source
    p = pool(review)
    s, counts = assign(d, p)
    print(
        s.groupby("sport")
        .agg(
            dated=("now_dated", "sum"),
            unresolved=("still_unresolved", "sum"),
            new=("proposed", "count"),
            nested=("nested", "sum"),
            missing=("remaining", "sum"),
        )
        .to_string()
    )
    print(len(p), s.proposed_games.sum(), s.proposed.count(), s.remaining.sum())
    assert (
        len(s) == 1400
        and not s.duplicated(KEY).any()
        and not s.complete_schedule_verified.any()
    )
    if "--write" in sys.argv:
        save("reviewed", review)
        save("alternative_index", p, True)
        save("evidence", counts)
        save("coverage", s)
        save(
            "needs_alternative",
            s[s.remaining][KEY + ["competition", "status_now", "action"]],
        )
        save(
            "unresolved",
            pd.read_csv(PREV / "open_evidence.csv").merge(
                s[s.still_unresolved][KEY], on=KEY, validate="1:1"
            ),
        )


if __name__ == "__main__":
    main()
