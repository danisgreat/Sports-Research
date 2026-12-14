"""Allow alternate club game-log conventions without inferring orientation from outcomes."""

import calendar
import re

import pandas as pd
from lxml import html

from . import cached, read, save
from .decisions import named
from .logs import url

ARENAS = {
    "NYR": "Madison Square Garden",
    "TOR": "Scotiabank Arena",
    "WSH": "Capital One Arena",
    "CHI": "Notre Dame Stadium",
}


def game(row, day, host, visitor, season):
    if len(row) < 5:
        return
    date = re.sub(r"\s*\(.*?\)", "", row[1]).strip()
    if day != date or not named(row[2], visitor):
        return
    value = re.fullmatch(r"(?:[WL]\s+)?(\d+)[–-](\d+)(?:\s*(?:OT|SO))?", row[3])
    if not value:
        return
    x, y = map(int, value.groups())
    if named(row[4], host):
        return y, x
    if host in ARENAS and ARENAS[host] in row:
        return x, y
    if host == "WSH" and season == 2020 and row[4] == "":
        return x, y


def tables(tree):
    months = {m: calendar.month_name[i] for i, m in enumerate(calendar.month_abbr) if i}
    for r in tree.xpath("//tr"):
        v = [" ".join(i.text_content().split()) for i in r.xpath("./td")]
        if len(v) < 5:
            continue
        if v[1].isdigit() and re.match(r"\d+:\d+", v[2]):
            head = [
                i.text_content().strip()
                for i in r.xpath("ancestor::table[1]//tr[1]/th")
            ]
            if (
                len(head) < 6
                or head[1] not in months
                or head[3:6] != ["Visitor", "Score", "Home"]
            ):
                continue
            yield [v[0], months[head[1]] + " " + v[1], *v[3:]]
        else:
            yield v


def main():
    d = read("hockey_final")
    records = []
    for (season, host), g in d[d.final_basis.eq("one archive only")].groupby(
        ["season", "home"]
    ):
        u = url(season, host)
        rows = list(tables(html.fromstring(cached(u).decode())))
        for r in g.itertuples():
            when = pd.Timestamp(str(r.day))
            day = when.strftime("%B ") + str(when.day)
            matches = {m for row in rows if (m := game(row, day, host, r.away, season))}
            if len(matches) != 1:
                continue
            ((a, b),) = matches
            records.append(
                {
                    "game_id": r.game_id,
                    "source": u,
                    "host_score": a,
                    "visitor_score": b,
                    "agree": a == r.final_home and b == r.final_away,
                }
            )
    v = pd.DataFrame(records)
    print(len(v), v.agree.sum(), v[~v.agree].game_id.tolist())
    save("other_logs", v)
    accept = d.game_id.isin(v.loc[v.agree, "game_id"])
    d.loc[accept, "final_basis"] = "team and game log"
    d.loc[accept, "book"] = d.loc[accept, "game_id"].map(v.set_index("game_id").source)
    d.loc[d.game_id.isin(v.loc[~v.agree, "game_id"]), "final_basis"] = "review"
    print(d.final_basis.value_counts().to_dict())
    print(
        d.loc[
            d.final_basis.isin(["review", "one archive only"]),
            ["game_id", "day", "home", "away", "final_home", "final_away"],
        ].head(14)
    )
    save("club_log_review", d, True)


if __name__ == "__main__":
    main()
