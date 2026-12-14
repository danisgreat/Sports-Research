"""Observed annual honours. No inferred game dates or appointment windows."""

import re

import pandas as pd

from . import WIKI, YEARS, save
from .regional import cells, page

VAFA = "https://www.vafa.com.au/history/finals-series/premier-grand-finals/"
GFL = WIKI + "Geelong_Football_Netball_League"
SITE = "https://www.countryfootyscores.com/sitemap.html"


def football():
    for tr in page(VAFA).select("tr"):
        v = cells(tr)
        if len(v) == 10 and v[0] in {"2015", "2016", "2017", "2018", "2019"}:
            year = int(v[0])
            yield (year, 17, "Jock Nelson Medal", v[6], "", "", VAFA, "")
            yield (year, 17, "Premiership coach", v[7], v[1], "", VAFA, "")
    for y in range(2015, 2020):
        url = WIKI + str(y) + "_AFL_Under_18_Championships"
        for tr in page(url).select("tr"):
            v = cells(tr)
            if len(v) == 2 and v[0] == "Larke Medal":
                yield (y, 13, "Larke Medal", v[1].split(" (")[0], "", "", url, "")
    corroboration = {}
    for a in page(SITE).select('a[href*="/season-stats/"]'):
        u = a["href"]
        if "fairest" not in u or "netball" in u:
            continue
        for y in [2015, 2016, 2017, 2018, 2019, 2021]:
            if str(y) + "-season" not in u:
                continue
            t = page(u)
            if str(y) not in t.title.text:
                raise ValueError(u)
            for tr in t.select("tr"):
                v = cells(tr)
                if len(v) == 3 and v[0] == "Geelong":
                    corroboration[y] = (v[1], u)
    for table in page(GFL).select("table"):
        if not any(
            k in table.text for k in ["Jai Thompson", "Jase Perkins", "Harry Benson"]
        ):
            continue
        h = cells(table.select_one("tr"))
        for tr in table.select("tr"):
            v = cells(tr)
            if not v or v[0] not in set(map(str, YEARS)):
                continue
            y = int(v[0])
            if len(v) < 4:
                continue
            if "Best on ground" in h:
                yield (y, 20, "Grand final best on ground", v[5], "", "", GFL, "")
            else:
                name = re.sub(r" \(\d+\)$", "", v[1])
                ref = ""
                if h[3] == "Votes":
                    other, ref = corroboration[y]
                    if other.replace("Matthew ", "Matt ") != name:
                        raise ValueError((name, other))
                yield (
                    y,
                    20,
                    "Mathieson Medal" if h[3] == "Votes" else "Leading goal kicker",
                    name,
                    v[2],
                    v[3],
                    GFL,
                    ref,
                )


if __name__ == "__main__":
    q = pd.DataFrame(
        football(),
        columns=[
            "year",
            "rank",
            "honour",
            "recipient",
            "team",
            "value",
            "source",
            "second_reference",
        ],
    )
    print(q.groupby("honour").size())
    if len(q) != 32 or q.duplicated(["year", "rank", "honour"]).any():
        raise ValueError("award count")
    save("australian_honours", q)
