"""Rebuild the full candidate pool independently of archived grades and prices."""

from functools import lru_cache
from pathlib import Path

import pandas as pd
from threadpoolctl import threadpool_limits

from ... import evaluate as ev
from ...refit import CUT
from ...refit import STORE as SOURCE
from .. import rank

ROOT = Path(__file__).resolve().parent
PRIVATE = SOURCE.parent / "review"
ALLOW = [
    "card_id",
    "sport",
    "game_key",
    "date",
    "date_basis",
    "home",
    "away",
    "competition",
    "endpoint",
    "family",
    "line",
    "side",
    "subject",
    "period",
    "contract",
    "synthetic_side",
]


@lru_cache(None)
def table(lane):
    d = pd.read_parquet(PRIVATE / f"{lane}.parquet")
    if not (d.day.lt(d.known) & d.known.le(CUT.toordinal())).all():
        raise ValueError("Unavailable score history")
    return d


def replay(book, ledger, *, history_table=table):
    lines, pairs = [], []
    for card, q in book[ALLOW].groupby("card_id"):
        rows, choices = ev.run_card(
            q, ledger.get(card, {}), history_table=history_table
        )
        lines.extend(rows)
        sides = {x["row_id"]: x for x in rows}
        for pair in choices:
            x, y = (sides[pair[k]] for k in ("first", "second"))
            if (
                x["last_known"] != y["last_known"]
                or x["last_known"] > pair["date"]
                or x["axis"] == y["axis"]
                or x["lane"] != y["lane"]
                or x["synthetic"] != "0"
                or y["synthetic"] != "0"
            ):
                raise ValueError("Invalid pair or timing")
            pair.update(
                rank.attributes(
                    x["sport"],
                    x["status"],
                    x["axis"],
                    y["axis"],
                    x["side"],
                    y["side"],
                    x["p"],
                    y["p"],
                )
            )
            pair["last_known"] = x["last_known"]
            pairs.append(pair)
    replayed = pd.DataFrame(lines).set_index("row_id").sort_index()
    if not replayed.index.equals(book.index):
        raise ValueError("Incomplete replay")
    return replayed, pd.DataFrame(pairs)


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
        d, p = replay(book, ledger)
    keys = ["game_key", "card", "first", "second"]
    prior = pd.read_csv(rank.PRIVATE / "candidates.csv", usecols=keys)
    pd.testing.assert_frame_equal(
        p[keys].sort_values(keys, ignore_index=True),
        prior[keys].sort_values(keys, ignore_index=True),
    )
    d.to_csv(ROOT / "lines.csv", lineterminator="\n")
    ev.grade(p, book).reset_index().to_csv(
        PRIVATE / "candidates.csv", index=False, lineterminator="\n"
    )
    print(len(d), len(p), p.game_key.nunique())


if __name__ == "__main__":
    main()
