"""Match MLB official results to independent play-by-play, retaining status and competing evidence."""

import hashlib
import json
import sys

import pandas as pd

from . import BASE, cached, save
from .intake import months
from .recaps import links

TEAMS = dict(
    zip(
        [
            108,
            109,
            110,
            111,
            112,
            113,
            114,
            115,
            116,
            117,
            118,
            119,
            120,
            121,
            133,
            134,
            135,
            136,
            137,
            138,
            139,
            140,
            141,
            142,
            143,
            144,
            145,
            146,
            147,
            158,
            159,
            160,
        ],
        [
            "ANA",
            "ARI",
            "BAL",
            "BOS",
            "CHN",
            "CIN",
            "CLE",
            "COL",
            "DET",
            "HOU",
            "KCA",
            "LAN",
            "WAS",
            "NYN",
            "OAK",
            "PIT",
            "SDN",
            "SEA",
            "SFN",
            "SLN",
            "TBA",
            "TEX",
            "TOR",
            "MIN",
            "PHI",
            "ATL",
            "CHA",
            "MIA",
            "NYA",
            "MIL",
            "ALS",
            "NLS",
        ],
        strict=True,
    )
)


def games(url):
    doc = json.loads(cached(url))
    for t in doc["dates"]:
        for g in t["games"]:
            if (
                g["status"]["abstractGameState"] == "Final"
                and g["status"]["detailedState"] not in ["Cancelled", "Postponed"]
                and all("score" in g["teams"][s] for s in ("home", "away"))
            ):
                yield g


def stories():
    for u in links():
        for g in games(u):
            content = g.get("content", {}).get("editorial", {}).get("recap") or {}
            for side, r in content.items():
                if (
                    not isinstance(r, dict)
                    or not r.get("body")
                    or r.get("type") != "article"
                ):
                    continue
                yield {
                    "game": g["gamePk"],
                    "edition": side,
                    "published": r.get("date"),
                    "byline": "|".join(
                        i.get("name", "") for i in r.get("contributors") or []
                    ),
                    "publisher_url": r.get("url"),
                    "slug": r.get("slug"),
                    "characters": len(r["body"]),
                    "digest": hashlib.sha256(r["body"].encode()).hexdigest(),
                    "archive": u,
                }


def main():
    data = []
    ump = []
    players = []
    seen = set()
    for _, _, u in months():
        for g in games(u):
            key = g["gamePk"]
            if key in seen:
                continue
            seen.add(key)
            a, b = [g["teams"][s] for s in ("home", "away")]
            w = g.get("weather", {})
            innings = g.get("linescore", {}).get("innings", [])
            total = [
                sum(t.get(side, {}).get("runs", 0) for t in innings)
                for side in ["home", "away"]
            ]
            data.append(
                {
                    "game": key,
                    "start": g["gameDate"],
                    "day": g["officialDate"],
                    "phase": g.get("gameType"),
                    "number": g.get("gameNumber"),
                    "home": a["team"]["name"],
                    "away": b["team"]["name"],
                    "hometeam": TEAMS.get(a["team"]["id"]),
                    "visteam": TEAMS.get(b["team"]["id"]),
                    "hruns": a["score"],
                    "vruns": b["score"],
                    "venue": g["venue"].get("name"),
                    "park": g["venue"].get("id"),
                    "condition": w.get("condition"),
                    "wind": w.get("wind"),
                    "temperature": w.get("temp"),
                    "attendance": g.get("gameInfo", {}).get("attendance"),
                    "line_ok": bool(innings) and total == [a["score"], b["score"]],
                    "source": u,
                }
            )
            for v in g.get("officials", []):
                p = v["official"]
                ump.append(
                    {
                        "game": key,
                        "role": v.get("officialType"),
                        "pid": p.get("id"),
                        "person": p.get("fullName"),
                    }
                )
            for s in ["home", "away"]:
                for pos, p in enumerate(g.get("lineups", {}).get(s + "Players", []), 1):
                    players.append(
                        {
                            "game": key,
                            "side": s,
                            "order_in_feed": pos,
                            "pid": p.get("id"),
                            "person": p.get("fullName"),
                            "position": p.get("primaryPosition", {}).get(
                                "abbreviation"
                            ),
                        }
                    )
    d = pd.DataFrame(data)
    print(len(d), len(ump), len(players), d.phase.value_counts(), flush=True)
    retro = pd.read_csv(BASE / "games_checked.csv.gz")
    official = d[d.phase.isin(["R", "D", "F", "L", "W", "A"])].copy()
    keys = ["day", "hometeam", "visteam"]
    # In doubleheaders, use the game number rather than the score for linkage.
    for frame in [official, retro]:
        frame["part"] = frame.number.where(frame.duplicated(keys, keep=False), 0)
    j = retro.merge(
        official,
        how="outer",
        on=keys + ["part"],
        suffixes=("_events", "_mlb"),
        indicator="link_state",
        validate="1:1",
    )
    j["agreement"] = (j.hruns_events == j.hruns_mlb) & (j.vruns_events == j.vruns_mlb)
    print(j.link_state.value_counts(), j.agreement.sum(), flush=True)
    r = (
        pd.DataFrame(stories())
        .drop_duplicates(["game", "digest"])
        .merge(d[["game", "day", "start", "home", "away"]], on="game", validate="m:1")
    )
    r["hours"] = (
        pd.to_datetime(r.published, utc=True, format="mixed", errors="coerce")
        - pd.to_datetime(r.start, utc=True, format="mixed")
    ).dt.total_seconds() / 3600
    r["timely"] = r.hours.between(1, 72) & r.characters.ge(300)
    print(len(r), r.game.nunique(), r[r.timely].game.nunique(), flush=True)
    p = pd.DataFrame(players)
    o = pd.DataFrame(ump)
    d["reports"] = d.game.map(r[r.timely].groupby("game").size()).fillna(0).gt(0)
    d["crew"] = d.game.map(o.groupby("game").size()).fillna(0)
    d["lineup"] = d.game.map(p.groupby("game").size()).fillna(0)
    d["year"] = d.day.str[:4]
    if "--write" in sys.argv:
        for name, v in [
            ("mlb", d),
            ("officials", o),
            ("lineups", p),
            ("comparisons", j),
            ("editorial", r),
        ]:
            save(name, v, True)
        save(
            "mlb_annual",
            d.groupby(["year", "phase"])
            .agg(
                games=("game", "size"),
                line_checked=("line_ok", "sum"),
                crew=("crew", "sum"),
                lineup=("lineup", "sum"),
                weather=("condition", "count"),
                reports=("reports", "sum"),
            )
            .reset_index(),
        )
        save(
            "compare",
            j.assign(year=j.day.str[:4])
            .groupby("year")
            .agg(
                retrosheet=("gid", "count"),
                official=("game", "count"),
                score_agreement=("agreement", "sum"),
            )
            .reset_index(),
        )
        save(
            "differences",
            j[~j.agreement][
                [
                    "gid",
                    "game",
                    "day",
                    "home",
                    "away",
                    "hometeam",
                    "visteam",
                    "hruns_events",
                    "vruns_events",
                    "hruns_mlb",
                    "vruns_mlb",
                    "link_state",
                ]
            ],
        )


if __name__ == "__main__":
    main()
