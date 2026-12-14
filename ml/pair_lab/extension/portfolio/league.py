"""Reconcile match centre, scoreboard, player points, and cumulative scoring events."""

import itertools
import json
import sys

import pandas as pd
from bs4 import BeautifulSoup

from . import PREV, cached, save
from .intake import detail


def scoring(timeline, score):
    last = [0, 0]
    trace = []
    for t in timeline:
        for k, f in enumerate(["homeScore", "awayScore"]):
            if f not in t:
                continue
            value = t[f]
            if value == last[k]:
                continue
            if value - last[k] not in (1, 2, 4, 5, 6) or t.get("gameSeconds") is None:
                return
            trace.append([t["gameSeconds"], k, value - last[k]])
            last[k] = value
    if (
        trace
        and last == score
        and all(a[0] <= b[0] for a, b in itertools.pairwise(trace))
    ):
        return trace


def main():
    games = []
    stats = []
    staff = []
    events = []
    exceptions = []
    prior = set(pd.read_csv(PREV / "cup_checks.csv").source)
    seen = set()
    for c, y, g, u in detail():
        if u in prior:
            continue
        node = BeautifulSoup(cached(u), "html.parser").select_one("#vue-match-centre")
        m = json.loads(node["q-data"])["match"] if node else {}
        sides = ["homeTeam", "awayTeam"]
        if (
            not m
            or not m.get("startTime", "").startswith(str(y))
            or m["competition"]["competitionId"] != c
            or m["matchState"] != "FullTime"
            or any(g[s][k] != m[s][k] for s in sides for k in ["score", "teamId"])
        ):
            exceptions.append([u, "identity or score disagreement"])
            continue
        game = m["matchId"]
        if game in seen:
            exceptions.append([u, "duplicate centre ID"])
            continue
        seen.add(game)
        score = [m[s]["score"] for s in sides]
        timeline = m.get("timeline", [])
        path = scoring(timeline, score)
        start = m["startTime"]
        for i, t in enumerate(timeline):
            events.append(
                dict(
                    game=game,
                    sequence=i,
                    **{
                        k: t.get(k)
                        for k in [
                            "type",
                            "gameSeconds",
                            "playerId",
                            "teamId",
                            "homeScore",
                            "awayScore",
                        ]
                    },
                )
            )
        for o in m.get("officials", []):
            staff.append(
                {
                    "game": game,
                    "start": start,
                    "source": u,
                    "role": o.get("position"),
                    "person": (
                        o.get("firstName", "") + " " + o.get("lastName", "")
                    ).strip(),
                    "profile": o.get("profileId"),
                }
            )
        checked = True
        for s in sides:
            team = m[s]
            players = team.get("players", [])
            raw = (m.get("stats") or {}).get("players", {}).get(s, [])
            index = {v["playerId"]: v for v in raw}
            good = (
                bool(raw)
                and len(index) == len(raw)
                and set(index) <= {v["playerId"] for v in players}
                and sum(v.get("points", 0) or 0 for v in raw) == team["score"]
            )
            checked &= good
            for p in players:
                stats.append(
                    dict(
                        game=game,
                        team=team["teamId"],
                        reconciled=good,
                        **(
                            {
                                k: p.get(k)
                                for k in [
                                    "firstName",
                                    "lastName",
                                    "position",
                                    "number",
                                    "playerId",
                                ]
                            }
                            | index.get(p["playerId"], {})
                        ),
                    )
                )
        stage = m.get("roundTitle", "")
        phase = {
            119: "preseason",
            145: "all_star",
            169: "all_star",
            116: "origin",
            134: "club_challenge",
            115: "state_championship",
        }.get(
            c,
            "playoff"
            if "final" in stage.lower()
            else "regular"
            if c in [111, 161]
            else "representative",
        )
        games.append(
            {
                "game": game,
                "code": c,
                "phase": phase,
                "stage": stage,
                "league": m["competition"]["name"],
                "year": y,
                "start": start,
                "date": start[:10],
                "a": m[sides[0]].get("name") or m[sides[0]]["nickName"],
                "b": m[sides[1]].get("name") or m[sides[1]]["nickName"],
                "score_a": score[0],
                "score_b": score[1],
                "venue": m.get("venue"),
                "city": m.get("venueCity"),
                "weather": m.get("weather"),
                "ground": m.get("groundConditions"),
                "attendance": m.get("attendance"),
                "segments": m.get("segmentCount"),
                "duration": m.get("segmentDuration"),
                "officials": len(m.get("officials", [])),
                "events": len(timeline),
                "players_checked": checked,
                "path": json.dumps(path) if path else None,
                "source": u,
            }
        )
    g = pd.DataFrame(games)
    assert not g.game.duplicated().any()
    print(len(stats), len(staff), len(events), len(exceptions))
    print(
        g.groupby(["code", "league", "phase"])
        .agg(
            n=("game", "size"),
            players=("players_checked", "sum"),
            paths=("path", "count"),
        )
        .to_string()
    )
    if "--write" in sys.argv:
        for n, x in [
            ("league", g),
            ("league_players", pd.DataFrame(stats)),
            ("crew", pd.DataFrame(staff)),
            ("events", pd.DataFrame(events)),
        ]:
            save(n, x, True)
        save("draw_exceptions", pd.DataFrame(exceptions, columns=["url", "reason"]))
        save(
            "league_annual",
            g.groupby(["year", "code", "league", "phase"])
            .agg(
                games=("game", "size"),
                venue=("venue", "count"),
                weather=("weather", "count"),
                ground=("ground", "count"),
                crew_entries=("officials", "sum"),
                events=("events", "sum"),
                reconciled_players=("players_checked", "sum"),
                reconciled_paths=("path", "count"),
            )
            .reset_index(),
        )


if __name__ == "__main__":
    main()
