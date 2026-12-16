"""Recover charted Limoges player evidence separately from the disputed request."""

import pandas as pd

from ml.bulk.tennis import MCP, _csv

from ..settlement.capture import URLS, get
from .prepare import HERE, OUT


def load(suffix):
    key = "charting-w-" + suffix
    URLS[key] = MCP + key + ".csv"
    return pd.DataFrame(_csv(get(key)[1]))


def run():
    m = load("matches")
    m = m[
        m.Tournament.str.strip().eq("Limoges") & m.Date.between("20111217", "20261214")
    ].copy()
    t = load("stats-Overview")
    x = m.merge(t[t["set"].eq("Total")], on="match_id", validate="1:m")
    assert x.groupby("match_id").size().eq(2).all()
    assert (x.player.eq(x["Player 1"]) | x.player.eq(x["Player 2"])).all()
    for k, base in [
        ("aces", "serve_pts"),
        ("first_in", "serve_pts"),
        ("return_pts_won", "return_pts"),
    ]:
        x[k + "_rate"] = pd.to_numeric(x[k]) / pd.to_numeric(x[base])
        assert x[k + "_rate"].between(0, 1).all()
    x.to_csv(OUT.parent / "limoges_players.csv", index=False)
    z = pd.read_parquet(OUT / "tennis_observations.parquet")
    subset = z[z.game_id.str.lower().str.contains("limoges")]
    assert subset.competition.eq("Tennis/WTA 125").all()
    summary = subset.groupby("year").agg(
        tournament_rows=("game_id", "size"), fit_in_wta125=("ready", "sum")
    )
    summary = summary.join(
        x.groupby(x.Date.str[:4].astype(int))
        .match_id.nunique()
        .rename("charted_matches"),
        how="outer",
    )
    summary.fillna(0).astype(int).to_csv(HERE / "limoges.csv", index_label="year")
    print(summary)


if __name__ == "__main__":
    run()
