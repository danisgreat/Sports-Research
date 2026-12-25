"""NRL.com match-centre facts for NRLW (competition 161) 2018-2026 and, optionally, NRL (111) 2014-2020.

    python nrlcom_mc.py fetch 161 2018 2026     # NRLW
    python nrlcom_mc.py fetch 111 2014 2020     # NRL seasons before best/nrlcom.py's 2021-2026
    python nrlcom_mc.py parse                   # private nrlcom_mc_private.csv (one row per match) and
                                                # nrlcom_mc_players_private.csv (one row per match/side/player)

Same paths and fields as best/nrlcom.py (draw listing /draw/data?competition=C&season=Y&round=R and <matchCentreUrl>data;
robots allows them), cached through net.get with receipts. Only team lists, officials, venue, kick-off, scores and the
weather / ground-conditions fields are kept. Timing caveat as in best/nrlcom.py: the weather and ground fields and the
player list are the match centre's state when fetched (after the game): the players are the final 17 (plus any listed
reserves), the weather field's timing is undocumented.
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import net  # noqa: E402

NRL = "https://www.nrl.com"
SUB = "nrlcom_mc"


def fetch(comp: int, y0: int, y1: int):
    n = 0
    for Y in range(y0, y1 + 1):
        miss = 0
        for R in range(1, 35):
            b = net.get(f"{NRL}/draw/data?competition={comp}&season={Y}&round={R}", SUB, f"draw_{comp}_{Y}_{R}")
            fx = json.loads(b).get("fixtures", []) if b else []
            if not fx:
                miss += 1
                if miss >= 3:
                    break
                continue
            miss = 0
            for f in fx:
                u = f.get("matchCentreUrl")
                if f.get("type") != "Match" or not u:
                    continue
                name = "mc_" + u.strip("/").replace("/", "_")
                if net.get(NRL + u + "data", SUB, name) is not None:
                    n += 1
        print("comp", comp, "season", Y, "matches so far", n, flush=True)


def parse():
    rows, prow = [], []
    for p in sorted((net.PRIV / SUB).glob("mc_*.gz")):
        try:
            m = json.loads(gzip.decompress(p.read_bytes()))
        except Exception:
            continue
        u = p.name[3:-3]
        comp = 161 if ("nrlw" in u or "women" in u) else 111
        rec = dict(key=u, comp=comp, season=m.get("season") or u.split("_")[2], roundTitle=m.get("roundTitle"),
                   startTime=m.get("startTime"), venue=m.get("venue"), venueCity=m.get("venueCity"),
                   weather=m.get("weather"), groundConditions=m.get("groundConditions"),
                   home=(m.get("homeTeam") or {}).get("nickName"), away=(m.get("awayTeam") or {}).get("nickName"),
                   home_score=(m.get("homeTeam") or {}).get("score"), away_score=(m.get("awayTeam") or {}).get("score"),
                   referee="; ".join(f"{o.get('firstName', '')} {o.get('lastName', '')}" for o in m.get("officials", [])
                                     if "referee" in str(o.get("position", "")).lower() and "video" not in
                                     str(o.get("position", "")).lower()))
        rows.append(rec)
        for side in ("home", "away"):
            for pl in (m.get(f"{side}Team") or {}).get("players", []) or []:
                prow.append(dict(key=u, side=side, team=rec[side], number=pl.get("number"), position=pl.get("position"),
                                 player=f"{pl.get('firstName', '')} {pl.get('lastName', '')}".strip(),
                                 player_id=pl.get("playerId")))
    M, P = pd.DataFrame(rows), pd.DataFrame(prow)
    M.to_csv(net.PRIV / "nrlcom_mc_private.csv", index=False)
    P.to_csv(net.PRIV / "nrlcom_mc_players_private.csv", index=False)
    print("matches", len(M), "player rows", len(P))
    if len(M):
        print(M.assign(has_weather=M.weather.notna(), has_ground=M.groundConditions.notna())
              .groupby(["comp", "season"]).agg(n=("key", "size"), weather=("has_weather", "mean"),
                                               ground=("has_ground", "mean")).to_string())


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    if cmd == "fetch":
        fetch(int(a[0]), int(a[1]), int(a[2]))
    else:
        parse()
