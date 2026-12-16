import collections
import csv
import hashlib
import json
import re
from datetime import date
from time import strptime

import pandas as pd
from probes import BeautifulSoup, D, P, capture, links

from ml import source_audit
from ml.bulk.derived import SPORTS, features

R = D.parents[2]


def read(f):
    with f.open(encoding="utf-8-sig") as fp:
        return list(csv.DictReader(fp))


a = [
    x
    for x in read(R / "bulk_history/preseason/v30.1/PRESEASON_TEAM_GAMES.csv")
    if x["competition"].startswith("Soccer/")
]
audit = source_audit.audit(sorted({x["source_url"] for x in a} | {links[0]}))
pd.DataFrame(audit).to_csv(D / "admission.csv", index=False)
approved = {x["url"] for x in audit if x["status"] in source_audit.OPEN}
rows = []


def add(c, day, h, b, score, url, scorers=""):
    m = re.fullmatch(r"(\d+)\s*[–-]\s*(\d+)", score)
    if (
        url not in approved
        or not m
        or not h
        or not b
        or h == b
        or not ("2011-12-16" <= day < "2026-12-15")
    ):
        return
    date.fromisoformat(day)
    rows.append(
        {
            "competition": "Soccer/" + c,
            "date": day,
            "home": h,
            "away": b,
            "home_score": int(m[1]),
            "away_score": int(m[2]),
            "source": url,
            "scorers": scorers,
        }
    )


for x in a:
    data = json.loads(x["raw"])
    name = str(data.get("round", "")).lower()
    if name == "friendly":
        c = "Men's club friendly"
    elif "coupang play series" in name:
        c = "Coupang Play Series"
    else:
        continue
    if re.search(
        r"penalties|a\.e\.t|extra.time|abandoned|shoot.out|120 minutes|3x|4x|3 ×|4 ×|3 x|4 x",
        x["raw"],
        re.IGNORECASE,
    ):
        continue
    add(c, x["date"], x["home_team"], x["away_team"], x["score_text"], x["source_url"])
if links[0] in approved:
    t = BeautifulSoup(capture.fetch(links[0]), "lxml")
    block = next(
        x
        for x in t.select("table")
        if "SFA A Division S-League"
        in x.find_previous(["h2", "h3", "h4"]).get_text(strip=True)
        and "Results" in x.find_previous(["h2", "h3", "h4"]).get_text(strip=True)
    )
    for tr in block.select("tr"):
        r = [x.get_text(strip=True) for x in tr.select("td")]
        if (
            len(r) != 7
            or r[1] != "league"
            or not re.fullmatch(r"[A-Za-z]+ \d{1,2}, 20\d\d", r[0])
        ):
            continue
        day = date(*strptime(r[0], "%B %d, %Y")[:3]).isoformat()
        add("Sikkim SFA A Division S-League", day, r[2], r[4], r[3], links[0], r[5])
g = pd.DataFrame(rows).drop_duplicates(
    ["competition", "date", "home", "away", "home_score", "away_score"]
)
counts = collections.Counter(
    (r.competition, r.date, side) for r in g.itertuples() for side in (r.home, r.away)
)
g = g[
    [
        all(counts[r.competition, r.date, side] == 1 for side in (r.home, r.away))
        for r in g.itertuples()
    ]
].copy()
g.drop(columns=["scorers"]).to_csv(P / "matches.csv", index=False)
g[g.scorers != ""].to_csv(P / "reported_scorers.csv", index=False)
status = []
for label in [
    "Argentina Primera C Reserves",
    "Cambodia KCC Pre-Season Cup",
    "Coupang Play Series",
    "France Ligue 3",
    "Israel U19 Elite Division",
    "Men's club friendly",
    "Mexico Liga Premier Serie A",
    "Sikkim SFA A Division S-League",
]:
    c = "Soccer/" + label
    block = g[g.competition == c]
    status.append(
        {
            "competition": c,
            "source": "|".join(sorted(set(block.source)))
            or "Local historical settlements",
            "rows": len(block),
            "reason": "Dated scores, partial"
            if len(block)
            else "Event-only historical settlement, excluded from training",
        }
    )
pd.DataFrame(status).to_csv(D / "status.csv", index=False)
print(g.groupby("competition").size(), flush=True)
g["game_id"] = [
    "local-" + hashlib.sha256("|".join(parts).encode()).hexdigest()[:24]
    for parts in zip(g.competition, g.date, g.home, g.away)
]
g["season"] = g.date.str[:4]
g["date"] = pd.to_datetime(g.date).dt.date
g["hs"] = g["final_home"] = g.home_score
g["as_"] = g["final_away"] = g.away_score
g["neutral"] = False
t = features(g, SPORTS["soccer"])
assert len(t) == 2 * len(g)
t.to_csv(P / "SOCCER_TEAM_GAME_FEATURES.csv", index=False)
