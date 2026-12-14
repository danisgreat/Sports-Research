"""Cross-check final scores against historical home-team game logs."""

import re
from collections import defaultdict

import numpy as np
import pandas as pd
from lxml import html

from . import REPORT, cached, read, save
from .logs import CLUB, url

CITY = {c: v.rsplit(" ", 1)[0] for c, v in CLUB.items()}
CITY.update(
    CBJ="Columbus",
    DET="Detroit",
    TOR="Toronto",
    VGK="Vegas",
    NYR="NY Rangers",
    NYI="NY Islanders",
)


def named(text, code):
    return text.replace("é", "e").strip() in {
        CITY[code],
        CLUB[code],
        {
            "NYI": "N.Y. Islanders",
            "NYR": "N.Y. Rangers",
            "STL": "St Louis",
            "NJD": "New Jersey",
            "TBL": "Tampa Bay",
        }.get(code, "?"),
    }


def parse(cells, date, home, away):
    for i, cell in enumerate(cells[:-2]):
        if cell != date:
            continue
        left = cells[i + 1]
        if not named(left, away):
            continue
        m = re.fullmatch(r"(\d+)\s*[–−-]\s*(\d+)", cells[i + 2])
        if not m:
            continue
        x, y = map(int, m.groups())
        if i + 3 < len(cells) and named(cells[i + 3], home):
            return y, x
        # For the 22 investigated exceptions these team logs use the host's score first.
        if (
            home in ("TBL", "CHI")
            and not left.startswith("@")
            and any(v in ("United Center", "Amalie Arena") for v in cells)
        ):
            return x, y
        if home == "TBL" and away == "WSH" and date == "August 3" and "SO" in cells:
            return x, y


def lines(b):
    tree = html.fromstring(b.decode("utf-8"))
    for row in tree.xpath("//tr"):
        cells = [" ".join(td.text_content().split()) for td in row.xpath("./td|./th")]
        if (
            len(cells) >= 5
            and len(cells[0]) < 14
            and any(re.match(r"^[A-Z][a-z]+ \d{1,2}$", v) for v in cells[:4])
        ):
            yield cells


def decisions(a):
    found = []
    for (y, home), g in a.groupby(["season", "home"]):
        u = url(y, home)
        if not (b := cached(u)):
            continue
        checks = defaultdict(list)
        for cells in lines(b):
            for v in cells[:4]:
                if re.fullmatch(r"[A-Z][a-z]+ \d{1,2}", v):
                    checks[v].append(cells)
        for r in g.itertuples():
            when = pd.Timestamp(str(r.day))
            date = when.strftime("%B ") + str(when.day)
            results = {v for c in checks[date] if (v := parse(c, date, home, r.away))}
            if len(results) != 1:
                continue
            x, y0 = results.pop()
            if x == y0:
                continue
            found.append(
                {"game_id": r.game_id, "book_home": x, "book_away": y0, "book": u}
            )
    return pd.DataFrame(found)


def main():
    d = read("results")
    extra = decisions(d[d.final_basis.isin(["review", "one archive only"])])
    j = d.merge(extra, on="game_id", how="left", validate="1:1")
    tied = j.home_mp.eq(j.away_mp)
    home = j.home_mp + (tied & j.winner.eq(1))
    away = j.away_mp + (tied & j.winner.eq(0))
    box = home.eq(j.book_home) & away.eq(j.book_away)
    goals = np.array([j.h_reg, j.a_reg]).T
    for name in ["ot", "so"]:
        vals = j[name].fillna("0:0").str.split(":", expand=True).astype(int).to_numpy()
        goals += vals
    other = j.book_home.eq(goals[:, 0]) & j.book_away.eq(goals[:, 1])
    evidence = box | other
    j.loc[evidence, ["final_home", "final_away"]] = j.loc[
        evidence, ["book_home", "book_away"]
    ].to_numpy()
    j.loc[box, "final_basis"] = "team and game log"
    j.loc[other, "final_basis"] = "results and game log"
    conflict = j.book_home.notna() & ~evidence
    j.loc[conflict, "final_basis"] = "review"
    j.loc[conflict, ["final_home", "final_away"]] = np.nan
    overrides = {
        2014020580: "https://media.d3.nhle.com/image/private/t_document/prd/sno9gkpjalwmzuburchl.pdf#page=162",
        2014021162: "https://media.d3.nhle.com/image/private/t_document/prd/ckyht04tfyyn5hu2wtn4.pdf#page=142",
        2016020125: "https://www.nbcsports.com/nhl/news/brandon-manning-wins-it-for-the-flyers",
    }
    j["tiebreak_source"] = j.game_id.map(overrides)
    for gid in overrides:
        mask = j.game_id.eq(gid)
        assert (
            mask.sum() == 1
            and conflict[mask].all()
            and home[mask].eq(3).all()
            and away[mask].eq(4).all()
        )
        j.loc[mask, ["final_home", "final_away", "final_basis"]] = [
            3,
            4,
            "team and contemporary record",
        ]
    print(j.final_basis.value_counts().to_dict())
    print(
        j[j.final_basis.eq("review")][
            ["game_id", "day", "home", "away", "book_home", "book_away"]
        ].head(9)
    )
    q = j[j.season.between(2015, 2020) & j.game_type.eq("REG")]
    a = pd.concat(
        [
            pd.DataFrame(
                {
                    "season": q.season,
                    "team": q[side],
                    "goals": q["final_" + side],
                    "allowed": q["final_" + opp],
                    "win": q["final_" + side] > q["final_" + opp],
                }
            )
            for side, opp in [("home", "away"), ("away", "home")]
        ]
    )
    agg = (
        a.groupby(["season", "team"])
        .agg(
            resolved=("goals", "count"),
            wins=("win", "sum"),
            gf=("goals", "sum"),
            ga=("allowed", "sum"),
        )
        .reset_index()
    )
    v = pd.read_csv(REPORT / "season_review.csv")
    c = v[
        [
            "season",
            "team",
            "played",
            "victories",
            "scored_ref",
            "conceded_ref",
            "second",
        ]
    ].merge(agg, on=["season", "team"], validate="1:1")
    c["agreed"] = (
        c.resolved.eq(c.played)
        & c.wins.eq(c.victories)
        & c.gf.eq(c.scored_ref)
        & c.ga.eq(c.conceded_ref)
    )
    print(c.agreed.sum(), len(c))
    if "--write" in __import__("sys").argv:
        save("hockey_final", j, True)
        save("hockey_standings", c)
        save(
            "additional_logs",
            j[j.book.notna()][
                [
                    "game_id",
                    "day",
                    "home",
                    "away",
                    "book_home",
                    "book_away",
                    "final_home",
                    "final_away",
                    "final_basis",
                    "book",
                    "tiebreak_source",
                ]
            ],
        )
        save(
            "hockey_remaining",
            j[j.final_basis.isin(["review", "one archive only"])][
                [
                    "game_id",
                    "day",
                    "home",
                    "away",
                    "final_home",
                    "final_away",
                    "final_basis",
                ]
            ],
        )


if __name__ == "__main__":
    main()
