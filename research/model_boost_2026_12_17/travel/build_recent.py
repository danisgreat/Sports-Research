"""First fill of params/recent_schedule.csv: games from 10 November 2026 in each sport's saved table, then the 15-21 December download. Dates and names only."""
import sys
import tempfile
from pathlib import Path

import pandas as pd

from ml.boost import schedule

P = Path.home() / "sports_private_data/model_boost_2026_12_17"
SOURCES = {"Basketball": ("basketball/tables/oot_ctx.parquet", "competition"), "Ice Hockey": ("ice_hockey/tables/games.csv", "comp"), "American Football": ("american_football/tables/games.csv", "comp"),
           "Baseball": ("baseball/games.parquet", "comp"), "Rugby Union": ("rugby_union/games.csv", "competition"), "Soccer": ("soccer/tables/games.parquet", "comp")}
NFL = dict(ARI="Arizona Cardinals", ATL="Atlanta Falcons", BAL="Baltimore Ravens", BUF="Buffalo Bills", CAR="Carolina Panthers", CHI="Chicago Bears", CIN="Cincinnati Bengals", CLE="Cleveland Browns", DAL="Dallas Cowboys",
           DEN="Denver Broncos", DET="Detroit Lions", GB="Green Bay Packers", HOU="Houston Texans", IND="Indianapolis Colts", JAX="Jacksonville Jaguars", KC="Kansas City Chiefs", LA="Los Angeles Rams", LAC="Los Angeles Chargers",
           LV="Las Vegas Raiders", MIA="Miami Dolphins", MIN="Minnesota Vikings", NE="New England Patriots", NO="New Orleans Saints", NYG="New York Giants", NYJ="New York Jets", PHI="Philadelphia Eagles", PIT="Pittsburgh Steelers",
           SEA="Seattle Seahawks", SF="San Francisco 49ers", TB="Tampa Bay Buccaneers", TEN="Tennessee Titans", WAS="Washington Commanders")

if __name__ == "__main__":
    out = []
    for sport, (path, comp) in SOURCES.items():
        want = [comp, "date", "home", "away", "neutral"] + (["ts"] if sport == "Ice Hockey" else [])
        d = pd.read_parquet(P / path, columns=want) if path.endswith("parquet") else pd.read_csv(P / path, usecols=want, low_memory=False)
        d["date"] = pd.to_datetime(d.date).dt.strftime("%Y-%m-%d")
        d = d[d.date >= "2026-11-10"].rename(columns={comp: "competition"}).assign(sport=sport)
        if sport == "Ice Hockey":  # this table is dated in UTC: a North American evening game would sit on the next day
            utc = pd.to_datetime(d.pop("ts"), unit="s", utc=True)
            d["date"] = [schedule.local_start(dict(competition=c, scheduled_start=t.isoformat()))[:10] for c, t in zip(d.competition, utc)]
        if sport == "American Football":
            k = d.competition == "NFL"
            d.loc[k, ["home", "away"]] = d.loc[k, ["home", "away"]].replace(NFL)
        out.append(d)
        print(sport, len(d), d.date.max())
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "saved.csv"
        pd.concat(out).to_csv(f, index=False)
        print(schedule.add([f, *sys.argv[1:]]), "games kept")
