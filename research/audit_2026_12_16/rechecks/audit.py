"""Read-only recheck of the archived OneChat sporting grades."""

import csv
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

from bs4 import BeautifulSoup
from capture import ROOT, STORE, urls

D = Path(__file__).parent
CHAT = ROOT / "research/one_chat"
receipts = []
raw = {}
for key, url in urls.items():
    meta = json.loads((STORE / (key + ".json")).read_bytes())
    if meta.get("admission") != "ml.source_access.fetch":
        raise ValueError("unapproved")
    data = (STORE / meta["sha256"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != meta["sha256"] or url != meta["url"]:
        raise ValueError(key)
    receipts.append({"key": key, **meta})
    raw[key] = data


def save(file, rows):
    with (D / file).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def page(key):
    return " ".join(BeautifulSoup(raw[key], "html.parser").stripped_strings)


def require(cond):
    if not cond:
        raise ValueError("evidence mismatch")


def parsed(key):
    return json.loads(raw[key])


evidence = {}


def record(suffix, source, ref, h, a, first="", corners=""):
    evidence[suffix] = {
        "source": source,
        "source_ref": ref,
        "home_or_first": h,
        "away_or_chase": a,
        "period_total": first,
        "corners": corners,
    }


for key, suffix, team in [
    ("125a4", "06T0130B", "FC Augsburg"),
    ("30098", "06T0130D", "RB Leipzig"),
    ("592b2", "06T0335A", "Manchester United"),
    ("d79a4", "06T0130E", "SC Freiburg"),
    ("e0846", "06T0130F", "Union Berlin"),
    ("eee6f", "06T0130C", "Bayer Leverkusen"),
]:
    text = page(key)
    match = re.search(team + r" FT ([0-9]+) - ([0-9]+) HT ([0-9]+)-([0-9]+)", text)
    require(match is not None)
    h, a, h1, a1 = map(int, match.groups())
    corners = ""
    if key == "125a4":
        corners = len(
            re.findall(
                r"(?:wins a corner|A corner is awarded|is awarded a corner)", text
            )
        )
        require(corners == 9)
    record(suffix, key, match[0], h, a, h1 + a1, corners)
for suffix, eid in [("06T0330B", 2701513), ("06T0330A", 2701515)]:
    g = next(g for g in parsed("fin") if g["id"] == eid)
    require(g["ended"])
    record(suffix, "fin", eid, g["homeTeam"]["goals"], g["awayTeam"]["goals"])
for key, suffix, eid in [("au", "G0007", 1528710), ("wb", "05T1920A", 1543986)]:
    with zipfile.ZipFile(io.BytesIO(raw[key])) as z:
        game = json.loads(z.read(str(eid) + ".json"))

    def runs(index, n, game=game):
        return sum(
            d["runs"]["total"]
            for o in game["innings"][index]["overs"][:n]
            for d in o["deliveries"]
        )

    record(
        suffix,
        key,
        str(eid) + " " + game["innings"][0]["team"],
        runs(0, 20),
        runs(1, 20),
        runs(0, 6),
    )
for key, suffix, quote, h, a in [
    ("01781", "05T1307A", "Sabres 6-4 Canucks (Dec 4, 2026)", 4, 6),
    ("d069b", "05T1330A", "Spurs 129-122 Mavericks (Dec 4, 2026)", 122, 129),
    ("nhl5", "06T0737A", "Capitals 10-3 Flames (Dec 5, 2026)", 3, 10),
    ("shlB2", "06T0115A", "Djurgårdens IF 2 – 1 Timrå IK", 2, 1),
    ("shlB2", "06T0115B", "IF Björklöven 2–1 Luleå HF", 2, 1),
    ("ahlGR", "G0009", "Moose Beat Griffins 4-2", 2, 4),
    ("ahlUT", "G0008", "Comets Beat Hammers 2-0", 2, 0),
]:
    require(quote in page(key))
    record(suffix, key, quote, h, a)


def ident(row):
    return row["card_key"], row["label"], row["side"]


picks = {ident(r): r for r in read(CHAT / "intake/2026-12-06-1/PICKS.csv")}
out = []
seen = set()
for batch in ("2026-12-05-1", "2026-12-06-1", "2026-12-06-2", "2026-12-06-4"):
    for r in read(CHAT / "outcomes" / batch / "OUTCOMES.csv"):
        k = ident(r)
        matches = [
            s
            for s in evidence
            if (
                "MINI202612" + s + "-G0001"
                if not s.startswith("G")
                else "202612019C4D7FA214524DB2-" + s
            )
            == k[0]
        ]
        if not matches:
            continue
        e = evidence[matches[0]]
        p = picks[k]
        h, a = e["home_or_first"], e["away_or_chase"]
        side = k[-1]
        line = float(p["line"] or 0)
        if side in ("AWAY", "HOME"):
            value = (h - a) if side == "HOME" else (a - h)
            delta = value + line
        else:
            value = {
                "TOTAL": h + a,
                "PERIOD": e["period_total"],
                "CORNERS": e["corners"],
                "TEAM_TOTAL": h,
            }[p["family"]]
            delta = (value - line) * (1 if side == "OVER" else -1)
        grade = "WIN" if delta > 0 else "LOSS" if delta < 0 else "PUSH"
        out.append(
            dict(
                batch=batch,
                card_key=k[0],
                event_id=r["event_id"],
                label=k[1],
                side=side,
                family=p["family"],
                line=p["line"],
                original_grade=r["grade"],
                original_sha=r["final_capture_sha256"],
                **e,
                value=value,
                rechecked_grade=grade,
                agreement=grade == r["grade"],
                repeated_side=k in seen,
            )
        )
        seen.add(k)
require(len(out) == 84 and len(seen) == 80)
save("evidence.csv", receipts)
save("grades.csv", out)
print(len(out), len(seen), sum(r["agreement"] for r in out))
for r in out:
    if not r["agreement"]:
        print(r)
