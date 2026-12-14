"""Manually checked third-source score resolutions. Never overwrite staging files."""

import pandas as pd

from . import save
from .register import read, summarise
from .simulation import main as simulate

# Date and scores use the ordered club keys in comparisons, not home designation.
CHECKED = {
    "2017-12-27": (
        "Central Districts",
        "Northern Districts",
        201,
        152,
        "https://cricketfieldguide.com/match/central-districts-v-northern-districts-01m4y5zd69e57tknh253m4rj57",
    ),
    "2018-01-09": (
        "Central Districts",
        "Otago",
        217,
        99,
        "https://www.dream11.com/cricket/match/central-districts-vs-otago-super-smash-2017-18-match-25",
    ),
    "2019-03-10": (
        "Gujarat",
        "Maharashtra",
        143,
        149,
        "https://www.ipl.com/matches/syed-mushtaq-ali-trophy-112301/gujarat-vs-maharashtra-40175/scorecard",
    ),
    "2019-03-08": (
        "Delhi",
        "Vidarbha",
        83,
        85,
        "https://www.cricbuzz.com/live-cricket-scores/22214/vid-vs-del-super-league-group-b-a2-vs-b1-syed-mushtaq-ali-trophy-2019",
    ),
    "2020-10-10": (
        "Queensland",
        "Tasmania",
        529,
        470,
        "https://cricketdatabase.com/matches/2020-10-10-tasmania-v-queensland",
    ),
    "2021-03-06": (
        "New South Wales",
        "South Australia",
        664,
        660,
        "https://www.cricbuzz.com/cricket-series/3269/sheffield-shield-2020-21/matches",
    ),
    "2021-10-07": (
        "Queensland",
        "Tasmania",
        355,
        696,
        "https://www.cricbuzz.com/live-cricket-scores/39202/ql-vs-tas-2nd-match-sheffield-shield-2021-22",
    ),
    "2021-04-17": (
        "Peel Thunder",
        "South Fremantle",
        77,
        95,
        "https://next.wafl.com.au/match/league-south-fremantle-v-peel-thunder-round-3-2021",
    ),
}


def reviewed():
    pairs = read("comparisons")
    pool = read("excluded_rows")
    rows = []
    decisions = []
    for q in pairs[~pairs.scores_agree].itertuples():
        a, b, x, y, url = CHECKED[q.date]
        if (q.team1, q.team2, q.s1_y, q.s2_y) != (a, b, x, y):
            raise ValueError("Changed conflict")
        r = pool[
            (pool.date == q.date)
            & (pool.source == q.source_y)
            & (pool.reason == "two-source score disagreement")
            & (
                (
                    (pool.a == a)
                    & (pool.b == b)
                    & (pool.score_a == x)
                    & (pool.score_b == y)
                )
                | (
                    (pool.a == b)
                    & (pool.b == a)
                    & (pool.score_a == y)
                    & (pool.score_b == x)
                )
            )
        ]
        if len(r) != 1:
            raise ValueError("Review ambiguous")
        rows.append(r.assign(reason="", verified_with=url))
        decisions.append(
            {
                "date": q.date,
                "team_1": a,
                "team_2": b,
                "retained_1": x,
                "retained_2": y,
                "discarded_1": q.s1_x,
                "discarded_2": q.s2_x,
                "retained": q.source_y,
                "discarded": q.source_x,
                "additional_source": url,
            }
        )
    if len(rows) != len(CHECKED):
        raise ValueError("review scope")
    return pd.concat([read("samples"), *rows], ignore_index=True), pd.DataFrame(
        decisions
    )


def main():
    t, decisions = reviewed()
    save("resolutions", decisions)
    save("reviewed_samples", t, True)
    x, c = summarise(t)
    save("reviewed_coverage", x)
    save("reviewed_series", c)
    t["has_lineup"] = t.lineup.notna() & ~t.lineup.isin(["null", "[null, null]", "{}"])
    t["has_official"] = t.officials.notna() & ~t.officials.isin(["null", "{}"])
    t["total"] = t.score_a + t.score_b
    annual = (
        t.groupby(["sport", "rank", "year", "feed", "league", "substitute"])
        .agg(
            samples=("date", "size"),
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
    save("reviewed_annual", annual)
    print(annual.sum(numeric_only=True).to_dict(), flush=True)
    simulate("reviewed_samples", "_reviewed")


if __name__ == "__main__":
    main()
