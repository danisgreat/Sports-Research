import re
from datetime import date
from time import strptime
from urllib.parse import urljoin

from bs4 import BeautifulSoup, SoupStrainer

from . import YEARS, cached, download
from .match import dump, row, txt

HOST = "https://www.footyinfo.com"
GROUPS = {
    14: "WAFL+Colts",
    15: "SANFL+U18",
    8: "Talent+League",
    11: "Talent+League+Girls",
}


def index(k):
    return HOST + "/venues?competition=" + GROUPS[k]


def venues():
    for k in GROUPS:
        raw = cached(index(k))
        if not raw:
            continue
        for a in BeautifulSoup(raw, "html.parser").select("a[href^='/venue/']"):
            yield k, urljoin(HOST, a["href"])


def classify(path):
    m = re.match(r"/match/(wafl|sanfl|talent-league)/(\d{4})/(.+)", path)
    if not m or int(m[2]) not in YEARS:
        return
    if m[1] == "wafl" and m[3].startswith("colts/"):
        return 14
    if m[1] == "sanfl" and m[3].startswith("under-18s/"):
        return 15
    if m[1] == "talent-league":
        return 11 if "girls/" in m[3] else 8


def fixtures(raw, k):
    soup = BeautifulSoup(raw, "html.parser", parse_only=SoupStrainer(["a", "title"]))
    venue = (
        txt(soup.title)
        .split(" Records")[0]
        .removesuffix(" " + GROUPS[k].replace("+", " "))
    )
    for a in soup.select('a[href^="/match/"]'):
        path = a["href"]
        if classify(path) != k:
            continue
        label = txt(a)
        m = re.fullmatch(r"(.+?) · (\d+ \w+ \d{4}) (.+)", label)
        if not m:
            continue
        day = date(*strptime(m[2], "%d %b %Y")[:3])
        if f"/{day.year}/" not in path:
            continue
        matches = re.findall(
            r"(.+?) (\d+) goals? (\d+) behinds?, (\d+) points? (\d+) *\. *(\d+) *\( *(\d+) *\)",
            m[3],
        )
        if len(matches) != 2:
            continue
        if any(
            v[1:4] != v[4:] or int(v[1]) * 6 + int(v[2]) != int(v[3]) for v in matches
        ):
            continue
        a, b = matches
        yield row(
            "Australian rules",
            k,
            GROUPS[k].replace("+", " "),
            day,
            a[0].strip(),
            b[0].strip(),
            int(a[3]),
            int(b[3]),
            reference=urljoin(HOST, path),
            stage=m[1],
            phase="playoff" if "final" in m[1].lower() else "regular",
            venue=venue,
            goals_behinds=dump([[int(v[1]), int(v[2])] for v in matches]),
        )


if __name__ == "__main__":
    download([HOST + "/sitemaps/matches.xml", *[index(k) for k in GROUPS]])
    download([u for _, u in venues()])
