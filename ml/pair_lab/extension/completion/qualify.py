"""Link ITF archive finals to independent tournament weeks, scores and players."""

import json
import re

import pandas as pd

from . import cached
from .match import norm
from .scores import observations
from .tour import csvs, weeks


def person(a, b):
    def tokens(t):
        return re.findall("[a-z]+", norm(t))

    x, y = tokens(a), tokens(b)
    if len(x) < 2 or len(y) < 2:
        return False
    if x == y or x == y[::-1]:
        return True
    return (
        len(x) == 2
        and len(y) >= 2
        and (
            (x[-1] == y[-1] and len(x[-1]) > 2 and x[0] == y[0][:1])
            or (x[0] == y[-1] and len(x[0]) > 2 and x[1] == y[0][:1])
        )
    )


def result(s):
    return [
        list(map(int, p))
        for p in re.findall(r"(\d+)\s*[-–]\s*(\d+)", re.sub(r"\([^)]*\)", "", s))
    ]


def matches(game, final):
    rev = game.score_b > game.score_a
    winner, loser = (game.b, game.a) if rev else (game.a, game.b)
    seq = json.loads(game.periods)
    if rev:
        seq = [pair[::-1] for pair in seq]
    return (
        person(winner, final.champion)
        and person(loser, final.finalist)
        and seq == result(final.score)
    )


def matched():
    tour = weeks().dropna(subset=["champion", "finalist", "score"])
    tour["week_of"] = pd.to_datetime(tour.week_of)
    rows = []
    for gender, item, y, url in csvs():
        if not cached(url):
            continue
        t = pd.DataFrame(observations(cached(url), "Tennis", 0, item, y))
        if t.empty:
            continue
        t["stamp"] = pd.to_datetime(t.date)
        current = tour[
            (tour.gender == gender)
            & (tour.week_of >= t.stamp.min() - pd.Timedelta(days=8))
            & (tour.week_of <= t.stamp.max())
        ]
        for final in current.itertuples():
            day = (t.stamp - final.week_of).dt.days
            if not day.between(4, 8).any():
                continue
            finals = [g for g in t[day.between(4, 8)].itertuples() if matches(g, final)]
            if len(finals) != 1:
                continue
            g = finals[0]
            entry = t.loc[g.Index].drop("stamp").to_dict()
            entry.update(
                feed="matched_itf_final",
                league=final.tournament,
                rank=final.rank,
                source=url,
                reference=final.source,
                year=y,
                phase="final",
                reason="",
            )
            rows.append(entry)
    if not rows:
        return pd.DataFrame()
    return (
        pd.DataFrame(rows)
        .drop_duplicates(["source", "source_line"], keep=False)
        .drop_duplicates(["league", "year", "a", "b", "date"], keep=False)
    )
