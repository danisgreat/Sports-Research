"""Six 2019 Oceania Cup team sheets and officials, known only retrospectively."""

import json
import re

import pandas as pd

from . import WIKI, save
from .regional import cells, oceania, page

URLS = [
    "https://www.nrl.com/draw/internationals/2019/round-1/new-zealand-v-mate-maa-tonga/",
    "https://www.nrl.com/draw/internationals/2019/round-2/australia-v-new-zealand/",
    "https://www.nrl.com/draw/internationals/2019/round-3/tonga-invitational-v-australia/",
    "https://www.nrl.com/draw/internationals/2019/round-1/samoa-v-papua-new-guinea/",
    "https://www.nrl.com/draw/internationals/2019/round-3/samoa-v-fiji/",
    "https://www.nrl.com/draw/internationals/2019/round-4/fiji-v-papua-new-guinea/",
]
SCORERS = "https://leagueunlimited.com/live-update/show/2353/15000/Scorers"


def enrich(s):
    players, stats, events, checks = [], [], [], []
    for g, u, url in zip(oceania(), s.itertuples(), URLS, strict=True):
        m = json.loads(page(url).select_one("#vue-match-centre")["q-data"])["match"]
        order = ["homeTeam", "awayTeam"]
        if g["a"] == "Papua New Guinea":
            order.reverse()
        scores = [m[k]["score"] for k in order]
        ok = scores == [g["score_a"], g["score_b"]]
        if not ok and (g["b"] != "Samoa" or scores != [6, 18]):
            raise ValueError(scores)
        if m["matchState"] != "FullTime" or m["startTime"][:10] != g["date"]:
            raise ValueError(url)
        common = {"match": m["matchId"], "date": g["date"], "source": url}
        checks.append(
            dict(
                **common,
                a=g["a"],
                b=g["b"],
                venue=m["venue"],
                weather=m["weather"],
                ground=m["groundConditions"],
                nrl_a=scores[0],
                nrl_b=scores[1],
                agrees=ok,
                nrl_attendance=m["attendance"] or None,
                attendance=u.attendance,
                review="" if ok else SCORERS,
                crew=" | ".join(
                    o["position"] + " " + o["firstName"] + " " + o["lastName"]
                    for o in m["officials"]
                ),
            )
        )
        for k, team, target in zip(
            order, [g["a"], g["b"]], [g["score_a"], g["score_b"]]
        ):
            by_id = {r["playerId"]: r for r in m["stats"]["players"][k]}
            total = 0
            for p in m[k]["players"]:
                v = by_id[p["playerId"]]
                points = v["points"]
                if not ok and team == "Samoa":
                    points = {
                        "Isaako": 8,
                        "Luai": 4,
                        "Aloiai": 4,
                        "Harris-Tavita": 4,
                        "Paulo": 4,
                    }.get(p["lastName"], 0)
                total += points
                players.append(
                    dict(
                        **common,
                        team=team,
                        number=p["number"],
                        position=p["position"],
                        name=p["firstName"] + " " + p["lastName"],
                        playerId=p["playerId"],
                        points=points,
                        scoring_reference=url if ok else SCORERS,
                    )
                )
                if ok:
                    stats.append(dict(**common, team=team, **v))
            if total != target:
                raise ValueError((team, total, target))
        if ok:
            for n, v in enumerate(m["timeline"]):
                events.append(
                    dict(
                        **common,
                        sequence=n,
                        **{
                            k: v.get(k)
                            for k in (
                                "type",
                                "gameSeconds",
                                "playerId",
                                "teamId",
                                "homeScore",
                                "awayScore",
                            )
                        },
                    )
                )
    p = pd.DataFrame(players)
    if len(p) != 204 or p.duplicated(["match", "team", "number"]).any():
        raise ValueError("official roster")
    print(len(p), len(stats), len(events))
    save("cup_checks", pd.DataFrame(checks))
    save("cup_rosters", p, True)
    save("cup_stats", pd.DataFrame(stats), True)
    save("cup_events", pd.DataFrame(events), True)


def collect():
    tables = page(WIKI + "2019_Oceania_Cup").select("table")
    indices = [
        i
        for i, t in enumerate(tables)
        if re.match(r"\d+ \w+ 2019 \d+:", t.get_text(" ", strip=True))
    ]
    players = []
    staff = []
    for g, i in zip(oceania(), indices, strict=True):
        table = tables[i + 3]
        detail = tables[i + 2].get_text(" ", strip=True)
        key = {k: g[k] for k in ["date", "a", "b", "source", "venue"]}
        if table.select("table"):
            left, right, off = table.select("table")[-3:]
            sheets = [
                [
                    cells(tr)
                    for tr in t.select("tr")
                    if len(cells(tr)) == 3 and cells(tr)[1].isdigit()
                ]
                for t in (left, right)
            ]
            coaches = [cells(t.select("tr")[-1])[0] for t in [left, right]]
            other = off.get_text(" ", strip=True)
        else:
            vs = [cells(tr) for tr in table.select("tr") if len(cells(tr)) == 5]
            sheets = [
                [[v[2], v[n], v[m]] for v in vs if v[n].isdigit()]
                for n, m in [(1, 0), (3, 4)]
            ]
            coaches = [vs[-1][0], vs[-1][-1]]
            other = detail.split("Video referee:")[-1]
            other = "Video referee: " + other
        for team, sheet in zip([g["a"], g["b"]], sheets):
            for pos, number, name in sheet:
                players.append(
                    dict(
                        **key,
                        team=team,
                        number=int(number),
                        position=pos,
                        player=name,
                        bench=pos in ("IN", "BE"),
                    )
                )
        judges = re.search(r"Touch judges: (.*?)(?: Video referee|$)", other)
        video = re.search(r"Video referees?: (.*?)(?: Touch judges|$)", other)
        staff.append(
            dict(
                **key,
                coach_a=coaches[0],
                coach_b=coaches[1],
                referee=g["referee"],
                touch_judges=judges[1],
                video=video[1],
                attendance=int(
                    re.search(r"Attendance: ([\d,]+)", detail)[1].replace(",", "")
                ),
            )
        )
    return pd.DataFrame(players), pd.DataFrame(staff)


if __name__ == "__main__":
    p, s = collect()
    print(
        s[["a", "coach_a", "b", "coach_b", "referee", "attendance"]].to_string(
            index=False
        )
    )
    print(len(p), p.position.value_counts().to_dict())
    s["shared_gate"] = s.duplicated(["date", "venue"], keep=False)
    if (
        len(s) != 6
        or s.drop_duplicates(["date", "venue"]).attendance.sum() != 84268
        or len(p) != 204
        or not p.groupby(["date", "team"]).bench.sum().eq(4).all()
    ):
        raise ValueError("cup")
    enrich(s)
    save("oceania_staff", s)
