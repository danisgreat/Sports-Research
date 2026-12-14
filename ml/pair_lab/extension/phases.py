"""Phase-only, paired-score predictive distributions with previous-year holdouts."""

import numpy as np
import pandas as pd

from . import DATA, OLD, save
from .processes import crps


def samples():
    t = pd.read_csv(
        OLD / "annual_2015_2021/PHASE_FIXTURE_SCORES_2015_2021.csv", low_memory=False
    )
    t = t[t.publisher.ne("Retrosheet")]
    # NBA historic archive lists the winner first in the All-Star fixtures.
    # Use the independent designated sides for these records and Rising Stars.
    t = t[~((t.competition == "NBA") & (t.phase == "all_star"))]
    specials = (
        pd.read_csv(DATA / "espn_schedules.csv.gz", low_memory=False)
        .query("league=='nba'")
        .copy()
    )
    special = specials.phase.isin(["all_star", "rising_stars"])
    specials = specials[special].copy()
    specials["competition"] = "NBA"
    specials["publisher"] = "ESPN via hoopR"
    u = (
        pd.read_csv(DATA / "openfootball.csv.gz")
        .query("league=='uefa.cl'")
        .assign(
            competition="UEFA Champions League", phase="cup", publisher="OpenFootball"
        )
    )
    f = pd.read_csv(OLD / "tables/FA_CUP_QUALIFYING_RESULTS.csv").assign(
        competition="FA Cup qualifying", phase="cup", publisher="Football Web Pages"
    )
    f["year"] = pd.to_datetime(f.date).dt.year
    b = pd.read_csv(DATA / "mlb_schedule.csv.gz")
    b["competition"] = b.league
    b["phase"] = b.phase.map(
        {
            "S": "preseason",
            "R": "regular_season",
            "A": "all_star",
            "E": "exhibition",
            "P": "postseason",
            "F": "postseason",
            "D": "postseason",
            "L": "postseason",
            "W": "postseason",
        }
    )
    b["publisher"] = "MLB"
    cols = [
        "year",
        "competition",
        "date",
        "phase",
        "publisher",
        "game_id",
        "score_a",
        "score_b",
    ]
    d = pd.concat([x[cols] for x in [t, u, f, b, specials]]).dropna()
    d = d[d.year.between(2015, 2021) & d.score_a.ge(0) & d.score_b.ge(0)]
    return d.drop_duplicates(["competition", "game_id"], keep=False)


def fit(d):
    # Keep observed score pairs together to preserve tie frequency and dependence.
    raw = d[["score_a", "score_b"]].to_numpy(float)
    if not len(raw):
        raise ValueError("No phase history")
    values, counts = np.unique(raw, axis=0, return_counts=True)
    return values, counts / counts.sum()


def main():
    t = samples()
    rows = []
    cards = []
    for (c, phase), d in t.groupby(["competition", "phase"]):
        if phase == "regular_season":
            continue
        x, p = fit(d)
        cards.append(
            pd.DataFrame(
                {
                    "competition": c,
                    "phase": phase,
                    "a": x[:, 0],
                    "b": x[:, 1],
                    "probability": p,
                    "games": len(d),
                    "last": d.date.max(),
                }
            )
        )
        for y in sorted(d.year.unique()):
            h = d[d.year == y]
            old = d[d.year < y]
            baseline = t[
                (t.competition == c) & (t.phase == "regular_season") & (t.year < y)
            ]
            actual = (h.score_a + h.score_b).to_numpy()
            r = {
                "competition": c,
                "phase": phase,
                "year": y,
                "games": len(h),
                "prior": len(old),
                "observed": actual.mean(),
                "status": "no prior"
                if not len(old)
                else ("very sparse" if len(old) < 20 else "historical"),
            }
            if len(old):
                pairs, probs = fit(old)
                r.update(
                    expected=probs @ pairs.sum(axis=1),
                    crps=crps((old.score_a + old.score_b).to_numpy(), actual),
                    p_a=probs @ (pairs[:, 0] > pairs[:, 1]),
                    p_tie=probs @ (pairs[:, 0] == pairs[:, 1]),
                )
            if len(baseline):
                r.update(
                    regular_crps=crps(
                        (baseline.score_a + baseline.score_b).to_numpy(), actual
                    )
                )
            rows.append(r)
    save("phase_grids", pd.concat(cards), True)
    checks = pd.DataFrame(rows)
    save("phase_checks", checks)
    print(
        checks.groupby("phase").agg(
            {"competition": "nunique", "games": "sum", "crps": "count"}
        )
    )


if __name__ == "__main__":
    main()
