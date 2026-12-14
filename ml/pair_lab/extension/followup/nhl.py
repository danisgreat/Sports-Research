"""MoneyPuck.com game and shot files, matched to independently published results."""

import io
import sys

import numpy as np
import pandas as pd

from .. import OLD
from . import cached, read, save
from .intake import SCORES

ALIASES = {"S.J": "SJS", "L.A": "LAK", "T.B": "TBL", "N.J": "NJD"}
NAMES = "Anaheim Ducks|Boston Bruins|Buffalo Sabres|Calgary Flames|Carolina Hurricanes|Chicago Blackhawks|Colorado Avalanche|Columbus Blue Jackets|Dallas Stars|Detroit Red Wings|Edmonton Oilers|Florida Panthers|Los Angeles Kings|Minnesota Wild|Montréal Canadiens|Nashville Predators|New Jersey Devils|New York Islanders|New York Rangers|Ottawa Senators|Philadelphia Flyers|Pittsburgh Penguins|San Jose Sharks|Seattle Kraken|St. Louis Blues|Tampa Bay Lightning|Toronto Maple Leafs|Utah Mammoth|Vancouver Canucks|Vegas Golden Knights|Washington Capitals|Winnipeg Jets"
TEAMS = dict(
    zip(
        NAMES.split("|"),
        [
            "ANA",
            "BOS",
            "BUF",
            "CGY",
            "CAR",
            "CHI",
            "COL",
            "CBJ",
            "DAL",
            "DET",
            "EDM",
            "FLA",
            "LAK",
            "MIN",
            "MTL",
            "NSH",
            "NJD",
            "NYI",
            "NYR",
            "OTT",
            "PHI",
            "PIT",
            "SJS",
            "SEA",
            "STL",
            "TBL",
            "TOR",
            "ARI",
            "VAN",
            "VGK",
            "WSH",
            "WPG",
        ],
        strict=True,
    )
)
KEY = ["day", "home", "away"]


def periods(t):
    a, b = t.str.extract(r"^(\d+):(\d+)$").astype(float).values.T
    return a, b


def compare():
    parts = []
    for y in range(2015, 2023):
        url = SCORES + str(y) + ".csv"
        t = pd.read_csv(
            io.BytesIO(cached(url)),
            sep=";",
            usecols=[0, 1, 4, 5, 12, 13, 14, 15, 16, 17],
        )
        t.columns = [
            "date",
            "time",
            "h",
            "a",
            "reg",
            "first",
            "second",
            "third",
            "ot",
            "so",
        ]
        t["line"] = np.arange(len(t)) + 2
        parts.append(t.assign(source=url))
    v = pd.concat(parts, ignore_index=True)
    v["day"] = (
        pd.to_datetime(v.date + " " + v.time, format="%d.%m.%Y %H:%M", utc=True)
        .dt.tz_convert("America/New_York")
        .dt.strftime("%Y%m%d")
        .astype(int)
    )
    v = v[v.day.between(20150101, 20211231)].copy()
    v["home"] = v.h.map(TEAMS)
    v["away"] = v.a.map(TEAMS)
    v["alias"] = v.h.eq("Utah Mammoth") | v.a.eq("Utah Mammoth")
    v["h_reg"], v["a_reg"] = periods(v.reg)
    steps = np.array([periods(v[c]) for c in ["first", "second", "third"]])
    v["period_ok"] = (steps.sum(0).T == v[["h_reg", "a_reg"]].to_numpy()).all(1)
    assert v[KEY].notna().all().all()
    return v


def extract():
    chunks = []
    for y in range(2014, 2022):
        cols = [
            "gameId",
            "period",
            "time",
            "goal",
            "event",
            "team",
            "teamCode",
            "homeTeamCode",
            "awayTeamCode",
            "homeTeamWon",
            "shooterPlayerId",
            "goalieIdForShot",
            "shotDistance",
            "xGoal",
        ]
        x = pd.read_csv(OLD / f"tables/NHL_SHOTS_{y}.csv.gz", usecols=cols)
        x["source_row"] = np.arange(len(x)) + 2
        chunks.append(x)
    t = pd.concat(chunks, ignore_index=True)
    t = t.rename(
        columns={
            "gameId": "game_id",
            "shotDistance": "shot_distance",
            "event": "event_type",
            "source_row": "event_idx",
        }
    )
    t.event_type = t.event_type.replace({"MISS": "MISSED_SHOT"})
    t["event_team_type"] = t.team.str.lower()
    t["period_seconds"] = t.time - (t.period - 1) * 1200
    assert t.event_type.eq("GOAL").eq(t.goal.eq(1)).all()
    save("attempts", t, True)


def schedule():
    m = pd.read_csv(
        OLD / "tables/NHL_TEAM_STATS.csv.gz",
        usecols=[
            "gameId",
            "season",
            "team",
            "opposingTeam",
            "gameDate",
            "situation",
            "home_or_away",
            "goalsFor",
            "goalsAgainst",
            "shotsOnGoalFor",
        ],
    )
    m = m[m.situation.eq("all")].rename(
        columns={"gameId": "game_id", "gameDate": "day"}
    )
    for x in ["team", "opposingTeam"]:
        m[x] = m[x].replace(ALIASES)
    h = m[m.home_or_away.eq("HOME")].rename(
        columns={
            "team": "home",
            "opposingTeam": "away",
            "goalsFor": "home_mp",
            "goalsAgainst": "away_mp",
        }
    )
    b = m[m.home_or_away.eq("AWAY")].rename(
        columns={"team": "away", "opposingTeam": "home"}
    )
    d = h.merge(b, how="outer", on=["game_id", "season", *KEY], validate="1:1")
    assert d.home_mp.eq(d.goalsAgainst).all() and d.away_mp.eq(d.goalsFor).all()
    d = d[["game_id", "season", *KEY, "home_mp", "away_mp"]].copy()
    d["game_type"] = d.game_id.astype(str).str[4:6].map({"02": "REG", "03": "POST"})
    d["year"] = d.day // 10000
    return d


def build():
    a = schedule()
    x = read("attempts")
    for k in ["homeTeamCode", "awayTeamCode"]:
        x[k] = x[k].replace(ALIASES)
    for side in ["home", "away"]:
        x[side + "_goals"] = x.goal * x.event_team_type.eq(side)
        x[side + "_reg"] = x[side + "_goals"] * x.period.le(3)
    t = (
        x.groupby("game_id")
        .agg(
            shot_home=("homeTeamCode", "first"),
            shot_away=("awayTeamCode", "first"),
            attempts=("event_idx", "size"),
            winner=("homeTeamWon", "first"),
            home_reg=("home_reg", "sum"),
            away_reg=("away_reg", "sum"),
            home_play=("home_goals", "sum"),
            away_play=("away_goals", "sum"),
        )
        .reset_index()
    )
    d = a.merge(t, on="game_id", how="outer", validate="1:1")
    d["same_sides"] = d.shot_home.eq(d.home) & d.shot_away.eq(d.away)
    d["goals_agree"] = d.home_mp.eq(d.home_play) & d.away_mp.eq(d.away_play)
    d["same_winner"] = d.home_play.eq(d.away_play) | d.home_play.gt(d.away_play).eq(
        d.winner.eq(1)
    )
    d["clock_ok"] = ~d.game_id.isin(
        x.loc[x.period.le(3) & ~x.period_seconds.between(0, 1200), "game_id"]
    )
    z = compare()
    print("duplicate", z.duplicated(KEY, False).sum(), "raw", len(z))
    z = z[~z.duplicated(KEY, False)]
    j = d.merge(z, how="outer", on=KEY, validate="1:1", indicator=True)
    print(
        j._merge.value_counts().to_dict(),
        j[["same_sides", "goals_agree", "same_winner", "clock_ok"]].sum().to_dict(),
    )
    print(j[j._merge.eq("right_only")][KEY].head(4))
    j["reg_verified"] = (
        j.h_reg.eq(j.home_reg) & j.a_reg.eq(j.away_reg) & j.period_ok.eq(True)
    )
    j["training"] = (
        j.same_sides.eq(True)
        & j.goals_agree.eq(True)
        & j.clock_ok.eq(True)
        & j.same_winner.eq(True)
        & (j._merge.eq("left_only") | j.reg_verified)
        & j.game_type.notna()
    )
    print(
        j.groupby("year")
        .agg(
            games=("game_id", "size"),
            paired=("reg", "count"),
            verified=("reg_verified", "sum"),
            training=("training", "sum"),
        )
        .to_string()
    )
    if "--write" in sys.argv:
        save("schedule", j[j.game_id.notna()], True)
        save(
            "hockey_years",
            j.groupby(["year", "game_type"])
            .agg(
                games=("game_id", "size"),
                shots=("attempts", "sum"),
                matched=("reg", "count"),
                verified=("reg_verified", "sum"),
                agreement=("goals_agree", "sum"),
                training=("training", "sum"),
            )
            .reset_index(),
        )
        save(
            "hockey_exceptions",
            j[~j.training][
                [
                    "game_id",
                    *KEY,
                    "home_mp",
                    "away_mp",
                    "home_play",
                    "away_play",
                    "reg",
                    "home_reg",
                    "away_reg",
                    "same_sides",
                    "same_winner",
                    "clock_ok",
                    "source",
                    "line",
                ]
            ],
        )


if __name__ == "__main__":
    if "--extract" in sys.argv:
        extract()
    build()
