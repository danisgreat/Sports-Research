"""Convert the original supplied choices into dated, price-free inputs."""

from datetime import datetime, timedelta

import pandas as pd
from threadpoolctl import threadpool_limits

from ml.sport_models.replay import ALIASES, LEAGUES

from .projection import HERE, INTAKE, ROOT, A, read, select

teams = dict(ALIASES)
teams.update(
    {
        "USC Upstate": "South Carolina Upstate",
        "College of Charleston": "Charleston",
        "NC State": "North Carolina State",
        "Chicago Bulls": "CHI",
        "Miami Heat": "MIA",
        "Memphis Grizzlies": "MEM",
        "Golden State Warriors": "GSW",
        "Cleveland Cavaliers": "CLE",
        "San Antonio Spurs": "SAS",
        "Colorado Avalanche": "COL",
        "Utah Mammoth": "UTA",
        "Columbus Blue Jackets": "CBJ",
        "Carolina Hurricanes": "CAR",
        "Buffalo Sabres": "BUF",
        "Calgary Flames": "CGY",
        "Boston Bruins": "BOS",
        "Florida Panthers": "FLA",
        "Pittsburgh Penguins": "PIT",
        "Tampa Bay Lightning": "TBL",
        "New Jersey Devils": "NJD",
        "New York Rangers": "NYR",
        "Detroit Red Wings": "DET",
        "Los Angeles Kings": "LAK",
        "Dallas Stars": "DAL",
        "Washington Capitals": "WSH",
        "Chiba Jets": "千葉J",
        "Akita Northern Happinets": "秋田",
    }
)
japan = {
    "506660": "千葉J 名古屋D",
    "506668": "神戸 島根",
    "506669": "長崎 A千葉",
    "506667": "大阪 富山",
    "506663": "三遠 秋田",
    "506659": "仙台 北海道",
    "506665": "滋賀 茨城",
    "506661": "東京SR 佐賀",
    "506662": "横浜BC 広島",
    "ANYANG": "부산 KCC|안양 정관장",
    "121602": "Ｇ大阪 柏",
    "121601": "鹿島 町田",
}
for g in read(A / "logs/games.csv"):
    pair = japan[g["fixture_id"].split(":")[-1]]
    teams.update(
        zip(
            [g["home"], g["away"]], pair.split("|" if "|" in pair else " "), strict=True
        )
    )
groups = {
    **LEAGUES,
    "Japan B.LEAGUE PREMIER": "Basketball/B.LEAGUE PREMIER",
    "Japan B league Premier": "Basketball/B.LEAGUE PREMIER",
    "Korean Basketball League": "Basketball/KBL",
    "Japan J1 League": "Soccer/J1 League",
    "Israel Super League": "Basketball/Israel Super League",
    "Latvia Premjerliga": "Ice Hockey/Latvia Premjerliga",
    "AHL": "Ice Hockey/AHL",
    "China NBL": "Basketball/China NBL",
    "BBL": "Cricket/BBL",
}


def day(start, group):
    offset = (
        16
        if group.endswith(("/NBA", "/NHL", "/AHL", "Division I Men"))
        else 10
        if group.endswith(("League", "Bundesliga", "Liiga", "SHL", "Premjerliga"))
        else 0
    )
    return str((datetime.fromisoformat(start) - timedelta(hours=offset)).date())


def events():
    for name in ("games", "supplemental_games"):
        sub = name.startswith("supp")
        rows = read(A / "logs" / ("supplemental_markets.csv" if sub else "markets.csv"))
        for g in read(A / "logs" / (name + ".csv")):
            k = g["fixture_id"]
            if k.startswith(("REQUEST:", "BCCI:")):
                continue
            group = groups[g["competition"]]
            a, b = (g["home_team"], g["away_team"]) if sub else (g["home"], g["away"])
            lane = group.split("/")[0].lower().replace(" ", "_")
            iso = day(
                g["verified_scheduled_start_aedt"] if sub else g["scheduled"], group
            )
            lines = []
            for r in rows:
                if (
                    r["fixture_id"] != k
                    or r.get("model_variant", "primary") != "primary"
                ):
                    continue
                if sub:
                    if r["side"] in ("O", "U"):
                        side = {"O": "OVER", "U": "UNDER"}[r["side"]]
                    else:
                        side = {a: "HOME", b: "AWAY"}[r["participant_as_requested"]]
                    metric = (
                        "MARGIN"
                        if side in ("HOME", "AWAY")
                        else "SIX"
                        if lane == "cricket" and r["label"] == "L2"
                        else "TOTAL"
                    )
                    txt = r["original_outcome_text"]
                else:
                    side = r["side"]
                    metric = {
                        "TOTAL_POINTS": "TOTAL",
                        "TOTAL_GOALS": "TOTAL",
                        "TOTAL_CORNERS": "CORNERS",
                        "FIRST_HALF_GOALS": "HALF",
                        "HANDICAP": "MARGIN",
                    }[r["family"]]
                    txt = (
                        r["contract"]
                        if metric == "MARGIN"
                        else f"{metric} {side} {r['line']}"
                    )
                lines.append(
                    (r.get("label", metric), metric, side, float(r["line"]), txt)
                )
            if lane == "cricket":
                a, b = b, a
            yield k, "ZIP", lane, group, teams.get(a, a), teams.get(b, b), iso, lines
    picks = read(INTAKE / "PICKS.csv")
    for g in read(INTAKE / "CARDS.csv"):
        k = g["card_key"]
        p = [r for r in picks if r["card_key"] == k]
        if not p:
            continue
        a, b = g["home"], g["away"]
        lane = g["sport"].lower().replace(" ", "_")
        if lane == "cricket":
            group = "Cricket/Men's T20I" if a == "Australia" else "Cricket/WBBL"
            if k == "MINI20261205T1920A-G0001":
                a, b = b, a
            a, b = a.replace("(W)", " Women"), b.replace("(W)", " Women")
        else:
            group = groups[g["competition"]]
        lines = []
        for r in p:
            metric = (
                ("SIX" if r["label"] == "L2" else "TOTAL")
                if lane == "cricket"
                else {
                    "TOTAL": "TOTAL",
                    "HANDICAP": "MARGIN",
                    "WINNER": "MARGIN",
                    "PERIOD": "HALF",
                    "CORNERS": "CORNERS",
                }[r["family"]]
            )
            lines.append(
                (
                    r["label"],
                    metric,
                    r["side"],
                    float(r["line"] or 0),
                    f"{r['family']} {r['side']} {r['line']}",
                )
            )
        yield (
            k,
            "ONECHAT",
            lane,
            group,
            teams.get(a, a),
            teams.get(b, b),
            day(g["scheduled_start"], group),
            lines,
        )
    lines = []
    for r in read(
        ROOT / "research/sport_models/game_logs/2026-12-14-nba-0022600354.csv"
    ):
        lines.extend(
            [
                (
                    "L1",
                    "MARGIN",
                    "HOME" if r["spread_team"] == "SAC" else "AWAY",
                    float(r["spread_line"]),
                    r["spread_team"] + " " + r["spread_line"],
                ),
                (
                    "L2",
                    "TOTAL",
                    r["total_direction"],
                    float(r["total_line"]),
                    r["total_direction"] + " " + r["total_line"],
                ),
            ]
        )
    yield (
        "0022600354",
        "POST_START",
        "basketball",
        "Basketball/NBA",
        "SAC",
        "NOP",
        "2026-12-13",
        list(dict.fromkeys(lines)),
    )


def run():
    sides = []
    pairs = []
    for e in events():
        x, y = select(*e)
        sides.extend(x)
        pairs.extend(y)
        print(e[0], e[3], len(x), x[0]["method"] if x else "no", flush=True)
    pd.DataFrame(sides).to_csv(HERE / "forecasts.csv", index=False)
    pd.DataFrame(pairs).to_csv(HERE / "pairs.csv", index=False)


if __name__ == "__main__":
    with threadpool_limits(1):
        run()
