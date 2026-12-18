"""Use the same contract and timing gates for the retrained histories."""

from functools import lru_cache
from pathlib import Path

import pandas as pd
from threadpoolctl import threadpool_limits

from .. import extract as prior
from ..extract import CUT, ev

ROOT = Path(__file__).resolve().parent
PRIVATE = prior.PRIVATE.parent / "specific"


@lru_cache(None)
def table(lane):
    d = pd.read_parquet(PRIVATE / f"{lane}.parquet")
    if not (d.day.lt(d.known) & d.known.le(CUT.toordinal())).all():
        raise ValueError("Illegal result availability")
    return d


def main():
    book = pd.read_csv(
        ev.ROOT.parent / "book_lines/BOOK_LINES.csv", dtype=str, keep_default_na=False
    )
    ledger = (
        pd.read_csv(ev.OLD / "improve/ledger.csv", dtype=str, keep_default_na=False)
        .set_index("card")
        .to_dict("index")
    )
    with threadpool_limits(1):
        lines, candidates = prior.replay(book, ledger, history_table=table)
    keys = [
        "game_key",
        "card",
        "date",
        "first",
        "second",
        "axis1",
        "axis2",
        "side1",
        "side2",
    ]
    old = pd.read_csv(prior.PRIVATE / "candidates.csv", usecols=keys)
    pd.testing.assert_frame_equal(
        candidates[keys].sort_values(keys, ignore_index=True),
        old[keys].sort_values(keys, ignore_index=True),
    )
    lines.to_csv(ROOT / "lines.csv", lineterminator="\n")
    ev.grade(candidates, book).reset_index().to_csv(
        PRIVATE / "candidates.csv", index=False, lineterminator="\n"
    )
    print(len(lines), len(candidates), candidates.game_key.nunique())


if __name__ == "__main__":
    main()
