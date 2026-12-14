"""Time-keyed official assignments and week-level availability linkage."""

import io

import pandas as pd

from ..recovery.weather import URL
from . import BASE, cached, download

OFFICIALS = URL.replace("games.csv", "officials.csv")
CODES = {
    "referee": "R",
    "umpire": "U",
    "down_judge": "DJ",
    "head_linesman": "DJ",
    "line_judge": "LJ",
    "field_judge": "FJ",
    "side_judge": "SJ",
    "back_judge": "BJ",
    "replay_official": "RO",
}
FIELD = {"R", "U", "DJ", "LJ", "FJ", "SJ", "BJ"}


def base_data():
    g = pd.read_csv(BASE.parent / "recovery/nfl_reviewed.csv.gz")
    schedule = pd.read_csv(
        io.BytesIO(cached(URL)), low_memory=False, dtype={"espn": str}
    )
    g = g.merge(
        schedule[["game_id", "week", "season", "espn"]], validate="1:1", on="game_id"
    )
    off = pd.read_csv(io.BytesIO(cached(OFFICIALS)))
    off = off[off.game_id.isin(g.game_id)].copy()
    off["source"] = OFFICIALS
    extra = pd.read_csv(BASE.parent / "recovery/nfl_crew.csv.gz")
    extra["off_pos"] = extra.role.map(CODES)
    off = pd.concat([off, extra.drop(columns="role")], ignore_index=True)
    return g, off


def espn(g, off):
    c = off[off.off_pos.isin(FIELD)].groupby("game_id").off_pos.agg(["size", "nunique"])
    for t in g.itertuples():
        if pd.notna(t.espn) and (
            t.game_id not in c.index or tuple(c.loc[t.game_id]) != (7, 7)
        ):
            yield (
                t.game_id,
                f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={t.espn}",
            )


def fetch_crews():
    download([OFFICIALS])
    g, off = base_data()
    todo = list(espn(g, off))
    print(len(todo), flush=True)
    download([u for i, u in todo])


if __name__ == "__main__":
    fetch_crews()
