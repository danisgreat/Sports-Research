"""Historical MLB coaching rosters. Season labels do not identify effective dates."""

import json

import pandas as pd

from . import YEARS, cached, download, save
from .mlb import TEAMS


def plan():
    for year in YEARS:
        for team, abbr in TEAMS.items():
            if team not in (159, 160):
                yield (
                    year,
                    abbr,
                    f"https://statsapi.mlb.com/api/v1/teams/{team}/coaches?season={year}",
                )


def main():
    download([u for _, _, u in plan()])
    rows = []
    for year, team, u in plan():
        if not (data := cached(u)):
            continue
        for r in json.loads(data).get("roster", []):
            p = r["person"]
            rows.append(
                {
                    "team": team,
                    "year": year,
                    "pid": p["id"],
                    "name": p["fullName"],
                    "role": r.get("job"),
                    "title": r.get("title"),
                    "job_id": r.get("jobId"),
                    "source": u,
                }
            )
    d = pd.DataFrame(rows).drop_duplicates()
    print(len(d), d.groupby(["year", "team"]).ngroups, d.role.value_counts().head(10))
    save("mlb_staff", d, True)
    save(
        "staff_coverage",
        d.assign(manager=d.job_id.eq("MNGR"))
        .groupby(["year", "team"])
        .agg(
            roles=("pid", "size"),
            people=("pid", "nunique"),
            managers=("manager", "sum"),
            source=("source", "first"),
        )
        .reset_index(),
    )


if __name__ == "__main__":
    main()
