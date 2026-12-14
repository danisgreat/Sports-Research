"""Derived statistics built from the downloaded tables (owner request, 8 December 2026). Offline; research data only.

    python -m ml.bulk.derived            # writes research/bulk_history/derived/v30.1/

Time safety: every column of ``TEAM_GAME_FEATURES_*`` that is not named ``result_*`` uses only games of the same
competition and season played on **earlier dates**. The box-score tables (basketball, hockey, ...) describe the game they
sit on: lag them before using them as predictors. Nothing here enters data packs, the reference or RANK-v6.
See DERIVED_NOTES.md for formulas, assumptions and what could not be built.
"""
from __future__ import annotations

import glob
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
BULK = ROOT / "research" / "bulk_history"
OUT = BULK / "derived" / "v30.1"

# sport -> files and columns, margin cap, "close game" margin, Pythagorean exponent (rugby and soccer are assumptions)
SPORTS = {
    "basketball": dict(file="GAMES.csv", h="home_team", a="away_team", hs="home_pts", as_="away_pts", neutral="neutral",
                       cap=20, close=3, k=14.0),
    "ice_hockey": dict(file="GAMES.csv", h="home_team", a="away_team", hs="home_reg", as_="away_reg", final=("home_score", "away_score"),
                       cap=3, close=1, k=2.0),
    "baseball": dict(file="GAMES.csv", h="home_team", a="away_team", hs="home_score", as_="away_score", cap=5, close=1, k=1.83),
    "american_football": dict(file="GAMES.csv", h="home_team", a="away_team", hs="home_score", as_="away_score",
                              neutral="neutral_site", cap=21, close=8, k=2.37),
    "soccer": dict(file="MATCHES.csv", h="home", a="away", hs="ft_home", as_="ft_away", cap=3, close=1, k=1.4),
    "rugby_league": dict(file="GAMES.csv", h="home_team", a="away_team", hs="home_score", as_="away_score", cap=24, close=6, k=2.0),
    "rugby_union": dict(file="GAMES.csv", h="home_team", a="away_team", hs="home_score", as_="away_score", cap=24, close=7, k=2.0),
}
RIDGE = 5.0
HALF_LIFE = 5.0


def read(path: Path, **kw) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, low_memory=False, **kw)


def num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.replace(",", ""), errors="coerce")


def div(a, b):
    return (a / b).where(b != 0) if isinstance(b, pd.Series) else (a / b if b else np.nan)


def save(df: pd.DataFrame, name: str, out: Path = OUT) -> int:
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob(name + "*.csv"):          # this table and its numbered parts only, never a longer name
        if re.fullmatch(re.escape(name) + r"(_\d+)?\.csv", old.name):
            old.unlink()
    parts = max(1, int(np.ceil(len(df) / 150_000)))
    for i in range(parts):
        suffix = f"_{i + 1}" if parts > 1 else ""
        df.iloc[i * 150_000:(i + 1) * 150_000].to_csv(out / f"{name}{suffix}.csv", index=False, lineterminator="\n",
                                                     float_format="%.4f")
    return len(df)


# ------------------------------------------------------------------ universal pre-game features
class Ratings:
    """Opponent-adjusted offence/defence from team scores: score = mean + off[team] - def[opponent] + home edge.

    A ridge fit whose sums are updated one score at a time, so a date costs one solve however many games came before."""

    def __init__(self, teams: dict, ridge: float = RIDGE):
        self.teams, self.n, self.count, self.total = teams, len(teams), 0, 0.0
        size = 2 * self.n + 1
        self.xtx = np.eye(size) * ridge
        self.xtx[-1, -1] = 1e-6
        self.xty = np.zeros(size)
        self.xsum = np.zeros(size)

    def add(self, team: str, opponent: str, score: float, home: float) -> None:
        idx = [self.teams[team], self.n + self.teams[opponent], 2 * self.n]
        val = [1.0, -1.0, home]
        for i, a in zip(idx, val):
            self.xty[i] += a * score
            self.xsum[i] += a
            for j, b in zip(idx, val):
                self.xtx[i, j] += a * b
        self.count += 1
        self.total += score

    def solve(self):
        beta = np.linalg.solve(self.xtx, self.xty - self.xsum * (self.total / self.count))
        return beta[:self.n], beta[self.n:2 * self.n], beta[2 * self.n]


def features(games: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """One row per team per scored, dated game. ``games`` has date, home, away, hs, as_, neutral, final_home, final_away."""
    out = []
    for (comp, season), block in games.groupby(["competition", "season"], sort=True):
        block = block.sort_values(["date", "game_id"])
        teams = {t: i for i, t in enumerate(sorted(set(block["home"]) | set(block["away"])))}
        history = {t: [] for t in teams}          # (date, pf, pa, won, is_home)
        scored = Ratings(teams)
        home_margins = []
        for date, day in block.groupby("date", sort=True):
            fit = scored.solve() if scored.count >= 4 else None
            league_home = float(np.mean(home_margins)) if home_margins else np.nan
            rows = []
            for g in day.itertuples(index=False):
                for team, opp, pf, pa, ff, fa, is_home in (
                        (g.home, g.away, g.hs, g.as_, g.final_home, g.final_away, 1),
                        (g.away, g.home, g.as_, g.hs, g.final_away, g.final_home, 0)):
                    won = 1.0 if ff > fa else (0.5 if ff == fa else 0.0)
                    r = dict(competition=comp, season=season, date=date, game_id=g.game_id, team=team, opponent=opp,
                             is_home=is_home, neutral=g.neutral, result_for=pf, result_against=pa, result_win=won)
                    h = history[team]
                    r["games_prior"] = len(h)
                    if h:
                        d = np.array([x[0].toordinal() for x in h])
                        f = np.array([x[1] for x in h], float)
                        a = np.array([x[2] for x in h], float)
                        w = np.array([x[3] for x in h], float)
                        m = f - a
                        today = date.toordinal()
                        decay = 0.5 ** (np.arange(len(h))[::-1] / HALF_LIFE)
                        r.update(win_pct=w.mean(), for_avg=f.mean(), against_avg=a.mean(),
                                 capped_margin_avg=np.clip(m, -cfg["cap"], cfg["cap"]).mean(),
                                 ewma_margin_minus_avg=float((decay * m).sum() / decay.sum() - m.mean()),
                                 for_var_to_mean=float(f.var(ddof=1) / f.mean()) if len(h) > 1 and f.mean() else np.nan,
                                 rest_days=int(today - d[-1]), games_last_7d=int((d >= today - 7).sum()),
                                 games_last_14d=int((d >= today - 14).sum()), back_to_back=int(today - d[-1] == 1))
                        for n in (5, 10, 20):
                            r[f"for_l{n}"], r[f"against_l{n}"] = f[-n:].mean(), a[-n:].mean()
                        close = np.abs(m) <= cfg["close"]
                        r["close_games"] = int(close.sum())
                        r["close_win_pct"] = w[close].mean() if close.any() else np.nan
                        pf_k, pa_k = f.sum() ** cfg["k"], a.sum() ** cfg["k"]
                        if pf_k + pa_k:
                            r["pythagorean_win_pct"] = pf_k / (pf_k + pa_k)
                            r["luck_gap"] = r["win_pct"] - r["pythagorean_win_pct"]
                        same = [x[1] - x[2] for x in h if x[4] == is_home]
                        if same and not np.isnan(league_home):
                            r["venue_margin_vs_league"] = float(np.mean(same) - (league_home if is_home else -league_home))
                    if fit is not None:
                        off, dfn, edge = fit
                        r.update(rating_off=off[teams[team]], rating_def=dfn[teams[team]],
                                 rating_net=off[teams[team]] + dfn[teams[team]], rating_home_edge=edge)
                    rows.append(r)
            for a, b in zip(rows[::2], rows[1::2]):          # rest advantage of the home side
                if a.get("rest_days") is not None and b.get("rest_days") is not None:
                    a["rest_advantage"] = a["rest_days"] - b["rest_days"]
                    b["rest_advantage"] = -a["rest_advantage"]
            out += rows
            for g in day.itertuples(index=False):             # only now do today's games become history
                edge = 0.0 if g.neutral else 1.0
                history[g.home].append((date, g.hs, g.as_, 1.0 if g.final_home > g.final_away else
                                        (0.5 if g.final_home == g.final_away else 0.0), 1))
                history[g.away].append((date, g.as_, g.hs, 1.0 if g.final_away > g.final_home else
                                        (0.5 if g.final_home == g.final_away else 0.0), 0))
                scored.add(g.home, g.away, g.hs, edge)
                scored.add(g.away, g.home, g.as_, 0.0)
                if not g.neutral:
                    home_margins.append(g.hs - g.as_)
    return pd.DataFrame(out)


def games_frame(sport: str, cfg: dict) -> pd.DataFrame:
    d = read(BULK / sport / "v30.1" / cfg["file"])
    key = "game_id" if "game_id" in d else "match_id"
    g = pd.DataFrame(dict(competition=d["competition"], season=d["season"], game_id=d[key], home=d[cfg["h"]], away=d[cfg["a"]],
                          date=pd.to_datetime(d["date"].str[:10], errors="coerce").dt.date,
                          hs=num(d[cfg["hs"]]), as_=num(d[cfg["as_"]])))
    fh, fa = cfg.get("final", (cfg["hs"], cfg["as_"]))
    g["final_home"], g["final_away"] = num(d[fh]), num(d[fa])
    flag = d[cfg["neutral"]] if cfg.get("neutral") in d else pd.Series("", index=d.index)
    g["neutral"] = flag.str.strip().str.lower().isin(("1", "true", "yes", "y", "neutral"))
    g = g.dropna(subset=["date", "hs", "as_", "final_home", "final_away"])
    return g[(g["home"] != "") & (g["away"] != "")]


# ------------------------------------------------------------------ basketball box derivations
def team_box(t: pd.DataFrame) -> pd.DataFrame:
    """Rate statistics for team box rows. Needs competition, season, date, game_id, team, opponent, pts, opp_pts, fgm, fga,
    fg2m, fg2a, fg3m, fg3a, ftm, fta, oreb, dreb, tov as numbers. The conversion rates behind x_pts use earlier dates only."""
    opp = t[["game_id", "team", "dreb", "fga", "fta", "oreb", "tov"]].rename(
        columns={"team": "opponent", "dreb": "opp_dreb", "fga": "opp_fga", "fta": "opp_fta", "oreb": "opp_oreb", "tov": "opp_tov"})
    t = t.merge(opp.drop_duplicates(["game_id", "opponent"]), on=["game_id", "opponent"], how="left")
    own = t["fga"] + 0.44 * t["fta"] - t["oreb"] + t["tov"]
    other = t["opp_fga"] + 0.44 * t["opp_fta"] - t["opp_oreb"] + t["opp_tov"]
    t["poss_est"] = ((own + other) / 2).fillna(own)
    t["off_rating"] = 100 * div(t["pts"], t["poss_est"])
    t["def_rating"] = 100 * div(t["opp_pts"], t["poss_est"])
    t["net_rating"] = t["off_rating"] - t["def_rating"]
    t["efg_pct"] = div(t["fgm"] + 0.5 * t["fg3m"], t["fga"])
    t["tov_pct"] = div(t["tov"], t["fga"] + 0.44 * t["fta"] + t["tov"])
    t["orb_pct"] = div(t["oreb"], t["oreb"] + t["opp_dreb"])
    t["ft_rate"] = div(t["fta"], t["fga"])
    t["three_attempt_rate"] = div(t["fg3a"], t["fga"])
    t["ts_pct"] = div(t["pts"], 2 * (t["fga"] + 0.44 * t["fta"]))
    t["date_d"] = pd.to_datetime(t["date"].str[:10], errors="coerce")
    # expected points from the league's conversion rates on EARLIER dates of the season
    day = t.groupby(["competition", "season", "date_d"])[["fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta"]].sum().sort_index()
    prior = day.groupby(level=[0, 1]).cumsum() - day
    rates = pd.DataFrame({"r2": div(prior["fg2m"], prior["fg2a"]), "r3": div(prior["fg3m"], prior["fg3a"]),
                          "rf": div(prior["ftm"], prior["fta"])}).reset_index()
    t = t.merge(rates, on=["competition", "season", "date_d"], how="left")
    t["x_pts"] = 2 * t["r2"] * t["fg2a"] + 3 * t["r3"] * t["fg3a"] + t["rf"] * t["fta"]
    t["pts_minus_x_pts"] = t["pts"] - t["x_pts"]
    return t


def player_box(p: pd.DataFrame, t: pd.DataFrame) -> pd.DataFrame:
    """Usage, true shooting, eFG and 3-point rate for player rows; ``t`` is the output of team_box (with ``minutes`` = the
    game length, or the side's total player minutes)."""
    for c in ("minutes", "pts", "fgm", "fga", "fg3m", "fg3a", "fta", "tov"):
        p[c] = num(p[c])
    tm = t[["game_id", "team", "minutes", "fga", "fta", "tov"]].rename(
        columns={"minutes": "game_min", "fga": "tm_fga", "fta": "tm_fta", "tov": "tm_tov"}).drop_duplicates(["game_id", "team"])
    tm.loc[tm["game_min"] > 100, "game_min"] /= 5          # some leagues publish the side's total player minutes
    p = p.merge(tm, on=["game_id", "team"], how="left")
    p["ts_pct"] = div(p["pts"], 2 * (p["fga"] + 0.44 * p["fta"]))
    p["efg_pct"] = div(p["fgm"] + 0.5 * p["fg3m"], p["fga"])
    p["three_attempt_rate"] = div(p["fg3a"], p["fga"])
    p["usage_pct"] = 100 * div((p["fga"] + 0.44 * p["fta"] + p["tov"]) * p["game_min"],
                               p["minutes"] * (p["tm_fga"] + 0.44 * p["tm_fta"] + p["tm_tov"]))
    return p


def basketball() -> dict:
    folder = BULK / "basketball" / "v30.1"
    t = pd.concat([read(Path(f)) for f in sorted(glob.glob(str(folder / "TEAM_GAME_STATS_*.csv")))], ignore_index=True)
    for c in ("pts", "opp_pts", "minutes", "fgm", "fga", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "tov"):
        t[c] = num(t[c])
    for c in ("pts", "opp_pts", "minutes", "fgm", "fga", "fg2m", "fg2a", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "tov"):
        t[c] = num(t[c])
    t = team_box(t)
    keep = ["competition", "season", "date", "game_id", "team", "opponent", "poss_est", "off_rating", "def_rating", "net_rating",
            "efg_pct", "tov_pct", "orb_pct", "ft_rate", "three_attempt_rate", "ts_pct", "x_pts", "pts_minus_x_pts"]
    n = save(t[keep], "BASKETBALL_TEAM_GAME")
    p = pd.concat([read(Path(f)) for f in sorted(glob.glob(str(folder / "PLAYER_GAME_STATS_*.csv")))], ignore_index=True)
    for c in ("minutes", "pts", "fgm", "fga", "fg3m", "fg3a", "fta", "tov"):
        p[c] = num(p[c])
    p = player_box(p, t)
    keep = ["competition", "season", "date", "game_id", "team", "player", "minutes", "usage_pct", "ts_pct", "efg_pct",
            "three_attempt_rate"]
    return dict(BASKETBALL_TEAM_GAME=n, BASKETBALL_PLAYER_GAME=save(p[p["minutes"] > 0][keep], "BASKETBALL_PLAYER_GAME"))


# ------------------------------------------------------------------ ice hockey
def hockey() -> dict:
    folder = BULK / "ice_hockey" / "v30.1"
    t = read(folder / "TEAM_GAME_STATS.csv")
    special = t[t["situation"].isin(("5on4", "4on5"))].copy()
    t = t[t["situation"].isin(("all", ""))].copy()
    cols = ("goals_for", "goals_against", "shots_for", "shots_against", "shot_attempts_for", "shot_attempts_against",
            "unblocked_attempts_for", "unblocked_attempts_against", "xg_for", "xg_against", "pp_goals", "pp_opportunities",
            "penalties", "penalties_drawn")
    for c in cols:
        t[c] = num(t[c])
    opp = t[["game_id", "team", "pp_goals", "pp_opportunities"]].rename(
        columns={"team": "opponent", "pp_goals": "opp_pp_goals", "pp_opportunities": "opp_pp_opp"})
    t = t.merge(opp.drop_duplicates(["game_id", "opponent"]), on=["game_id", "opponent"], how="left")
    t["corsi_for_pct"] = div(t["shot_attempts_for"], t["shot_attempts_for"] + t["shot_attempts_against"])
    t["fenwick_for_pct"] = div(t["unblocked_attempts_for"], t["unblocked_attempts_for"] + t["unblocked_attempts_against"])
    t["xg_for_pct"] = div(t["xg_for"], t["xg_for"] + t["xg_against"])
    t["shooting_pct"] = div(t["goals_for"], t["shots_for"])
    t["save_pct"] = 1 - div(t["goals_against"], t["shots_against"])
    t["pdo"] = 100 * (t["shooting_pct"] + t["save_pct"])
    # a league whose opportunity count is only ever filled when a goal was scored would give a biased percentage
    for comp, rows in t.groupby("competition"):
        known = rows[rows["pp_opportunities"].notna()]
        if len(known) and (known["pp_goals"] == 0).mean() < 0.10:      # sound leagues: zero goals in about half the rows
            t.loc[rows.index, ["pp_opportunities"]] = np.nan
    opp = t[["game_id", "team", "pp_goals", "pp_opportunities"]].rename(
        columns={"team": "opponent", "pp_goals": "opp_pp_goals", "pp_opportunities": "opp_pp_opp"})
    t = t.drop(columns=["opp_pp_goals", "opp_pp_opp"]).merge(opp.drop_duplicates(["game_id", "opponent"]),
                                                              on=["game_id", "opponent"], how="left")
    for situation, col, name in (("5on4", "goals_for", "pp_goals_per60_5on4"), ("4on5", "goals_against", "pk_goals_against_per60_4on5")):
        x = special[special["situation"] == situation][["game_id", "team", col, "toi_sec"]].copy()
        x[name] = 3600 * div(num(x[col]), num(x["toi_sec"]))
        x[name + "_goals"], x[name + "_toi_sec"] = num(x[col]), num(x["toi_sec"])        # sum these for a season rate
        t = t.merge(x[["game_id", "team", name, name + "_goals", name + "_toi_sec"]].drop_duplicates(["game_id", "team"]),
                    on=["game_id", "team"], how="left")
    t["pp_pct"] = div(t["pp_goals"], t["pp_opportunities"])
    t["pk_pct"] = 1 - div(t["opp_pp_goals"], t["opp_pp_opp"])
    t["special_teams_net"] = 100 * (t["pp_pct"] + t["pk_pct"])
    t["penalty_differential"] = t["penalties_drawn"] - t["penalties"]
    keep = ["competition", "season", "date", "game_id", "team", "opponent", "corsi_for_pct", "fenwick_for_pct", "xg_for_pct",
            "shooting_pct", "save_pct", "pdo", "pp_pct", "pk_pct", "special_teams_net", "penalty_differential",
            "pp_goals_per60_5on4", "pk_goals_against_per60_4on5", "pp_goals_per60_5on4_goals", "pp_goals_per60_5on4_toi_sec",
            "pk_goals_against_per60_4on5_goals", "pk_goals_against_per60_4on5_toi_sec"]
    n = save(t[keep], "HOCKEY_TEAM_GAME")
    g = read(folder / "GOALIE_GAME_STATS.csv")
    if "situation" in g:
        g = g[g["situation"].isin(("all", ""))].copy()
    g["shots_against"], g["saves"] = num(g["shots_against"]), num(g["saves"])
    g = g[g["shots_against"] > 0].copy()
    g["date_d"] = pd.to_datetime(g["date"].str[:10], errors="coerce")
    day = g.groupby(["competition", "season", "date_d"])[["saves", "shots_against"]].sum().sort_index()
    prior = day.groupby(level=[0, 1]).cumsum() - day
    league = div(prior["saves"], prior["shots_against"]).rename("league_sv_pct_prior").reset_index()
    g = g.merge(league, on=["competition", "season", "date_d"], how="left")
    g["save_pct"] = g["saves"] / g["shots_against"]
    g["gsaa"] = g["shots_against"] * (g["save_pct"] - g["league_sv_pct_prior"])
    keep = ["competition", "season", "date", "game_id", "team", "player", "started", "shots_against", "saves", "save_pct",
            "league_sv_pct_prior", "gsaa"]
    return dict(HOCKEY_TEAM_GAME=n, HOCKEY_GOALIE_GAME=save(g[[c for c in keep if c in g]], "HOCKEY_GOALIE_GAME"))


# ------------------------------------------------------------------ baseball season totals
def baseball() -> dict:
    folder = BULK / "baseball" / "v30.1"
    p = read(folder / "PLAYER_SEASON_PITCHING.csv")
    for c in ("H", "HR", "BB", "HBP", "SO", "BFP", "R"):
        p[c] = num(p[c])
    in_play = p["BFP"] - p["SO"] - p["BB"] - p["HBP"] - p["HR"]
    p["babip_allowed_approx"] = div(p["H"] - p["HR"], in_play)
    runners = p["H"] + p["BB"] + p["HBP"]
    p["lob_pct"] = div(runners - p["R"], runners - 1.4 * p["HR"])
    p["k_minus_bb_pct"] = div(p["SO"] - p["BB"], p["BFP"])
    keep = ["competition", "season", "team", "player", "player_id", "BFP", "FIP", "k_minus_bb_pct", "babip_allowed_approx", "lob_pct"]
    n = save(p[keep], "BASEBALL_PITCHER_SEASON")
    b = read(folder / "PLAYER_SEASON_BATTING.csv")
    for c in ("AB", "H", "2B", "3B", "HR", "BB", "IBB", "HBP", "SF", "SO", "PA"):
        b[c] = num(b[c]).fillna(0)
    singles = b["H"] - b["2B"] - b["3B"] - b["HR"]
    b["babip"] = div(b["H"] - b["HR"], b["AB"] - b["SO"] - b["HR"] + b["SF"])
    b["woba_fixed_weights"] = div(0.69 * (b["BB"] - b["IBB"]) + 0.72 * b["HBP"] + 0.89 * singles + 1.27 * b["2B"]
                                  + 1.62 * b["3B"] + 2.10 * b["HR"], b["AB"] + b["BB"] - b["IBB"] + b["SF"] + b["HBP"])
    keep = ["competition", "season", "team", "player", "player_id", "PA", "OBP", "SLG", "ISO", "babip", "woba_fixed_weights"]
    return dict(BASEBALL_PITCHER_SEASON=n, BASEBALL_BATTER_SEASON=save(b[keep], "BASEBALL_BATTER_SEASON"))


# ------------------------------------------------------------------ cricket
PHASES = {"T20": ((1, 6, "powerplay"), (7, 15, "middle"), (16, 20, "death")),
          "ODI": ((1, 10, "powerplay"), (11, 40, "middle"), (41, 50, "death"))}


def cricket() -> dict:
    folder = BULK / "cricket" / "v30.1"
    o = pd.concat([read(Path(f)) for f in sorted(glob.glob(str(folder / "OVERS_*.csv")))], ignore_index=True)
    for c in ("over", "runs", "wickets", "legal_balls", "fours", "sixes", "dots"):
        o[c] = num(o[c])
    keys = ["competition", "format", "season", "match_id", "start_date", "innings", "batting_team"]
    tot = o.groupby(keys, as_index=False)[["runs", "wickets", "legal_balls", "fours", "sixes", "dots"]].sum()
    boundary = 4 * tot["fours"] + 6 * tot["sixes"]
    tot["run_rate"] = 6 * div(tot["runs"], tot["legal_balls"])
    tot["boundary_run_pct"] = div(boundary, tot["runs"])
    tot["non_boundary_strike_rate"] = 100 * div(tot["runs"] - boundary, tot["legal_balls"] - tot["fours"] - tot["sixes"])
    tot["dot_pct"] = div(tot["dots"], tot["legal_balls"])
    for fmt, phases in PHASES.items():
        for lo, hi, name in phases:
            part = o[(o["format"] == fmt) & o["over"].between(lo, hi)].groupby(keys, as_index=False)[["runs", "wickets", "legal_balls"]].sum()
            part[f"{name}_run_rate"] = 6 * div(part["runs"], part["legal_balls"])
            part[f"{name}_balls_per_wicket"] = div(part["legal_balls"], part["wickets"])
            col = part[keys + [f"{name}_run_rate", f"{name}_balls_per_wicket"]]
            tot = tot.merge(col, on=keys, how="left", suffixes=("", "_new"))
            for c in (f"{name}_run_rate", f"{name}_balls_per_wicket"):
                if c + "_new" in tot:
                    tot[c] = tot[c].fillna(tot.pop(c + "_new"))
    m = read(folder / "MATCHES.csv")[["match_id", "venue"]].drop_duplicates("match_id")
    tot = tot.merge(m, on="match_id", how="left")
    tot["date_d"] = pd.to_datetime(tot["start_date"], errors="coerce")
    first = tot[tot["innings"] == "1"].groupby(["format", "venue", "date_d"])["runs"].agg(["sum", "count"]).sort_index()
    prior = first.groupby(level=[0, 1]).cumsum() - first
    par = pd.DataFrame({"venue_par_prior": div(prior["sum"], prior["count"]), "venue_innings_prior": prior["count"]}).reset_index()
    tot = tot.merge(par, on=["format", "venue", "date_d"], how="left")
    tot["score_to_venue_par"] = div(tot["runs"], tot["venue_par_prior"])
    n = save(tot.drop(columns=["date_d"]), "CRICKET_TEAM_INNINGS")
    b = o.groupby(["competition", "format", "season", "match_id", "start_date", "bowler"], as_index=False)[["runs", "legal_balls", "wickets", "dots"]].sum()
    match = o.groupby("match_id")[["runs", "legal_balls"]].sum()
    b["economy"] = 6 * div(b["runs"], b["legal_balls"])
    b["economy_minus_match_run_rate"] = b["economy"] - b["match_id"].map(6 * match["runs"] / match["legal_balls"])
    b["dot_pct"] = div(b["dots"], b["legal_balls"])
    return dict(CRICKET_TEAM_INNINGS=n, CRICKET_BOWLER_MATCH=save(b, "CRICKET_BOWLER_MATCH"))


# ------------------------------------------------------------------ tennis
def hold_probability(p):
    """Chance of winning a service game when each point is won with probability p (independent points)."""
    q = 1 - p
    return p ** 4 * (1 + 4 * q + 10 * q ** 2) + 20 * p ** 3 * q ** 3 * p ** 2 / (1 - 2 * p * q)


def tennis() -> dict:
    d = read(BULK / "tennis" / "v30.1" / "MATCH_STATS.csv")
    for c in ("serve_pts", "first_in", "first_won", "second_in", "second_won", "bk_pts", "bp_saved", "return_pts",
              "return_pts_won", "bp_converted", "bp_chances", "bp_faced"):
        d[c] = num(d[c])
    d["serve_points_won_pct"] = div(d["first_won"] + d["second_won"], d["serve_pts"])
    d["return_points_won_pct"] = div(d["return_pts_won"], d["return_pts"])
    d["dominance_ratio"] = div(d["return_points_won_pct"], 1 - d["serve_points_won_pct"])
    d["hold_pct_model"] = hold_probability(d["serve_points_won_pct"])
    d["break_pct_model"] = 1 - hold_probability(1 - d["return_points_won_pct"])
    d["bp_converted_minus_rpw"] = div(d["bp_converted"], d["bp_chances"]) - d["return_points_won_pct"]
    d["bp_saved_minus_spw"] = div(d["bp_saved"], d["bp_faced"]) - d["serve_points_won_pct"]
    keep = ["competition", "season", "match_date", "tournament", "round", "surface", "best_of", "player", "opponent", "hand",
            "serve_points_won_pct", "return_points_won_pct", "dominance_ratio", "hold_pct_model", "break_pct_model",
            "bp_converted_minus_rpw", "bp_saved_minus_spw"]
    return dict(TENNIS_PLAYER_MATCH=save(d[keep], "TENNIS_PLAYER_MATCH"))


# ------------------------------------------------------------------ American football
def american_football() -> dict:
    d = read(BULK / "american_football" / "v30.1" / "TEAM_GAME_STATS.csv")
    d["value"] = num(d["value"])
    w = d.dropna(subset=["value"]).pivot_table(index=["competition", "season", "game_id", "team", "opponent"], columns="stat",
                                               values="value", aggfunc="first").reset_index()

    def col(name, other=None):
        s = w[name] if name in w else pd.Series(np.nan, index=w.index)
        return s.fillna(w[other]) if other and other in w else s

    plays, yards = col("plays"), col("total_yards")
    att, pyds = col("pass_att", "sum_players_pass_att"), col("pass_yds", "sum_players_pass_yds")
    ints, tds = col("pass_int", "sum_players_pass_int"), col("sum_players_pass_td")
    w["yards_per_play"] = div(yards, plays)
    w["yards_per_rush"] = div(col("rush_yds", "sum_players_rush_yds"), col("rush_att", "sum_players_rush_att"))
    w["yards_per_pass_att"] = div(pyds, att)
    w["adjusted_yards_per_att"] = div(pyds + 20 * tds - 45 * ints, att)          # AY/A: sack yards are not published
    other = w[["game_id", "team"]].assign(opp_dst_sacks=col("dst_sacks"), opp_turnovers=col("turnovers")).rename(columns={"team": "opponent"})
    w = w.merge(other.drop_duplicates(["game_id", "opponent"]), on=["game_id", "opponent"], how="left")
    w["sack_rate_taken"] = div(w["opp_dst_sacks"], att.values + w["opp_dst_sacks"])
    w["turnover_margin"] = w["opp_turnovers"] - col("turnovers")
    keep = ["competition", "season", "game_id", "team", "opponent", "yards_per_play", "yards_per_rush", "yards_per_pass_att",
            "adjusted_yards_per_att", "sack_rate_taken", "turnover_margin"]
    return dict(FOOTBALL_TEAM_GAME=save(w[keep].dropna(subset=keep[5:], how="all"), "FOOTBALL_TEAM_GAME"))


# ------------------------------------------------------------------ soccer
def soccer() -> dict:
    folder = BULK / "soccer" / "v30.1"
    t = read(folder / "TEAM_MATCH_STATS.csv")
    for c in ("goals", "goals_against", "ht_goals", "penalty_goals"):
        t[c] = num(t[c])
    t["non_penalty_goals"] = t["goals"] - t["penalty_goals"].fillna(0)
    t["first_half_goal_share"] = div(t["ht_goals"], t["goals"])
    e = read(folder / "EVENTS.csv")
    goals = e[e["event_type"].isin(("GOAL", "PENALTY_GOAL", "OWN_GOAL"))].copy()
    goals["late"] = (num(goals["minute"]) >= 75).astype(int)
    side = "side"
    late = goals.groupby(["match_id", side])["late"].sum().rename("goals_75_plus").reset_index()
    t = t.merge(late, on=["match_id", side], how="left")
    listed = set(goals["match_id"])
    t.loc[t["match_id"].isin(listed), "goals_75_plus"] = t.loc[t["match_id"].isin(listed), "goals_75_plus"].fillna(0)
    keep = ["competition", "season", "match_id", "team", "side", "goals", "non_penalty_goals", "first_half_goal_share", "goals_75_plus"]
    return dict(SOCCER_TEAM_GAME=save(t[[c for c in keep if c in t]], "SOCCER_TEAM_GAME"))


# ------------------------------------------------------------------ rugby goal-kicking
def rugby(sport: str, parts: tuple) -> dict:
    """Points had the side kicked at the competition's own earlier rate. parts: (made column, attempts column, points)."""
    folder = BULK / sport / "v30.1"
    t = read(folder / "TEAM_GAME_STATS.csv")
    g = read(folder / "GAMES.csv")[["game_id", "date"]].drop_duplicates("game_id")
    if "date" not in t:
        t = t.merge(g, on="game_id", how="left")
    t["date_d"] = pd.to_datetime(t["date"].str[:10], errors="coerce")
    t["points"] = num(t["points"])
    adj = t["points"].copy()
    usable = t["points"].notna()
    for made, att, value in parts:
        t[made], t[att] = num(t[made]), num(t[att])
        known = t[att].notna() & t[made].notna()
        day = t[known].groupby(["competition", "season", "date_d"])[[made, att]].sum().sort_index()
        prior = day.groupby(level=[0, 1]).cumsum() - day
        rate = div(prior[made], prior[att]).rename(made + "_rate_prior").reset_index()
        t = t.merge(rate, on=["competition", "season", "date_d"], how="left")
        adj = adj - value * t[made] + value * t[att] * t[made + "_rate_prior"]
        usable &= t[made].notna() & t[att].notna()
    t["kicker_adjusted_points"] = adj.where(usable)
    name = sport.upper() + "_TEAM_GAME"
    out = t.loc[t["kicker_adjusted_points"].notna(), ["competition", "season", "date", "game_id", "team", "points", "kicker_adjusted_points"]]
    return {name: save(out, name)}


def main() -> None:
    results = {}
    for sport, cfg in SPORTS.items():
        f = features(games_frame(sport, cfg), cfg)
        results[f"TEAM_GAME_FEATURES_{sport}"] = save(f, f"TEAM_GAME_FEATURES_{sport}")
        print(sport, "features", len(f), flush=True)
    jobs = [basketball, hockey, baseball, cricket, tennis, american_football, soccer,
            lambda: rugby("rugby_league", (("goals", "goal_attempts", 2),)),
            lambda: rugby("rugby_union", (("conversions", "conversion_attempts", 2), ("penalty_goals", "penalty_goal_attempts", 3)))]
    for job in jobs:
        try:
            got = job()
            results.update(got)
            print(got, flush=True)
        except Exception as exc:                  # noqa: BLE001 -- reported, and the other sports still build
            print("FAILED", getattr(job, "__name__", "rugby"), type(exc).__name__, str(exc)[:200], flush=True)
    print("DONE", sum(results.values()), "rows")


if __name__ == "__main__":
    main()
