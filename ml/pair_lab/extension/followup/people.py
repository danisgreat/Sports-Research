"""Season context and explicitly dated injury histories, excluded from predictors."""

import pandas as pd
from lxml import html

from . import cached, read, save
from .logs import url


def label(cell):
    return " ".join(" ".join(cell.itertext()).split())


def date(value):
    return pd.to_datetime(value, format="%B %d, %Y", errors="coerce")


def extract(raw):
    tree = html.fromstring(raw.decode())
    for tag in tree.xpath("//style|//sup|//script"):
        tag.drop_tree()
    fields = {
        "General manager": "gm",
        "Head coach": "coach",
        "Coach": "coach",
        "Captain": "captain",
        "Arena": "arena",
        "Average attendance": "attendance",
    }
    row = {}
    for r in tree.xpath('(//table[contains(@class,"infobox")])[1]//tr[th and td]'):
        key = fields.get(label(r.find("th")))
        if key:
            row[key] = label(r.find("td"))
    rows = []
    for header in tree.xpath('//tr[th[contains(.,"Injury")]]'):
        cols = [label(x).lower() for x in header.xpath("./th")]
        if cols[:4] != ["player", "injury", "date", "returned"]:
            continue
        for r in header.xpath("following-sibling::tr"):
            values = [label(x) for x in r.xpath("./td")]
            if len(values) < 4:
                continue
            player, injury, onset, back = values[:4]
            start = date(onset)
            end = date(back)
            if pd.isna(start) or not 2015 <= start.year <= 2021:
                continue
            if not pd.isna(end) and end < start:
                end = pd.NaT
            missed = (
                values[4]
                if len(values) > 4 and len(cols) > 4 and "missed" in cols[4]
                else ""
            )
            rows.append(
                {
                    "player": player,
                    "injury": injury,
                    "onset": start,
                    "returned": end,
                    "return_text": back,
                    "missed": missed,
                }
            )
    return row, rows


def main():
    d = read("schedule")
    staff = []
    history = []
    for y, club in sorted(set(zip(d.season, d.home))):
        u = url(y, club)
        key = {"season": y, "team": club, "source": u}
        body = cached(u)
        row, records = extract(body) if body else ({}, [])
        staff.append(dict(**key, **row, injuries=len(records)))
        history.extend(dict(**key, **r) for r in records)
    a = pd.DataFrame(staff)
    h = pd.DataFrame(history)
    print(
        a.count(),
        len(h),
        h.player.nunique(),
        h.team.unique(),
        a[a.coach.isna()].team.tolist()[:10],
    )
    summary = (
        a.groupby("season")
        .agg(
            clubs=("team", "size"),
            coaches=("coach", "count"),
            arenas=("arena", "count"),
            managers=("gm", "count"),
            captains=("captain", "count"),
            injury_rows=("injuries", "sum"),
        )
        .reset_index()
    )
    print(summary)
    if "--write" in __import__("sys").argv:
        save("personnel", a)
        save("season_coverage", summary)
        save("player_history", h, True)


if __name__ == "__main__":
    main()
