"""Produce a joined inventory for the latest review and private match-level rugby corrections."""

import csv

from .corrected import AUDIT, BACK, PRIVATE, SPORTS, STORE, save
from .shadow import REPORT, trial


def read(name, folder=AUDIT):
    with (folder / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def register():
    collections = []

    def window(name):
        return {
            (r["sport"], r["rank"]): r
            for r in read(name + "_2015_2021.csv")
            if r["year"] == "2021"
        }

    context, annual, phase, awards = (
        window(k)
        for k in (
            "top20_scope",
            "annual_scope_coverage",
            "annual_phase_coverage",
            "annual_award_scope",
        )
    )
    for row in read("top20_register.csv"):
        key = row["sport"], row["rank"]
        c, a = context[key], annual[key]
        if (
            row["competition"] != c["original_group"]
            or row["competition"] != a["competition_group"]
        ):
            raise ValueError("Ranking identity changed")
        note = {
            "Premier12": "NO_FINALS_EDITION",
            "EuroLeague": "SCORE_AND_DATE_APPLIED_IN_SHADOW",
            "WNBA": "102_OF_192_REGULAR_AND_0_OF_17_PLAYOFF_BOXES",
            "Top 14": "4_LEAGUE_RULINGS_IN_PRIVATE_OVERLAY",
            "Pro D2": "119_EXACT_DATE_LINKS",
            "NPB": "874_OFFICIAL_CLUB_GAMES_IN_SHADOW",
            "Bundesliga": "HALF_TIME_CONFIRMED_BY_LEAGUE",
            "Tokyo Olympic tennis": "208_DATED_DRAW_ENTRIES_2_WALKOVERS",
        }.get(row["competition"], "")
        collections.append(
            {
                "sport": key[0],
                "rank": key[1],
                "competition": row["competition"],
                "original_acquisition_status": row["status"],
                "edition": c["edition_evidence"],
                "provider_records": c["fixture_provider_rows"],
                "linked_labels": c["matched_labels"],
                "max_dated_one_feed": a["max_dated_fixture_rows_one_feed"],
                "max_scored_one_feed": a["max_score_rows_one_feed"],
                "annual_status": a["fixture_status"],
                "phase_status": phase[key]["phase_audit_status"],
                "injury_status": a["injury_history_status"],
                "award_status": awards[key]["status"],
                "subsequent_review": note,
            }
        )
    if len({(r["sport"], r["rank"]) for r in collections}) != 200:
        raise ValueError("Incomplete competition inventory")
    return collections


def rugby():
    corrections = [
        r for r in read("adjudications.csv", REPORT) if r["competition"] == "Top 14"
    ]
    out = []
    for league, folder, file in (
        ("Top 14", "alternatives_2021/top14", "CROSSWALK.csv"),
        ("Pro D2", "top20/prod2", "DATED_RESULTS.csv"),
    ):
        for row in read(file, BACK / folder / "tables"):
            if not row["game_id"]:
                continue
            source = row["source_url"]
            if row["link_status"] == "SCORE_CONFLICT":
                matches = [
                    c
                    for c in corrections
                    if (
                        c["competition"],
                        c["date"],
                        c["home"],
                        c["away"],
                        c["home_value"],
                        c["away_value"],
                    )
                    == (
                        league,
                        row["reported_match_date"],
                        row["home_team"],
                        row["away_team"],
                        row["source_home_score"],
                        row["source_away_score"],
                    )
                ]
                if len(matches) != 1:
                    raise ValueError("Unresolved score conflict")
                source = matches[0]["source"]
                corrections.remove(matches[0])
            elif row["link_status"] != "EXACT_SCORE":
                raise ValueError("Unknown link status")
            out.append(
                {
                    "competition": league,
                    "game_id": row["game_id"],
                    "original": row,
                    "date": row["reported_match_date"],
                    "home_score": int(row["source_home_score"]),
                    "away_score": int(row["source_away_score"]),
                    "source": source,
                }
            )
    if corrections or len(out) != 307 or len({r["game_id"] for r in out}) != 307:
        raise ValueError("Review rugby coverage")
    return out


def write(name, rows):
    import io

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    raw = buffer.getvalue().encode()
    path = REPORT / name
    if not path.exists():
        with path.open("xb") as f:
            f.write(raw)
    if path.read_bytes() != raw:
        raise ValueError("Changed " + name)


def main():
    write("inventory_2021.csv", register())
    save(PRIVATE / "backfill_2021" / "rugby_review_20261214.json", rugby())
    groups = []
    for sport in SPORTS:
        data = trial.read(STORE / (sport + ".json"))
        for name, p in data["parts"].items():
            for group, block in p["archive"].items():
                test = next((t for t in p["tests"] if t["group"] == group), {})
                groups.append(
                    {
                        "sport": sport,
                        "segment": name,
                        "group": group,
                        "paths": len(block["paths"]),
                        "scoreless_draws": sum(v[3] == 0 for v in block["paths"])
                        if sport == "soccer"
                        else "",
                        "tests": test.get("games", 0),
                        "joint_brier": test.get("joint_brier", ""),
                    }
                )
    write("groups.csv", groups)
    print("Verified 200 groups, 307 rugby results and", len(groups), "model archives")


if __name__ == "__main__":
    main()
