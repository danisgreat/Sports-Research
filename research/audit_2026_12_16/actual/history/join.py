"""Crosswalk using logged fixture titles and dates only, never outcomes."""

import csv
import re
import unicodedata
from datetime import date
from pathlib import Path

import pandas as pd

D = Path(__file__).resolve().parent
M = Path.home() / "sports_private_data/audit_20261216/gaps/models"


def norm(x):
    return set(
        re.findall(
            "[a-z]{3,}",
            unicodedata.normalize("NFKD", x.lower().replace("ø", "o"))
            .encode("ascii", "ignore")
            .decode(),
        )
    ) - {
        "city",
        "united",
        "real",
        "club",
        "athletic",
        "the",
        "sporting",
        "borussia",
        "tennis",
        "open",
        "atp",
        "wta",
        "challenge",
        "challenger",
        "masters",
        "singles",
        "women",
        "men",
        "round",
        "soccer",
        "league",
    }


cols = ["group", "a", "b", "date", "game_id"]
rows = []
for lane in ["soccer", "soccer_ft", "tennis"]:
    frame = pd.read_parquet(
        M / f"{lane}_observations.parquet",
        columns=["competition", *cols],
        filters=[("date", ">=", "2026-07-01")],
    )
    for r in frame.to_dict("records"):
        r.update(
            lane=lane,
            an=norm(r["a"]),
            bn=norm(r["b"]),
            day=date.fromisoformat(r["date"]),
        )
        rows.append(r)
with (D / "lines.csv").open(encoding="utf8") as f:
    cards = {
        r["card"]: r
        for r in csv.DictReader(f)
        if r["identity_basis"] == "UNVERIFIED"
        and r["competition"].startswith(("Soccer/", "Tennis/"))
    }
reviewed = dict(
    line.split() for line in (D / "reviewed_ids.txt").read_text().splitlines()
)
out = []
for key, x in cards.items():
    title = norm(x["title"])
    if x["reporting_date"] == "nan":
        continue
    day = date.fromisoformat(x["reporting_date"])
    for r in rows:
        if abs((r["day"] - day).days) > (18 if r["lane"] == "tennis" else 1) or not (
            r["competition"] == x["competition"]
            or (x["competition"].startswith("Tennis/") and r["lane"] == "tennis")
        ):
            continue
        if not (r["an"] & title and r["bn"] & title):
            continue
        if reviewed.get(key) != r["game_id"]:
            continue
        out.append(dict(card=key, lane=r["lane"], **{c: r[c] for c in cols}))
assert len(out) == len(reviewed) == len({r["card"] for r in out})
with (D / "more_joins.csv").open("w", encoding="utf8", newline="") as f:
    w = csv.DictWriter(f, ["card", "lane", *cols], lineterminator="\n")
    w.writeheader()
    w.writerows(out)
