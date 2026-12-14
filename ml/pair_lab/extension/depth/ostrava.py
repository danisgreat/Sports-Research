"""Czech club records. Match the title and dated teams before using the linked book."""

import json
import re
from urllib.parse import urljoin

import numpy as np
import pandas as pd
from bs4 import BeautifulSoup

from . import REPORT, cached, save

INDEX = "https://www.ostravasteelers.cz/schedule_alltime.html"


def cells(t):
    return [
        [
            " ".join(i.stripped_strings)
            for i in row.find_all(["td", "th"], recursive=False)
        ]
        for row in t.select("tr")
    ]


def books():
    h = BeautifulSoup(cached(INDEX), "html.parser")
    for link in h.select('a[href^="games/game_2020"]'):
        url = urljoin(INDEX, link["href"])
        article = BeautifulSoup(cached(url), "html.parser")
        path = next(
            a["href"]
            for a in article.select('a[href^="stats/2020"]')
            if len(a["href"].split("-")) == 3
        )
        yield url, urljoin(url, path)


def main():
    v = pd.read_csv(REPORT / "reviewed_samples.csv")
    rows = v[
        (v.league == "Czech Paddock Liga")
        & (v.side_a.eq("Ostrava Steelers") | v.side_b.eq("Ostrava Steelers"))
    ].sort_values("date")
    games = []
    drives = []
    players = []
    team = []
    events = []
    for r, (article, url) in zip(rows.itertuples(), books(), strict=True):
        h = BeautifulSoup(cached(url), "html.parser")
        title = h.title.get_text(strip=True)
        game = {
            "date": r.date,
            "side_a": r.side_a,
            "side_b": r.side_b,
            "score_a": r.score_a,
            "score_b": r.score_b,
            "source": r.source,
            "report": article,
            "book": url,
            "title": title,
        }
        book_date = (
            pd.to_datetime(title.split("(")[1].rstrip(")"), format="%b %d, %Y")
            .date()
            .isoformat()
        )
        if book_date != r.date:
            if not (r.date == "2020-08-29" and book_date == "2020-08-23"):
                raise ValueError(title)
            games.append(dict(**game, matched=False))
            continue
        assert title.startswith(r.side_a + " vs " + r.side_b + " (")
        pre = " ".join(h.pre.text.split())
        periods = re.findall(r"\.+ (\d+) (\d+) (\d+) (\d+) - (\d+) Record:", pre)
        assert len(periods) == 2
        for p, final in zip(periods, (r.score_a, r.score_b), strict=True):
            assert sum(map(int, p[:4])) == int(p[-1]) == final
        t = h.select("table")
        assert len(t) == 45 and "Drive Started" in t[29].text
        body = " ".join(h.pre.text.split("Officials:")[1].split())
        people = body.split("Temperature:")[0]
        conditions = re.search(
            r"Temperature:\s*(.*?)\s*Wind:\s*(.*?)\s*Weather:\s*([^\r\n]*)", h.pre.text
        )
        ctx = (
            dict(
                zip(
                    ["temperature", "wind", "weather"], conditions.groups(), strict=True
                )
            )
            if conditions
            else {}
        )
        games.append(
            dict(
                **game,
                matched=True,
                quarters=json.dumps(periods),
                officials=people,
                **ctx,
            )
        )
        for row in cells(t[29])[2:]:
            if not row or not row[0] or len(row) < 12:
                continue
            if not re.fullmatch("[A-Z]{3}", row[0]):
                continue
            plays, yards = row[9].split("-", 1)
            drives.append(
                {
                    "date": r.date,
                    "team": row[0],
                    "quarter": row[1],
                    "start": row[2],
                    "clock": row[3],
                    "origin": row[4],
                    "end": row[5],
                    "end_clock": row[6],
                    "result": row[8],
                    "plays": int(plays),
                    "yards": int(yards),
                    "possession": row[10],
                    "source": url,
                }
            )
        for row in cells(t[6])[1:]:
            if len(row) == 3:
                team.append(
                    {
                        "date": r.date,
                        "metric": row[0],
                        "side_a": row[1],
                        "side_b": row[2],
                        "source": url,
                    }
                )
        for n in [9, 11, 13, 15, 19, 23, 31]:
            for side, club in enumerate([r.side_a, r.side_b]):
                head, *data = cells(t[n + side])
                for row in data:
                    if len(row) != len(head) or "total" in row[0].lower() or not row[0]:
                        continue
                    first = 2 if n == 31 else 1
                    players.append(
                        {
                            "date": r.date,
                            "team": club,
                            "group": "defense" if n == 31 else head[0],
                            "player": row[first - 1],
                            "measures": json.dumps(
                                list(zip(head[first:], row[first:], strict=True))
                            ),
                            "source": url,
                        }
                    )
        for quarter in range(1, 5):
            for order, row in enumerate(t[38 + quarter].select("tr")):
                fields = row.find_all("td")
                if not fields:
                    continue
                desc = " ".join(fields[-1].stripped_strings)
                down = re.search(r"\b([1-4])-(\d+|G)\b", row.get_text(" ", strip=True))
                if down:
                    events.append(
                        {
                            "date": r.date,
                            "quarter": quarter,
                            "order": order,
                            "down": down[1],
                            "distance": down[2],
                            "detail": desc,
                            "source": url,
                        }
                    )
    for name, data in [
        ("books", games),
        ("drives", drives),
        ("players", players),
        ("team", team),
        ("downs", events),
    ]:
        q = pd.DataFrame(data)
        print(name, len(q), q.date.nunique())
        save("ostrava_" + name, q, name != "books")
    player_rows = pd.DataFrame(players)
    save(
        "ostrava_individual",
        player_rows[player_rows.player.str.casefold() != "team"],
        True,
    )
    drive_trials(pd.DataFrame(drives))


def drive_trials(d):
    """Bootstrap possession origins from prior games and resample outcomes by origin."""
    from .multisport import compare

    data = d.assign(td=d.result.eq("TOUCHDOWN").astype(int))
    rng = np.random.default_rng(709)
    rows = []
    for day, game in data.groupby("date"):
        train = data[data.date < day]
        if train.empty:
            continue
        paths = [g.origin.to_numpy() for _, g in train.groupby("date")]
        counts = np.zeros(10000, dtype=int)
        templates = rng.integers(len(paths), size=len(counts))
        for key, sub in train.groupby("origin"):
            opportunities = np.array([(seq == key).sum() for seq in paths])[templates]
            counts += rng.binomial(opportunities, sub.td.mean())
        actual = game.td.sum()
        prior = train.groupby("date").td.sum().to_numpy()
        rows.append(
            {
                "date": day,
                "through": train.date.max(),
                "history": len(paths),
                "actual": actual,
                "mean": counts.mean(),
                "p10": np.quantile(counts, 0.1),
                "p90": np.quantile(counts, 0.9),
                "crps": compare(counts, np.array([actual]))[0],
                "prior_crps": compare(prior, np.array([actual]))[0],
            }
        )
    save("ostrava_trials", pd.DataFrame(rows))


if __name__ == "__main__":
    main()
