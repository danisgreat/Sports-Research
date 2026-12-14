"""Cricsheet delivery ledger. Retain supers and penalty adjustments separately."""

import io
import json
import sys
from collections import Counter, defaultdict
from zipfile import ZipFile

import pandas as pd

from . import cached, save
from .intake import cricket


def tally(inn, team, stats):
    events = []
    t = Counter()
    for o in inn.get("overs", []):
        for d in o["deliveries"]:
            e = d.get("extras", {})
            r = d["runs"]
            assert (
                r["total"] == r["batter"] + r["extras"]
                and sum(e.values()) == r["extras"]
            )
            bat = stats[team, d["batter"]]
            bowl = (
                stats[d["bowler_team"], d["bowler"]]
                if "bowler_team" in d
                else stats[None, d["bowler"]]
            )
            legal = int(not ("wides" in e or "noballs" in e))
            bat["runs"] += r["batter"]
            bat["faced"] += int("wides" not in e)
            bat["fours"] += int(r["batter"] == 4 and not r.get("non_boundary"))
            bat["sixes"] += int(r["batter"] == 6 and not r.get("non_boundary"))
            bowl["legal"] += legal
            bowl["charged"] += r["batter"] + e.get("noballs", 0) + e.get("wides", 0)
            bowl["dots"] += int(legal and r["total"] == 0)
            wickets = 0
            for w in d.get("wickets", []):
                if w["kind"] not in ("retired hurt", "retired not out"):
                    wickets += 1
                    stats[team, w["player_out"]]["dismissals"] += 1
                bowl["credited"] += int(
                    w["kind"]
                    in (
                        "bowled",
                        "caught",
                        "caught and bowled",
                        "lbw",
                        "stumped",
                        "hit wicket",
                    )
                )
            events.append([r["total"], legal, wickets])
            t.update(balls=legal, runs=r["total"], extras=r["extras"], wickets=wickets)
    adj = inn.get("penalty_runs", {})
    return dict(
        t,
        penalty=sum(adj.values()),
        total=t["runs"] + sum(adj.values()),
        deliveries=len(events),
        path=json.dumps(events, separators=(",", ":")),
    )


def build():
    games = []
    players = []
    officials = []
    innings = []
    seen = set()
    for url in cricket():
        with ZipFile(io.BytesIO(cached(url))) as z:
            for f in sorted(z.namelist()):
                if not f.endswith(".json"):
                    continue
                j = json.loads(z.read(f))
                info = j["info"]
                date = info["dates"][0]
                if date[:4] != url.split("/")[-1][:4]:
                    continue
                key = f[:-5]
                assert key not in seen
                seen.add(key)
                event = info.get("event", {})
                a, b = info["teams"]
                outcome = info["outcome"]
                ids = info.get("registry", {}).get("people", {})
                games.append(
                    {
                        "game": key,
                        "date": date,
                        "end": info["dates"][-1],
                        "year": int(date[:4]),
                        "league": event.get("name", ""),
                        "stage": event.get("stage"),
                        "gender": info["gender"],
                        "kind": info["match_type"],
                        "team_type": info.get("team_type"),
                        "a": a,
                        "b": b,
                        "winner": outcome.get("winner"),
                        "result": outcome.get("result"),
                        "method": outcome.get("method"),
                        "venue": info["venue"],
                        "city": info.get("city"),
                        "toss": info.get("toss", {}).get("winner"),
                        "award": "|".join(info.get("player_of_match", [])),
                        "scheduled": info.get("overs"),
                        "per_over": info.get("balls_per_over"),
                        "missing": bool(info.get("missing")),
                        "source": url,
                    }
                )
                for role, people in info.get("officials", {}).items():
                    for p in people:
                        officials.append(
                            {
                                "game": key,
                                "date": date,
                                "role": role,
                                "person": p,
                                "identifier": ids.get(p),
                            }
                        )
                stats = defaultdict(Counter)
                for team, ps in info.get("players", {}).items():
                    for p in ps:
                        stats[team, p]["listed"] = 1
                for i, inn in enumerate(j["innings"]):
                    team = inn["team"]
                    assert team in (a, b)
                    sub = defaultdict(Counter)
                    t = tally(inn, team, sub)
                    if not t["deliveries"]:
                        continue
                    assert (
                        sum(v["runs"] for v in sub.values())
                        + t["extras"]
                        + t["penalty"]
                        == t["total"]
                    )
                    so = inn.get("super_over", False)
                    innings.append(
                        dict(game=key, number=i + 1, batting=team, super_over=so, **t)
                    )
                    if not so:
                        for (club, p), v in sub.items():
                            stats[club or (b if team == a else a), p].update(v)
                for (team, p), v in stats.items():
                    players.append(
                        dict(
                            game=key,
                            team=team,
                            person=p,
                            identifier=ids.get(p),
                            **{
                                col: v[col]
                                for col in [
                                    "listed",
                                    "runs",
                                    "faced",
                                    "fours",
                                    "sixes",
                                    "legal",
                                    "charged",
                                    "dots",
                                    "credited",
                                    "dismissals",
                                ]
                            },
                        )
                    )
        print(url, len(games), flush=True)
    tables = {
        "cricket": pd.DataFrame(games),
        "innings": pd.DataFrame(innings),
        "players": pd.DataFrame(players),
        "officials": pd.DataFrame(officials),
    }
    g = tables["cricket"]
    v = tables["innings"]
    print(len(v), v.deliveries.sum(), len(players), len(officials))
    summary = (
        g.merge(v.groupby("game").deliveries.sum(), on="game", how="left")
        .groupby(["year", "gender", "kind", "league"], dropna=False)
        .agg(
            games=("game", "size"),
            decided=("winner", "count"),
            awards=("award", lambda a: a.ne("").sum()),
            balls_recorded=("deliveries", "sum"),
        )
        .reset_index()
    )
    if "--write" in sys.argv:
        for k, v in tables.items():
            save(k, v, True)
        save("cricket_annual", summary)


if __name__ == "__main__":
    build()
