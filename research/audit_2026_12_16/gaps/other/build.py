"""Rebuild ordered, final-only data and leakage-safe pregame counts."""

import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup
from collect import BASE, CACHE

P = Path(__file__).parent
A = "American Football/MEAC/SWAC Challenge"
B = "Baseball/Triple-A Pacific Coast League"
C = "Ice Hockey/AIHL Goodall Cup"
N = "Ice Hockey/NHL Preseason"
U = "Ice Hockey/Finland U20 SM-sarja"
R = "Rugby Union/In Extenso SuperSevens"
rows = {}
manifest = {}


def get(k):
    meta = json.loads((CACHE / (k + ".json")).read_bytes())
    b = (CACHE / meta["sha256"]).read_bytes()
    if hashlib.sha256(b).hexdigest() != meta["sha256"]:
        raise ValueError(k)
    manifest[k] = meta
    return b


def page(k):
    return BeautifulSoup(get(k), "html.parser")


def add(c, d, h, a, x, y, key, ref):
    if "2011-12-16" <= d <= "2026-12-14" and x != y:
        row = (c, d, h, a, int(x), int(y), manifest[key]["url"])
        if (c, ref) not in rows:
            rows[c, ref] = row


def out(f, fields, data):
    with f.open("w", encoding="utf8", newline="") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(fields.split())
        w.writerows(data)


for file in sorted(CACHE.glob("pcl*.json")):
    k = file.stem
    for day in json.loads(get(k))["dates"]:
        for g in day["games"]:
            if g["status"]["codedGameState"] != "F" or g["gameType"] != "R":
                continue
            h, a = g["teams"]["home"], g["teams"]["away"]
            add(
                B,
                g["officialDate"],
                h["team"]["name"],
                a["team"]["name"],
                h["score"],
                a["score"],
                k,
                g["gamePk"],
            )

for file in sorted(CACHE.glob("nhl*.json")):
    k = file.stem
    text = " ".join(
        re.sub("<[^>]*>", " ", get(k).decode("latin1")[:14000])
        .replace("&nbsp;", " ")
        .split()
    )
    m = re.search(
        r"VISITOR (\d+) (.+?) Game \d+ .*?([A-Z][a-z]+ \d+, 20\d\d).*?Game (\d+) Final HOME (\d+) (.+?) Game \d+",
        text,
    )
    if not m:
        continue
    d = datetime.strptime(m[3], "%B %d, %Y").date().isoformat()  # noqa: DTZ007
    if d[:4] != k[3:7] or d[5:7] not in ("09", "10") or int(k[-4:]) != int(m[4]):
        continue

    def canonical(team):
        return "MONTREAL CANADIENS" if team.endswith(" CANADIENS") else team

    add(N, d, canonical(m[6]), canonical(m[2]), m[5], m[1], k, k)

from datetime import timedelta, timezone

for part in get("u20").decode().split("~AA÷")[1:]:
    game = dict(
        field.split("÷", 1) for field in ("AA÷" + part).split("¬") if "÷" in field
    )
    if game.get("AB") != "3" or not all(
        k in game for k in ["AE", "AF", "AG", "AH", "AD"]
    ):
        continue
    if not all("U20" in game[k] for k in ("AE", "AF")):
        continue
    when = datetime.fromtimestamp(int(game["AD"]), timezone.utc)
    if (when + timedelta(hours=2)).date() != (when + timedelta(hours=3)).date():
        continue
    add(
        U,
        (when + timedelta(hours=2)).date().isoformat(),
        game["AE"],
        game["AF"],
        game["AG"],
        game["AH"],
        "u20",
        game["AA"],
    )

for y in range(2021, 2026):
    k = "rug" + str(y)
    t = page(k)
    brackets = [
        a
        for a in t.select("table")
        if "Huitièmes de finale" in a.get_text(" ", strip=True)[:22]
    ]
    assert len(brackets) == 3
    for b, stage in zip(brackets, t.select("table")[2].select("tr")[1:4], strict=True):
        r = b.select("tr")
        assert len(r) == 50
        day = stage.select("td")[3].get_text(" ", strip=True)
        d = (
            datetime.strptime(  # noqa: DTZ007
                day.replace("août", "08").replace("septembre", "09"), "%d %m %Y"
            )
            .date()
            .isoformat()
        )
        for i in [3, 9, 15, 21, 27, 33, 39, 45, 6, 18, 30, 42, 12, 36, 24, 46]:
            cells = [
                [
                    a.get_text(" ", strip=True)
                    for a in r[j].select("td")
                    if a.get_text(strip=True)
                ]
                for j in [i, i + 2]
            ]
            if any(len(c) < 2 or not re.fullmatch(r"\d+( ap)?", c[1]) for c in cells):
                continue
            h, a = cells
            add(R, d, h[0], a[0], h[1].split()[0], a[1].split()[0], k, (d, i))

for file in sorted(CACHE.glob("aus*.json")):
    k = file.stem
    for table in page(k).select("table"):
        r = [a.get_text(" ", strip=True) for a in table.select("td")]
        if len(r) < 4:
            continue
        date = re.match(r"(\d+ (?:August|September) 20\d\d)", r[0])
        score = re.match(r"(\d+)\s*[–-]\s*(\d+)\s*\(", r[2])
        if not date or not score:
            continue
        d = datetime.strptime(date[1], "%d %B %Y").date().isoformat()  # noqa: DTZ007
        if r[1].startswith("Team ") or r[3].startswith("Team "):
            continue  # All-star exhibition, outside the Goodall Cup.
        add(C, d, r[3], r[1], score[2], score[1], k, (d, r[3], r[1]))

for tr in page("meac").select("table.wikitable tr"):
    r = [a.get_text(" ", strip=True) for a in tr.select("th,td")]
    if len(r) < 5 or not r[0].isdigit() or r[0] in ("2016", "2020"):
        continue
    k = "fcs" + r[0]
    if not (CACHE / (k + ".json")).exists():
        continue
    for t in page(k).select("tr"):
        text = t.get_text(" ", strip=True)
        m = re.match(r"((?:August|September) \d+)", text)
        if m and "MEAC/SWAC" in text and r[2] + "–" + r[4] in text:
            d = datetime.strptime(m[1] + " " + r[0], "%B %d %Y").date().isoformat()  # noqa: DTZ007
            add(A, d, r[1], r[3], r[2], r[4], k, r[0])

ordered = sorted(rows.values())
out(
    BASE / "event_keys.csv",
    "row competition original_id",
    (
        (i, k[0], k[1])
        for i, (k, v) in enumerate(sorted(rows.items(), key=lambda pair: pair[1]), 1)
    ),
)
out(
    BASE / "matches.csv",
    "competition date home away home_score away_score source",
    ordered,
)
out(
    BASE / "captures.csv",
    "key url final sha256 at",
    (
        (k, *[r[x] for x in ("url", "final", "sha256", "at")])
        for k, r in sorted(manifest.items())
    ),
)
from itertools import groupby

state = defaultdict(lambda: [0, 0, 0, 0])
teams = []
for date, events in groupby(sorted(ordered, key=lambda r: r[1]), key=lambda r: r[1]):
    updates = []
    for c, d, h, a, x, y, s in events:
        for t, o, f, g in [(h, a, x, y), (a, h, y, x)]:
            teams.append((c, d, t, o, *state[c, t], s))
            updates.append((c, t, f, g))
    for c, t, f, g in updates:
        q = state[c, t]
        q[0] += 1
        q[1] += int(f > g)
        q[2] += f
        q[3] += g
out(
    BASE / "teams.csv",
    "competition date team opponent prior_matches prior_wins prior_for prior_against source",
    teams,
)
count = Counter(r[0] for r in ordered)
notes = {
    A: (
        "MEAC/SWAC Challenge and FCS team schedules",
        "MEAC first on neutral fields. Excludes 2016 no contest and 2020 cancellation.",
    ),
    B: (
        "MLB Stats API league 112",
        "PCL regular season schedules including interleague. Excludes 2020 and 2021.",
    ),
    C: (
        "AIHL season postseason tables",
        "Dated finals with period splits only. Second team coded home on neutral fields.",
    ),
    N: (
        "Official NHL GS01 summaries",
        "Only final records with matching season and game number.",
    ),
    R: (
        "French Supersevens season tables",
        "2021-25 qualifying stages, first-listed team coded home on neutral fields.",
    ),
    U: (
        "Flashscore results",
        "Published Finnish U20 results page. Local date must agree in both offsets.",
    ),
}
for t in [
    "ITF M15",
    "ITF M25",
    "UTR PTT Clemson Men",
    "WTA 125",
    "WTA Limoges (date conflict)",
]:
    notes["Tennis/" + t] = (
        "existing tennis release" if t == "WTA 125" else "No confirmed daily source",
        "7434 tournament-dated rows already in release, excluded from daily matches."
        if t == "WTA 125"
        else "No verified match-date scores yet."
        if "Limoges" not in t
        else "Calendar conflict. No inferred identity.",
    )
out(
    P / "status.csv",
    "competition source rows reason",
    ((k, v[0], count[k], v[1]) for k, v in sorted(notes.items())),
)
print(count)
