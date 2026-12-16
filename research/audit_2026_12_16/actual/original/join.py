"""Only read identity fields from model tables. Never use scores to select a date."""

import csv
import re
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

P = Path(__file__).resolve().parent
ROOT = P.parents[3]


def read(p):
    with p.open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def run():
    import pandas as pd

    D = Path.home() / "sports_private_data/audit_20261216/gaps/models"
    games = defaultdict(list)
    for lane in ["baseball", "basketball", "ice_hockey", "american_football"]:
        d = pd.read_parquet(
            D / f"{lane}_observations.parquet",
            columns=["group", "date", "a", "b", "game_id"],
        )
        for g in d[d.date > "2026-07-01"].to_dict("records"):
            games[g["group"]].append(dict(lane=lane, **g))
    cards = {
        r["card"]: r
        for r in read(P.parent / "history/cards.csv")
        if r["card"] <= "P-638"
        and r["competition"] in games
        and re.search("/(MLB|KBO|NPB|NBA|NFL)|Ice Hockey", r["competition"])
    }
    dates = defaultdict(list)
    for f in sorted((ROOT / "prediction logs").glob("*md")):
        lines = f.read_text(encoding="utf8").splitlines()
        for i, text in enumerate(lines):
            m = re.match(r"^#+ [`*]*(P-\d{3})\b", text)
            if (
                not m
                or m[1] not in cards
                or re.search(
                    r"settlement|review|retro|final:|update", text, re.IGNORECASE
                )
            ):
                continue
            k = m[1]
            for j, line in enumerate(lines[i : i + 30]):
                if j and re.match(r"^#+ P-\d", line):
                    break
                if j and not re.search(
                    "schedul|event key|date & venue|official start|local start|game time|event date|kickoff|first pitch",
                    line,
                    re.IGNORECASE,
                ):
                    continue
                match = re.search(
                    r"2026[-/]\d\d[-/]\d\d|\d{1,2} (?:Jul|Aug|Sep|Oct|Nov)\w* 2026|(?:Jul|Aug|Sep|Oct|Nov)\w* \d{1,2},? 2026",
                    line,
                )
                if not match:
                    continue
                x = match[0].replace(",", "").replace("/", "-")
                for fmt in ["%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%b %d %Y", "%B %d %Y"]:
                    try:
                        d = datetime.strptime(x, fmt).date()  # noqa: DTZ007 - calendar dates only
                        break
                    except ValueError:
                        continue
                else:
                    continue
                if (
                    re.search("MLB|NFL|NBA|NHL", cards[k]["competition"])
                    and re.search(
                        "AEST|AEDT|Australia/", line[match.end() : match.end() + 26]
                    )
                    and not re.search(
                        "EDT|CDT|PDT|local|ET |UTC",
                        line[match.end() : match.end() + 26],
                    )
                ):
                    d -= timedelta(days=1)
                dates[k].append((d.isoformat(), f.name + ":" + str(i + j + 1)))
                if j:
                    break
    aliases = {
        "NHL": {
            "ANA": "Ducks",
            "EDM": "Oilers",
            "LAK": "Kings",
            "FLA": "Panthers",
            "NJD": "Devils",
            "PHI": "Flyers",
            "CGY": "Flames",
            "MIN": "Wild",
            "BOS": "Bruins",
            "SJS": "Sharks",
            "PIT": "Penguins",
            "COL": "Avalanche",
        },
        "NBA": {
            "GSW": "Warriors",
            "LAL": "Lakers",
            "OKC": "Thunder",
            "SAS": "Spurs",
            "ATL": "Hawks",
            "ORL": "Magic",
            "MIL": "Bucks",
            "WAS": "Wizards",
        },
        "NFL": {
            "SF": "49ers",
            "LA": "Rams",
            "ATL": "Falcons",
            "PIT": "Steelers",
            "BAL": "Ravens",
            "IND": "Colts",
            "BUF": "Bills",
            "HOU": "Texans",
            "DEN": "Broncos",
            "KC": "Chiefs",
            "NYG": "Giants",
            "SEA": "Seahawks",
        },
    }
    manual = {
        # Explicit local start in the original venue block, distinct from UTC and AEST.
        14: "08-03",
        64: "08-24",
        52: "08-17",
        353: "09-09",
        361: "09-10",
        376: "09-10",
        412: "09-13",
        413: "09-13",
        414: "09-13",
        422: "09-14",
        **dict.fromkeys([442, 443, 444, 446, 447, 448, 449, 450], "09-16"),
    }
    result = []
    for k, c in cards.items():
        group = c["competition"]
        title = c["title"].lower()

        def ok(name, group=group, title=title):
            t = aliases.get(group.split("/")[-1], {}).get(name, name)
            z = (
                " ".join(t.lower().split()[-2:])
                if t.endswith(" Sox")
                else t.lower().split()[-1]
            )
            return (
                bool(re.search(r"\b" + re.escape(z) + r"\b", title))
                or (z == "marines" and "lotte" in title)
                or (z == "fighters" and "nippon" in title)
            )

        ds = dates[k]
        if int(k[2:]) in manual:
            ds = [("2026-" + manual[int(k[2:])], "documented local date")]
        matches = [
            g
            for g in games[group]
            if ok(g["a"]) and ok(g["b"]) and g["date"] in {d[0] for d in ds}
        ]
        if len(matches) == 1:
            result.append(dict(card=k, **matches[0]))
    with (P / "more_joins.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=["card", "lane", "group", "a", "b", "date", "game_id"],
            lineterminator="\n",
        )
        w.writeheader()
        w.writerows(result)
    print("matched", len(result))


if __name__ == "__main__":
    run()

