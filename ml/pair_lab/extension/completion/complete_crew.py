"""Apply official gamebook assignments only after checking both teams, date and referee."""

from pathlib import Path

import pandas as pd

from . import cached, download, save
from .league import gamebook, resolved
from .staff import BASE, base_data, book, crews, link_reports

MIN = "https://www.nfl.com/games/vikings-at-bears-2018-reg-11"


def resolve():
    g, off = base_data()
    t = resolved()
    download([MIN])
    u = gamebook(MIN)
    download([u])
    chosen = pd.concat(
        [
            t,
            pd.read_csv(Path(__file__).with_name("gamebooks.csv")),
            pd.DataFrame(
                [
                    {
                        "game_id": "2018_11_MIN_CHI",
                        "listing": MIN,
                        "away_name": "Minnesota Vikings",
                        "home_name": "Chicago Bears",
                        "url": u,
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    chosen = chosen.drop_duplicates(["game_id", "url"])
    corrected = g.referee.eq("John Perry")
    if set(g.loc[corrected, "game_id"]) != {"2017_04_OAK_DEN", "2018_11_MIN_CHI"}:
        raise ValueError("referee scope changed")
    g.loc[corrected, "referee"] = "John Parry"
    official = pd.DataFrame(
        [
            d
            for v in g.merge(chosen, on="game_id", validate="1:1").itertuples()
            if v.url and cached(v.url)
            for d in book(cached(v.url), v, v.url)
        ]
    )
    if not set(g.loc[corrected, "game_id"]).issubset(set(official.game_id)):
        raise ValueError("unverified correction")
    # The gamebook explicitly leaves this position empty. The two listings may
    # share an upstream provider. Do not attribute the replacement to the PDF.
    if not ((official.game_id == "2015_03_CHI_SEA") & (official.off_pos == "LJ")).any():
        off = pd.concat(
            [
                off,
                pd.DataFrame(
                    [
                        {
                            "game_id": "2015_03_CHI_SEA",
                            "off_pos": "LJ",
                            "name": "Tim Podraza",
                            "source": "https://www.leaguestation.com/games/3872",
                            "additional_source": "https://football.nathanite.com/game/4294",
                        }
                    ]
                ),
            ],
            ignore_index=True,
        )
    raw, roles, audit = crews(g, off, official)
    print(audit.roles.value_counts(), audit[audit.roles != 7].game_id.tolist()[:15])
    print(
        "book count",
        len(official),
        official.game_id.nunique(),
        "unique games",
        roles.game_id.nunique(),
        "duplicates",
        roles.duplicated(["game_id", "name"]).sum(),
    )
    if not audit.roles.eq(7).all() or roles.duplicated(["game_id", "name"]).any():
        raise ValueError("crew gaps")
    save("gamebook_references", chosen)
    save("role_comparisons", raw, True)
    save("nfl_assignments_final", roles, True)
    save("nfl_games_final", g, True)
    save(
        "nfl_calendar_final",
        audit.groupby("year")
        .agg(
            games=("game_id", "size"),
            field_roles=("roles", "sum"),
            seven_positions=("roles", lambda s: (s == 7).sum()),
            gamebooks=("book", "sum"),
        )
        .reset_index(),
    )
    save(
        "referee_corrections",
        g[corrected][["game_id", "gameday", "referee"]]
        .assign(prior="John Perry")
        .merge(chosen[["game_id", "url"]], on="game_id"),
    )
    _a, v = link_reports(g, pd.read_csv(BASE.parent / "nfl_reports.csv.gz"))
    missing = v[v.game_id.isna()]
    if not (missing.season.eq(2021) & missing.week.isin(["reg17", "reg18"])).all():
        raise ValueError("unresolved weekly links")
    save(
        "weekly_calendar",
        v[v.game_id.notna()]
        .assign(year=lambda x: x.gameday.str[:4])
        .groupby("year")
        .agg(
            reports=("player", "size"),
            games=("game_id", "nunique"),
            timestamped=("publication_time", "count"),
        )
        .reset_index(),
    )


if __name__ == "__main__":
    resolve()
