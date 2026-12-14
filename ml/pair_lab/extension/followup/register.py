"""Current coverage, including partial evidence and explicit exceptions."""

import pandas as pd

from ..qualification import monitor, trial
from . import OUT, PREV, REPORT, read, save


def report(name):
    return pd.read_csv(REPORT / (name + ".csv"))


def current():
    d = pd.read_csv(PREV / "current.csv")
    a = report("geelong")
    d["prior_now_dated"] = d.now_dated
    d["prior_unresolved"] = d.still_unresolved
    d["update"] = "unchanged"
    u = pd.read_csv(OUT / "portfolio/unresolved.csv")
    rows = [u[u.sport.eq("Rugby league")]]
    for r in a.itertuples():
        mask = d.sport.eq("Australian rules") & d["rank"].eq(20) & d.year.eq(r.year)
        assert mask.sum() == 1 and d.loc[mask, "still_unresolved"].all()
        reason = (
            "derived final date with score"
            if r.exact_score
            else "dated match evidence without score"
        )
        action = (
            "verify date against match sheet and recover schedule"
            if r.exact_score
            else "recover senior result and schedule"
        )
        d.loc[
            mask,
            [
                "update",
                "now_dated",
                "still_unresolved",
                "status_now",
                "date_source",
                "action_now",
                "action",
            ],
        ] = [reason, True, False, reason, r.notice, action, action]
        if not r.exact_score:
            rows.append(
                pd.DataFrame(
                    [
                        {
                            "sport": "Australian rules",
                            "rank": 20,
                            "year": r.year,
                            "finding": f"{r.date} {r.a} v {r.b}. {r.method}",
                            "needed": action,
                            "reference": r.notice,
                            "second_reference": r.reference,
                        }
                    ]
                )
            )
    d["partial_date_only"] = d["update"].eq("dated match evidence without score")
    d["alternative_only"] = ~(d.now_dated | d.still_unresolved)
    assert (d.now_dated.sum(), d.still_unresolved.sum(), d.alternative_only.sum()) == (
        1210,
        2,
        188,
    )
    assert (
        d.groupby(["sport", "year"]).size().eq(20).all()
        and not d.complete_schedule_verified.any()
    )
    save("current", d)
    save("unresolved", pd.concat(rows, ignore_index=True))
    save(
        "coverage",
        d.groupby("sport")
        .agg(
            slots=("year", "size"),
            dated=("now_dated", "sum"),
            new_date_only=("partial_date_only", "sum"),
            alternatives=("alternative_only", "sum"),
            undated=("still_unresolved", "sum"),
            complete=("complete_schedule_verified", "sum"),
        )
        .reset_index(),
    )


def weather():
    w = pd.concat([report(x) for x in ["grid_2018", "earlier_grid", "grid_comparison"]])
    a = read("airport", "depth").query("model=='GFS'")
    d = a[
        [
            "game_id",
            "year",
            "gameday",
            "station",
            "start",
            "taf_mph",
            "reported_wind_mph",
        ]
    ].merge(
        w.drop(columns=["taf_mph"]),
        on=["game_id", "station", "start"],
        how="outer",
        validate="1:1",
    )
    assert len(d) == 1138 and d.grid_mph.count() == 645 and d.taf_mph.count() == 1130
    d["both"] = d.grid_mph.notna() & d.taf_mph.notna()
    assert d.both.sum() == 637
    x = d[d.grid_mph.notna()]
    start, cycle, valid = [
        pd.to_datetime(x[k], utc=True) for k in ["start", "cycle", "valid"]
    ]
    assert cycle.lt(valid).all() and valid.eq(start.dt.floor("h")).all()
    assert x.reported.eq(x.reported_wind_mph).all()
    print(x.distance_km.max(), d[d.grid_mph.isna()].groupby("year").size())
    for col in ["grid", "taf"]:
        d["paired_" + col] = (d[col + "_mph"] - d.reported_wind_mph).abs().where(d.both)
    save(
        "wind_years",
        d.groupby("year")
        .agg(
            games=("game_id", "size"),
            grid=("grid_mph", "count"),
            taf=("taf_mph", "count"),
            paired=("both", "sum"),
            grid_mae=("paired_grid", "mean"),
            taf_mae=("paired_taf", "mean"),
        )
        .reset_index(),
    )
    save(
        "wind_open",
        d.loc[
            ~d.both, ["game_id", "gameday", "station", "start", "taf_mph", "grid_mph"]
        ],
    )
    save("wind_panel", d, True)


if __name__ == "__main__":
    current()
    weather()
    pairs = pd.read_csv(OUT / "portfolio/pair_checks.csv")
    assert len(pairs) == 56 and not pairs.eligible_live.any()
    q = pd.DataFrame(monitor(trial.STORE))
    print(q)
    save("prospective", q)
