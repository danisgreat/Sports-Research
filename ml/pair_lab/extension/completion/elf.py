from datetime import date
from time import strptime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from . import cached, download
from .match import cells, dump, row, txt

ARCHIVE = "https://elfdata.eu/seasons/ELF/ELF%202021/index.html"


def links():
    s = BeautifulSoup(cached(ARCHIVE), "html.parser")
    return sorted(
        {urljoin(ARCHIVE, a["href"]) for a in s.select("a[href*='games/elf/2021/']")}
    )


def elf():
    for u in links():
        b = cached(u)
        if not b:
            continue
        s = BeautifulSoup(b, "html.parser")
        meta = txt(s.select_one(".gc-meta .dim")).split(" · ")
        tables = s.select("table")
        if not tables or len(meta) < 3:
            continue
        stamp = date(*strptime(meta[0], "%a %d %b %Y")[:3])
        c = [cells(tr) for tr in tables[0].select("tr")]
        if (
            len(c) != 3
            or c[0][-1] != "T"
            or any(not v.isdigit() for r in c[1:] for v in r[1:])
        ):
            continue
        _, home, away = c
        if len(home) != len(away) or any(
            sum(map(int, r[1:-1])) != int(r[-1]) for r in c[1:]
        ):
            continue
        stage = txt(s.select_one(".gc-meta")).split(meta[0])[0].strip()
        events = [
            [cells(tr) for tr in t.select("tr")[1:]]
            for t in tables
            if txt(t).startswith("Dn&Dist")
        ]
        stats = [cells(tr) for tr in tables[1].select("tr")] if len(tables) > 1 else []
        ref = s.select_one("a[href$='.pdf']")
        yield row(
            "American football",
            6,
            "ELF",
            stamp,
            home[0],
            away[0],
            int(home[-1]),
            int(away[-1]),
            phase="playoff"
            if "championship" in stage.lower() or "semi" in stage.lower()
            else "regular",
            stage=stage,
            source=u,
            feed="elf_archive",
            reference=ref["href"] if ref else "",
            periods=dump([list(map(int, x)) for x in zip(home[1:-1], away[1:-1])]),
            venue=meta[2],
            weather=next((v for v in meta if "°C" in v), ""),
            detail=dump(stats),
            event=dump(events),
            play_rows=sum(map(len, events)),
        )


if __name__ == "__main__":
    download([ARCHIVE])
    download(links())
