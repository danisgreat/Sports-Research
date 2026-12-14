"""Estimate scoring shifts from earlier postseason results and subsequent forecast errors."""

from datetime import date

import numpy as np
import pandas as pd

from ml.sport_models.data import BULK, PRIVATE, games

from .history import history, prior_and_test

PHASE_FILE = (
    PRIVATE / "history_2015_2021/annual_2015_2021/PHASE_FIXTURE_SCORES_2015_2021.csv"
)
LEAGUES = {
    "basketball": ("Basketball/NBA", "phase", "NBA historical box archive"),
    "baseball": ("Baseball/MLB", "game_type", "MLB official schedule"),
    "american_football": ("American Football/NFL", "game_type", "nflverse"),
    # MoneyPuck excludes the deciding shootout tally. Use endpoint-matched modern games only.
    "ice_hockey": ("Ice Hockey/NHL", "stage", None),
}


def prior_shift(archive, group, publisher):
    if publisher is None:
        return 0.0, 0
    rows = archive.loc[
        archive.competition.eq(group.split("/")[-1])
        & archive.publisher.eq(publisher)
        & archive.phase.isin(["regular_season", "postseason"])
        & archive.year.between(2015, 2021)
    ].copy()
    if rows.duplicated("game_id").any():
        raise ValueError("Duplicate historical phase score")
    rows["total"] = rows.score_a + rows.score_b
    regular = rows.loc[rows.phase.eq("regular_season")].groupby("year").total.mean()
    post = rows.loc[rows.phase.eq("postseason")]
    residual = post.total - post.year.map(regular)
    if residual.isna().any() or not len(residual):
        raise ValueError("Missing historical regular season reference")
    return float(residual.mean()), len(residual)


def recent(sport, group, field):
    source = BULK / sport / "v30.1/GAMES.csv"
    schedule = pd.read_csv(
        source, dtype=str, usecols=["competition", "date", "game_id", field]
    )
    schedule = schedule.loc[schedule.competition.eq(group)].copy()
    schedule["post"] = schedule[field].map(
        {
            "regular": False,
            "REG": False,
            "postseason": True,
            "playoffs": True,
            "POST": True,
        }
    )
    schedule["day"] = pd.to_datetime(schedule.date).map(date.toordinal)
    records = history(sport)
    rows = records.loc[records.group.eq(group)].merge(
        schedule,
        on=["day", "game_id"],
        how="left",
        validate="one_to_one",
        indicator=True,
    )
    if not rows._merge.eq("both").all():
        raise ValueError(f"Unmatched phase in {group}")
    rows = rows.loc[rows.post.notna()].copy()
    rows["post"] = rows.post.astype(int)
    rows["error"] = rows.v3 - rows.v1
    return rows, games.digest(source)


def estimate(rows, prior, count):
    # A limited historical prior protects against structural changes and differences in opposition.
    post = rows.loc[rows.post.eq(1)]
    regular = rows.loc[rows.post.eq(0)]
    strength = min(30, count)
    if not len(regular) or not len(post):
        return 0.0, 0.0
    change = (
        len(post) * (post.error.mean() - regular.error.mean()) + strength * prior
    ) / (len(post) + strength + 30)
    return float(change), float(rows.post.mean())


def phase_fit():
    archive = pd.read_csv(PHASE_FILE, dtype={"game_id": str})
    output = []
    for sport, (group, field, publisher) in LEAGUES.items():
        prior, n = prior_shift(archive, group, publisher)
        records, source_hash = recent(sport, group, field)
        validation = []
        for year in (2024, 2025, 2026):
            before, held = prior_and_test(records, year)
            change, frequency = estimate(records.loc[before], prior, n)
            subset = records.loc[held]
            residual = subset.error.to_numpy()
            shift = (subset.post.to_numpy() - frequency) * change
            if year < 2026:
                validation.append((residual, shift))
        errors, shifts = (np.concatenate(a) for a in zip(*validation, strict=True))
        factor = float(np.clip((errors @ shifts) / max(shifts @ shifts, 1e-9), 0, 1))
        for label, flag in (("regular_season", 0), ("postseason", 1)):
            mask = subset.post.to_numpy() == flag
            output.append(
                {
                    "sport": sport,
                    "group": group,
                    "phase": label,
                    "prior_post_games": n,
                    "prior_difference": prior if n else None,
                    "validation_factor": factor,
                    "total_shift": factor * (flag - frequency) * change,
                    "test_games": int(mask.sum()),
                    "base_projection_rmse": np.sqrt(np.mean(residual[mask] ** 2)),
                    "adjusted_projection_rmse": np.sqrt(
                        np.mean((residual[mask] - factor * shift[mask]) ** 2)
                    ),
                    "schedule_sha256": source_hash,
                    "phase_sha256": games.digest(PHASE_FILE),
                }
            )
    return output
