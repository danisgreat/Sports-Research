"""Reconcile the private backfill and report evidence separately from model eligibility."""

import hashlib
import json

import pandas as pd

from ml.bulk.audit_tables import END, OUT, REPORT, ROOT, START

EARLY = ROOT / "early"


def read(name, **kw):
    return pd.read_csv(EARLY / name, low_memory=False, **kw)


def check():
    mlb = read("MLB_GAMES.csv")
    hitters = read("MLB_BATTING.csv", usecols=["gid", "team", "b_r"])
    runs = hitters.groupby(["gid", "team"]).b_r.sum()
    for side in ("a", "b"):
        expected = runs.reindex(
            list(zip(mlb.game_id, mlb["team_" + side], strict=True))
        ).to_numpy()
        assert (expected == mlb["score_" + side]).all()
    nba = read("NBA_PLAYER_TEAM_RECONCILIATION.csv")
    assert nba.score_check.eq("PLAYER_TOTAL_EQUALS_TEAM_POINTS").all()
    nhl = read("NHL_TEAM_STATS.csv.gz", usecols=["date", "gameId"]).drop_duplicates()
    assert nhl.gameId.is_unique
    manifest = json.loads((OUT / "SHA256.json").read_bytes())
    for path, digest in manifest.items():
        assert hashlib.sha256((OUT / path).read_bytes()).hexdigest() == digest, path
    games = pd.read_csv(OUT / "basketball/GAMES.csv", low_memory=False)
    soccer = pd.read_csv(OUT / "soccer/MATCHES.csv", low_memory=False)
    for d, key, sport, folder in [
        (games, "game_id", "BASKETBALL", OUT / "derived"),
        (soccer, "match_id", "SOCCER", OUT / "derived"),
        (read("MATCHES.csv"), "match_id", "SOCCER", EARLY),
    ]:
        f = pd.read_csv(
            folder / (sport + "_TEAM_GAME_FEATURES.csv"),
            usecols=["game_id", "date", "games_prior", "team", "season", "competition"],
        )
        assert (
            d[key].is_unique
            and f.groupby("game_id").size().eq(2).all()
            and set(d[key]) == set(f.game_id)
        )
        keys = ["competition", "season", "team"]
        f = f.sort_values(keys + ["date"])
        assert f.games_prior.eq(
            f.groupby(keys)
            .cumcount()
            .groupby([f[k] for k in keys + ["date"]])
            .transform("min")
        ).all()
    assert (soccer.ht_home.dropna() <= soccer.ft_home[soccer.ht_home.notna()]).all()
    assert (soccer.ht_away.dropna() <= soccer.ft_away[soccer.ht_away.notna()]).all()
    inventory = []

    def add(d, source, label=None):
        for name, block in [(label, d)] if label else d.groupby("competition"):
            assert block.date.between(START, END).all()
            inventory.append(
                {
                    "competition": name,
                    "provider": source,
                    "rows": len(block),
                    "first": block.date.min(),
                    "last": block.date.max(),
                    "calendar_years": " ".join(sorted(set(block.date.str[:4]))),
                }
            )

    add(games, "Official schedule")
    add(soccer, "J.League")
    add(read("MATCHES.csv"), "openfootball")
    add(mlb, "Retrosheet", "Baseball/MLB")
    add(nba.drop_duplicates("game_id"), "NocturneBear", "Basketball/NBA")
    add(nhl, "MoneyPuck", "Ice Hockey/NHL")
    add(read("NFL_GAMES.csv"), "nflverse", "American Football/NFL")
    add(read("cricket/MATCHES.csv").rename(columns={"start_date": "date"}), "Cricsheet")
    tennis = read("TENNIS_EVENT_RESULTS.csv", dtype=str)
    tennis["date"] = pd.to_datetime(tennis.tourney_date, format="mixed").dt.strftime(
        "%Y-%m-%d"
    )
    for name, g in tennis.groupby("series"):
        add(g, "TennisMyLife tournament dates", "Tennis/" + name)
    index = pd.DataFrame(inventory)
    index.to_csv(REPORT / "source_coverage.csv", index=False)
    mapping = {
        "Basketball/B.LEAGUE PREMIER": "Basketball/Japan B.LEAGUE Premier",
        "Basketball/B.LEAGUE ONE": "Basketball/Japan B.LEAGUE ONE",
        "Soccer/Belgian Pro League": "Soccer/Belgium First Division A",
        "Tennis/ATP Challenger": "Tennis/ATP Challenger Tour",
    }
    index.competition = index.competition.replace(mapping)
    baseline = pd.read_csv(
        REPORT / "history/competition_gaps.csv", keep_default_na=False
    )
    combined = baseline.merge(
        index,
        on="competition",
        how="left",
        validate="one_to_one",
        suffixes=("_baseline", "_supplement"),
    )
    combined["remaining_years_without_evidence"] = [
        " ".join(sorted(set(a.split()) - set(b.split())))
        for a, b in zip(
            combined.years_without_date_evidence,
            combined.calendar_years.fillna(""),
            strict=True,
        )
    ]
    combined.to_csv(REPORT / "coverage.csv", index=False)
    print(len(combined), "scopes,", combined.provider.notna().sum(), "with supplement")
    print(index.groupby("provider").rows.sum())
    print(games.groupby("competition").size(), soccer.ht_home.count(), "halves")
    print("MLB and NBA point sums passed", len(mlb), len(nba))
    print("Team features verified", len(games), len(soccer))
    for path in sorted(OUT.rglob("*.csv")):
        print(path.name, len(pd.read_csv(path, low_memory=False, usecols=[0])))


if __name__ == "__main__":
    check()
