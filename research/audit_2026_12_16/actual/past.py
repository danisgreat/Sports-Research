"""Historical recorded-choice subset. Require an unambiguous model fixture and line."""

import re
import unicodedata
from collections import defaultdict
from datetime import date

import pandas as pd
from threadpoolctl import threadpool_limits

from .inputs import teams
from .projection import HERE, OUT, read, select

aliases = dict(
    zip(
        [
            "GUI",
            "SSD",
            "IRI",
            "NZL",
            "CPV",
            "EGY",
            "COD",
            "POL",
            "GER",
            "JPN",
            "QAT",
            "USA",
            "CHN",
            "KOR",
            "NGA",
            "MLI",
            "ESP",
            "HUN",
            "PUR",
            "FRA",
            "BEL",
        ],
        [
            "Guinea",
            "South Sudan",
            "Iran",
            "New Zealand",
            "Cape Verde",
            "Egypt",
            "Congo",
            "Poland",
            "Germany",
            "Japan",
            "Qatar",
            "United States USA",
            "China",
            "Korea",
            "Nigeria",
            "Mali",
            "Spain",
            "Hungary",
            "Puerto Rico",
            "France",
            "Belgium",
        ],
        strict=True,
    )
)
for a, b in teams.items():
    if b.isascii() and b.isupper() and len(b) == 3:
        aliases[b] = aliases.get(b, "") + " " + a


def norm(x):
    return set(
        re.findall(
            "[a-z0-9]{3,}",
            unicodedata.normalize("NFKD", x.lower()).encode("ascii", "ignore").decode(),
        )
    ) - {
        "the",
        "and",
        "over",
        "under",
        "tennis",
        "football",
        "club",
        "united",
        "city",
        "state",
        "game",
        "games",
        "total",
        "point",
        "points",
        "basketball",
        "baseball",
        "match",
        "handicap",
    }


def matched(a, b, text):
    x = norm(a + " " + aliases.get(a, ""))
    y = norm(b + " " + aliases.get(b, ""))
    n = norm(text)
    if n & (x - y) and not n & (y - x):
        return "HOME"
    if n & (y - x) and not n & (x - y):
        return "AWAY"
    return None


def join():
    links = {
        r["card"]: r
        for sub in ["history", "original"]
        for r in read(HERE / sub / "more_joins.csv")
    }
    games = defaultdict(list)
    for s in [
        "basketball",
        "baseball",
        "american_football",
        "ice_hockey",
        "afl",
        "soccer",
        "soccer_ft",
        "sevens",
        "rugby_league",
        "rugby_union",
    ]:
        frame = pd.read_parquet(
            OUT / f"{s}_observations.parquet",
            columns=["group", "a", "b", "date", "game_id"],
            filters=[("date", ">=", "2026-07-01")],
        )
        for r in frame.to_dict("records"):
            games[r["group"]].append(dict(lane=s, **r))
    details = read(HERE / "history/lines.csv")
    for k, r in {r["card"]: r for r in details}.items():
        if k in links:
            continue
        comp = r["competition"]
        q = games.get(comp, [])
        if not q:
            continue
        a, b = [teams.get(r[t], r[t]) for t in ("home", "away")]
        if r["identity_basis"] == "GAP_PROVIDER":
            hits = [
                g
                for g in q
                if (g["a"], g["b"], g["date"]) == (r["home"], r["away"], r["date"])
            ]
        elif r["date"]:
            hits = [
                g
                for g in q
                if {g["a"], g["b"]} == {a, b}
                and abs(
                    (date.fromisoformat(g["date"]) - date.fromisoformat(r["date"])).days
                )
                <= 1
            ]
        else:
            if comp.startswith(("Baseball", "Ice Hockey")) or not r[
                "reporting_date"
            ].startswith("2026-"):
                continue
            ref = date.fromisoformat(r["reporting_date"])
            words = norm(r["title"].split(" — FORECAST")[0])
            hits = []
            for g in q:
                if abs((date.fromisoformat(g["date"]) - ref).days) > 1:
                    continue
                x, y = norm(g["a"]), norm(g["b"])
                if (x - y) & words and (y - x) & words:
                    hits.append(g)
        if len(hits) == 1:
            links[k] = dict(card=k, **hits[0])
    return links, details


def parse(r, g):
    text = r["contract"].split("[")[0].strip().replace("−", "-")
    lane = g["lane"]
    if re.search(
        r"\b(team total|team corners|quarter|sets?|1st set|first set|first five|first 5|f5|1q|q1|regulation only|double chance|or draw|1x|x2|1st period|first period)\b",
        text,
        re.IGNORECASE,
    ):
        return
    if re.search(r" / Combined|three-way|3-way", text, re.IGNORECASE):
        return
    f = r["family"]
    if f in ("WINNER", "HANDICAP"):
        if lane == "soccer" or (lane == "tennis" and f == "WINNER"):
            return
        if f == "HANDICAP" and not r["line"]:
            return
        line = float(r["line"] or 0)
        if f == "HANDICAP" and line == 0:
            return
        side = matched(g["a"], g["b"], text)
        if not side:
            return
        metric = "MARGIN"
    elif f in ("TOTAL", "PERIOD") and r["direction"] in ("OVER", "UNDER") and r["line"]:
        if (
            re.search(
                r"\b(team|player|inning|innings|strikeouts|runs allowed|rebounds|hits|1h|half|period|corners)\b",
                text,
                re.IGNORECASE,
            )
            and f == "TOTAL"
        ):
            return
        if f == "PERIOD" and (
            lane != "soccer" or not re.search("half|1h", text, re.IGNORECASE)
        ):
            return
        line = float(r["line"])
        if f == "TOTAL" and lane == "soccer" and matched(g["a"], g["b"], text):
            return
        metric = "HALF" if f == "PERIOD" else "TOTAL"
        side = r["direction"]
    else:
        return
    return r["row_id"], metric, side, line, text


def run():
    links, lines = join()
    side_rows = []
    pair_rows = []
    ledger = []
    records = read(HERE / "history/cards.csv")
    for card in records:
        k = card["card"]
        if not k.startswith("P-") or card["record"] != k:
            continue
        g = links.get(k)
        rows = [r for r in lines if r["card"] == k and r["view"] == card["view"]]
        entry = {
            "card": k,
            "view": card["view"],
            "raw": len(rows),
            "priced": 0,
            "reason": "NO_UNIQUE_MODEL_JOIN",
        }
        ledger.append(entry)
        if not g:
            continue
        entry.update(g)
        orig = [x for r in rows if (x := parse(r, g))]
        if not orig:
            entry["reason"] = "NO_SUPPORTED_LINE"
            continue
        x, y = select(
            k,
            "HISTORICAL",
            g["lane"],
            g["group"],
            g["a"],
            g["b"],
            g["date"],
            orig,
            neutral=g["lane"] == "tennis",
        )
        entry.update(priced=len(x), reason="PAIR" if y else "SINGLE_AXIS_OR_SPARSE")
        side_rows += x
        pair_rows += y
    pd.DataFrame(ledger).to_csv(HERE / "history_coverage.csv", index=False)
    df = pd.DataFrame(side_rows)
    df.to_csv(HERE / "history_forecasts.csv", index=False)
    out = pd.DataFrame(pair_rows)
    out.to_csv(HERE / "history_pairs.csv", index=False)
    grades = {x["row_id"]: x["grade"] for x in lines}
    for i in "12":
        out["grade" + i] = out["label" + i].map(grades)
    out["decisive"] = out.grade1.isin(["WIN", "LOSS"]) & out.grade2.isin(
        ["WIN", "LOSS"]
    )
    out["both"] = out.grade1.eq("WIN") & out.grade2.eq("WIN")
    out.to_csv(HERE / "history_graded.csv", index=False)
    print(
        len(ledger),
        len(links),
        len(df),
        len(out),
        out.groupby(["rule", "method"]).agg(
            {"card": "size", "decisive": "sum", "both": "sum"}
        ),
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        run()
