"""Build scored evidence for historically underrepresented competitions."""

import collections
import csv
import gzip
import hashlib
import os
import re
import sys
from datetime import date
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import pandas as pd
from fetch import RAW, P

D = Path(__file__).resolve().parent
R = D.parents[1]
sys.path.insert(0, str(R.parent))
from ml.bulk.derived import SPORTS, features

B = R / "bulk_stats"
H = R / "bulk_history"
out = []


def read(f, enc="utf-8-sig"):
    with (gzip.open if f.suffix == ".gz" else open)(
        f, "rt", encoding=enc, newline=""
    ) as stream:
        yield from csv.DictReader(stream)


def save(name, arr):
    with name.open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, list(arr[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(arr)


approved = {
    r["url"]
    for r in read(P / "admission.csv")
    if r["status"] in {"ALLOWED", "NO_RULES_FILE"}
}


def add(c, day, a, b, x, y, url, kind, uid="", season="", neutral="", detail=""):
    if not (
        "2011-12-16" < day < "2026-12-15"
        and a
        and b
        and a != b
        and url in approved
        and str(x).isdigit()
        and str(y).isdigit()
    ):
        return
    date.fromisoformat(day)
    if not uid:
        uid = hashlib.sha256(f"{c}|{day}|{a}|{b}".encode()).hexdigest()[:24]
    out.append(
        {
            "competition": c,
            "season": season or day[:4],
            "date": day,
            "game_id": uid,
            "team_a": a,
            "team_b": b,
            "score_a": x,
            "score_b": y,
            "basis": kind,
            "neutral": neutral,
            "detail": detail,
            "source_url": url,
        }
    )


links = {x["name"]: x["url"] for x in read(P / "downloads.csv") if x["status"] == "OK"}
if "international.csv" not in links or hashlib.sha256(
    (RAW / "international.csv").read_bytes()
).hexdigest() != next(
    r["sha256"] for r in read(P / "downloads.csv") if r["name"] == "international.csv"
):
    raise ValueError("International source failed admission or hash")
for row in read(RAW / "international.csv"):
    c = {
        "Friendly": "Men's international friendly",
        "UEFA Nations League": "UEFA Nations League",
        "AFF Championship": "ASEAN Cup",
        "ASEAN Championship": "ASEAN Cup",
    }.get(row["tournament"])
    if c:
        add(
            "Soccer/" + c,
            row["date"],
            row["home_team"],
            row["away_team"],
            row["home_score"],
            row["away_score"],
            links["international.csv"],
            "published_international_score",
            neutral=row["neutral"],
            detail=row["tournament"],
        )
for row in read(H / "soccer/v30.1/MATCHES.csv"):
    if row["stage"] == "QUALIFYING" and row["competition"] in (
        "Soccer/UEFA Conference League",
        "Soccer/UEFA Europa League",
    ):
        add(
            row["competition"] + " Qualifying",
            row["date"],
            row["home"],
            row["away"],
            row["ft_home"],
            row["ft_away"],
            row["source_url"],
            "published_qualifying_ft",
            row["match_id"],
            row["season"],
        )
for row in read(B / "ice_hockey_r2/data/games.csv.gz"):
    if row["competition"] == "AHL":
        add(
            "Ice Hockey/AHL",
            row["date"],
            row["team1"],
            row["team2"],
            row["team1_score"],
            row["team2_score"],
            row["source_url"],
            "box_order_final",
            row["game_id"],
            row["season"],
            detail=row["decision"],
        )
for row in read(B / "rugby_union/data/games.csv"):
    if {row["home_team_short"], row["away_team_short"]} == {
        "Australia",
        "New Zealand",
    } and row["competition"] == "Rugby Championship":
        add(
            "Rugby Union/Bledisloe Cup",
            row["kickoff_utc"][:10],
            row["home_team"],
            row["away_team"],
            row["home_score"],
            row["away_score"],
            row["source_url"],
            "rugby_championship_aus_nz_subset",
            row["game_id"],
            row["season"],
        )
for row in read(H / "preseason/v30.1/PRESEASON_TEAM_GAMES.csv"):
    c = row["competition"]
    if (
        c not in ("Basketball/NBA", "Ice Hockey/NHL", "American Football/NFL")
        or row["home_away"] != "away"
    ):
        continue
    m = re.search(r"(\d+)\s*[-–—]\s*(\d+)", row["score_text"])
    if not m or row["result"] not in ("W", "L"):
        continue
    x, y = map(int, m.groups())
    if (x > y) != (row["result"] == "W") or x == y:
        continue
    add(
        c + " Preseason",
        row["date"],
        row["team"],
        row["opponent"],
        x,
        y,
        row["source_url"],
        "team_schedule_away_row",
        season=row["season"],
    )


cr = B / "cricket/data"
innings = collections.defaultdict(list)
for row in read(cr / "innings.csv"):
    if row["innings"] in ("1", "2"):
        innings[row["match_id"]].append(row)
ids = {}
for row in read(cr / "matches.csv.gz"):
    c = {
        "Women's Asia Cup": "Women's T20 Asia Cup",
        "Women's Twenty20 Asia Cup": "Women's T20 Asia Cup",
        "Women's Caribbean Premier League": "WCPL",
        "European T20 Premier League": "European T20 Premier League",
        "ECB Women's One-Day Cup": "Metro Bank One Day Cup Women",
        "Namibia T20I Tri-Series": "Namibia T20I Tri-Series",
        "Pakistan ODI Tri-Series": "ODI Tri-Series",
        "UAE ODI Tri-Series": "ODI Tri-Series",
    }.get(row["competition"])
    key = row["match_id"]
    if not c or len(innings[key]) != 2 or row["result"] == "no result":
        continue
    a, b = sorted(innings[key], key=lambda i: i["innings"])
    if a["innings"] == b["innings"]:
        continue
    before = len(out)
    add(
        "Cricket/" + c,
        row["end_date"],
        a["batting_team"],
        b["batting_team"],
        a["runs"],
        b["runs"],
        "https://cricsheet.org/downloads/",
        "innings_runs",
        key,
        row["season"],
        detail=row["competition"]
        + " | "
        + row["source_member"]
        + " | "
        + row["method"],
    )
    if len(out) > before:
        ids[key] = out[-1]
for file in ["player_match_bowling.csv.gz", "player_match_batting.csv.gz"]:
    data = [
        dict(
            competition=ids[x["match_id"]]["competition"],
            date=ids[x["match_id"]]["date"],
            **x,
        )
        for x in read(cr / file)
        if x["match_id"] in ids
    ]
    save(P / file[:-3], data)
save(
    P / "innings.csv",
    [
        dict(competition=ids[k]["competition"], date=ids[k]["date"], **i)
        for k in ids
        for i in innings[k]
    ],
)
unique = {}
for row in out:
    key = (row["competition"], row["game_id"])
    if key in unique and unique[key] != row:
        raise ValueError(key)
    unique[key] = row
out = list(unique.values())
save(P / "scores.csv", out)
frame = pd.DataFrame(out)
print(len(out), frame.groupby("competition").size(), flush=True)
cfg = SPORTS["soccer"]
games = (
    frame[frame.basis == "published_qualifying_ft"]
    .rename(
        columns={"team_a": "home", "team_b": "away", "score_a": "hs", "score_b": "as_"}
    )
    .copy()
)
games["hs"] = games["final_home"] = games["hs"].astype(float)
games["as_"] = games["final_away"] = games["as_"].astype(float)
games["date"] = pd.to_datetime(games["date"]).dt.date
games["neutral"] = False
f = features(games, cfg)
assert len(f) == 2 * len(games)
f.to_csv(P / "SOCCER_TEAM_GAME_FEATURES.csv", index=False)
summary = []
for c, g in frame.groupby("competition"):
    summary.append(
        {
            "competition": c,
            "rows": len(g),
            "first": g.date.min(),
            "last": g.date.max(),
            "years": " ".join(sorted(set(g.date.str[:4]))),
            "basis": "|".join(sorted(set(g.basis))),
            "derived_team_rows": (f.competition == c).sum(),
        }
    )
save(D / "summary.csv", summary)
