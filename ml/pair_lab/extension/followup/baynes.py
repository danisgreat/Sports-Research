"""Secondary report sensitivity. Preserve official evidence and test the entire reported game."""

import numpy as np
import pandas as pd

from .. import minutes
from . import BASE, read, save
from .intake import HQ


def media():
    report = "2021-05-13T19:30:00-04:00"
    rows = []
    for team, players in {
        "TOR": [
            ("Aron Baynes", "Probable"),
            ("Kyle Lowry", "Out"),
            ("Fred VanVleet", "Out"),
            ("Pascal Siakam", "Out"),
            ("OG Anunoby", "Out"),
            ("Paul Watson", "Out"),
            ("Rodney Hood", "Out"),
        ],
        "CHI": [
            ("Tomas Satoransky", "Questionable"),
            ("Troy Brown Jr.", "Out"),
            ("Daniel Theis", "Out"),
        ],
    }.items():
        for player, status in players:
            rows.append(
                {
                    "report_time": report,
                    "date": "2021-05-13",
                    "match": "TOR@CHI",
                    "team": team,
                    "player": player,
                    "status": status,
                    "source": HQ,
                }
            )
    return pd.DataFrame(rows)


def main():
    added = media()
    prior = read("availability", "depth")
    save("media", added)
    save("expanded", pd.concat([prior, added], ignore_index=True), True)
    minutes.main(BASE / "expanded.csv.gz", writer=save)
    updated = read("nba_minutes")
    original = read("nba_minutes", "depth")
    k = ["game_id", "team", "pid"]
    z = updated.merge(
        original,
        on=k,
        how="outer",
        suffixes=("", "_prior"),
        validate="1:1",
        indicator=True,
    )
    assert z._merge.eq("both").all()
    mask = z.date.eq("2021-05-13") & z.match.eq("TOR@CHI")
    assert np.allclose(z[~mask].minutes, z[~mask].minutes_prior)
    q = z[mask]
    assert q[q.source.eq(HQ)].lead.eq(30).all()
    assert np.allclose(q.groupby("team").minutes.sum(), 240)
    print(
        q[q.source.eq(HQ)][
            ["name", "status_prior", "status", "minutes", "minutes_prior", "target"]
        ].to_string(index=False)
    )
    save(
        "media_sensitivity",
        q[
            [
                "game_id",
                "match",
                "date",
                "team",
                "name",
                "status_prior",
                "status",
                "source_prior",
                "source",
                "lead",
                "p_play_prior",
                "p_play",
                "minutes_prior",
                "minutes",
                "target",
                "replacement",
            ]
        ],
        True,
    )
    save(
        "media_changes",
        q[q.source.eq(HQ)][
            [
                "game_id",
                "team",
                "name",
                "status_prior",
                "status",
                "lead",
                "minutes_prior",
                "minutes",
                "target",
                "source_prior",
                "source",
            ]
        ],
    )


if __name__ == "__main__":
    main()
