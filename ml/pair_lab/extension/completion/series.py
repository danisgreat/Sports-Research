import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from . import YEARS, cached, download
from .discovery import DATABASE

BB = {
    3: ["international-fiba-world-cup"],
    4: ["spain-liga-acb"],
    8: ["japan-b-league"],
    10: ["usa-nba-g-league", "south-korea-korean-basketball-league"],
    11: ["china-china-cba"],
    12: ["international-champions-league"],
    13: ["italy-lega-a-basket"],
    14: ["france-lnb-elite"],
    15: ["germany-germany-bbl"],
    16: ["international-admiralbet-aba-league"],
    17: ["russia-vtb-united-league"],
    19: ["lithuania-betsson-lkl"],
    20: ["international-fiba-afrobasket"],
    1: ["usa-nba-preseason", "usa-nba-summer-league"],
}
ICE = {
    9: ["north-america-ahl"],
    15: ["north-america-echl"],
    11: ["slovakia-tipsport-liga"],
    1: ["north-america-nhl-preseason"],
    3: ["russia-khl"],
    4: ["sweden-shl"],
    7: ["czech-republic-extraliga"],
    8: ["germany-del"],
    5: ["switzerland-national-league-a"],
    6: ["finland-liiga"],
    13: ["sweden-hockeyallsvenskan"],
    2: ["international-iihf-world-championship"],
}
FOOT = {
    12: ["argentina-liga-profesional-de-futbol"],
    15: ["north-central-america-concacaf-champions-cup"],
    8: ["england-championship"],
    17: ["japan-j1-league"],
}


def links(cat):
    u = DATABASE + "/" + cat
    return sorted(
        {
            a["href"].split("/")[-1]
            for a in BeautifulSoup(cached(u), "html.parser").select(
                f'a[href*="databases/{cat}/"]'
            )
        }
    )


def pages():
    for slug, sp, lookup in [
        ("basketball", "Basketball", BB),
        ("football", "Soccer", FOOT),
        ("ice-hockey", "Ice hockey", ICE),
    ]:
        known = links(slug)
        for rank, items in lookup.items():
            for item in items:
                if item in known:
                    yield sp, rank, item, f"{DATABASE}/{slug}/{item}"
    for item in links("tennis"):
        if (
            re.search("australian-open|wimbledon|roland-garros|us-open", item)
            and item.endswith("-doubles")
            and "mixed" not in item
        ):
            rank = 16
        elif item.startswith("wta-125-"):
            rank = 15
        elif item == "atp-next-gen-finals":
            rank = 14
        elif item.startswith("itf-men-itf-m25-"):
            rank = 19
        elif item.startswith("itf-men-itf-m15-"):
            rank = 20
        else:
            continue
        yield "Tennis", rank, item, DATABASE + "/tennis/" + item


def files():
    for sp, rank, item, u in pages():
        raw = cached(u)
        if not raw:
            continue
        for a in BeautifulSoup(raw, "html.parser").select('a[href$=".csv"]'):
            url = urljoin(u, a["href"])
            if (
                url.startswith(u + "/")
                and re.fullmatch(r"20\d\d\.csv", url.split("/")[-1])
                and int(url[-8:-4]) in YEARS
            ):
                yield sp, rank, item, int(url[-8:-4]), url


if __name__ == "__main__":
    todo = list(pages())
    print("index", len(todo))
    for group in [todo[:26], todo[26:]]:
        download([v[-1] for v in group], interval=0.9)
        wanted = {v[2] for v in group}
        download([v[-1] for v in files() if v[2] in wanted], interval=0.9)
