"""Dated competition evidence. Never infer rank or schedule completeness from activity."""

import re
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from . import PREV, YEARS, cached, save

BALL = "Baseball"
GRID = "American football"
AUS = "Australian rules"
DUTCH = "https://catcher.home.xs4all.nl/headline2020.htm"


def match(sport, league, date, a, b, x, y, url, **fields):
    return dict(
        sport=sport,
        league=league,
        date=date,
        side_a=a,
        side_b=b,
        score_a=int(x),
        score_b=int(y),
        source=url,
        **fields,
    )


def football():
    for k, league, country in [
        (8013, "Sweden Superserien", "Schweden"),
        (8015, "Denmark National Ligaen", "Dänemark"),
        (8022, "Czech Paddock Liga", "Tschechien"),
        (8023, "Russia LAF", "Russland"),
    ]:
        url = (
            f"https://www.football-aktuell.de/cgi-bin/aschedule.pl?jahr=2020&rubrik={k}"
        )
        h = BeautifulSoup(cached(url), "html.parser")
        assert country + " 2020" in h.title.text
        for i in h.find_all(string=lambda x: x and re.fullmatch(r"\d\d\.\d\d\.", x)):
            t = " ".join(i.parent.parent.stripped_strings)
            m = re.match(r"(\d\d)\.(\d\d)\. (.+?) - (.+?) (\d+) : (\d+)(.*)$", t)
            if m:
                day, month, a, b, x, y, others = m.groups()
                quarters = re.findall(r"(\d+) : (\d+)", others)
                if len(quarters) >= 4 and [
                    sum(map(int, v)) for v in zip(*quarters)
                ] != [int(x), int(y)]:
                    yield match(
                        GRID,
                        league,
                        f"2020-{month}-{day}",
                        a,
                        b,
                        x,
                        y,
                        url,
                        conflict="quarter totals disagree",
                        raw_periods=others,
                    )
                    continue
                yield match(
                    GRID,
                    league,
                    f"2020-{month}-{day}",
                    a,
                    b,
                    x,
                    y,
                    url,
                    periods=" ".join(":".join(v) for v in quarters),
                    award_unchecked=0 in (int(x), int(y)) and max(int(x), int(y)) == 20,
                )


def japan():
    for year in YEARS:
        for half in ["spring", "autumn"]:
            url = f"https://big6.onrender.com/seasons/{year}/{half}"
            h = BeautifulSoup(cached(url), "html.parser")
            for row in h.select("tr"):
                v = [" ".join(i.stripped_strings) for i in row.select("td")]
                if len(v) < 3 or not re.fullmatch(rf"{year}-\d\d-\d\d", v[0]):
                    continue
                m = re.fullmatch(r"(.+?)\s+(\d+)\s*-\s*(\d+)\s+(.+)", v[2])
                if m:
                    a, x, y, b = m.groups()
                    yield match(BALL, "Tokyo Big6", v[0], a, b, x, y, url, stage=half)


def dutch():
    page = BeautifulSoup(cached(DUTCH), "html.parser")
    for url in dict.fromkeys(
        urljoin(DUTCH, v["href"]) for v in page.select("a[href^=bb20-2307]")
    ):
        h = BeautifulSoup(cached(url).decode("latin1"), "html.parser")
        rows = []
        for row in h.select("tr"):
            v = [
                " ".join(td.stripped_strings)
                for td in row.find_all("td", recursive=False)
            ]
            if len(v) == 8 and v[4] == "-":
                assert sum(int(c) for c in "".join(v[1:4]) if c.isdigit()) == int(v[5])
                rows.append(v)
        a, b = rows
        text = " ".join(" ".join(h.stripped_strings).split())

        def field(pattern, text=text):
            m = re.search(pattern, text)
            if m:
                return m.group(1)

        yield match(
            BALL,
            "Dutch Hoofdklasse",
            "2020-07-23",
            a[0],
            b[0],
            a[5],
            b[5],
            url,
            stage="opening",
            hits_a=a[6],
            hits_b=b[6],
            errors_a=a[7],
            errors_b=b[7],
            crew=field(r"Umpires: (.*?)\. Official"),
            venue=field(r"Locatie -(.*?)\. Game"),
            temperature_c=field(r"(\d+,\d+)° C"),
            wind_kmh=field(r"windsnelheid (\d+) km"),
            humidity=field(r"luchtvochtigheid (\d+)%"),
        )


def curate():
    root = "https://www.baseball-softball.de/2020/10/"
    bonn = "Bonn Capitals"
    heid = "Heidenheim Heideköpfe"
    for d, a, b, x, y in [
        (10, bonn, heid, 3, 12),
        (11, bonn, heid, 0, 3),
        (17, heid, bonn, 8, 3),
    ]:
        url = root + (
            "17/heidenheim-heidekoepfe-gewinnen-deutsche-baseballmeisterschaft-2020/"
            if d == 17
            else "11/heidenheim-heidekoepfe-gewinnen-erste-beiden-spiele-der-finalserie-in-bens-baseball-bundesliga/"
        )
        yield match(
            BALL,
            "German Baseball Bundesliga",
            f"2020-10-{d}",
            a,
            b,
            x,
            y,
            url,
            stage="final",
        )
    k, a, d, e = "Kotlářka Praha", "Arrows Ostrava", "Draci Brno", "Eagles Praha"
    for day, l, r, x, y in [
        (4, k, a, 4, 3),
        (4, d, e, 5, 4),
        (5, e, d, 5, 7),
        (5, a, k, 3, 0),
        (6, k, a, 4, 13),
        (11, d, a, 6, 1),
        (12, a, d, 4, 6),
        (18, d, a, 1, 3),
        (19, a, d, 1, 4),
    ]:
        yield match(
            BALL,
            "Czech Extraliga",
            f"2020-09-{day:02}",
            l,
            r,
            x,
            y,
            "https://old.baseball.cz/soutez-520/extraliga/play-off",
            stage="playoffs",
            method="indexed result table",
        )
    pfl = "https://www.perthfootball.com.au/news/grand-final-results/"
    png = "https://www.thenational.com.pg/"
    cairns = "https://archive.newsport.com.au/2020/october/crocs-finish-undefeated-to-take-minor-premiership-in-both-grades/"
    for league, date, l, r, x, y, url, extra, stage in [
        (
            "Perth Football League A",
            "09-26",
            "Scarborough",
            "North Beach",
            58,
            31,
            pfl,
            None,
            "final",
        ),
        (
            "Perth Football League Women A",
            "09-05",
            "Curtin Uni Wesley",
            "Warnbro Swans",
            29,
            20,
            pfl,
            None,
            "final",
        ),
        (
            "Perth Football League B",
            "09-19",
            "Wembley",
            "West Coast",
            34,
            28,
            pfl,
            None,
            "final",
        ),
        (
            "Port Moresby AFL",
            "11-28",
            "West Eagles",
            "Kokofa Cats",
            44,
            33,
            png + "west-eagles-retain-crown/",
            png + "pomafl-acknowledges-efforts-of-teams-stakeholders/",
            "final",
        ),
        (
            "Port Moresby AFL",
            "11-21",
            "Kokofa Cats",
            "Dockers",
            37,
            34,
            png + "kokofa-cats-reach-playoff/",
            None,
            "preliminary final",
        ),
        (
            "AFL Cairns",
            "10-10",
            "Port Douglas",
            "Manunda",
            141,
            1,
            cairns,
            None,
            "regular",
        ),
        (
            "AFL Cairns Reserves",
            "10-10",
            "Port Douglas",
            "Manunda",
            136,
            6,
            cairns,
            None,
            "regular",
        ),
        (
            "WAFL Reserves",
            "10-04",
            "East Perth",
            "Claremont",
            66,
            37,
            "https://wafootball.com.au/news/reserves-grand-final-east-perth-claim-premiership/",
            None,
            "final",
        ),
        (
            "QAFLW",
            "09-27",
            "Yeronga South Brisbane",
            "Coolangatta",
            56,
            9,
            "https://www.afl.com.au/aflw/news/1003014/fourth-to-a-flag-for-yeronga-lions-dominate-awards",
            "https://www.aflq.com.au/seq-senior-grand-final-venues-set/",
            "final",
        ),
        (
            "AFL Darling Downs Women",
            "10-03",
            "Toowoomba Tigers",
            "South Toowoomba",
            44,
            10,
            "https://southburnett.com.au/news2/2020/10/06/bombers-shoot-down-hawks/",
            "https://www.aflq.com.au/afldd-grand-final-information/",
            "final",
        ),
    ]:
        yield match(
            AUS,
            league,
            "2020-" + date,
            l,
            r,
            x,
            y,
            url,
            additional=extra,
            stage=stage,
            method="Saturday from dated report"
            if url.startswith(png) or url == cairns
            else "published results",
        )


def unique(r):
    d = (
        pd.DataFrame(r)
        .drop_duplicates()
        .sort_values(["sport", "league", "date", "side_a"])
    )
    assert pd.to_datetime(d.date).dt.year.isin(YEARS).all()
    assert not d.duplicated(["sport", "league", "date", "side_a", "side_b"]).any()
    assert not d.side_a.eq(d.side_b).any()
    return d


def main():
    d = unique([*football(), *japan(), *dutch(), *curate()])
    d["year"] = pd.to_datetime(d.date).dt.year
    d["cached_source"] = d.source.map({u: bool(cached(u)) for u in d.source.unique()})
    d["eligible_for_training"] = False
    print(d.groupby(["league", "year"]).size().to_string())
    s = pd.read_csv(PREV / "current.csv")
    s["remaining_before"] = s.remaining
    for sport, group in s[s.remaining].groupby("sport"):
        series = d[d.year.eq(2020) & d.sport.eq(sport)].groupby("league")
        for idx, (league, g) in zip(
            group.sort_values("rank").index, series, strict=True
        ):
            assert s.at[idx, "year"] == 2020
            s.loc[
                idx,
                [
                    "proposed",
                    "series_source",
                    "proposed_games",
                    "nested",
                    "remaining",
                    "action",
                ],
            ] = [
                league,
                "depth/samples.csv",
                len(g),
                league.endswith(("Reserves", " B")) or league == "QAFLW",
                False,
                "verify scope, independent ranking and full schedule",
            ]
    assert not s.remaining.any()
    save("samples", d)
    save("current", s)


if __name__ == "__main__":
    main()
