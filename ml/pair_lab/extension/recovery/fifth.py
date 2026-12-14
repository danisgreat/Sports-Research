import io

import pandas as pd

from . import cached
from .build import build, row
from .four import days
from .fourth import japan_games
from .more import chart


def category(g, t, y):
    if t in ["Olympics", "Tokyo Olympics"]:
        return 11 if y == 2021 else None
    if t.startswith(("Davis Cup", "Fed Cup", "BJK Cup")):
        return 9
    if t in ("Australian Open", "Roland Garros", "Wimbledon", "US Open"):
        return 1 + ["Australian Open", "Roland Garros", "Wimbledon", "US Open"].index(t)
    if t in ("Tour Finals", "Shenzhen Finals", "WTA Finals"):
        return 5
    if g == "m":
        if t.endswith(" Masters"):
            return 6
        if t in (
            "Rotterdam",
            "Washington",
            "Dubai",
            "Acapulco",
            "Barcelona",
            "Beijing",
            "Halle",
            "Queens Club",
            "Rio de Janeiro",
            "Basel",
            "Vienna",
            "Tokyo",
        ):
            return 8
        if t in (
            "Doha",
            "Brisbane",
            "Chennai",
            "Auckland",
            "Metz",
            "Stockholm",
            "Stuttgart",
            "Marseille",
            "Sofia",
            "Antwerp",
            "Montpellier",
            "Delray Beach",
            "Munich",
        ):
            return 10
        return {"ATP Cup": 12, "Laver Cup": 13, "NextGen Finals": 14}.get(t)
    if t in (
        "Indian Wells",
        "Miami",
        "Beijing",
        "Madrid",
        "Rome",
        "Wuhan",
        "Toronto",
        "Montreal",
        "Cincinnati",
    ):
        return 7
    if t in ("Charleston", "Stuttgart"):
        return 8
    if t in (
        "Auckland",
        "Hobart",
        "Monterrey",
        "Strasbourg",
        "Palermo",
        "Hua Hin",
        "Bogota",
        "Bucharest",
    ):
        return 10
    return None


def final_sets(pt, best, short=False):
    if str(best) not in ("3", "5"):
        return None
    try:
        sets = [int(pt.Set1), int(pt.Set2)]
        games = [int(pt.Gm1), int(pt.Gm2)]
        w = int(pt.PtWinner) - 1
        p = pt.Pts.split("-")
        if w not in (0, 1) or int(pt.Svr) not in (1, 2) or len(p) != 2:
            return None
        if int(pt.Svr) != w + 1:
            p.reverse()
        limit = 3 if short else 6
        if games == [limit, limit]:
            if (
                int(p[0]) < 6
                or int(p[0]) - int(p[1]) != 1
                and int(p[0]) != 6
                or int(p[0]) - int(p[1]) < 1
            ):
                return None
            if int(p[0]) == 6 and int(p[1]) > 5:
                return None
            if str(pt.TbSet).lower() not in ("true", "1"):
                return None
            if (
                int(pt.Set1) + int(pt.Set2) == int(best) - 1
                and "Australian_Open" in pt.match_id
                and pt.match_id[:4] >= "2019"
            ):
                return None
        else:
            normal = p[0] == "40" and p[1] in ("0", "15", "30")
            if not (normal or p == ["AD", "40"] or short and p == ["40", "40"]):
                return None
            if games[w] < limit - int(not short) or games[w] - games[1 - w] < 1:
                return None
        target = int(best) // 2 + 1
        if sets[w] != target - 1 or not 0 <= sets[1 - w] < target:
            return None
        sets[w] += 1
        return sets
    except (TypeError, ValueError, AttributeError):
        return None


def tennis(blob, g, decade, *, rio=False):
    meta_url = chart(g, "matches")
    totals_url = chart(g, "stats-Overview")

    def read(b, **kwargs):
        return pd.read_csv(io.BytesIO(b), encoding="latin1", dtype=str, **kwargs)

    matches = read(cached(meta_url)).drop_duplicates("match_id", keep=False)
    matches = matches[
        matches.Date.str[:4].between("2015", "2021")
        & matches.match_id.str.startswith(decade[:3])
    ]
    matches = matches.set_index("match_id")
    stats = read(cached(totals_url))
    stats = stats[
        (stats["set"] == "Total") & stats.match_id.isin(matches.index)
    ].set_index("match_id")
    stats = {k: x for k, x in stats.groupby(level=0) if len(x) == 2}
    points = read(
        blob,
        usecols=[
            "match_id",
            "Pt",
            "Set1",
            "Set2",
            "Gm1",
            "Gm2",
            "Pts",
            "TbSet",
            "Svr",
            "PtWinner",
        ],
    )
    for event, x in points[points.match_id.isin(matches.index)].groupby("match_id"):
        m = matches.loc[event]
        r = category(g, m.Tournament, int(m.Date[:4]))
        if rio:
            if m.Tournament != "Olympics" or m.Date[:4] != "2016":
                continue
            r = 11
        if not r or event not in stats or not event.startswith(m.Date + "-"):
            continue
        z = stats[event]
        if z.player.tolist() != [m["Player 1"], m["Player 2"]]:
            continue
        if not x.PtWinner.isin(["1", "2"]).all() or not x.Svr.isin(["1", "2"]).all():
            continue
        if x.Pt.tolist() != list(map(str, range(1, len(x) + 1))):
            continue
        if any(
            (x.Svr == str(i)).sum() != int(t.serve_pts)
            or ((x.Svr != str(i)) & (x.PtWinner == str(i))).sum()
            != int(t.return_pts_won)
            for i, t in enumerate(z.itertuples(), 1)
        ):
            continue
        sets = final_sets(x.iloc[-1], m["Best of"], r == 14)
        if not sets:
            continue
        yield row(
            "Tennis",
            r,
            g + " " + m.Tournament,
            pd.Timestamp(m.Date),
            *z.player,
            *sets,
            score_basis="sets",
            **({"substitute": True} if rio else {}),
            event=event,
            officials=m.Umpire,
            phase=m.Round,
            surface=m.Surface,
            detail=z.to_json(orient="records"),
            reference=meta_url,
            stats_source=totals_url,
        )


if __name__ == "__main__":
    build(
        "fifth",
        [
            (
                tennis,
                [
                    (g, d, chart(g, "points-" + d))
                    for g in "mw"
                    for d in ["2010s", "2020s"]
                ],
            ),
            (japan_games, days()),
        ],
    )
