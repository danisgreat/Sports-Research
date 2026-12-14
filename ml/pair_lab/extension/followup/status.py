"""A later prior appearance cancels an apparent absence. Same-day moves remain unavailable."""

import re

import numpy as np
import pandas as pd

from . import read, save
from .availability import prior_status


def first_dates(x):
    z = x.sort_values(["team", "pid", "dated", "transaction"]).copy()
    z["reset"] = z.action.eq("activated")
    z["seq"] = z.groupby(["team", "pid"]).reset.cumsum()
    z["start"] = pd.to_datetime(z.effective).where(
        z.action.eq("placed") & ~z.uncertain_date
    )
    z["first"] = z.groupby(["team", "pid", "seq"]).start.cummin()
    z["days"] = pd.to_numeric(
        z.detail.str.extract(
            r"\b(\d+)[ -]day (?:injured|disabled) list",
            flags=re.IGNORECASE,
            expand=False,
        )
    )
    return z.drop(columns=["reset", "seq", "start"])


def adjust(t, moves):
    j = prior_status(t.copy(), first_dates(moves))
    appeared = t[t.actual.gt(0)][["day", "team", "pid"]].drop_duplicates()
    appeared = appeared.assign(
        asof=pd.to_datetime(appeared.day), seen=pd.to_datetime(appeared.day)
    ).drop(columns="day")
    j = pd.merge_asof(
        j.sort_values("asof"),
        appeared.sort_values("asof"),
        on="asof",
        by=["team", "pid"],
        allow_exact_matches=False,
    )
    assert (j.seen.isna() | j.seen.lt(j["asof"])).all()
    j["earlier_return"] = j.seen.ge(pd.to_datetime(j.dated))
    age = (j["asof"] - j["first"]).dt.days
    j["within_stint"] = age.gt(0) & age.lt(j.days)
    j["recent_placement"] = j.listed_out & ~j.earlier_return & j.within_stint
    keys = [j.game, j.team]
    old = j.expected_pa
    # Never hard-zero from a day-only source. Retain a reserve for same-day returns.
    v = old.where(~j.recent_placement, 0.15 * old)
    j["adjusted"] = (
        v * old.groupby(keys).transform("sum") / v.groupby(keys).transform("sum")
    )
    assert np.allclose(old.groupby(keys).sum(), j.adjusted.groupby(keys).sum())
    return j


def main():
    x = read("batter_adjusted")
    m = read("roster_moves")
    t = x[["day", "game", "team", "pid", "expected_pa", "actual"]]
    j = adjust(t, m)
    save("date_sensitivity", j, True)
    summary = pd.DataFrame(
        [
            {
                "rows": len(j),
                "prior_mae": (t.expected_pa - t.actual).abs().mean(),
                "adjusted_mae": (j.adjusted - j.actual).abs().mean(),
                "eligible": j.recent_placement.sum(),
                "played_despite_flag": (j.recent_placement & j.actual.gt(0)).sum(),
                "reserve": 0.15,
            }
        ]
    )
    save("revised_sensitivity", summary)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
