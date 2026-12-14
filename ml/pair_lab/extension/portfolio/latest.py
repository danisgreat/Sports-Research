import pandas as pd

from . import REPORT, save
from .coverage import HERE, KEY, read


def main():
    s = pd.read_csv(REPORT / "coverage.csv")
    extra = pd.read_csv(HERE / "extra.csv")
    extra["year"] = extra.date.str[:4].astype(int)
    for item in extra.itertuples():
        open_rows = s[s.remaining & s.year.eq(item.year) & s.sport.eq(item.sport)]
        assert len(open_rows) > 0 and item.league not in set(
            s[s.year.eq(item.year)].proposed
        )
        k = open_rows.index[0]
        s.loc[
            k,
            [
                "proposed",
                "proposed_games",
                "series_source",
                "remaining",
                "nested",
                "action",
            ],
        ] = [
            item.league,
            1,
            "extra",
            False,
            False,
            "Check stand-alone event definition and wider results",
        ]
    save("extra", extra)
    save("register", s)
    save("open_slots", s[s.remaining][KEY + ["competition", "status_now", "action"]])
    f = pd.concat([read("forecast_pairs"), read("forecast_pairs_six_hours")]).dropna(
        subset=["issued"]
    )
    print(f.game_id.nunique(), len(f.drop_duplicates(["game_id", "product"])))
    print(
        s.groupby("sport").agg(
            direct=("now_dated", "sum"),
            open_direct=("still_unresolved", "sum"),
            added=("proposed", "count"),
            remaining=("remaining", "sum"),
        )
    )
    print(s.proposed_games.sum(), s.proposed_games.le(5).sum())


if __name__ == "__main__":
    main()
