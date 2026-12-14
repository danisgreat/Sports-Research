"""Frozen historical comparison on the new series. No impact on the live trial."""

import numpy as np
import pandas as pd

from ..completion.replay import COHORT, period_test
from ..recovery.simulation import evaluate
from . import BASE, save


def load():
    return pd.concat(
        [
            pd.read_csv(BASE / (name + ".csv.gz"), keep_default_na=False)
            for name in ["samples", "candidates"]
        ],
        ignore_index=True,
    )


def series(d):
    # Avoid winner-ordered records, special events, mixed endpoints and exhibitions.
    return d[
        d.feed.isin(["candidate_archive", "elite_to_grassroots"])
        & d.score_basis.isin(["regulation", "final"])
        & d.phase.isin(["regular", "unclassified"])
    ]


def summary(d):
    totals = d.score_a + d.score_b
    report = d.assign(
        combined_score=totals,
        first_win=d.score_a > d.score_b,
        level=d.score_a == d.score_b,
        with_periods=d.periods.ne(""),
        with_venue=d.venue.fillna("").ne(""),
    )
    annual = (
        report.groupby(COHORT + ["year"])
        .agg(
            games=("date", "size"),
            first=("date", "min"),
            last=("date", "max"),
            mean_total=("combined_score", "mean"),
            std_total=("combined_score", "std"),
            maximum=("combined_score", "max"),
            periods=("with_periods", "sum"),
            venue=("with_venue", "sum"),
        )
        .reset_index()
    )
    teams = []
    for a, b in [("a", "b"), ("b", "a")]:
        teams.append(
            report[report.score_basis != "abandoned_draw"].rename(
                columns={
                    a: "participant",
                    "score_" + a: "scored",
                    "score_" + b: "allowed",
                }
            )
        )
    team_year = (
        pd.concat(teams)
        .groupby(COHORT + ["year", "participant"])
        .agg(
            games=("date", "size"),
            scoring=("scored", "mean"),
            defense=("allowed", "mean"),
            pts_for=("scored", "sum"),
            pts_against=("allowed", "sum"),
        )
        .reset_index()
    )
    return annual, team_year


def run(d):
    stats = []
    rng = np.random.default_rng(20261214)
    for keys, q in series(d).groupby(COHORT):
        s = pd.DataFrame(evaluate(q, rng))
        if not len(s):
            continue
        s["phase"], s["score_basis"] = keys[-2:]
        periods = pd.DataFrame(period_test(q))
        if len(periods):
            s = s.merge(periods, on="sample", how="left", validate="1:1")
        stats.append(s)
    paths = pd.concat(stats, ignore_index=True)
    if paths["sample"].duplicated().any() or not (paths.through < paths.date).all():
        raise ValueError("sample identity")
    if not (paths.p_a_win + paths.p_tie <= 1 + 1e-10).all():
        raise ValueError("probability")
    for pred in paths.itertuples():
        target = d.loc[pred.sample]
        history = d.loc[pred.example_path]
        if (
            history.year >= 2021
            or target.year != 2021
            or not history[COHORT].equals(target[COHORT])
        ):
            raise ValueError("mixed path")
    results = (
        paths.groupby(COHORT)
        .agg(
            training=("train", "first"),
            tests=("sample", "size"),
            win_brier=("brier", "mean"),
            prior_win_brier=("prior_brier", "mean"),
            total_crps=("crps", "mean"),
            prior_total_crps=("baseline", "mean"),
            period_tests=("first_period_observed", "count"),
            period_crps=("first_period_crps", "mean"),
            prior_period_crps=("first_period_baseline", "mean"),
        )
        .reset_index()
    )
    print(
        len(paths),
        len(results),
        sum(results.win_brier < results.prior_win_brier),
        sum(results.total_crps < results.prior_total_crps),
        sum(results.period_crps < results.prior_period_crps),
    )
    save("paths", paths, True)
    save("simulations", results)


if __name__ == "__main__":
    d = load()
    annual, team = summary(d)
    save("annual", annual)
    save("team_year", team, True)
    run(d)
