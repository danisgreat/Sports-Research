"""Dated score rows from plain footballbox final fields."""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import hashlib
import json
import re
from collections import Counter
from datetime import date
from time import strptime

import pandas as pd
from bs4 import BeautifulSoup
from getpages import D, P, pages

from ml.bulk.derived import SPORTS, features


def parse_date(box, year, competition):
    tag = box.select_one(".fdate")
    if tag is None:
        return ""
    value = tag.get_text(" ", strip=True)
    m = re.search(r"20\d\d-\d\d-\d\d", value)
    if m:
        return date.fromisoformat(m[0]).isoformat()
    for fmt in ("%d %B %Y", "%B %d, %Y"):
        try:
            return date(*strptime(value, fmt)[:3]).isoformat()
        except ValueError:
            continue
    if competition == "Soccer/MLS NEXT Pro":
        try:
            return date(*strptime(value + ", " + year, "%B %d, %Y")[:3]).isoformat()
        except ValueError:
            return ""
    return ""


def team(tag):
    for item in tag.select("sup,.flagicon"):
        item.decompose()
    return re.sub(r"\s+\(\d+\)$", "", tag.get_text(" ", strip=True))


rows = []
audit = []
for url, scope in pages.items():
    key = hashlib.sha256(url.encode()).hexdigest()
    f = P / key
    if not f.exists():
        continue
    meta = json.loads(f.with_suffix(".json").read_text())
    body = f.read_bytes()
    assert meta["url"] == url and hashlib.sha256(body).hexdigest() == meta["sha256"]
    soup = BeautifulSoup(body, "lxml")
    title = soup.title.get_text(strip=True)
    year = url.split("/")[-1][:4]
    if year not in title:
        continue
    # Avoid team pages and unrelated redirects.
    if scope.split("/", 1)[1].lower().split()[0] not in title.lower() and not (
        "FFA Cup" in title or "Copa de la División Profesional" in title
    ):
        continue
    before = len(rows)
    for box in soup.select(".footballbox"):
        home = box.select_one(".fhome")
        away = box.select_one(".faway")
        score = box.select_one(".fscore")
        if home is None or away is None or score is None:
            continue
        m = re.fullmatch(
            r"(\d{1,2})\s*[–-]\s*(\d{1,2})", score.get_text(" ", strip=True)
        )
        if not m or re.search(
            r"extra time|a\.e\.t\.|penalties|awarded|abandoned|voided|annulled|postponed|cancelled|walkover",
            box.get_text(" ", strip=True),
            re.IGNORECASE,
        ):
            continue
        if box.select_one(".fpen,.fpenalty,.fpenalties"):
            continue
        day = parse_date(box, year, scope)
        if not "2011-12-16" <= day <= "2026-12-14" or int(day[:4]) not in {
            int(year),
            int(year) + 1,
        }:
            continue
        a, b = team(home), team(away)
        if not a or not b or a == b or "TBD" in (a, b):
            continue
        if m[1] == m[2] and scope in {
            "Soccer/Australia Cup",
            "Soccer/FIFA Intercontinental Cup",
            "Soccer/Leagues Cup",
            "Soccer/MLS NEXT Pro",
        }:
            continue
        rows.append(
            {
                "competition": scope,
                "date": day,
                "home": a,
                "away": b,
                "home_score": int(m[1]),
                "away_score": int(m[2]),
                "source": url,
                "season": year,
            }
        )
    audit.append(dict(**meta, title=title, candidates=len(rows) - before))
g = (
    pd.DataFrame(rows)
    .drop_duplicates(
        ["competition", "date", "home", "away", "home_score", "away_score"]
    )
    .copy()
)
counts = Counter(
    (r.competition, r.date, side) for r in g.itertuples() for side in (r.home, r.away)
)
g = g[
    [
        all(counts[r.competition, r.date, side] == 1 for side in (r.home, r.away))
        for r in g.itertuples()
    ]
].copy()
assert len(g) > 0
g.drop(columns=["season"]).to_csv(P / "matches.csv", index=False)
print(len(g), g.groupby("competition").size(), flush=True)
pd.DataFrame(audit).to_csv(D / "receipts.csv", index=False)
status = []
for c in sorted(set(pages.values())):
    group = g[g.competition == c]
    status.append(
        {
            "competition": c,
            "source": "|".join(sorted(set(group.source)))
            or next(k for k, v in pages.items() if v == c),
            "rows": len(group),
            "reason": "Plain scored footballbox rows only"
            if len(group)
            else "No qualifying footballbox result",
        }
    )
pd.DataFrame(status).to_csv(D / "status.csv", index=False)
g["game_id"] = [
    "wiki-" + hashlib.sha256("|".join(parts).encode()).hexdigest()[:24]
    for parts in zip(g.competition, g.date, g.home, g.away)
]
g["date"] = pd.to_datetime(g.date).dt.date
g["hs"] = g["final_home"] = g.home_score.astype(float)
g["as_"] = g["final_away"] = g.away_score.astype(float)
g["neutral"] = False
t = features(g, SPORTS["soccer"])
assert len(t) == 2 * len(g)
t.to_csv(P / "SOCCER_TEAM_GAME_FEATURES.csv", index=False)
