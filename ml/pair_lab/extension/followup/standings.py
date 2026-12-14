"""Reconcile regular-season team counts against Hockey Archives standings."""

import re

import pandas as pd
from bs4 import BeautifulSoup

from . import cached, read, save
from .nhl import TEAMS

CODES = {
    **TEAMS,
    "Canadiens de Montréal": "MTL",
    "Anaheim Mighty Ducks": "ANA",
    "San José Sharks": "SJS",
    "Saint Louis Blues": "STL",
    "Arizona Coyotes": "ARI",
}


def clubs():
    for y in range(2015, 2023):
        url = f"https://www.hockeyarchives.info/NHL{y}.htm"
        h = BeautifulSoup(cached(url), "html.parser")
        for a in h.select("pre")[: 2 if y == 2020 else 4]:
            for s in a.text.splitlines():
                if not re.match(r"^\s*\d+", s):
                    continue
                name = re.split(r"\s+\d+", re.sub(r"^\s*\d+\s*", "", s))[0].strip()
                m = re.search(
                    r"(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)-(\d+)", s
                )
                if not m:
                    raise ValueError(s)
                n = list(map(int, m.groups()))
                yield {
                    "season": y - 1,
                    "team": CODES[name],
                    "name": name,
                    "expected": sum(n[:6]),
                    "wins": sum(n[:3]),
                    "gf": n[6],
                    "ga": n[7],
                    "url": url,
                }


def main():
    v = pd.DataFrame(clubs())
    a = read("schedule").query("game_type=='REG'")
    out = []
    for side, other, won in [("home", "away", 1), ("away", "home", 0)]:
        scored = a[side + "_play"]
        allowed = a[other + "_play"]
        extra = scored.eq(allowed)
        won_game = a.winner.eq(won)
        out.append(
            pd.DataFrame(
                {
                    "season": a.season,
                    "team": a[side],
                    "game": a.game_id,
                    "win": won_game,
                    "goals": scored + (extra & won_game),
                    "conceded": allowed + (extra & ~won_game),
                }
            )
        )
    t = (
        pd.concat(out)
        .groupby(["season", "team"])
        .agg(
            observed=("game", "nunique"),
            observed_wins=("win", "sum"),
            scored=("goals", "sum"),
            allowed=("conceded", "sum"),
        )
        .reset_index()
    )
    q = v.merge(t, on=["season", "team"], how="outer", validate="1:1")
    q["full_window"] = q.season.between(2015, 2020)
    q["count_match"] = q.observed.eq(q.expected) & q.full_window
    q["win_match"] = q.observed_wins.eq(q.wins) & q.full_window
    q["goal_match"] = q.scored.eq(q.gf) & q.allowed.eq(q.ga) & q.full_window
    print(
        q.groupby("season")[
            ["expected", "observed", "count_match", "win_match", "goal_match"]
        ].sum()
    )
    assert q.team.notna().all()
    save("regular_teams", q)


if __name__ == "__main__":
    main()
