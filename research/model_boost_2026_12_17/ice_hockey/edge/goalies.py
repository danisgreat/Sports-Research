#!/usr/bin/env python3
"""Goalie game table from MoneyPuck shot-level files (edge round, 18 Dec 2026).

Download (cached, 2 s between files, original source): https://peter-tanner.com/moneypuck/downloads/shots_{season}.zip
(MoneyPuck's own download links; robots.txt carries no directives; MoneyPuck data, credit MoneyPuck.com).
Output (private): ~/sports_private_data/model_boost_2026_12_17/ice_hockey/edge/tables/goalie_games.csv, one row per NHL
game and defending team: date, team (table name), starter id/name (goalie who faced the team's first unblocked shot
attempt), goalies used, unblocked attempts faced, xG faced and goals allowed by the starter (empty-net shots dropped).

TIMING: the starter is read from the game itself, i.e. it is the ACTUAL starter. Announced starters are usually public a
few hours before puck drop (morning skate / confirmed by beat writers); openers are usually posted the evening before.
Using actual starters is therefore an OPTIMISTIC UPPER BOUND on what was knowable at the opener, and roughly what was
knowable at the close (late scratches aside). Goalie QUALITY is always computed from games strictly before the date.
"""
import hashlib, os, subprocess, sys, time, zipfile
import numpy as np, pandas as pd

PRIV = os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/ice_hockey")
RAW = os.path.join(PRIV, "edge", "raw", "moneypuck_shots")
TAB = os.path.join(PRIV, "edge", "tables")
URL = "https://peter-tanner.com/moneypuck/downloads/shots_{y}.zip"
COLS = ["game_id", "season", "isPlayoffGame", "isHomeTeam", "homeTeamCode", "awayTeamCode", "period", "time",
        "goalieIdForShot", "goalieNameForShot", "xGoal", "goal", "shotOnEmptyNet", "event"]


def download(years=range(2010, 2027)):
    os.makedirs(RAW, exist_ok=True)
    for y in years:
        p = os.path.join(RAW, f"shots_{y}.zip")
        if os.path.exists(p) and os.path.getsize(p) > 0:
            continue
        subprocess.run(["curl", "-sS", "-m", "600", "-o", p, URL.format(y=y)], check=True)
        open(p.replace(".zip", ".retrieved"), "w").write(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        time.sleep(2)


def build():
    os.makedirs(TAB, exist_ok=True)
    cmap = pd.read_csv(os.path.join(PRIV, "tables", "moneypuck_club_map.csv"), index_col=0).iloc[:, 0].to_dict()
    at = pd.read_csv(os.path.join(PRIV, "raw", "moneypuck", "all_teams.csv"),
                     usecols=["gameId", "gameDate", "playerTeam", "home_or_away", "situation"])
    at = at[at.situation == "all"].drop_duplicates(["gameId", "playerTeam"])
    gdate = at.drop_duplicates("gameId").set_index("gameId").gameDate.to_dict()
    out, rec = [], []
    for y in range(2010, 2027):
        p = os.path.join(RAW, f"shots_{y}.zip")
        rec.append(dict(file=os.path.basename(p), url=URL.format(y=y),
                        sha256=hashlib.sha256(open(p, "rb").read()).hexdigest(),
                        retrieved_utc=open(p.replace(".zip", ".retrieved")).read().strip()))
        with zipfile.ZipFile(p) as z:
            s = pd.read_csv(z.open(z.namelist()[0]), usecols=COLS, low_memory=False)
        s = s[(s.shotOnEmptyNet == 0) & (s.goalieIdForShot.fillna(0) > 0)].copy()
        s["t"] = (s.period - 1) * 1200 + s.time
        # defending team: shooter is home -> defending is away
        s["def_home"] = 1 - s.isHomeTeam.astype(int)
        s["gid"] = s.season.astype(int) * 1000000 + s.game_id.astype(int)
        s = s.sort_values(["gid", "def_home", "t"])
        first = s.groupby(["gid", "def_home"]).first().reset_index()
        agg = s.groupby(["gid", "def_home", "goalieIdForShot"]).agg(fa=("xGoal", "size"), xga=("xGoal", "sum"),
                                                                       ga=("goal", "sum")).reset_index()
        st = first[["gid", "def_home", "season", "isPlayoffGame", "homeTeamCode", "awayTeamCode", "goalieIdForShot",
                    "goalieNameForShot"]].rename(columns={"goalieIdForShot": "starter_id", "goalieNameForShot": "starter"})
        st = st.merge(agg.rename(columns={"goalieIdForShot": "starter_id"}), on=["gid", "def_home", "starter_id"])
        ng = agg.groupby(["gid", "def_home"]).size().rename("n_goalies").reset_index()
        st = st.merge(ng, on=["gid", "def_home"])
        out.append(st)
        print(y, len(st), flush=True)
    g = pd.concat(out, ignore_index=True)
    g["date"] = g.gid.map(gdate)
    g["date"] = pd.to_datetime(g.date.astype("Int64").astype(str), format="%Y%m%d", errors="coerce").dt.strftime("%Y-%m-%d")
    code = np.where(g.def_home == 1, g.homeTeamCode, g.awayTeamCode)
    g["team_code"] = code
    g["team"] = pd.Series(code).map(cmap).values
    g["opp"] = pd.Series(np.where(g.def_home == 1, g.awayTeamCode, g.homeTeamCode)).map(cmap).values
    g.to_csv(os.path.join(TAB, "goalie_games.csv"), index=False)
    pd.DataFrame(rec).to_csv(os.path.join(TAB, "goalie_receipts.csv"), index=False)
    print("rows", len(g), "no date", g.date.isna().sum(), "no team", g.team.isna().sum())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("download", "all"):
        download()
    if cmd in ("build", "all"):
        build()
