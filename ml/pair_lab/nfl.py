"""A reversible, source-bound NFL feature overlay. Original files remain intact."""

import argparse
from urllib.request import urlopen

import numpy as np
import pandas as pd

from ml.sport_models import engine
from ml.sport_models.data import PRIVATE, games, load

from .history import prior_and_test

ROOT = PRIVATE / "models/nfl_weekly_20261213"
BASE = "https://github.com/nflverse/nflverse-data/releases/download/stats_team/"


def weekly(download=False):
    ROOT.mkdir(exist_ok=True, parents=True)
    parts = []
    receipts = []
    for year in range(2015, 2027):
        f = ROOT / f"stats_team_week_{year}.csv"
        if download and not f.exists():
            with urlopen(BASE + f.name, timeout=45) as stream:
                data = stream.read()
            if b"passing_yards" not in data[:2000]:
                raise ValueError("Unexpected NFL response")
            with f.open("xb") as fp:
                fp.write(data)
        d = pd.read_csv(f)
        if not d.season.eq(year).all() or d.duplicated(["game_id", "team"]).any():
            raise ValueError(f"Invalid NFL rows for {year}")
        receipts.append(
            {
                "season": year,
                "url": BASE + f.name,
                "sha256": games.digest(f),
                "rows": len(d),
            }
        )
        parts.append(d)
    w = pd.concat(parts, ignore_index=True).copy()
    plays = w.carries + w.attempts + w.sacks_suffered
    w["yards_per_play"] = (
        w.passing_yards + w.rushing_yards + w.sack_yards_lost
    ) / plays.where(plays > 0)
    w["giveaways"] = w.fumbles_lost_total + w.passing_interceptions
    w["recoveries"] = w.fumble_recovery_opp + w.def_interceptions
    other = w[["game_id", "team", "opponent_team", "giveaways", "recoveries"]].rename(
        columns={
            "team": "opponent_team",
            "opponent_team": "team",
            "giveaways": "other_losses",
            "recoveries": "other_recovered",
        }
    )
    w = w.merge(other, validate="1:1", how="left")
    # A turnover balance must reconcile in both directions, including fumbles.
    w["turnover_margin"] = (w.other_losses - w.giveaways).where(
        w.recoveries.eq(w.other_losses) & w.giveaways.eq(w.other_recovered)
    )
    return w, pd.DataFrame(receipts)


def overlay(d, w):
    d = d.copy()
    for side, opp in [("a", "b"), ("b", "a")]:
        idx = pd.MultiIndex.from_frame(d[["game_id", side, opp]])
        matched = w.set_index(["game_id", "team", "opponent_team"]).reindex(idx)
        for field in ["yards_per_play", "turnover_margin"]:
            key = side + "_" + field
            ix = d.competition.eq("American Football/NFL") & d[key].isna()
            d.loc[ix, key] = matched[field].to_numpy()[ix]
    return d


def run(out, download=False):
    w, r = weekly(download)
    original, fields = load("american_football")
    d = overlay(original, w)
    nfl = d[d.competition.eq("American Football/NFL")]
    y = d[["u", "v"]].to_numpy(float)
    before, held = prior_and_test(d, 2026)
    result = []
    for name, data in [("original", original), ("supplement", d)]:
        x, ok, _ = engine.design("american_football", data, fields)
        ix = held & ok & data.competition.eq("American Football/NFL").to_numpy()
        pred = engine.predict(
            engine.fit("american_football", x[before & ok], y[before & ok]), x[ix]
        )
        rmse = np.sqrt(((pred - y[ix]) ** 2).mean(axis=0))
        result.append(
            dict(
                version=name,
                games=ix.sum(),
                margin_rmse=rmse[0],
                total_rmse=rmse[1],
                **{
                    f: data.loc[nfl.index, ["a_" + f, "b_" + f]]
                    .notna()
                    .all(axis=1)
                    .sum()
                    for f in ["yards_per_play", "turnover_margin"]
                },
            )
        )
    out.mkdir(exist_ok=True, parents=True)
    r.to_csv(out / "nfl_sources.csv", index=False, mode="x")
    pd.DataFrame(result).to_csv(out / "nfl.csv", index=False, mode="x")
    paired = nfl[
        [
            "date",
            "game_id",
            "a",
            "b",
            "a_yards_per_play",
            "b_yards_per_play",
            "a_turnover_margin",
            "b_turnover_margin",
        ]
    ]
    path = ROOT / "paired.csv"
    if path.exists():
        pd.testing.assert_frame_equal(pd.read_csv(path), paired.reset_index(drop=True))
    else:
        paired.to_csv(path, index=False, mode="x")
    print(result)


if __name__ == "__main__":
    from pathlib import Path

    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--download", action="store_true")
    args = p.parse_args()
    run(args.out, args.download)
