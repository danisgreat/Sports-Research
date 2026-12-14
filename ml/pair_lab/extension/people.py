"""Dated assignments, reported changes, and bounded stints with distinct meanings."""

import pandas as pd

from ml.sport_models.data import BULK

from . import AUDIT, OLD, save


def changes(t, sport):
    rows = []
    for action, col, stamp in [
        ("appointment", "incoming", "appointment_date"),
        ("departure", "outgoing", "vacancy_date"),
    ]:
        d = (
            t[["competition", "team", "source_url", col, stamp]]
            .rename(columns={col: "person", stamp: "date"})
            .copy()
        )
        d["date"] = pd.to_datetime(
            d.date, format="%d %B %Y", errors="coerce"
        ).dt.strftime("%Y-%m-%d")
        rows.append(
            d.assign(
                event=action,
                sport=sport,
                role="head coach" if sport == "basketball" else "manager",
                basis="reported change",
            )
        )
    return pd.concat(rows)


def main():
    parts = []
    for key in ["COACH", "OFFICIAL"]:
        d = pd.read_csv(
            OLD / f"tables/MATCH_{key}_OBSERVATIONS.csv", low_memory=False
        ).rename(columns={"name_as_published": "person"})
        parts.append(d.assign(event="assignment", basis="historical observation"))
    t = pd.read_csv(OLD / "tables/MLB_COACH_STINTS.csv").rename(
        columns={"name_as_published": "person"}
    )
    for field in ["first_g", "last_g"]:
        parts.append(
            t.assign(
                date=t[field],
                event=field,
                sport="Baseball",
                competition="MLB",
                basis="stint boundary",
            )
        )
    news = pd.read_csv(AUDIT / "staff_news_2015_2021.csv")
    parts.append(news.assign(date=news.event_date, basis="news"))
    for sport, file in [("basketball", "COACH_CHANGES"), ("soccer", "MANAGER_CHANGES")]:
        d = pd.read_csv(BULK / sport / "v30.1" / (file + ".csv")).rename(
            columns={
                "incoming_manager": "incoming",
                "outgoing_manager": "outgoing",
                "date_of_appointment": "appointment_date",
                "date_of_vacancy": "vacancy_date",
            }
        )
        parts.append(changes(d, sport))
    for sport in [
        "basketball",
        "rugby_union",
        "american_football",
        "ice_hockey",
        "soccer",
        "cricket",
        "rugby_league",
        "baseball",
    ]:
        path = BULK / sport / "v30.1"
        file = "MATCHES" if sport in ["soccer", "cricket"] else "GAMES"
        g = pd.read_csv(path / (file + ".csv"), low_memory=False, dtype=str).rename(
            columns={"match_id": "game_id", "start_date": "date"}
        )
        k = ["competition", "game_id", "date"]
        if sport in ["basketball", "rugby_union"]:
            h = pd.read_csv(
                path
                / ("OFFICIALS.csv" if sport == "basketball" else "MATCH_OFFICIALS.csv"),
                dtype=str,
            ).rename(columns={"official": "person", "name": "person"})
            if "date" not in h:
                h = h.merge(g[k].drop_duplicates(k[:2], keep=False), on=k[:2])
            parts.append(
                h.assign(
                    fixture_key=h.game_id,
                    sport=sport,
                    basis="named official",
                    event="assignment",
                )
            )
        for role in [
            "home_coach",
            "away_coach",
            "referee",
            "video_referee",
            "assistant_referees",
            "linesmen",
            "umpires",
            "tv_umpires",
            "reserve_umpires",
            "match_referees",
            "referees",
        ]:
            if role not in g or role == "referees" and sport == "basketball":
                continue
            ix = g[role].notna()
            h = g.loc[ix, k + ["source_url", role]].rename(columns={role: "person"})
            if role.endswith("_coach"):
                h["team"] = g.loc[ix, role.replace("coach", "team")]
            h["person"] = h.person.str.split(";")
            h = h.explode("person")
            parts.append(
                h.assign(
                    fixture_key=h.game_id,
                    sport=sport,
                    basis="published field",
                    role=role,
                    event="assignment",
                )
            )
    fields = [
        "date",
        "sport",
        "competition",
        "event",
        "basis",
        "fixture_key",
        "team",
        "role",
        "person",
        "source_url",
        "reported_date",
        "fact",
    ]
    a = pd.concat([x.reindex(columns=fields) for x in parts], ignore_index=True)
    a["person"] = a.person.str.strip()
    a = a[
        a.person.notna()
        & ~a.person.str.lower().isin(["", "unknown", "n/a", "tbd", "-"])
        & a.date.between("2015-01-01", "2021-12-31")
        & a.source_url.notna()
    ].copy()
    a = (
        a[pd.to_datetime(a.date, format="%Y-%m-%d", errors="coerce").notna()]
        .drop_duplicates()
        .sort_values(["date", "competition", "person"])
    )
    save("staff_ledger", a, True)
    a["year"] = a.date.str[:4]
    r = (
        a.groupby(["year", "sport", "competition", "basis", "event"])
        .agg(
            observations=("person", "size"),
            distinct_labels=("person", "nunique"),
            first=("date", "min"),
            last=("date", "max"),
            linked_fixtures=("fixture_key", "nunique"),
        )
        .reset_index()
    )
    save("staff_years", r)
    print(a.groupby("basis").size(), a.groupby("event").size().head())


if __name__ == "__main__":
    main()
