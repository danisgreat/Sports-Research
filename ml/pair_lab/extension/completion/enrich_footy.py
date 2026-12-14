"""Use game pages to enrich schedule-only entries, enforcing source agreement."""

import pandas as pd

from . import cached, download, fetch, save
from .aggregate import read
from .detail import match_page
from .match_pages import targets


def enrich():
    t = read("footy")
    download(t.reference)
    d = read("footy_details")
    extra = []
    for u in sorted(({v for k, v in targets()} | set(t.reference)) - set(d.reference)):
        b = cached(u)
        if not b:
            try:
                b = fetch(u)
            except (ValueError, OSError):
                continue
        r = match_page(b, u)
        if r:
            extra.append(r)
    foot = pd.concat([d, pd.DataFrame(extra)], ignore_index=True)
    if foot.reference.duplicated().any():
        raise ValueError("duplicate page")
    check = t.merge(foot, on="reference", validate="1:1")
    for f in ["date", "a", "b", "score_a", "score_b"]:
        if f in ("a", "b"):
            # Ground pages use the current club name on earlier game pages.
            alias = (
                (check.date_x < "2017")
                & (check[f + "_x"] == "GWV Rebels")
                & (check[f + "_y"] == "North Ballarat Rebels")
            )
            check.loc[alias, f + "_x"] = "North Ballarat Rebels"
        if not check[f + "_x"].eq(check[f + "_y"]).all():
            raise ValueError(
                check[check[f + "_x"] != check[f + "_y"]].reference.tolist()[:5]
            )
    rest = t[~t.reference.isin(foot.reference)]
    final = pd.concat([foot, rest], ignore_index=True)
    print(
        "indexed",
        len(list(targets())),
        "active",
        len(final),
        "venue comparisons",
        len(check),
        "players",
        foot.player_rows.sum(),
    )
    print(
        final.groupby("rank").agg(
            matches=("date", "size"), players=("player_rows", "sum")
        )
    )
    save("footy_verified", final, True)


if __name__ == "__main__":
    enrich()
