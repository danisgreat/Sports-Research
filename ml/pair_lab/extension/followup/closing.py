"""Supplemental date formats and shootout results in club histories."""

import re

import pandas as pd
from lxml import html

from . import cached, read, save
from .decisions import named
from .logs import url
from .supplement import tables


def playoff_score(c, day, host, visitor):
    if len(c) < 6 or not c[1].startswith(day):
        return
    if re.sub(r"\(.*\)", "", c[1]).strip() != day:
        return
    if not (
        named(c[2], visitor)
        or (host == "PIT" and visitor == "NYR" and c[2] == "New York")
    ):
        return
    m = re.fullmatch(r"(\d+)[–-](\d+)(?:\s*(?:OT|SO))?", c[3])
    if not m:
        return
    a, b = map(int, m.groups())
    if named(c[4].split("(")[0].strip(), host):
        return b, a
    if host in ("NYR", "WSH") and re.search(r"lead|win|tied", c[5], re.IGNORECASE):
        return a, b


def main():
    d = read("club_log_review")
    rows = []
    for (host, y), g in d[d.final_basis.eq("one archive only")].groupby(
        ["home", "season"]
    ):
        u = url(y, host)
        t = html.fromstring(cached(u).decode())
        for cell in t.xpath("//td"):
            if cell.text:
                cell.text = re.sub(r"^(\d+)\[[A-Z]\]$", r"\1", cell.text)
            for tag in cell.xpath(".//sup"):
                tag.drop_tree()
        lines = list(tables(t))
        for r in g.itertuples():
            dt = pd.Timestamp(str(r.day))
            day = dt.strftime("%B ") + str(dt.day)
            choices = {p for c in lines if (p := playoff_score(c, day, host, r.away))}
            ref = u
            if (r.game_id, r.day, host, r.away) == (2014020692, 20150121, "PIT", "CHI"):
                # Club log has reversed order. Manually checked against AP and the league shootout summary.
                choices = {(2, 3)}
                ref = "https://www.foxnews.com/sports/toews-and-kane-score-in-shootout-blackhawks-edge-short-handed-penguins-3-2"
            if len(choices) == 1:
                ((a, b),) = choices
                rows.append(
                    {
                        "game_id": r.game_id,
                        "day": r.day,
                        "home": host,
                        "away": r.away,
                        "x": a,
                        "y": b,
                        "agree": (a, b) == (r.final_home, r.final_away),
                        "source": ref,
                    }
                )
    v = pd.DataFrame(rows)
    print(len(v), v.agree.sum())
    matched = d.game_id.isin(v.loc[v.agree, "game_id"])
    d.loc[matched, "book"] = d.loc[matched, "game_id"].map(
        v.set_index("game_id").source
    )
    d.loc[matched, "final_basis"] = "team and game log"
    d.loc[d.game_id.eq(2014020692), "final_basis"] = "team and AP recap"
    # A shootout can change the final score without changing the verified regulation target.
    d["include_events"] = d.training
    print(d[d.final_basis.eq("one archive only")][["day", "home", "away"]].head(12))
    if "--write" in __import__("sys").argv:
        assert (
            v.agree.all()
            and len(v) == 30
            and not d.final_basis.isin(["review", "one archive only"]).any()
        )
        save("last_logs", v)
        save("final_schedule", d, True)
        save(
            "verified_games",
            d[
                [
                    "game_id",
                    "day",
                    "home",
                    "away",
                    "game_type",
                    "final_home",
                    "final_away",
                    "final_basis",
                    "source",
                    "book",
                    "tiebreak_source",
                    "alias_inferred",
                    "training",
                ]
            ],
        )


if __name__ == "__main__":
    main()
