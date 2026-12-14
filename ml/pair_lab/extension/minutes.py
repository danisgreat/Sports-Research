"""Pregame NBA player workloads and constrained replacement scenarios."""

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
)
from threadpoolctl import threadpool_limits

from . import DATA, OLD, save
from .availability import clubs


def allocate(weights, absent, slots=5, duration=48):
    w = np.where(absent, 0.0, np.maximum(weights, 1.0e-8))
    if np.count_nonzero(w) < slots:
        return np.full(len(w), np.nan)
    left = slots * duration
    out = np.zeros_like(w)
    while left > 1.0e-7:
        proposed = w * (left / w.sum())
        full = proposed >= duration
        if not full.any():
            out += proposed
            break
        out[full] = duration
        w[full] = 0
        left -= duration * full.sum()
    return out


def key(x):
    return (
        x.str.normalize("NFKD")
        .str.encode("ascii", "ignore")
        .str.decode("ascii")
        .str.lower()
        .str.replace("[^a-z]", "", regex=True)
    )


def reports(report_path=DATA / "nba_reports_checked.csv.gz"):
    s = (
        pd.read_csv(DATA / "espn_schedules.csv.gz", low_memory=False)
        .query("league=='nba'")
        .copy()
    )
    mapping = clubs()
    s["match"] = s.b.map(mapping) + "@" + s.a.map(mapping)
    s = s.dropna(subset=["match"]).drop_duplicates(["date", "match"], keep=False)
    r = pd.read_csv(report_path).merge(
        s[["date", "match", "start"]], on=["date", "match"]
    )
    r["name"] = key(r.player)
    r["issued"] = pd.to_datetime(r.report_time, utc=True)
    r["lead"] = (
        pd.to_datetime(r.start, utc=True, format="mixed") - r.issued
    ).dt.total_seconds() / 60
    ident = ["date", "match", "team", "name"]
    return (
        r[(r.lead >= 15) & (r.lead < 2880)]
        .drop_duplicates(ident + ["issued"], keep=False)
        .sort_values("issued")
        .drop_duplicates(ident, keep="last")[
            ident + ["status", "lead", "report_time", "source"]
        ]
    )


def valid_budgets(minutes):
    # Each overtime adds five minutes for each of five players. Allow for
    # rounding of the individual clocks, including games with 3+ overtimes.
    extra = np.rint((minutes - 240) / 25)
    return (extra >= 0) & ((minutes - 240 - 25 * extra).abs() <= 1)


def panel(report_path=DATA / "nba_reports_checked.csv.gz"):
    d = pd.read_csv(OLD / "tables/NBA_PLAYER_BOXES.csv.gz", low_memory=False).rename(
        columns={"teamTricode": "team", "personId": "pid"}
    )
    d["day"] = pd.to_datetime(d.date)
    d["name"] = key(d.personName)
    clock = d.minutes.fillna("0:0").str.split(":", expand=True).astype(float)
    d["mins"] = clock[0] + clock[1] / 60
    g = ["team", "game_id"]
    d["budget"] = d.groupby(g).mins.transform("sum")
    valid = valid_budgets(d.budget)
    valid &= d.groupby("game_id").team.transform("nunique").eq(2)
    valid &= (
        d.groupby("game_id").budget.transform("max")
        - d.groupby("game_id").budget.transform("min")
        <= 1
    )
    d = d[valid.groupby(d.game_id).transform("all")].copy()
    d["target"] = d.mins * 240 / d.budget
    d["played"] = (d.mins > 0).astype(int)
    d["points"] = d.points.fillna(0)
    dates = d.drop_duplicates(g)[
        g + ["date", "day", "matchup", "season_year"]
    ].sort_values("day")
    dates["seq"] = dates.groupby(["team", "season_year"]).cumcount()
    opp = dates.matchup.str.split().str[-1]
    dates["match"] = np.where(
        dates.matchup.str.contains("@"), dates.team + "@" + opp, opp + "@" + dates.team
    )
    d = d.merge(dates[g + ["seq"]], on=g)
    # Roster candidates consist only of names listed on a previous same-season sheet.
    past = d[
        [
            "team",
            "season_year",
            "seq",
            "day",
            "name",
            "pid",
            "played",
            "target",
            "points",
        ]
    ].rename(columns={"day": "prior_day", "target": "prior"})
    a = pd.concat(
        [past.assign(seq=past.seq + i, lag=i) for i in range(1, 6)], ignore_index=True
    )
    a = a.merge(dates, on=["team", "season_year", "seq"])
    a["gap"] = (a.day - a.prior_day).dt.days
    a = a[a.gap.between(1, 45)].sort_values("lag")
    p = (
        a.groupby(g + ["pid"], sort=False)
        .agg(
            name=("name", "first"),
            gap=("gap", "first"),
            lag=("lag", "first"),
            last=("prior", "first"),
            avg=("prior", "mean"),
            maximum=("prior", "max"),
            sd=("prior", "std"),
            used=("played", "mean"),
            games=("played", "size"),
            pts=("points", "sum"),
            work=("prior", "sum"),
        )
        .reset_index()
    )
    p["rate"] = (p.pts + 12) / (p.work + 30)
    p = p.merge(dates, on=g).merge(
        d[g + ["pid", "target", "played"]], on=g + ["pid"], how="left", validate="1:1"
    )
    p[["target", "played"]] = p[["target", "played"]].fillna(0)
    p.loc[p.duplicated(g + ["name"], keep=False), "name"] = None
    p = p.merge(
        reports(report_path),
        on=["date", "match", "team", "name"],
        how="left",
        validate="m:1",
    )
    p["status_code"] = p.status.map(
        {"Out": 0, "Doubtful": 1, "Questionable": 2, "Probable": 3, "Available": 4}
    ).fillna(-1)
    p["vacated"] = (
        p.avg.where(p.status.eq("Out"), 0).groupby([p.team, p.game_id]).transform("sum")
    )
    p["share"] = p.avg / p.groupby(g).avg.transform("sum").clip(lower=1)
    return p, dates


def main(report_path=DATA / "nba_reports_checked.csv.gz", writer=save):
    data, dates = panel(report_path)
    features = [
        "gap",
        "lag",
        "last",
        "avg",
        "maximum",
        "sd",
        "used",
        "games",
        "rate",
        "share",
        "status_code",
        "vacated",
    ]
    train = data[data.date < "2021"]
    test = data[data.date >= "2021"].copy().reset_index(drop=True)
    active = train[train.played == 1]
    with threadpool_limits(3):
        params = {
            "max_iter": 80,
            "max_leaf_nodes": 15,
            "min_samples_leaf": 80,
            "random_state": 42,
            "early_stopping": False,
        }
        test["p_play"] = (
            HistGradientBoostingClassifier(**params)
            .fit(train[features], train.played)
            .predict_proba(test[features])[:, 1]
        )
        test["conditional"] = (
            HistGradientBoostingRegressor(**params)
            .fit(active[features], active.target)
            .predict(test[features])
            .clip(0, 48)
        )
    test["expected"] = test.p_play * test.conditional
    test["out"] = test.status.eq("Out")
    results = []
    for _, q in test.groupby(["team", "game_id"]):
        absent = q.out.to_numpy()
        v = q.expected.to_numpy()
        base = allocate(v, absent)
        if np.isnan(base).any():
            continue
        star = base.argmax()
        shocked = absent.copy()
        shocked[star] = True
        alt = allocate(v, shocked)
        results.append(
            q.assign(
                minutes=base,
                baseline=allocate(q.avg, absent),
                removed=q.pid.iloc[star],
                replacement=alt,
                point_change=(alt - base) * q.rate,
            )
        )
    z = pd.concat(results)
    writer("nba_minutes", z, True)
    rows = []
    for label, x in [
        ("all", z),
        ("known_status", z[z.status.notna()]),
        ("unknown_status", z[z.status.isna()]),
    ]:
        rows.append(
            {
                "sample": label,
                "rows": len(x),
                "team_games": x.groupby(["game_id", "team"]).ngroups,
                "mae": (x.minutes - x.target).abs().mean(),
                "prior_mae": (x.baseline - x.target).abs().mean(),
                "play_brier": ((x.p_play - x.played) ** 2).mean(),
                "actual_minutes": x.target.sum(),
                "all_2021_team_games": sum(dates.date >= "2021"),
                "unavailable_but_played": int((x.out & x.played.eq(1)).sum()),
            }
        )
    t = pd.DataFrame(rows)
    writer("nba_workload", t)
    print(t.to_string(index=False))


if __name__ == "__main__":
    main()
