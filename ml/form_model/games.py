"""Reconstruct pregame state from local v30.1 results. Never use a current match's box score."""

from __future__ import annotations

import hashlib
import heapq
import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "research/bulk_history"
# Typical margin scales, used only to put bounded inputs on similar scales.
SCALES = {
    "basketball": 14,
    "american_football": 17,
    "ice_hockey": 2,
    "baseball": 4,
    "rugby_league": 16,
    "rugby_union": 16,
    "soccer": 1.6,
    "tennis": 5,
    "cricket": 1,
}
FEATURES = [
    "venue",
    "slow",
    "fast",
    "surface",
    "adjusted_margin",
    "recent_margin",
    "form",
    "recent_form",
    "experience",
    "rest",
    "short_rest",
    "schedule",
    "strength_by_experience",
    "venue_form",
    "volatility",
    "inactivity",
]
NEUTRAL = {"tennis", "cricket"}


def sources(sport):
    if sport == "tennis":
        return sorted((DATA / "tennis/v30.1").glob("MATCHES_*.csv"))
    if sport == "cricket":
        return [DATA / "cricket/v30.1/MATCHES.csv"]
    return [DATA / f"derived/v30.1/TEAM_GAME_FEATURES_{sport}.csv"]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(sport, through):
    """One row per game. Blank player links and ambiguous same-day repeats are excluded."""
    files = sources(sport)
    if sport == "tennis" and len(files) != 4:
        raise ValueError("Expected ATP, WTA, Challenger and W125 tables")
    d = pd.concat([pd.read_csv(p, low_memory=False) for p in files], ignore_index=True)
    if sport not in NEUTRAL:
        d = d.loc[d.is_home == 1].copy()
    original = len(d)
    if sport == "tennis":
        d = (
            d.loc[d.outcome.eq("COMPLETED")]
            .dropna(subset=["winner_wiki", "loser_wiki", "games_w", "games_l"])
            .copy()
        )
        d["date"] = d.tourney_start
        d["a"], d["b"] = d.winner_wiki, d.loser_wiki
        d["margin"] = d.games_w - d.games_l
        d["y"] = 1.0
        d["surface"] = d.surface.fillna("")
        d["game_id"] = d.match_id
    elif sport == "cricket":
        # Cricsheet. No toss, innings order, final margin or player-of-match fields as features.
        d = d.loc[d.result.eq("win") & (d.winner.eq(d.team1) | d.winner.eq(d.team2))].copy()
        d["date"], d["a"], d["b"] = d.start_date, d.team1, d.team2
        d["y"] = d.winner.eq(d.team1).astype(float)
        d["margin"] = 2 * d.y - 1
        d["game_id"], d["surface"] = d.match_id, ""
    else:
        d["a"], d["b"], d["y"] = d.team, d.opponent, d.result_win
        d["margin"], d["surface"] = d.result_for - d.result_against, ""
        if sport in ("rugby_league", "rugby_union"):
            d = d.loc[(d.result_for + d.result_against) > 0].copy()
    if sport in NEUTRAL:
        # In particular never use the winner-first ordering of the tennis feed.
        flip = d.a > d.b
        d.loc[flip, ["a", "b"]] = d.loc[flip, ["b", "a"]].to_numpy()
        d.loc[flip, "y"] = 1 - d.loc[flip, "y"]
        d.loc[flip, "margin"] *= -1
        d["neutral"] = True
    d = d.dropna(subset=["competition", "a", "b", "date", "margin", "y", "game_id"]).copy()
    d["day"] = pd.to_datetime(d.date).map(date.toordinal)
    d["known"] = d.day + (21 if sport == "tennis" else 1)
    if sport == "cricket":
        d["known"] = pd.to_datetime(d.end_date).map(date.toordinal) + 1
    if d.duplicated(["competition", "game_id"]).any() or not d.y.isin([0, 0.5, 1]).all():
        raise ValueError(f"Check game identity and outcome in {sport}")
    d = d.loc[(d.a != d.b) & (d.known > d.day) & (d.known <= through.toordinal())].copy()
    if sport == "tennis":
        # Some January events have late-December dates in the named tournament year.
        # Quarantine cross-year tournament windows rather than guessing an earlier year.
        last_day = pd.to_datetime(d.date.str[:4] + "-12-31").map(date.toordinal)
        d = d.loc[d.known <= last_day + 1].copy()
    if sport != "baseball":  # legitimate doubleheaders with distinct game IDs
        d = d.drop_duplicates(["competition", "day", "a", "b"], keep=False)
    if sport not in NEUTRAL:
        # Missing flags mean that the source only supplies listed home/away order.
        d["neutral"] = d.neutral.eq(True)
    return d.sort_values(["day", "competition", "game_id"]), original


def pool(comp):
    if comp.startswith("Tennis/"):
        return "Tennis/M" if "ATP" in comp else "Tennis/W"
    return comp


def empty():
    return {
        "last": 0,
        "n": 0,
        "slow": 0.0,
        "fast": 0.0,
        "surface": {},
        "margin": 0.0,
        "recent": 0.0,
        "form": 0.0,
        "short": 0.0,
        "venue": [0.0, 0.0],
        "volatility": 0.0,
        "dates": [],
    }


def decay(t, day):
    # Partial carryover through long breaks, without season-end information.
    return 0.5 ** (max(0, day - t["last"] - 45) / 240)


def features(a, b, day, neutral, surface):
    def side(t, home):
        gap = min(60, day - t["last"]) if t["last"] else 14
        weight = decay(t, day)
        return [
            weight * t["slow"],
            weight * t["fast"],
            weight * t["surface"].get(surface, 0.0),
            weight * t["margin"],
            weight * t["recent"],
            weight * t["form"],
            weight * t["short"],
            math.log1p(min(t["n"], 100)),
            math.log(min(14, gap)),
            float(gap <= 1),
            sum(day - dt <= 10 for dt in t["dates"]),
            weight * t["venue"][home],
            weight * t["volatility"],
            float(gap > 30),
        ]

    delta = [x - y for x, y in zip(side(a, 1), side(b, 0))]
    if neutral:
        delta[11] = 0.0
    experience = math.log1p(min(60, a["n"], b["n"]))
    return [float(not neutral), *delta[:11], delta[0] * experience, *delta[11:]]


def update(a, b, day, neutral, surface, margin, y):
    home = 0 if neutral else 0.25
    for t in (a, b):
        w = decay(t, day)
        for key in ("slow", "fast", "margin", "recent", "form", "short", "volatility"):
            t[key] *= w
        t["surface"] = {k: w * v for k, v in t["surface"].items()}
        t["venue"] = [v * w for v in t["venue"]]
    slow_gap = a["slow"] - b["slow"]
    p = expit(slow_gap + home)
    pf = expit(a["fast"] - b["fast"] + home)
    ps = expit(a["surface"].get(surface, 0.0) - b["surface"].get(surface, 0.0))
    for t, opponent_rating, sign in [(a, b["slow"], 1), (b, a["slow"], -1)]:
        t["last"] = max(day, t["last"])
        t["dates"] = t["dates"][-10:] + [day]
        t["n"] += 1
        t["slow"] += 0.11 * sign * (y - p)
        t["fast"] += 0.32 * sign * (y - pf)
        if surface:
            t["surface"][surface] = t["surface"].get(surface, 0.0) + 0.18 * sign * (y - ps)
        adjusted = sign * (margin - home * 0.6) + 0.55 * opponent_rating
        t["margin"] += 0.085 * (adjusted - t["margin"])
        t["recent"] += 0.24 * (sign * margin - t["recent"])
        t["form"] += 0.06 * (sign * (y - 0.5) - t["form"])
        t["short"] += 0.21 * (sign * (y - 0.5) - t["short"])
        t["volatility"] += 0.1 * (abs(margin) - t["volatility"])
        if not neutral:
            i = int(sign > 0)
            t["venue"][i] += 0.12 * (sign * margin - t["venue"][i])


def replay(d, sport):
    """Emit features before applying results, including for doubleheaders and delayed labels."""
    state, pending, matrix, baseline = {}, [], [], []

    def flush(day):
        while pending and pending[0][0] <= day:
            _, _, args = heapq.heappop(pending)
            update(*args)

    for i, g in enumerate(d.itertuples(index=False)):
        flush(g.day)
        teams = state.setdefault(pool(g.competition), {})
        a, b = teams.setdefault(g.a, empty()), teams.setdefault(g.b, empty())
        row = features(a, b, g.day, g.neutral, g.surface)
        matrix.append(row)
        baseline.append(expit(row[1] + 0.25 * row[0]))
        margin = max(-2.5, min(2.5, g.margin / SCALES[sport]))
        args = (a, b, g.day, g.neutral, g.surface, margin, g.y)
        heapq.heappush(pending, (g.known, i, args))
    flush(math.inf)
    return np.asarray(matrix), np.array(baseline), state
