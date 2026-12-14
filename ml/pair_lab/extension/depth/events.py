"""Read original Retrosheet data. Retain game identity and flag any score or state conflicts."""

import io
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

from . import YEARS, cached, save
from .intake import retro


def table(name, member, cols=None):
    url = f"https://www.retrosheet.org/downloads/{name}.zip"
    with ZipFile(io.BytesIO(cached(url))) as z:
        return pd.read_csv(
            z.open(member), low_memory=False, encoding="latin1", usecols=cols
        )


def state(d, suffix):
    return (
        sum(d[f"br{i}_{suffix}"].notna().astype(int) * 2 ** (i - 1) for i in (1, 2, 3))
        + 8 * d[f"outs_{suffix}"]
    )


def playable(d):
    """Discard only duplicate sequences with equal analytic fields and no-play markers."""
    key = d.gid.eq("ANA201904040")
    if key.sum() == 180:
        g = d[key].drop(columns="event").reset_index(drop=True)
        if not g.iloc[:90].equals(g.iloc[90:].reset_index(drop=True)):
            raise ValueError("2019 sequence requires new review")
        d = d.drop(d[key].index[90:])
    markers = d[d.event.eq("NP")]
    if markers.runs.ne(0).any() or markers.pa.ne(0).any():
        raise ValueError("Non-empty marker")
    return d[~d.event.eq("NP")].copy()


def main():
    g = table("gameinfo", "gameinfo.csv")
    g = g[g.season.isin(YEARS)].copy()
    g["day"] = pd.to_datetime(g.date.astype(str), format="%Y%m%d").dt.strftime(
        "%Y-%m-%d"
    )
    assert g.gid.is_unique
    names = table("biodata", "biofile0.csv", ["id", "usename", "lastname"])
    staff = table("biodata", "coaches0.csv")
    staff = staff[staff.year.isin(YEARS)].merge(
        names, on="id", how="left", validate="m:1"
    )
    print(len(staff), staff.role.value_counts().head(), flush=True)
    if "--write" in sys.argv:
        save("coaches", staff, True)
    totals = []
    transitions = []
    batters = []
    pitchers = []
    for y in YEARS:
        cols = [
            "gid",
            "inning",
            "top_bot",
            "vis_home",
            "batteam",
            "pitteam",
            "batter",
            "pitcher",
            "pa",
            "ab",
            "single",
            "double",
            "triple",
            "hr",
            "walk",
            "k",
            "hbp",
            "sh",
            "sf",
            "gdp",
            "outs_pre",
            "outs_post",
            "br1_pre",
            "br2_pre",
            "br3_pre",
            "br1_post",
            "br2_post",
            "br3_post",
            "runs",
            "rbi",
            "nump",
            "score_v",
            "score_h",
        ]
        with ZipFile(io.BytesIO(cached(retro(y)))) as z:
            d = playable(
                pd.read_csv(
                    z.open(f"{y}plays.csv"), usecols=cols + ["event"], low_memory=False
                )
            )
        d["start_state"] = state(d, "pre")
        d["end_state"] = np.minimum(24, state(d, "post"))
        d["outs"] = d.outs_post - d.outs_pre
        d["away_runs"] = d.runs.where(d.vis_home == 0, 0)
        d["home_runs"] = d.runs.where(d.vis_home == 1, 0)
        v = d.groupby("gid")[["away_runs", "home_runs"]].cumsum()
        d["score_error"] = (v.away_runs - d.away_runs != d.score_v) | (
            v.home_runs - d.home_runs != d.score_h
        )
        same = (
            d.gid.eq(d.gid.shift())
            & d.inning.eq(d.inning.shift())
            & d.top_bot.eq(d.top_bot.shift())
        )
        d["state_error"] = (
            (same & d.start_state.ne(d.end_state.shift()))
            | ~d.outs.between(0, 3)
            | ~d.runs.between(0, 4)
            | ~d.start_state.between(0, 23)
        )
        d["early"] = d.runs.where(d.inning.le(5), 0)
        t = (
            d.groupby("gid")
            .agg(
                plays=("gid", "size"),
                plate_appearances=("pa", "sum"),
                V=("away_runs", "sum"),
                H=("home_runs", "sum"),
                score_error=("score_error", "sum"),
                state_error=("state_error", "sum"),
                five=("early", "sum"),
            )
            .reset_index()
        )
        t = t.merge(
            g[g.season.eq(y)], on="gid", validate="1:1", how="outer", indicator=True
        )
        t["totals_ok"] = t.H.eq(t.hruns) & t.V.eq(t.vruns)
        t["states_ok"] = t.state_error.eq(0) & t.score_error.eq(0) & t.totals_ok
        print(y, len(t), len(d), t.totals_ok.sum(), t.states_ok.sum(), flush=True)
        totals.append(t)
        valid = d[d.gid.isin(t.loc[t.totals_ok, "gid"])]
        bat = (
            valid.groupby(["gid", "batteam", "batter"])[
                [
                    "pa",
                    "ab",
                    "single",
                    "double",
                    "triple",
                    "hr",
                    "walk",
                    "k",
                    "hbp",
                    "sh",
                    "sf",
                    "gdp",
                    "rbi",
                ]
            ]
            .sum()
            .reset_index()
        )
        bat["hits"] = bat.single + bat.double + bat.triple + bat.hr
        bat["bases"] = bat.hits + bat.double + 2 * bat.triple + 3 * bat.hr
        batters.append(bat)
        pit = (
            valid.groupby(["gid", "pitteam", "pitcher"])[
                ["pa", "outs", "single", "double", "triple", "hr", "walk", "k", "hbp"]
            ]
            .sum()
            .reset_index()
        )
        pitchers.append(pit)
        ok = d[d.gid.isin(t.loc[t.states_ok, "gid"])]
        trans = (
            ok.groupby(["gid", "start_state", "end_state", "runs"])
            .size()
            .reset_index(name="n")
        )
        transitions.append(trans)
    games = pd.concat(totals)
    if "--write" in sys.argv:
        save("games_checked", games, True)
        save("batting_checked", pd.concat(batters), True)
        save("pitching_checked", pd.concat(pitchers), True)
        save("transitions_checked", pd.concat(transitions), True)
        save(
            "event_checked",
            games.groupby(["season", "gametype"])
            .agg(
                games=("gid", "size"),
                events=("plays", "sum"),
                pa=("plate_appearances", "sum"),
                totals=("totals_ok", "sum"),
                states=("states_ok", "sum"),
            )
            .reset_index(),
        )


if __name__ == "__main__":
    main()
