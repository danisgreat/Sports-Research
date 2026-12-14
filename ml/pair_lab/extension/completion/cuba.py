import re
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from . import YEARS, cached, download
from .match import cells, row, txt


def bases():
    for y in YEARS:
        yield f"https://www.beisbolencuba.com/series/serie-nacional-beisbol-{y - 1}-{y}"


def links():
    for base in bases():
        raw = cached(base)
        if not raw:
            continue
        s = BeautifulSoup(raw, "html.parser")
        for a in s.select("a[href]"):
            u = urljoin(base, a["href"])
            if u.startswith(base + "/") and u[len(base) + 1 :] in {
                "todos-contra",
                "serie-de-comodines",
                "segunda-fase",
                "cuartos-de-final",
                "semifinales",
                "final",
            }:
                yield u


def games():
    months = [
        "enero",
        "febrero",
        "marzo",
        "abril",
        "mayo",
        "junio",
        "julio",
        "agosto",
        "septiembre",
        "octubre",
        "noviembre",
        "diciembre",
    ]
    for u in sorted(set(links()) | {v + "/final" for v in bases()}):
        raw = cached(u)
        if not raw:
            continue
        s = BeautifulSoup(raw, "html.parser")
        for table in s.select("table.games table.fpgt"):
            x = table.find_previous("tr", class_="gdate")
            m = re.fullmatch(r"(\d+) de (\w+) de (\d{4})", txt(x))
            if not m or m[2] not in months or int(m[3]) not in YEARS:
                continue
            dt = date(int(m[3]), months.index(m[2]) + 1, int(m[1]))
            t = [cells(tr) for tr in table.select("tr")]
            if (
                len(t) != 3
                or t[0] != ["Final"]
                or any(len(r) != 3 or not r[2].isdigit() for r in t[1:])
            ):
                continue
            _, a, b = t
            if a[2] == b[2]:
                continue
            link = table.select_one("a[href]")
            ids = [
                img["src"].split("/")[-1].split("_s.")[0]
                for img in table.select('img[src*="/baseballteams/"]')
            ]
            if len(ids) != 2 or not link:
                continue
            verified = all(name in link["href"].split("/")[-1] for name in ids)
            stage = u.split("/")[-1]
            yield row(
                "Baseball",
                16,
                "Cuban National Series",
                dt,
                ids[0].replace("-", " ").title(),
                ids[1].replace("-", " ").title(),
                int(a[2]),
                int(b[2]),
                feed="beisbolencuba",
                game_key=table.get("id", "") if verified else "",
                printed_teams=a[1] + " / " + b[1],
                stage=stage,
                phase="regular"
                if stage in ("todos-contra", "segunda-fase")
                else "playoff",
                source=u,
                reference=urljoin(u, link["href"]) if link else "",
            )


if __name__ == "__main__":
    download(list(bases()))
    download(sorted(set(links())))
    import pandas as pd

    v = pd.DataFrame(games())
    print(v.groupby([v.date.str[:4], "phase"]).size(), v.reference.duplicated().sum())
