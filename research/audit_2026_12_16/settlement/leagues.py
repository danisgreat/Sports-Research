"""League supplements isolated from model training. Source finals and regulation stay distinct."""

import io
import json
import re
import zipfile
from datetime import date
from pathlib import Path
from time import strptime

import pandas as pd
from bs4 import BeautifulSoup

from ml.bulk import derived as D

from .capture import HERE, get
from .feeds import SOURCES, URLS

OUT = Path.home() / "sports_private_data/audit_20261216/league_supplements"
OUT.mkdir(parents=True, exist_ok=True)


def pack(k):
    return zipfile.ZipFile(io.BytesIO(get(k)[1]))


def write(frame, name):
    frame.to_csv(OUT / (name + ".csv"), index=False)
    print(name, len(frame))


def soccer():
    rows = []
    missing = []
    z = pack("saudi")
    for file in z.namelist():
        m = re.search(r"SPL-(\d{4}-\d{4})-FS.csv", file)
        if not m or int(m[1][:4]) < 2011:
            continue
        for x in pd.read_csv(io.BytesIO(z.read(file)), dtype=str).to_dict("records"):
            day = date(
                *strptime(x["Date"].replace(" ", ""), "%d.%m.%Y")[:3]
            ).isoformat()
            if day < "2011-12-16":
                continue
            rows.append(
                {
                    "match_id": "SPL-" + m[1] + "-" + x["matchNo"],
                    "competition": "Soccer/Saudi Pro League",
                    "season": m[1],
                    "round": x["Round"],
                    "date": day,
                    "kickoff_local": x["Time"],
                    "home": x["Team1"],
                    "away": x["Team2"],
                    "ft_home": int(x["Score1"]),
                    "ft_away": int(x["Score2"]),
                    "source": "saudi",
                }
            )
    z = pack("india")
    players = []
    teams = []
    for file in z.namelist():
        if not re.search(r"/\d+.json$", file):
            continue
        try:
            game = json.loads(z.read(file))
        except json.JSONDecodeError:
            missing.append((file, "invalid JSON"))
            continue
        x = game["match_detail"]
        if (
            not x["is_completed"]
            or x["match_stage"] != "League"
            or x["is_shootout"]
            or x["is_aggregate"]
        ):
            missing.append((file, "unconfirmed completion or non-league stage"))
            continue
        h, a = sorted(game["teams"], key=lambda t: not t["is_home_team"])
        assert h["is_home_team"] and not a["is_home_team"]
        gid = "ISL-" + str(x["match_id"])
        day = date(*strptime(x["date"], "%m/%d/%Y")[:3]).isoformat()
        rows.append(
            {
                "match_id": gid,
                "competition": "Soccer/Indian Super League",
                "season": x["series"]["name"].split(", ")[-1],
                "date": day,
                "home": h["name"],
                "away": a["name"],
                "ft_home": h["score"],
                "ft_away": a["score"],
                "venue": x["venue"]["name"],
                "source": "india",
            }
        )
        for t in (h, a):
            common = {
                "match_id": gid,
                "team": t["name"],
                "date": day,
                "team_id": t["id"],
            }
            teams.append(
                {**common, **pd.json_normalize(t["stats"] or {}).iloc[0].to_dict()}
            )
            for p in t["players"] or []:
                players.append(
                    {
                        **common,
                        **{
                            k: p.get(k)
                            for k in (
                                "id",
                                "name",
                                "position",
                                "minutes_played",
                                "is_started",
                                "is_onbench",
                                "is_substitute",
                            )
                        },
                        **(p.get("events") or {}),
                    }
                )
    write(pd.DataFrame(missing, columns=["member", "reason"]), "ISL_HELD")
    write(pd.DataFrame(players), "ISL_PLAYER_GAME")
    write(pd.DataFrame(teams), "ISL_TEAM_GAME")
    cup = []
    for y in range(2012, 2027):
        key = f"cup{y}"
        for link in BeautifulSoup(get(key)[1].decode(), "lxml").select(
            "a[href*=SFMS02]"
        ):
            t = [
                x.get_text(" ", strip=True) for x in link.find_parent("tr").select("td")
            ]
            day = date.fromisoformat("20" + t[3][:8].replace("/", "-")).isoformat()
            if not "2011-12-16" <= day < "2026-12-15":
                continue
            gid = link.get("href").split("=")[-1]
            record = {
                "match_id": "JC" + gid,
                "competition": "Soccer/J.League Levain Cup",
                "season": t[0],
                "stage": t[1],
                "round": t[2],
                "date": day,
                "kickoff_local": t[4],
                "home": t[5],
                "away": t[7],
                "published_score": t[6],
                "venue": t[8],
                "source": key,
                "regulation_verified": False,
            }
            if gid in ("35303", "35309"):
                URLS[gid] = "https://data.j-league.or.jp" + link.get("href")
                page = BeautifulSoup(get(gid)[1].decode(), "lxml")
                assert day.replace("-", "/") in page.get_text()
                scores = [
                    x.get_text(" ", strip=True)
                    for x in page.select("table")[0].select("td")
                ]
                u, v, b, c = map(int, re.findall(r"\d+", scores[1]))
                assert f"{u + b}-{v + c}" == t[6]
                (ck,) = [
                    x
                    for x in page.select("dl")
                    if x.dt and x.dt.get_text(strip=True) == "CK"
                ]
                ch, ca = [int(x.get_text(strip=True)) for x in ck.select("dd")]
                record.update(
                    ht_home=u,
                    ht_away=v,
                    ft_home=u + b,
                    ft_away=v + c,
                    corners_home=ch,
                    corners_away=ca,
                    regulation_verified=True,
                    detail_source=URLS[gid],
                )
            cup.append(record)
    for data, name in [(rows, "SOCCER_MATCHES"), (cup, "JAPAN_CUP")]:
        for x in data:
            x.update(
                source_url=URLS[x["source"]],
                source_sha256=get(x["source"])[0]["sha256"],
            )
        frame = pd.DataFrame(data)
        assert (
            frame.match_id.is_unique
            and frame.date.between("2011-12-16", "2026-12-15").all()
        )
        write(frame, name)
    f = pd.DataFrame(rows).rename(
        columns={"match_id": "game_id", "ft_home": "hs", "ft_away": "as_"}
    )
    f["final_home"], f["final_away"], f["neutral"] = f.hs, f.as_, False
    f.date = pd.to_datetime(f.date).dt.date
    feats = D.features(f, D.SPORTS["soccer"])
    assert len(feats) == len(f) * 2
    write(feats, "SOCCER_TEAM_GAME_FEATURES")
    checks = pd.DataFrame(cup).query("regulation_verified").copy()
    checks["card"] = checks.match_id.map({"JC35303": "P-647", "JC35309": "P-683"})
    checks.to_csv(HERE / "cup_checks.csv", index=False)
    return pd.DataFrame(rows + cup)


def wnbl():
    z = pack("wnbl")

    def frame(pattern):
        return pd.concat(
            [
                pd.read_csv(io.BytesIO(z.read(f)))
                for f in z.namelist()
                if pattern in f and f.endswith(".csv")
            ],
            ignore_index=True,
        )

    t, p = frame("/team_box_scores_"), frame("/detailed_box_scores_")
    keys = ["season", "page_id", "team_name"]
    sums = p.groupby(keys).points.sum()
    t["player_pts"] = sums.reindex(pd.MultiIndex.from_frame(t[keys])).to_numpy()
    t["match"] = t.points_total.eq(t.player_pts)
    t["paired"] = t.groupby(keys[:2])["match"].transform("sum").eq(2)
    write(t, "WNBL_TEAM_GAME")
    write(p, "WNBL_PLAYER_GAME")
    return t.loc[t.home_away_flag.eq("home")].assign(
        competition="Basketball/WNBL", source="wnbl", date=""
    )


if __name__ == "__main__":
    from functools import lru_cache

    get = lru_cache(None)(get)
    data = pd.concat([soccer(), wnbl()], ignore_index=True)
    summary = (
        data.groupby(["competition", "season", "source"])
        .date.agg(["size", "min", "max"])
        .reset_index()
    )
    summary.to_csv(HERE / "additional_seasons.csv", index=False)
    pd.DataFrame(
        [
            get(k)[0]
            for k in [
                *SOURCES,
                *[f"cup{y}" for y in range(2012, 2027)],
                "35303",
                "35309",
            ]
        ]
    ).to_csv(HERE / "league_receipts.csv", index=False)
    print(summary.groupby("competition")["size"].sum())
