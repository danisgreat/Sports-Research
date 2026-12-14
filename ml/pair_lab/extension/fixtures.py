"""Current-season source tables for the six missing requests."""

import re
from datetime import datetime

import pandas as pd
from bs4 import BeautifulSoup

from . import batch, fetch, save

JP = "https://www.bleague.jp/schedule/?tab=1&year=2026&mon="
LV = "https://www.lhf.lv/en/tournaments/optibet-hokeja-liga/2026-2027/1245"
IL = "https://basket.co.il/results-by-date.asp?Board=5&lang=en"
AH = "https://www.hockey.com/ahl/teams"


def html(url):
    return BeautifulSoup(fetch(url), "html.parser")


def parse(q, b):
    s = BeautifulSoup(b, "html.parser")
    league, code, url = q
    rows = []

    def add(event, day, home, away, x, y):
        rows.append(
            {
                "league": league,
                "event": str(event),
                "date": str(day),
                "home": home,
                "away": away,
                "x": int(x),
                "y": int(y),
                "source": url,
            }
        )

    if league == "JP":
        for li in s.select("ul#schedule-b1 li.list-item[id]"):
            text = li.get_text(" ", strip=True)
            match = re.match(r"(\S+) (\d+) (\d+) (\S+) ", text)
            if match and "FINAL" in text:
                a, x, y, c = match.groups()
                add(li["id"], code, a, c, x, y)
    for tr in s.select("tr"):
        cells = tr.select("td")
        row = [c.get_text(" ", strip=True) for c in cells]
        if league == "AHL" and len(cells) == 4:
            a = cells[2].select_one('a[href^="/ahl/scores/"]')
            match = re.match(r"([WL]) (\d+)-(\d+)", row[2])
            if not match or not a:
                continue
            day = datetime.strptime(row[0] + ", 2026", "%a, %b %d, %Y").date()  # noqa: DTZ007 - calendar date only
            opp = cells[1].select_one('a[href^="/ahl/teams/"]')["href"].split("/")[-1]
            win, x, y = match.groups()
            if (int(x) > int(y)) != (win == "W"):
                raise ValueError("Ambiguous score orientation")
            home = " vs " in (" " + row[1] + " ")
            if not home and " at " not in (" " + row[1] + " "):
                continue
            add(
                a["href"].split("/")[-1],
                day,
                code if home else opp,
                opp if home else code,
                x if home else y,
                y if home else x,
            )
        if league == "IL" and len(cells) == 10:
            score = re.fullmatch(r"(\d+) - (\d+)", row[-1])
            if not score:
                continue
            day = datetime.strptime(row[0].split()[0], "%d/%m/%Y").date()  # noqa: DTZ007 - calendar date only

            def name(i, row=row):
                raw = row[i]
                half = raw[: len(raw) // 2]
                return half if raw == half + " " + half else raw

            add(str(day) + " " + name(6), day, name(6), name(7), *score.groups())
        if league == "LV" and len(cells) == 10:
            a = tr.select_one('a[href*="/1245/schedule/"]')
            score = re.match(r"(\d+):(\d+)", row[8])
            if not a or not score:
                continue
            day = datetime.strptime(row[5], "%d.%m.%Y").date()  # noqa: DTZ007 - calendar date only
            add(a["href"].split("/")[-1], day, *row[1].split(), *score.groups())
    return rows


def main():
    tasks = [("IL", None, IL)]
    for m in [9, 10, 11]:
        u = JP + str(m)
        for day in sorted(
            {a["data-day"] for a in html(u).select(".js_click_data[data-day]")}
        ):
            if m < 11 or int(day) <= 18:
                tasks.append(("JP", f"2026-{m:02}-{int(day):02}", u + "&day=" + day))
    for team in sorted(
        {a["href"].split("/")[-1] for a in html(LV).select('a[href*="1245/teams/"]')}
    ):
        tasks.append(("LV", team, LV + "/teams/" + team))
    for path in sorted(
        {
            a["href"]
            for a in html(AH).select('a[href^="/ahl/teams/"]')
            if a["href"].count("/") == 3
        }
    ):
        tasks.append(
            ("AHL", path.split("/")[-1], "https://www.hockey.com" + path + "/schedule")
        )
    d, log = batch("fixtures", tasks, parse)
    if log.error.ne("").any():
        raise ValueError(log[log.error.ne("")].url.to_list())
    u = "https://www.lhf.lv/en/game/pun-pri/20261205/35893"
    if (
        html(u).title.get_text(strip=True)
        != "HC Hockey Punks-Mototoja 3:4 HK Prizma/RTU"
    ):
        raise ValueError("Final changed")
    d = pd.concat(
        [
            d,
            pd.DataFrame(
                [
                    {
                        "league": "LV",
                        "event": "35893",
                        "date": "2026-12-05",
                        "home": "PUN",
                        "away": "PRI",
                        "x": 3,
                        "y": 4,
                        "source": u,
                    }
                ]
            ),
        ]
    )
    keys = ["league", "event"]
    subsets = d.drop_duplicates([c for c in d if c != "source"])
    conflicts = subsets.duplicated(keys, keep=False)
    if conflicts.any():
        print(subsets[conflicts].head(4).to_string())
    t = subsets[~conflicts].sort_values(["league", "date", "event"])
    print(
        t.groupby("league").size(),
        t[
            t.event.isin(["506605", "35893", "1029340", "1029430", "1029426"])
        ].to_string(),
        t[(t.league == "IL") & t.date.eq("2026-11-20")].home.tolist(),
    )
    save("replay_schedules", t, True)
    save("replay_sources", log)


if __name__ == "__main__":
    main()
