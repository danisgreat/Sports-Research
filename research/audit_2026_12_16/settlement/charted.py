"""Tournament-specific player evidence, Match Charting Project CC BY-NC-SA 4.0."""

from collections import Counter, defaultdict
from datetime import date

from ml.bulk.tennis import MCP, _csv

from .capture import HERE, URLS, get
from .leagues import OUT
from .settle import write


def scope(r, g):
    t = r["Tournament"].strip()
    q = r["Round"].strip() in {"Q1", "Q2", "Q3"}
    if t == "US Open":
        if q:
            return "US Open Men's Qualifying" if g == "m" else None
        return "US Open Men" if g == "m" else "US Open Women"
    if q:
        return None
    if g == "m":
        return {
            "Stockholm": "ATP Stockholm Open",
            "Almaty": "ATP Almaty",
            "Shanghai Masters": "ATP Shanghai Masters",
            "Winston-Salem": "ATP Winston-Salem",
            "Winston Salem": "ATP Winston-Salem",
        }.get(t)
    if t == "Singapore" and r["Date"][:4] >= "2025":
        return "WTA Singapore"
    if t == "Seoul":
        return "WTA Korea Open"
    return None


def run():
    receipts = []
    out = []
    held = []
    for g in "mw":

        def load(suffix, gender=g):
            key = f"charting-{gender}-{suffix}"
            URLS[key] = MCP + key + ".csv"
            meta, b = get(key)
            receipts.append(meta)
            return list(_csv(b))

        stats = defaultdict(list)
        for z in load("stats-Overview"):
            if z["set"] == "Total":
                stats[z["match_id"]].append(z)
        seen = set()
        for r in load("matches"):
            name = scope(r, g)
            if not name or not "20111216" < r["Date"] < "20261215":
                continue
            day = date.fromisoformat(r["Date"]).isoformat()
            k = r["match_id"]
            pair = stats[k]
            players = [r["Player 1"], r["Player 2"]]
            by_name = {
                dict(zip(["1", "2"], players, strict=True)).get(
                    z["player"], z["player"]
                ): z
                for z in pair
            }
            if (
                k in seen
                or len(pair) != 2
                or set(players) != set(by_name)
                or len(by_name) != 2
            ):
                held.append(
                    {"match_id": k, "reason": "duplicate or incomplete player link"}
                )
                continue
            seen.add(k)
            a, b = [by_name[x] for x in players]
            if (
                a["serve_pts"] != b["return_pts"]
                or b["serve_pts"] != a["return_pts"]
                or not all(
                    z["serve_pts"].isdigit() and int(z["serve_pts"]) > 0 for z in pair
                )
            ):
                held.append({"match_id": k, "reason": "serve and return totals"})
                continue
            for i, z in enumerate([a, b]):
                row = {
                    "competition": "Tennis/" + name,
                    "date": day,
                    "mcp_match_id": k,
                    "round": r["Round"].strip(),
                    "surface": r["Surface"],
                    "player": players[i],
                    "opponent": players[1 - i],
                    "charted_by": r["Charted by"],
                    "source_url": receipts[-2]["url"],
                }
                for col in [
                    "serve_pts",
                    "aces",
                    "dfs",
                    "first_in",
                    "first_won",
                    "second_in",
                    "second_won",
                    "bk_pts",
                    "bp_saved",
                    "return_pts",
                    "return_pts_won",
                    "winners",
                    "unforced",
                ]:
                    row[col] = z[col]
                for col, base in [
                    ("aces", "serve_pts"),
                    ("first_in", "serve_pts"),
                    ("return_pts_won", "return_pts"),
                ]:
                    row[col + "_rate"] = (
                        round(int(z[col]) / int(z[base]), 6) if z[col].isdigit() else ""
                    )
                out.append(row)
    assert len(out) == len({(x["mcp_match_id"], x["player"]) for x in out})
    write(OUT / "CHARTED_PLAYERS.csv", out)
    write(OUT / "CHARTED_HELD.csv", held, ["match_id", "reason"])
    write(HERE / "charted_receipts.csv", receipts)
    print(len(out), len(held), Counter(x["competition"] for x in out))


if __name__ == "__main__":
    run()
