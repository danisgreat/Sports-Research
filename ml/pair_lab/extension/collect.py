"""Calendar-dated supplementary soccer and baseball schedules."""

import json

from . import YEARS, batch, save

LEAGUES = {
    117: 5,
    112: 5,
    125: 7,
    131: 8,
    595: 10,
    162: 12,
    135: 13,
    132: 14,
    133: 15,
    109: 17,
    111: 17,
    113: 17,
    116: 18,
    118: 18,
    126: 18,
    122: 18,
    123: 18,
    110: 18,
    436: 19,
}
FOOT = {
    "uefa.cl": 1,
    "en.1": 2,
    "es.1": 3,
    "it.1": 4,
    "de.1": 5,
    "fr.1": 6,
    "en.2": 8,
    "nl.1": 10,
    "pt.1": 10,
    "mx.1": 11,
    "ar.1": 12,
    "sco.1": 18,
    "tr.1": 20,
}


def baseball(q, b):
    year, level, url = q
    rows = []
    for dt in json.loads(b)["dates"]:
        for game in dt["games"]:
            a, b = [game["teams"][k] for k in ("home", "away")]
            league = a["team"].get("league", {})
            rank = LEAGUES.get(league.get("id"))
            if not rank and level in (11, 12, 13, 14) and year == 2021:
                rank = {11: 5, 12: 17, 13: 18, 14: 18}[level]
            if (
                not rank
                or game["status"]["abstractGameState"] != "Final"
                or any(x.get("score") == None for x in [a, b])
            ):
                continue
            if (
                "league" not in b["team"]
                or league.get("id") != b["team"]["league"]["id"]
            ):
                continue
            rows.append(
                {
                    "sport": "Baseball",
                    "rank": rank,
                    "league": league["name"],
                    "year": year,
                    "season": game["season"],
                    "phase": game["gameType"],
                    "date": dt["date"],
                    "start": game["gameDate"],
                    "game_id": str(game["gamePk"]),
                    "a": a["team"]["name"],
                    "b": b["team"]["name"],
                    "score_a": a["score"],
                    "score_b": b["score"],
                    "venue": game.get("venue", {}).get("name"),
                    "source": url,
                }
            )
    return rows


def soccer(q, raw):
    code, season, url = q
    matches = json.loads(raw)["matches"]
    rows = []
    for i, m in enumerate(matches):
        if not m.get("date") or int(m["date"][:4]) not in YEARS:
            continue
        score = m.get("score", {})
        if not score.get("ft"):
            continue
        a, b = score["ft"]
        ht = score.get("ht", [None, None])
        if a is None or b is None:
            continue
        rows.append(
            {
                "sport": "Soccer",
                "rank": FOOT[code],
                "league": code,
                "year": int(m["date"][:4]),
                "season": season,
                "date": m["date"],
                "game_id": code + "/" + season + "/" + str(i),
                "a": m["team1"],
                "b": m["team2"],
                "score_a": a,
                "score_b": b,
                "HTHG": ht[0],
                "HTAG": ht[1],
                "phase": m.get("round", ""),
                "source": url,
            }
        )
    return rows


def main():
    soc = []
    for y in range(2014, 2022):
        season = f"{y}-{(y + 1) % 100:02}"
        for c in FOOT:
            soc.append(
                (
                    c,
                    season,
                    f"https://raw.githubusercontent.com/openfootball/football.json/master/{season}/{c}.json",
                )
            )
    base = [
        (
            y,
            s,
            f"https://statsapi.mlb.com/api/v1/schedule?sportId={s}&startDate={y}-01-01&endDate={y}-12-31&hydrate=team(league)&fields=dates,date,games,gamePk,teams,home,away,team,name,id,score,status,abstractGameState,venue,gameDate,gameType,season,league",
        )
        for y in YEARS
        for s in [11, 12, 13, 14, 17, 23]
    ]
    for key, requests, parser in [
        ("openfootball", soc, soccer),
        ("mlb_schedule", base, baseball),
    ]:
        df, log = batch(key, requests, parser)
        print(df.duplicated("game_id").sum())
        if df.duplicated("game_id").any():
            df = df.drop_duplicates(
                ["game_id", "a", "b", "score_a", "score_b"]
            ).drop_duplicates("game_id", keep=False)
        save(key, df, True)
        save(key + "_sources", log)


if __name__ == "__main__":
    main()
