"""Select the current research snapshot. Preserve earlier source passes and every exclusion."""

import pandas as pd

from . import save
from .register import KEY, read, summarise
from .simulation import main as simulate

CLOSURES = {
    ("Tennis", 3): (
        "cancelled",
        "https://www.wimbledon.com/pdf/2020_Compendium.pdf#page=22",
    ),
    ("Tennis", 13): (
        "postponed",
        "https://lavercup.com/news/2020/11/24/dominic-thiem-heading-to-boston-for-laver-cup-2021",
    ),
    ("Tennis", 14): (
        "cancelled",
        "https://www.atptour.com/en/news/revised-atp-tour-calendar-13-august-2020",
    ),
    ("Australian rules", 3): (
        "cancelled",
        "https://www.afl.com.au/news/462777/vfl-forced-to-cancel-season-after-covid-spike",
    ),
}


def records():
    old = read("reviewed_samples")
    late = pd.concat(
        [
            read(name).assign(stage=name)
            for name in ("fall", "finals", "playoffs", "extras")
        ],
        ignore_index=True,
    )
    late["feed"] = late.feed.replace({"regular": "ha", "autumn": "football"})
    late["substitute"] = late.substitute.eq(True)
    late["scoring_log_ok"] = False
    late["phase"] = late.phase.fillna("")
    late.loc[late.league.eq("AHL") & late.year.eq(2021), "phase"] = (
        "Pacific Division postseason"
    )
    d = pd.concat([old, late], ignore_index=True)
    d["phase"] = d.phase.fillna("")
    d["reason"] = ""
    # The original 2015 KHL archive crosses into a playoff block without a standard table delimiter.
    d.loc[d.league.eq("KHL") & d.date.between("2015-02-25", "2015-06-30"), "reason"] = (
        "2015 playoff date block"
    )
    extra = d[d.stage.isin(["fall", "playoffs"])]
    both = pd.concat(
        [extra[["feed", "league", "date"]].assign(side=extra[k]) for k in ["a", "b"]]
    )
    d.loc[both[both.duplicated(keep=False)].index, "reason"] = "ambiguous team date"
    d.loc[
        d.duplicated(["feed", "league", "date", "a", "b"], keep=False)
        & d.stage.isin(["fall", "playoffs"]),
        "reason",
    ] = "repeat fixture"
    d.loc[d.a.isna() | d.b.isna() | d.a.eq(d.b), "reason"] = "invalid sides"
    save("later_exclusions", d[d.reason != ""], True)
    return d[d.reason == ""].copy().reset_index(drop=True)


def directory(d):
    x, counts = summarise(d)
    for name, col, label in [
        ("edition_results", "edition_finals", "annual_only"),
        ("tour_weeks", "weekly_finals", "week_only"),
    ]:
        evidence = read(name).groupby(KEY).size().rename(col)
        x = x.merge(evidence, on=KEY, how="left", validate="1:1")
        x[col] = x[col].fillna(0).astype(int)
        x.loc[x[col].gt(0) & x.updated_status.eq("unlinked"), "updated_status"] = label
    for (sport, r), (state, ref) in CLOSURES.items():
        i = (
            x.sport.eq(sport)
            & x["rank"].eq(r)
            & x.year.eq(2020)
            & x.updated_status.eq("unlinked")
        )
        x.loc[i, "updated_status"] = state
        x.loc[i, "cancellation_reference"] = ref
    x["follow_up"] = x.updated_status.map(
        {
            "dated_fixtures": "Compare match IDs and phases with a complete official schedule, then audit fields",
            "unlinked": "Confirm edition and obtain dated schedule and scores",
            "alternate_only": "Keep substitute separate and check original edition",
            "annual_only": "Recover calendar dates and full schedules from event records",
            "week_only": "Resolve tournament weeks to actual match dates using daily draws",
            "draw_only": "Recover individual dates and scores from daily orders of play",
            "cancelled": "No fixtures for cancelled edition. Keep any substitutes separate",
            "postponed": "Track rescheduled edition in actual year played",
        }
    )
    x.loc[
        x.updated_status.eq("unlinked")
        & x.exception.str.contains(
            "PRE_LAUNCH|NO_EDITION|NO_FINALS_EDITION|POSTPONED", na=False
        ),
        "follow_up",
    ] = "Check edition exception and seek a documented substitute"
    save("active_coverage", x)
    save("active_remaining", x[x.updated_status != "dated_fixtures"])
    save("active_series", counts)
    stat = pd.crosstab(x.sport, x.updated_status).join(
        x.groupby("sport").newly_dated.sum()
    )
    save("active_by_sport", stat.reset_index())
    print(stat.sum().to_dict(), flush=True)


def main():
    d = records()
    save("active_samples", d, True)
    directory(d)
    d["has_lineup"] = d.lineup.notna() & ~d.lineup.isin(["null", "[null, null]", "{}"])
    d["has_official"] = d.officials.notna() & ~d.officials.isin(["null", "{}"])
    d["total"] = d.score_a + d.score_b
    d["score_basis"] = d.score_basis.fillna("published score")
    groups = [*KEY, "feed", "league", "substitute", "score_basis"]
    annual = (
        d.groupby(groups)
        .agg(
            samples=("date", "size"),
            first=("date", "min"),
            last=("date", "max"),
            venues=("venue", "count"),
            officials=("has_official", "sum"),
            lineups=("has_lineup", "sum"),
            scoring_logs=("scoring_log_ok", "sum"),
            reports_linked=("report_link", "count"),
            mean_total=("total", "mean"),
            sd_total=("total", "std"),
        )
        .reset_index()
    )
    save("active_annual", annual)
    save(
        "active_phases",
        d.groupby([*groups, "phase"]).size().rename("samples").reset_index(),
    )
    print(
        len(d), d.source.nunique(), annual.sum(numeric_only=True).to_dict(), flush=True
    )
    simulate("active_samples", "_active")


if __name__ == "__main__":
    main()
