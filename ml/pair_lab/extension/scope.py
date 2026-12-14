"""Preserve edition exceptions and direct/replacement separation for each of 1,400 slots."""

import pandas as pd

from . import AUDIT, DATA, OLD, PRIVATE, save


def local():
    rows = []

    def add(t, sport, rank, label, key="date"):
        for year, n in (
            pd.to_datetime(t[key], format="mixed", errors="coerce")
            .dt.year.value_counts()
            .items()
        ):
            if 2015 <= year <= 2021:
                rows.append(
                    {
                        "sport": sport,
                        "rank": rank,
                        "year": int(year),
                        "league": label,
                        "feed": "prior archive",
                        "games": n,
                    }
                )

    folder = PRIVATE / "backfill_2021/top20"
    for label, sport, rank in [
        ("sydney_afl", "Australian rules", 16),
        ("spring_league", "American football", 15),
        ("italian_football", "American football", 16),
        ("austrian_football", "American football", 17),
        ("argentina", "Soccer", 12),
        ("concacaf", "Soccer", 15),
        ("j1_openfootball", "Soccer", 17),
        ("next_gen", "Tennis", 14),
        ("atp_cup", "Tennis", 12),
        ("laver_cup", "Tennis", 13),
    ]:
        t = pd.read_csv(folder / label / "tables/RESULTS.csv")
        add(t, sport, rank, label)
    t = pd.read_csv(folder / "prod2/tables/DATED_RESULTS.csv").dropna(
        subset=["source_home_score", "source_away_score"]
    )
    add(t, "Rugby union", 11, "Pro D2", "reported_match_date")
    t = pd.read_csv(folder / "olympic_team/tables/FIXTURES.csv")
    for label, d in t.groupby("event"):
        if "basketball" in label:
            add(d, "Basketball", 3, label)
        if "baseball" in label:
            add(d, "Baseball", 11, label)
    t = pd.read_csv(folder / "state_rugby/tables/FIXTURES.csv").dropna(
        subset=["home_score", "away_score"]
    )
    for label, d in t.groupby("competition"):
        rank = {
            "NSW Women's Premiership": 14,
            "QRL Women's Premiership": 15,
            "Jersey Flegg Cup": 16,
            "SG Ball Cup": 17,
            "Harold Matthews Cup": 18,
        }[label]
        add(d, "Rugby league", rank, label)
    for fname, sport, rank, name in [
        (
            "wiki_american_football",
            "American football",
            10,
            "American Football/IFAF World Championship",
        ),
        ("basketball_greek", "Basketball", 9, "Basketball/Greek Basket League"),
        ("wiki_basketball", "Basketball", 10, "Basketball/NBA G League"),
    ]:
        t = pd.read_csv(PRIVATE / "missing_comps/tables" / (fname + "_games.csv"))
        add(t[t.competition.eq(name)], sport, rank, name)
    return pd.DataFrame(rows)


ALIASES = {
    ("Soccer", 1): ["Champions League"],
    ("Soccer", 5): ["1. Bundesliga"],
    ("Soccer", 7): ["FIFA World Cup", "UEFA Euro"],
    ("Soccer", 9): ["Brasileirao Serie A", "Copa Libertadores"],
    ("Soccer", 10): ["UEFA Europa League"],
    ("Soccer", 20): ["Super Lig"],
    ("Basketball", 6): ["NBL"],
    ("Basketball", 13): ["LBA Serie A"],
    ("Ice hockey", 2): ["IIHF World Championship"],
    ("Ice hockey", 5): ["National League"],
    ("Ice hockey", 10): ["Champions Hockey League", "Denmark Metal Ligaen"],
    ("Ice hockey", 14): ["Norway Eliteserien"],
    ("Cricket", 1): ["Men's T20I"],
    ("Cricket", 2): ["Men's ODI"],
    ("Cricket", 3): ["Men's Test"],
    ("Cricket", 6): ["Women's ODI"],
    ("Cricket", 9): ["The Hundred Men", "The Hundred Women"],
    ("Rugby league", 9): ["Championship"],
    ("Rugby league", 11): ["League One"],
    ("Rugby union", 7): ["United Rugby Championship"],
    ("Rugby union", 9): ["Japan League One"],
}


def main():
    register = pd.read_csv(AUDIT / "annual_scope_coverage_2015_2021.csv").fillna("")
    if len(register) != 1400 or register.duplicated(["sport", "rank", "year"]).any():
        raise ValueError("Invalid scope")
    prev = OLD / "annual_2015_2021"
    trends = pd.read_csv(prev / "COMPETITION_YEAR_TRENDS.csv")
    draws = (
        pd.read_csv(prev / "TENNIS_COMPETITION_TRENDS_BY_EDITION_YEAR.csv")
        .groupby(["competition_group", "year"])
        .draw_entries.sum()
    )
    labels = {}
    for t in register.drop_duplicates(["sport", "rank"]).itertuples():
        for name in t.competition_group.split(" / ") + ALIASES.get(
            (t.sport, t.rank), []
        ):
            labels[t.sport, name.casefold()] = t.rank
    frames = []
    for key in ("openfootball", "mlb_schedule", "espn_schedules"):
        f = pd.read_csv(
            DATA / (key + ".csv.gz"), low_memory=False, dtype={"game_id": str}
        )
        if (
            f.duplicated(["sport", "league", "game_id"]).any()
            or not pd.to_datetime(f.date).dt.year.eq(f.year).all()
        ):
            raise ValueError(key)
        f["feed"] = key
        frames.append(f)
    extra = pd.concat(frames, ignore_index=True)
    summary = (
        extra.groupby(["sport", "rank", "year", "league", "feed"])
        .agg(
            games=("game_id", "size"),
            venues=("venue", "count"),
            first=("date", "min"),
            last=("date", "max"),
        )
        .reset_index()
    )
    summary = pd.concat([summary, local()], ignore_index=True)
    save("supplements", summary)
    by = {}
    for t in trends.itertuples():
        rank = labels.get((t.sport, t.competition.casefold()))
        if rank:
            by.setdefault((t.sport, rank, t.year), []).append(
                (t.competition, t.feed, t.dated_fixtures)
            )
    for t in summary.itertuples():
        by.setdefault((t.sport, t.rank, t.year), []).append((t.league, t.feed, t.games))
    out = []
    for t in register.itertuples():
        found = by.get((t.sport, t.rank, t.year), [])
        alternate = trends[
            (trends.sport == t.sport)
            & (trends.year == t.year)
            & trends.competition.isin(t.alternate_candidate.split(" | "))
        ]
        n = draws.get((t.competition_group, t.year), 0) if t.sport == "Tennis" else 0
        status = (
            "dated_fixtures"
            if found
            else "draw_only"
            if n
            else "alternate_only"
            if len(alternate)
            else "unlinked"
        )
        out.append(
            {
                "sport": t.sport,
                "rank": t.rank,
                "competition": t.competition_group,
                "year": t.year,
                "status": status,
                "best_single_series": max([int(z[2]) for z in found] + [0]),
                "sources": " | ".join(
                    f"{k} ({p}) {num}" for k, p, num in sorted(found)
                ),
                "draw_entries": n,
                "alternate": t.alternate_candidate,
                "alternate_best_series": alternate.dated_fixtures.max(),
                "exception": t.edition_evidence,
                "complete_schedule_verified": False,
            }
        )
    df = pd.DataFrame(out)
    save("scope", df)
    print(
        df.groupby(["sport", "status"]).size().unstack(fill_value=0).to_string(),
        df.status.value_counts(),
        len(extra),
    )


if __name__ == "__main__":
    main()
