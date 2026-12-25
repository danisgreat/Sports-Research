"""Player availability features (NBA, WNBA) from sportsdataverse ESPN player boxes, all LAGGED.

For every team-game g the module values the players expected to be available against the team's recent baseline:

  value(p, g)   expected minutes (EWMA of minutes when he played, half-life 10 games) x per-minute ratings
                (EWMA, half-life 25 played games, shrunk toward a prior with 300 pseudo-minutes):
                  gs  - Hollinger game score per minute
                  pm  - plus-minus per minute
                  pts - points per minute
                computed only from games BEFORE g (a game's own box never enters its own features).
  roster(g)     players whose most recent game was for this team, within the last 250 days (carries over summers).
  avail(p, g)   from one of three information sets (column suffix):
                  _lag   played in the team's previous game (pre-game knowable from the last box score)
                  _rep   official NBA injury report (Out/Doubtful = 0, Questionable = 0.5, else 1); players not
                         listed are available. Timestamp = the report's own time (see injury.py).
                  _orc   actually played in g (ORACLE, known only after the game; an upper bound, never bettable)
  D_x(g)        sum_p avail x expmin x rate_x  minus the EWMA (half-life 8 team games) of the same sum over the
                team's previous games with their ACTUAL availability - i.e. how much stronger or weaker the side
                on court should be than the side the team rating was learned from.  D_min is the same for minutes
                (the replacement-level term).
"""
from pathlib import Path

import numpy as np
import pandas as pd

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
RAW = PRIV / "edge/raw/sdv"
RATES = ("gs", "pm", "pts")
HL_RATE, HL_MIN, HL_BASE, K_PRIOR = 25.0, 10.0, 8.0, 300.0
ROSTER_DAYS = 250
PRIOR = {"gs": 0.33, "pm": -0.02, "pts": 0.40}      # roughly a bench player's per-minute level


def load_boxes(lg="nba"):
    yrs = range(2008, 2028) if lg == "nba" else range(2008, 2027)
    cols = ["game_id", "season", "season_type", "game_date", "game_date_time", "athlete_id", "athlete_display_name",
            "team_id", "team_display_name", "minutes", "plus_minus", "points", "field_goals_made",
            "field_goals_attempted", "free_throws_made", "free_throws_attempted", "offensive_rebounds",
            "defensive_rebounds", "assists", "steals", "blocks", "turnovers", "fouls", "did_not_play", "home_away"]
    out = []
    for y in yrs:
        f = RAW / f"{lg}_player_box_{y}.parquet"
        if f.exists():
            d = pd.read_parquet(f)
            out.append(d[[c for c in cols if c in d.columns]])
    d = pd.concat(out, ignore_index=True)
    d = d.loc[d.season_type.isin([2, 3, 5])]
    d["game_id"] = "espn:" + d.game_id.astype(str)
    for c in ("minutes", "points", "field_goals_made", "field_goals_attempted", "free_throws_made",
              "free_throws_attempted", "offensive_rebounds", "defensive_rebounds", "assists", "steals", "blocks",
              "turnovers", "fouls"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["plus_minus"] = pd.to_numeric(d.plus_minus.astype(str).str.replace("+", "", regex=False), errors="coerce")
    d["played"] = (d.minutes.fillna(0) > 0).astype(int)
    d["gs"] = (d.points + 0.4 * d.field_goals_made - 0.7 * d.field_goals_attempted
               - 0.4 * (d.free_throws_attempted - d.free_throws_made) + 0.7 * d.offensive_rebounds
               + 0.3 * d.defensive_rebounds + d.steals + 0.7 * d.assists + 0.7 * d.blocks - 0.4 * d.fouls - d.turnovers)
    d["t"] = pd.to_datetime(d.game_date_time, utc=True, errors="coerce")
    d["date"] = d.game_date.astype(str).str[:10]
    d = d.drop_duplicates(["game_id", "athlete_id"])
    return d


def player_rates(d):
    """Lagged per-minute ratings and expected minutes for every (game, player) row, computed from earlier played
    games only."""
    d = d.sort_values(["athlete_id", "t", "game_id"]).reset_index(drop=True)
    p = d.loc[d.played.eq(1)].copy()
    g = p.groupby("athlete_id", sort=False)
    a = 1 - 0.5 ** (1 / HL_RATE)
    prior = PRIOR
    m = p.minutes.clip(lower=1)
    for r in RATES:
        x = p[{"gs": "gs", "pm": "plus_minus", "pts": "points"}[r]].fillna(0)
        # decayed sums via ewm of the products (adjust=True gives weighted mean; times decayed count = sum)
        wsum = (x).groupby(p.athlete_id, sort=False).transform(lambda s: s.ewm(alpha=a, adjust=True).mean())
        msum = m.groupby(p.athlete_id, sort=False).transform(lambda s: s.ewm(alpha=a, adjust=True).mean())
        cnt = p.groupby("athlete_id", sort=False).cumcount() + 1
        eff = (1 - (1 - a) ** cnt) / a                   # decayed number of games
        num, den = wsum * eff, msum * eff
        p[f"q_{r}"] = (num + K_PRIOR * prior[r]) / (den + K_PRIOR)
    am = 1 - 0.5 ** (1 / HL_MIN)
    p["expmin"] = g.minutes.transform(lambda s: s.ewm(alpha=am, adjust=True).mean())
    keep = ["q_" + r for r in RATES] + ["expmin"]
    p = p[["athlete_id", "t", "game_id"] + keep]
    # value known BEFORE a game = the state after the player's previous played game
    d = d.merge(p, on=["athlete_id", "t", "game_id"], how="left")
    d[keep] = d.groupby("athlete_id", sort=False)[keep].transform(lambda s: s.shift(1).ffill())
    return d


def team_features(d, avail_sets):
    """avail_sets: dict suffix -> function(row-team-game frame) -> Series of availability for roster players.
    Returns one row per (game_id, team_id) with D_* columns for each suffix."""
    d = player_rates(d)
    d = d.sort_values(["t", "game_id"]).reset_index(drop=True)
    games = d.groupby(["game_id", "team_id"], sort=False).agg(t=("t", "first"), season=("season", "first"),
                                                              date=("date", "first")).reset_index()
    games = games.sort_values(["t", "game_id"]).reset_index(drop=True)
    by_game = {k: v for k, v in d.groupby(["game_id", "team_id"], sort=False)}
    out = []
    state = {}            # athlete -> dict(team, season, expmin, q_*)
    team_hist = {}        # team -> list of previous game index for played sets
    team_last_played = {}  # team -> set of athletes who played in team's last game
    base = {}             # (team, key) -> ewma baseline
    ab = 1 - 0.5 ** (1 / HL_BASE)
    for gi, row in enumerate(games.itertuples(index=False)):
        tm, season = row.team_id, row.season
        box = by_game[(row.game_id, tm)]
        roster = [a for a, s in state.items() if s["team"] == tm and s["expmin"] > 0
                  and (row.t - s["t"]).days <= ROSTER_DAYS]
        played_now = set(box.loc[box.played.eq(1), "athlete_id"])
        last = team_last_played.get(tm, set())
        rec = {"game_id": row.game_id, "team_id": tm, "n_roster": len(roster)}
        vals = {}
        for suf, fn in avail_sets.items():
            av = fn(row, tm, roster, played_now, last)
            for k in ("min",) + RATES:
                s = 0.0
                for a in roster:
                    st = state[a]
                    w = av.get(a, 1.0)
                    s += w * st["expmin"] * (1.0 if k == "min" else st["q_" + k])
                vals[(suf, k)] = s
        # actual (oracle) values for the baseline update
        act = {}
        for k in ("min",) + RATES:
            s = 0.0
            for a in roster:
                st = state[a]
                if a in played_now:
                    s += st["expmin"] * (1.0 if k == "min" else st["q_" + k])
            act[k] = s
        for (suf, k), v in vals.items():
            b = base.get((tm, k))
            rec[f"D{k}_{suf}"] = (v - b) if b is not None else 0.0
        for k, v in act.items():
            b = base.get((tm, k))
            base[(tm, k)] = v if b is None else (1 - ab) * b + ab * v
        out.append(rec)
        # update player states AFTER the game (lagged values for the next game come from player_rates' shift)
        for r in box.itertuples(index=False):
            if r.played:
                em = r.expmin if pd.notna(r.expmin) else r.minutes
                qs = {"q_" + k: (getattr(r, "q_" + k) if pd.notna(getattr(r, "q_" + k)) else PRIOR[k]) for k in RATES}
                state[r.athlete_id] = {"team": tm, "season": season, "t": row.t, "expmin": float(em), **qs}
        team_last_played[tm] = played_now
    f = pd.DataFrame(out)
    return f
