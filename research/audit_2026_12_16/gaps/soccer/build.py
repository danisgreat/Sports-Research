"""Extract only scored rows in matching RSSSF sections with explicit date blocks."""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
import calendar
import csv
import hashlib
import re
from datetime import date
from pathlib import Path

import pandas as pd
from capture import P

from archive import BeautifulSoup, url
from ml.bulk.derived import SPORTS, features

D = Path(__file__).resolve().parent
base = list(
    csv.DictReader((D.parents[1] / "settlement/coverage.csv").open(encoding="utf8"))
)
scope = [
    i["competition"]
    for i in base
    if i["competition"].startswith("Soccer/")
    and i["dated_slices"] == "0"
    and not i["individual_finals"]
    and i["undated_team_boxes"] == "0"
]
sections = {
    "den": {"ligaen reg": "Denmark Superliga", "cup": "Denmark DBU Pokalen"},
    "zwed": {"allsvenskan": "Allsvenskan"},
    "skor": {"k1 reg": "K League 1"},
    "kaz": {"premier": "Kazakhstan Premier League"},
    "oeg": {"fsl super usl upl": "Uganda Premier League"},
    "uae": {"leagp": "UAE Pro League"},
    "guat": {"1aperreg 1claureg": "Guatemala Liga Nacional"},
    "oez": {"pro": "Uzbekistan Pro Liga"},
    "venez": {"aperreg claureg apreg clreg": "Venezuela Primera Division"},
    "arme": {"cup": "Armenian Cup"},
    "bhutan": {"nat": "Bhutan Premier League"},
    "isra": {"gvia": "Israel State Cup"},
    "slow": {"pohar": "Slovakia Slovnaft Cup"},
    "tsje": {"cup": "Czech MOL Cup"},
    "ital": {"coppa": "Coppa Italia"},
    "eng": {"leaguecup": "EFL Cup"},
    "china": {"cl1": "China League One"},
    "lito": {"1lyga": "Lithuania I Lyga"},
    "bih": {"prvasrpska": "Prva Liga Republike Srpske"},
}
split = {
    "den",
    "oeg",
    "uae",
    "guat",
    "arme",
    "isra",
    "slow",
    "tsje",
    "ital",
    "eng",
    "bih",
}
months = {m: i for i, m in enumerate(calendar.month_abbr) if m}
rows = []
receipts = []
for code, groups in sections.items():
    for year in range(2012, 2027):
        if code == "oeg" and year == 2013:
            continue
        source = url(code, year)
        f = P / hashlib.sha256(source.encode()).hexdigest()
        if not f.exists():
            continue
        b = f.read_bytes()
        import json

        receipt = json.loads(f.with_suffix(".json").read_text())
        assert (
            receipt["url"] == source
            and hashlib.sha256(b).hexdigest() == receipt["sha256"]
        )
        encoding = "utf16" if b.startswith(b"\xff\xfe") else "latin1"
        if encoding == "latin1":
            try:
                b.decode("utf8")
                encoding = "utf8"
            except UnicodeDecodeError:
                pass
        soup = BeautifulSoup(b.decode(encoding), "html.parser")
        for tag in soup.select("a[name]"):
            tag.insert_before("@@@" + tag["name"] + "@@@")
        body = soup.get_text().replace("\r", "")
        for keys, league in groups.items():
            for key in keys.split():
                if "@@@" + key + "@@@" not in body:
                    continue
                segment = body.split("@@@" + key + "@@@", 1)[1].split("@@@")[0]
                if key == "reg" and code == "skor" and "@@@k1@@@" not in body:
                    continue
                if key == "nat" and "premier" not in segment[:80].lower():
                    continue
                day = None
                for line in segment.splitlines():
                    line = line.strip()
                    stamp = re.fullmatch(
                        r"(?:.{1,60} )?\[([A-Z][a-z]{2}) (\d{1,2})(?:,? (20\d{2}))?\]",
                        line,
                    )
                    if stamp and stamp[1] in months:
                        mo = months[stamp[1]]
                        y = (
                            int(stamp[3])
                            if stamp[3]
                            else year - int(code in split and mo >= 7)
                        )
                        try:
                            day = date(y, mo, int(stamp[2])).isoformat()
                        except ValueError:
                            day = None
                        continue
                    if line.startswith("[") and re.match(
                        r"\[[A-Z][a-z][a-z] +[0-9]", line
                    ):
                        day = None
                    if not line or line.startswith("["):
                        continue
                    m = re.fullmatch(
                        r"([^\[\]]{1,64}?)\s+([0-9]{1,2})-([0-9]{1,2})\s+([^\[\]]{1,64})",
                        line,
                    )
                    if not m:
                        day = None
                        continue
                    if not day or not ("2011-12-16" <= day < "2026-12-15"):
                        continue
                    h, x, y, a = m.groups()
                    a = a.strip()
                    h = h.strip()
                    if (
                        code in split
                        and year in (2020, 2021)
                        and day[5:7] in ("07", "08")
                    ):
                        continue
                    if any(
                        re.search(
                            r"\ba\.?e\.?t\b|\bpen\b|\bagg\b|\s{2,}", team, re.IGNORECASE
                        )
                        for team in (h, a)
                    ):
                        continue
                    if (
                        not h
                        or not a
                        or h == a
                        or re.search(
                            r"\d+\s+\d+|\d+[-:]\d+|aet|pen\.|awarded",
                            h + " " + a,
                            re.IGNORECASE,
                        )
                    ):
                        continue
                    if not any(k.isalpha() for k in a) or not any(
                        k.isalpha() for k in h
                    ):
                        continue
                    if int(x) + int(y) > 18:
                        continue
                    rows.append(
                        {
                            "competition": "Soccer/" + league,
                            "date": day,
                            "home": h,
                            "away": a,
                            "home_score": x,
                            "away_score": y,
                            "source": source + "#" + key,
                            "season": str(year),
                        }
                    )
        receipts.append(receipt)
g = pd.DataFrame(rows).drop_duplicates(
    ["competition", "date", "home", "away", "home_score", "away_score"]
)
g = g[~g.duplicated(["competition", "date", "home", "away"], keep=False)].copy()
import collections

counts = collections.Counter(
    (r.competition, r.date, side) for r in g.itertuples() for side in (r.home, r.away)
)
g = g[
    [
        all(counts[r.competition, r.date, side] == 1 for side in (r.home, r.away))
        for r in g.itertuples()
    ]
].copy()
assert set(g.competition) <= set(scope)
g.drop(columns=["season"]).to_csv(P / "matches.csv", index=False)
print(g.groupby("competition").size(), len(g), flush=True)
pd.DataFrame(receipts).to_csv(D / "receipts.csv", index=False)
status = []
for c in scope:
    block = g[g.competition == c]
    link = "|".join(sorted(set(block.source)))
    status.append(
        {
            "competition": c,
            "source": link or "https://www.rsssf.org/resultsp2020.html",
            "rows": len(block),
            "reason": "Dated source scores only, incomplete"
            if len(block)
            else "No unambiguous dated regulation scores extracted",
        }
    )
pd.DataFrame(status).to_csv(D / "status.csv", index=False)
g["game_id"] = [
    "rsssf-" + hashlib.sha256("|".join(parts).encode()).hexdigest()[:24]
    for parts in zip(g.competition, g.date, g.home, g.away)
]
g["date"] = pd.to_datetime(g.date).dt.date
g["hs"] = g["final_home"] = g.home_score.astype(float)
g["as_"] = g["final_away"] = g.away_score.astype(float)
g["neutral"] = False
t = features(g, SPORTS["soccer"])
assert len(t) == 2 * len(g)
t.to_csv(P / "SOCCER_TEAM_GAME_FEATURES.csv", index=False)
