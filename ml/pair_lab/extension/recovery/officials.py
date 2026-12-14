"""Keep league-wide rows distinct from supplemental gamebook evidence."""

import pandas as pd

from . import save
from .register import read

GAMEBOOK = (
    "https://static.clubs.nfl.com/image/upload/patriots/ekb4fu3jm9s1fwzukz6w.pdf#page=1"
)
SECOND = "https://nflmeta.org/games/2098"
CREW = {
    "referee": "Carl Cheffers",
    "umpire": "Tra Blake",
    "down_judge": "Jerry Bergman",
    "line_judge": "Jeff Seeman",
    "field_judge": "Nathan Jones",
    "side_judge": "Eugene Hall",
    "back_judge": "Matt Edwards",
    "replay_official": "Andrew Lambert",
}


def main():
    t = read("nfl_staff_weather")
    mask = (
        t.game_id.eq("2021_15_NE_IND")
        & t.gameday.eq("2021-12-18")
        & t.away_team.eq("NE")
        & t.home_team.eq("IND")
        & t.home_score.eq(27)
        & t.away_score.eq(17)
    )
    if mask.sum() != 1 or t.loc[mask, "referee"].notna().any():
        raise ValueError("gamebook identity")
    t.loc[mask, "referee"] = CREW["referee"]
    t["referee_source"] = t.source.where(~mask, GAMEBOOK)
    t["gamebook_start_et"] = pd.Series("20:15", index=t.index).where(mask)
    t["year"] = t.gameday.str[:4]
    save("nfl_reviewed", t, True)
    save(
        "nfl_crew",
        pd.DataFrame(
            [
                {
                    "game_id": "2021_15_NE_IND",
                    "role": k,
                    "name": v,
                    "source": GAMEBOOK,
                    "additional_source": SECOND if k != "replay_official" else "",
                }
                for k, v in CREW.items()
            ]
        ),
        True,
    )
    save(
        "nfl_years",
        t.groupby("year")
        .agg(
            games=("game_id", "size"),
            home_coach=("home_coach", "count"),
            away_coach=("away_coach", "count"),
            referee=("referee", "count"),
            stadium=("stadium", "count"),
            field_surface=("surface", "count"),
            roof=("roof", "count"),
            temperature=("temp", "count"),
            wind=("wind", "count"),
        )
        .reset_index(),
    )
    m = read("nba_minutes_late")
    save("status_exceptions", m[m.out & m.played.eq(1)], True)
    r = read("reports_late")
    save(
        "nba_years",
        r.assign(year=r.date.str[:4])
        .groupby("year")
        .agg(
            bulletins=("source", "nunique"),
            observations=("source", "size"),
            first=("date", "min"),
            last=("date", "max"),
        )
        .reset_index(),
    )


if __name__ == "__main__":
    main()
