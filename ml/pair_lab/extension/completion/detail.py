import json
import re
from datetime import date
from time import strptime

from bs4 import BeautifulSoup

from . import cached
from .footy import GROUPS, HOST, classify
from .match import cells, dump, row, txt
from .match_pages import targets


def quarters(label, pair):
    parts = re.search(
        r"G\.B Q1 Q2 Q3 Q4 \S+ ((?:\d+\.\d+ ){4})\S+ ((?:\d+\.\d+ ){3}\d+\.\d+)", label
    )
    if not parts:
        return []
    periods = []
    for series, final in zip(parts.groups(), pair):
        last = (0, 0)
        diffs = []
        for point in series.split():
            g, b = map(int, point.split("."))
            if g < last[0] or b < last[1]:
                return []
            diffs.append(6 * (g - last[0]) + b - last[1])
            last = g, b
        if sum(diffs) != final:
            return []
        periods.append(diffs)
    return list(zip(*periods))


def players(s):
    seq = []
    for side, table in enumerate(s.select("main table")[:2]):
        trs = table.select("tr")
        if not trs:
            continue
        headers = [v.split(" ")[0] for v in cells(trs[0])]
        if headers[:5] != ["#", "Player", "KI", "HB", "DI"]:
            continue
        for tr in trs[1:]:
            link = tr.select_one('a[href^="/player/"]')
            c = cells(tr)
            if (
                not link
                or len(c) != len(headers)
                or not all(v.isdigit() for v in c[2:5])
            ):
                continue
            if int(c[2]) + int(c[3]) != int(c[4]):
                continue
            seq.append({"side": side, "profile": link["href"], **dict(zip(headers, c))})
    return seq


def match_page(blob, url):
    path = url.removeprefix(HOST)
    k = classify(path)
    if not k:
        return
    s = BeautifulSoup(blob, "html.parser")
    data = next(
        (
            json.loads(t.text)
            for t in s.select('script[type="application/ld+json"]')
            if '"SportsEvent"' in t.text
        ),
        {},
    )
    if data.get("url") != url or len(data.get("competitor", [])) != 2:
        return
    a, b = [t["name"] for t in data["competitor"]]
    label = txt(s.select_one("main"))
    stamp = re.search(r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun), (\d+ \w{3}),", label)
    m = re.search(r"\((\d+)[-–](\d+)\)", txt(s.title))
    if not stamp or not m:
        return
    day = date(*strptime(stamp[2] + " " + path.split("/")[3], "%d %b %Y")[:3])
    if stamp[1] != day.strftime("%a"):
        return
    pair = tuple(map(int, m.groups()))
    scores = [
        tuple(map(int, p))
        for p in re.findall(r"(\d+) goals? (\d+) behinds?, (\d+) points?", label)[:2]
    ]
    if (
        len(scores) != 2
        or tuple(t[2] for t in scores) != pair
        or any(g * 6 + h != total for g, h, total in scores)
    ):
        return
    phase = "playoff" if "final/" in path else "regular"
    stats = players(s)
    return row(
        "Australian rules",
        k,
        GROUPS[k].replace("+", " "),
        day,
        a,
        b,
        *pair,
        phase=phase,
        venue=txt(s.select_one("main a[href^='/venue/']")),
        stage=path.split("/")[-2],
        periods=dump(quarters(label, pair)),
        player_stats=dump(stats),
        player_rows=len(stats),
        goals_behinds=dump([p[:2] for p in scores]),
        source=url,
        feed="fixtures",
        reference=url,
    )


def pages(limit=None):
    for _, url in targets():
        if limit is not None and url not in limit:
            continue
        raw = cached(url)
        if raw:
            d = match_page(raw, url)
            if d:
                yield d
