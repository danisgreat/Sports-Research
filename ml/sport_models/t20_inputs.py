"""Research-only T20 fit with two more lagged inputs. Never fill a live card.

The first fit reads a side's batting only from games where it batted first, and knows a side by its name. Two
inputs are added here, each dated before the game it describes:

- form from the second innings: a side's six-over score and scoring pace when it chased, and what the bowling
  side conceded when it defended;
- player strength from each side's last team sheet in the competition: every listed player's earlier T20
  batting and bowling in any competition, measured against that competition's usual rates and shrunk towards
  average. The last sheet is always known before a game, so no confirmed XI is needed.

The fitting method, reference paths and mixture are those of the corrected release. The earlier fit is unchanged.
"""

import argparse
import json
import math
from datetime import date

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from . import chase, corrected, cricket, engine
from .data import CUTOFF, PRIVATE, ROOT, csv
from .refresh import fit as refresh

STORE = PRIVATE / "models/t20-inputs-20261214"
PORTABLE = ROOT / "research/training_releases/t20_inputs_2026_12_14"
REPORT = ROOT / "research/sport_models/t20_inputs_2026_12_14"
NAMES = (
    "chase_six", "chase_pace", "chase_games", "defend_six", "defend_pace", "defend_games",
    "sheet_bat_runs", "sheet_bat_dismissals", "sheet_bat_known",
    "sheet_bowl_runs", "sheet_bowl_wickets", "sheet_bowl_known",
)
WINDOW = 12
MIN_SHEET = 9


def blank():
    return {"league": {}, "batters": {}, "bowlers": {}, "chasing": {}, "defending": {}, "sheets": {}}


def sheet(state, players, role):
    """Weighted strength of one team sheet. Runs and dismissals (or wickets) relative to competition rates."""
    if not players or len(players) < MIN_SHEET:
        return [math.nan] * 3
    table = state["batters" if role == "bat" else "bowlers"]
    rows = np.array([table.get(p, [0.0] * 6) for p in players], float)
    scored, expected, events, expected_events, balls, games = rows.T
    # A batter is weighed by balls faced per innings, a bowler by balls bowled per listed game.
    weight = (balls + 100) / (games + 10) if role == "bat" else balls / (games + 3) + 0.5
    runs = (scored + 80) / (expected + 80)
    rate = (events + 2) / (expected_events + 2)
    total = weight.sum()
    return [float(weight @ runs / total), float(weight @ rate / total), float((balls >= 30).mean())]


def form(state, kind, comp, team):
    n, six, pace = state[kind].get(comp, {}).get(team, [0, None, None])
    return [math.nan if six is None else six, math.nan if pace is None else pace, math.log1p(n)]


def row(state, comp, bat, bowl):
    """The twelve added inputs for one batting side against one bowling side."""
    if "cells" in state:
        from . import t20_scale

        return t20_scale.row(state, comp, bat, bowl)
    sheets = state["sheets"].get(comp, {})
    return [
        *form(state, "chasing", comp, bat),
        *form(state, "defending", comp, bowl),
        *sheet(state, sheets.get(bat), "bat"),
        *sheet(state, sheets.get(bowl), "bowl"),
    ]


def update(state, comp, match):
    """Apply one completed T20 match by the rule of the fit the state belongs to."""
    if "cells" in state:
        from . import t20_scale

        t20_scale.update(state, comp, match)
    else:
        apply(state, comp, match)


def apply(state, comp, match):
    """``match`` holds team sheets, player lines and the chase, if normal."""
    league = state["league"].setdefault(comp, [0.0] * 6)
    runs_rate = (league[0] + 130) / (league[1] + 100)
    out_rate = (league[2] + 5) / (league[1] + 100)
    conceded_rate = (league[3] + 130) / (league[4] + 100)
    wicket_rate = (league[5] + 5) / (league[4] + 100)
    for player, runs, balls, out in match.get("batting", ()):
        s = state["batters"].setdefault(player, [0.0] * 6)
        for k, v in enumerate((runs, balls * runs_rate, out, balls * out_rate, balls, 1.0)):
            s[k] += v
        league[0] += runs
        league[1] += balls
        league[2] += out
    for player, runs, balls, wickets in match.get("bowling", ()):
        s = state["bowlers"].setdefault(player, [0.0] * 6)
        for k, v in enumerate((runs, balls * conceded_rate, wickets, balls * wicket_rate, balls)):
            s[k] += v
        league[3] += runs
        league[4] += balls
        league[5] += wickets
    for team, players in match.get("sheets", {}).items():
        if players:
            state["sheets"].setdefault(comp, {})[team] = list(players)
            for player in players:
                state["bowlers"].setdefault(player, [0.0] * 6)[5] += 1
    if match.get("chase"):
        bat, bowl, six, pace = match["chase"]
        for kind, team in (("chasing", bat), ("defending", bowl)):
            n, old_six, old_pace = state[kind].setdefault(comp, {}).get(team, [0, None, None])
            n += 1
            if six is not None:
                old_six = six if old_six is None else old_six + (six - old_six) / min(WINDOW, n)
            old_pace = pace if old_pace is None else old_pace + (pace - old_pace) / min(WINDOW, n)
            state[kind][comp][team] = [n, old_six, old_pace]


def chase_of(batting_team, bowling_team, runs, balls, six):
    """A normal second innings of at least five overs: sides, six-over score if completed, pace per 120 balls."""
    if not balls or balls < 30:
        return None
    return (batting_team, bowling_team, None if six is None or not np.isfinite(six) else float(six), 120.0 * runs / balls)


def matches(cutoff=CUTOFF):
    """Every stored T20 match known by the cutoff, oldest first, as (day, match id, competition, match)."""
    m = csv(cricket.DIR / "MATCHES.csv")
    m = m.loc[m.format.eq("T20")].copy()
    m["day"] = pd.to_datetime(m.start_date).map(date.toordinal)
    m = m.loc[m.day + 1 <= cutoff.toordinal()]
    m["match_id"] = m.match_id.astype(str)
    normal = set(m.loc[m.method.isna() & m.result.isin(["win", "tie"]) & m.scheduled_overs.eq(20), "match_id"])
    out = {r.match_id: {"sheets": {}, "batting": [], "bowling": []} for r in m.itertuples(index=False)}
    xi = csv(cricket.DIR / "PLAYING_XI.csv")
    xi = xi.loc[xi.role.eq("listed")].dropna(subset=["player_id"])
    for (mid, team), players in xi.groupby([xi.match_id.astype(str), "team"]).player_id.agg(list).items():
        if mid in out:
            out[mid]["sheets"][team] = players
    bat = csv(cricket.DIR / "PLAYER_BATTING.csv")
    bat = bat.loc[bat.format.eq("T20")].dropna(subset=["player_id", "balls", "runs"])
    for mid, player, runs, balls, gone in zip(bat.match_id.astype(str), bat.player_id, bat.runs, bat.balls, bat.dismissed):
        if mid in out:
            out[mid]["batting"].append((player, float(runs), float(balls), float(gone == "Y")))
    bowl = csv(cricket.DIR / "PLAYER_BOWLING.csv")
    bowl = bowl.loc[bowl.format.eq("T20")].dropna(subset=["player_id", "legal_balls", "runs_conceded", "wickets"])
    for mid, player, runs, balls, wickets in zip(
        bowl.match_id.astype(str), bowl.player_id, bowl.runs_conceded, bowl.legal_balls, bowl.wickets
    ):
        if mid in out:
            out[mid]["bowling"].append((player, float(runs), float(balls), float(wickets)))
    inn = csv(cricket.DIR / "INNINGS.csv")
    inn = inn.loc[inn.format.eq("T20") & inn.super_over.eq("N") & inn.innings.eq(2) & inn.balls_per_over.eq(6)]
    for r in inn.itertuples(index=False):
        mid = str(r.match_id)
        if mid in normal:
            out[mid]["chase"] = chase_of(
                r.batting_team, r.bowling_team, r.runs, r.legal_balls, r.p1_runs if r.p1_legal_balls == 36 else None
            )
    m = m.sort_values(["day", "match_id"])
    return [(int(r.day), r.match_id, r.competition, out[r.match_id]) for r in m.itertuples(index=False)]


def extras(d, cutoff=CUTOFF, played=None):
    """Added inputs for both batting orders of every fitted innings, and the state after the last match."""
    played = matches(cutoff) if played is None else played
    index = {g: i for i, g in enumerate(d.game_id)}
    forward = np.full((len(d), len(NAMES)), np.nan)
    reverse = np.full((len(d), len(NAMES)), np.nan)
    state = blank()
    start = 0
    while start < len(played):
        end = start
        while end < len(played) and played[end][0] == played[start][0]:
            end += 1
        # Every game of a day is described before any of that day's results are applied.
        for _, mid, comp, _ in played[start:end]:
            i = index.get(mid)
            if i is not None:
                g = d.iloc[i]
                forward[i] = row(state, comp, g.a, g.b)
                reverse[i] = row(state, comp, g.b, g.a)
        for _, _, comp, match in played[start:end]:
            update(state, comp, match)
        start = end
    return forward, reverse, state


def observations(cutoff=CUTOFF):
    d, x, ok, reverse, ok_reverse, state, y = chase.observations(cutoff)
    forward, back, inputs = extras(d, cutoff)
    return d, np.column_stack([x, forward]), ok, np.column_stack([reverse, back]), ok_reverse, state, inputs, y


def extend(blob, group, bat, bowl, x):
    """Append the added inputs when the fit has them. The earlier fit passes through unchanged."""
    if "inputs" not in blob:
        return x
    return np.r_[x, row(blob["inputs"], group, bat, bowl)]


def build(data=None):
    d, x, ok, _, _, state, inputs, y = observations() if data is None else data
    intl = chase.international(d)
    parts = {}
    for name, mask in (("international", intl), ("domestic", ~intl)):
        comps = set(d.loc[mask, "group"])
        sub = {key: {k: v for k, v in table.items() if k in comps} for key, table in state.items()}
        parts[name] = corrected.build_part("cricket", d.loc[mask].reset_index(drop=True), x[mask], ok[mask], sub, y[mask])
    return {
        "sport": "cricket",
        "through": str(CUTOFF),
        "endpoint": engine.ENDPOINTS["cricket"],
        "added_inputs": list(NAMES),
        "parts": parts,
        "components": list(refresh.NAMES),
        "inputs": inputs,
    }


def reviewed():
    with (REPORT / "models.csv").open(encoding="utf8") as fp:
        table = pd.read_csv(fp)
    return dict(zip(table.model, table.sha256))


def load():
    """The private snapshot when it is the reviewed one, otherwise the published copy."""
    local = STORE / "cricket.json"
    if local.exists():
        raw = local.read_bytes()
        if refresh.hashlib.sha256(raw).hexdigest() != reviewed()["cricket"]:
            raise ValueError("Unexpected T20 inputs snapshot")
        data = json.loads(raw)
    else:
        from ml import model_snapshot

        data = model_snapshot.read(PORTABLE, "cricket")
    if data["sport"] != "cricket" or tuple(data["components"]) != refresh.NAMES or tuple(data["added_inputs"]) != NAMES:
        raise ValueError("Unexpected model structure")
    return data


def model(group):
    """One part of the fit, in the shape the forecasts read, and a digest of the whole fit."""
    return part(load(), group)


def part(data, group):
    from ml.pair_lab import trial

    selected = [p for p in data["parts"].values() if group in p["archive"]]
    if len(selected) != 1:
        raise ValueError("No exact group archive")
    blob = {**selected[0], "through": data["through"], "endpoint": data["endpoint"], "inputs": data["inputs"]}
    return blob, trial.digest(trial.encode(data))


def weights():
    parts = load()["parts"]
    return {True: parts["international"]["weights"], False: parts["domestic"]["weights"]}


def compare(year=2026):
    """Batting-first paths of one year: the earlier fit against this one, game by game, each with its own mixture.

    Mixture weights for this fit are learned on the years from 2024 that precede the scored year."""
    d, x, ok, _, _, _, _, y = observations()
    return scores(d, ok, y, (("earlier", x[:, : -len(NAMES)], chase.weights()), ("added", x, None)), year)


def scores(d, ok, y, fits, year):
    """Every fit is (name, inputs, mixture weights by part, or None to learn them on earlier years)."""
    from ml.pair_lab.mixture import learn
    from ml.pair_lab.train import grade, grid

    intl = chase.international(d)
    day, known = d.day.to_numpy(), d.known.to_numpy()
    blank_rows = np.full(len(d), False)
    rows = []
    for name, x, given in fits:
        pred = chase.projections(d, x, ok, x, blank_rows, y)[0]
        values = np.column_stack([pred, y])
        finite = np.isfinite(pred[:, 0])
        for flag in (True, False):
            def folds(target):
                start = date(target, 1, 1).toordinal()
                for group, ix in d.groupby("group").indices.items():
                    if bool(intl[ix[0]]) != flag:
                        continue
                    past = ix[finite[ix] & (known[ix] <= start)]
                    test = ix[finite[ix] & (day[ix] >= start) & (known[ix] <= date(target + 1, 1, 1).toordinal())]
                    if len(past) >= 80 and len(test):
                        pool = refresh.Paths("cricket", values[past], known[past], start)
                        yield group, test, *grid(pool, values[test], refresh.NAMES)

            if given is not None:
                alpha = np.asarray(given[flag])
            else:
                training = [r for yr in (2024, 2025) if yr < year for r in folds(yr)]
                alpha = learn(*(np.concatenate([r[k] for r in training]) for k in (2, 3)))
            for group, test, p, t in folds(year):
                loss = grade(p @ alpha, t)[0]
                for i, value in zip(test, loss):
                    rows.append({"fit": name, "group": group, "game_id": d.game_id.iloc[i], "day": int(day[i]),
                                 "brier": float(value), "six_error": float(pred[i, 0] - y[i, 0]),
                                 "total_error": float(chase.totals(pred[i]) - y[i, [0, 2, 3]].sum())})
    return pd.DataFrame(rows)


def tables(frame, year):
    from ml.pair_lab.train import interval

    wide = frame.pivot(index=["group", "game_id", "day"], columns="fit", values=["brier", "six_error", "total_error"])
    wide = wide.dropna().reset_index()
    intl = wide["group"].str.endswith("T20I")
    out = []
    for scope, q in (("all", wide), ("international", wide[intl]), ("domestic", wide[~intl])):
        delta = (q["brier"]["added"] - q["brier"]["earlier"]).to_numpy()
        low, high = interval(delta, q["day"].to_numpy())
        out.append({
            "year": year, "scope": scope, "games": len(q),
            "earlier": q["brier"]["earlier"].mean(), "added": q["brier"]["added"].mean(),
            "difference": delta.mean(), "low": low, "high": high,
            **{f"{k}_rmse_{fit}": float(np.sqrt((q[k + "_error"][fit] ** 2).mean()))
               for k in ("six", "total") for fit in ("earlier", "added")},
        })
    groups = wide.groupby("group").apply(
        lambda q: pd.Series({"games": len(q), "earlier": q["brier"]["earlier"].mean(), "added": q["brier"]["added"].mean()}),
        include_groups=False,
    ).reset_index()
    groups.insert(0, "year", year)
    groups["games"] = groups.games.astype(int)
    return pd.DataFrame(out), groups


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("fit", "compare", "export", "verify"))
    args = parser.parse_args()
    with threadpool_limits(1):
        if args.command == "fit":
            if STORE.resolve().is_relative_to(ROOT.resolve()):
                raise ValueError("Private model bundle required")
            STORE.mkdir(parents=True, exist_ok=True)
            corrected.save(STORE / "cricket.json", build())
            print(refresh.digest(STORE / "cricket.json"))
        elif args.command == "compare":
            REPORT.mkdir(parents=True, exist_ok=True)
            results = [tables(compare(year), year) for year in (2025, 2026)]
            chase.publish(REPORT / "first_innings.csv", pd.concat([r[0] for r in results]))
            chase.publish(REPORT / "first_innings_groups.csv", pd.concat([r[1] for r in results]))
            print(pd.concat([r[0] for r in results]).to_string(index=False))
        elif args.command == "export":
            from ml import model_snapshot

            if refresh.digest(STORE / "cricket.json") != reviewed()["cricket"]:
                raise ValueError("Only the reviewed snapshot can be exported")
            print(model_snapshot.export(STORE, PORTABLE, ["cricket"]))
        else:
            from ml import model_snapshot

            print(model_snapshot.verify(PORTABLE), len(load()["inputs"]["batters"]))


if __name__ == "__main__":
    main()
