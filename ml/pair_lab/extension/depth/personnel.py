"""Keep game, annual and published personnel facts on separate timelines."""

import json

import pandas as pd

from . import cached, download, save
from .align import read
from .players import register


def news():
    rows = [
        (
            "2015-05-04",
            "MIL",
            "Craig Counsell",
            "named manager",
            "news/craig-counsell-named-brewers-manager/c-122248348",
        ),
        (
            "2015-05-18",
            "MIA",
            "Dan Jennings",
            "named manager",
            "news/marlins-name-dan-jennings-manager/c-125116634",
        ),
        (
            "2015-06-26",
            "PHI",
            "Pete Mackanin",
            "interim after Sandberg resignation",
            "news/ryne-sandberg-resigns-as-phillies-manager-c133041334",
        ),
        (
            "2018-07-15",
            "SLN",
            "Mike Shildt",
            "interim after Matheny dismissal",
            "cardinals/news/cardinals-dismiss-manager-mike-matheny-c285883856",
        ),
        (
            "2020-01-29",
            "HOU",
            "Dusty Baker Jr.",
            "named manager",
            "press-release/dusty-baker-named-new-astros-manager",
        ),
        (
            "2020-02-11",
            "BOS",
            "Ron Roenicke",
            "interim appointment",
            "press-release/press-release-red-sox-name-ron-roenicke-interim-manager",
        ),
        (
            "2020-11-06",
            "BOS",
            "Alex Cora",
            "named for 2021",
            "press-release/press-release-red-sox-name-alex-cora-manager",
        ),
        (
            "2021-10-25",
            "MLB",
            "Tom Hallion",
            "World Series primary crew chief",
            "press-release/press-release-umpires-for-the-2021-world-series-announced",
        ),
    ]
    p = pd.DataFrame(rows, columns=["published", "team", "person", "event", "source"])
    p.source = "https://www.mlb.com/" + p.source
    return p


def main():
    d = read("mlb_staff")
    t = read("coaches")
    t["pid"] = t.id.map(register())
    p = news()
    for row in p.iloc[:-1].itertuples():
        assert (
            (d.name == row.person)
            & (d.team == row.team)
            & d.role.str.contains("Manager")
        ).any()
    save("news", p)
    lookup = {
        "1B": "First Base Coach",
        "3B": "Third Base Coach",
        "Pitching": "Pitching Coach",
        "Hitting": "Hitting Coach",
        "Bench": "Bench Coach",
        "Bullpen": "Bullpen Coach",
    }
    t["primary"] = t.role.map(lookup)
    keys = ["year", "team", "pid"]
    t = t.merge(
        d.groupby(keys)
        .role.agg(lambda x: "|".join(sorted(set(x))))
        .rename("official_roles")
        .reset_index(),
        how="left",
        on=keys,
        validate="m:1",
    )
    t["role_match"] = [
        isinstance(r, str) and k in r.split("|")
        for k, r in zip(t.primary, t.official_roles, strict=True)
    ]
    t["person_match"] = t.official_roles.notna()
    save("coach_tenures", t, True)
    v = (
        t.groupby(["year", "team"])
        .agg(
            retro=("id", "size"),
            people_found=("person_match", "sum"),
            exact_roles=("role_match", "sum"),
        )
        .reset_index()
    )
    managers = (
        d[d.role.str.contains("Manager")]
        .groupby(["year", "team"])
        .name.agg(lambda x: "|".join(sorted(set(x))))
    )
    v = v.merge(
        managers.rename("managers"), on=["year", "team"], how="left", validate="1:1"
    )
    print(v.managers.count(), t.person_match.sum(), t.role_match.sum())
    save("coaching_checks", v)
    a = read("crew_comparison")
    a = a[a.mapped.notna() | a.person.ne("NO UMPIRE") & a.pid.notna()].copy()
    a["finding"] = "agree"
    a.loc[~a.agreed, "finding"] = "unresolved"
    affected = a[~a.agreed].game.unique()
    urls = {
        g: f"https://statsapi.mlb.com/api/v1.1/game/{g}/feed/live" for g in affected
    }
    download(urls.values())
    for g, u in urls.items():
        j = json.loads(cached(u))
        assert j["gamePk"] == g
        mask = a.game.eq(g) & ~a.agreed
        a.loc[mask, "feed"] = u
        if resume := j["gameData"]["datetime"].get("resumeDate"):
            a.loc[mask, "finding"] = "suspended, opening and resumed crew may differ"
            a.loc[mask, "resume_date"] = resume
        if g == 567184:
            a.loc[mask, "finding"] = "Gonzalez exited after fourth, Wolf moved to plate"
            a.loc[mask, "news"] = (
                "https://www.closecallsports.com/2019_05_12_archive.html"
            )
        if g == 634159:
            a.loc[mask, "finding"] = "StatMuse supports Retrosheet, MLB reverses bases"
            a.loc[mask, "news"] = (
                "https://www.statmuse.com/mlb/game/5-11-2021-stl-at-mil-222721"
            )
    save("position_conflicts", a[~a.agreed])
    save("crew_review", a, True)
    save("assignments", read("crew_history").query("person!='NO UMPIRE'"), True)
    print(a.finding.value_counts())
    m = read("park_checks")
    save(
        "park_differences",
        m[m.temp_delta.ne(0) | m.wind_delta.ne(0)][
            [
                "gid",
                "game",
                "day",
                "venue",
                "temperature",
                "temp",
                "temp_delta",
                "wind_mph",
                "windspeed",
                "wind_delta",
                "source",
            ]
        ],
    )


if __name__ == "__main__":
    main()
