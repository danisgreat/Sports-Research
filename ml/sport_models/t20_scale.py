"""Research-only T20 fit with every player on one scale across competitions and opponents. Never fill a live card.

``t20_inputs`` measures a player against the usual rate of the competition the runs were made in, so the best
players of a weak competition are rated like the best of a strong one, and runs against a weak national side count
like runs against a strong one. Here a player's rate and the ease of scoring in each setting are solved together:

    runs = usual runs x player's rate x ease of the setting

A setting is a competition, or one opponent within an international competition. Players who appear in more than
one setting tie the scale together. The same is done for dismissals, runs conceded and wickets. The other inputs,
the fitting method, the reference paths and the mixture are those of ``t20_inputs``, which is unchanged.

Held-out games showed a gain for internationals and none for domestic leagues, so forecasts use this fit for
internationals and keep ``t20_inputs`` for leagues (``chase.latest``).
"""

import argparse
import json
import math

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from . import chase, corrected, cricket, engine, t20_inputs
from .data import CUTOFF, PRIVATE, ROOT, csv
from .refresh import fit as refresh

STORE = PRIVATE / "models/t20-scale-20261215"
PORTABLE = ROOT / "research/training_releases/t20_scale_2026_12_15"
REPORT = ROOT / "research/sport_models/t20_scale_2026_12_15"
PLAYER = (20.0, 0.5)  # prior weight of an average player: runs, then dismissals or wickets
SETTING = (300.0, 10.0)  # the same for a setting
ROUNDS = 25
EVERY = 30  # days between solutions


def blank():
    return {**t20_inputs.blank(), "cells": {"bat": {}, "bowl": {}}, "scale": [{}, {}, {}, {}], "solved": 0}


def setting(comp, opponent):
    return comp + "/" + opponent if comp.endswith("T20I") and opponent else comp


def ease(table, seen, usual, player, unit):
    """The ease of every setting, with player rates and settings solved in turn."""
    people, units, p, u, R, E = {}, {}, [], [], [], []
    for name, cells in table.items():
        i = people.setdefault(name, len(people))
        for key, cell in cells.items():
            p.append(i)
            u.append(units.setdefault(key, len(units)))
            R.append(cell[seen])
            E.append(cell[usual])
    if not p:
        return {}
    p, u, R, E = np.array(p), np.array(u), np.array(R), np.array(E)
    by_player, by_unit, g = np.bincount(p, R), np.bincount(u, R), np.ones(len(units))
    for _ in range(ROUNDS):
        rate = (by_player + player) / (np.bincount(p, E * g[u]) + player)
        g = (by_unit + unit) / (np.bincount(u, E * rate[p]) + unit)
    return dict(zip(units, np.round(g, 6).tolist()))


def solve(state, day):
    cells = state["cells"]
    state["scale"] = [
        ease(cells[kind], k, k + 1, PLAYER[k // 2], SETTING[k // 2]) for kind in ("bat", "bowl") for k in (0, 2)
    ]
    state["solved"] = int(day)


def rating(cells, scale):
    """Runs and dismissals (or wickets) against an average player in the same settings."""
    out = []
    for k, g in zip((0, 2), scale):
        seen = sum(c[k] for c in cells.values())
        usual = sum(c[k + 1] * g.get(u, 1.0) for u, c in cells.items())
        out.append((seen + PLAYER[k // 2]) / (usual + PLAYER[k // 2]))
    return out


def sheet(state, players, role):
    if not players or len(players) < t20_inputs.MIN_SHEET:
        return [math.nan] * 3
    record = state["batters" if role == "bat" else "bowlers"]
    scale = state["scale"][:2] if role == "bat" else state["scale"][2:]
    balls, games = np.array([record.get(p, [0.0] * 6)[4:6] for p in players], float).T
    weight = (balls + 100) / (games + 10) if role == "bat" else balls / (games + 3) + 0.5
    rates = np.array([rating(state["cells"][role].get(p, {}), scale) for p in players])
    return [*map(float, weight @ rates / weight.sum()), float((balls >= 30).mean())]


def row(state, comp, bat, bowl):
    """The twelve inputs of ``t20_inputs`` with the team-sheet strengths on the common scale."""
    sheets = state["sheets"].get(comp, {})
    return [
        *t20_inputs.form(state, "chasing", comp, bat),
        *t20_inputs.form(state, "defending", comp, bowl),
        *sheet(state, sheets.get(bat), "bat"),
        *sheet(state, sheets.get(bowl), "bowl"),
    ]


def update(state, comp, match):
    """Record one match by setting, then apply the earlier update. Setting eases change only in ``solve``."""
    league = state["league"].get(comp, [0.0] * 6)
    usual = {
        "bat": ((league[0] + 130) / (league[1] + 100), (league[2] + 5) / (league[1] + 100)),
        "bowl": ((league[3] + 130) / (league[4] + 100), (league[5] + 5) / (league[4] + 100)),
    }
    sides = match.get("sheets", {})
    versus = match.get("versus") or {
        p: other for team, names in sides.items() for other in sides if other != team for p in names
    }
    for kind, lines in (("bat", match.get("batting", ())), ("bowl", match.get("bowling", ()))):
        runs_rate, event_rate = usual[kind]
        for player, runs, balls, events in lines:
            unit = setting(comp, versus.get(player))
            cell = state["cells"][kind].setdefault(player, {}).setdefault(unit, [0.0] * 4)
            for k, v in enumerate((runs, balls * runs_rate, events, balls * event_rate)):
                cell[k] += v
    t20_inputs.apply(state, comp, match)


def matches(cutoff=CUTOFF):
    """``t20_inputs.matches`` with each player's opponent, from the score rows themselves."""
    played = t20_inputs.matches(cutoff)
    versus = {}
    for name in ("PLAYER_BATTING", "PLAYER_BOWLING"):
        t = csv(cricket.DIR / (name + ".csv"))
        t = t.loc[t.format.eq("T20")].dropna(subset=["player_id", "opponent"])
        for mid, player, opponent in zip(t.match_id.astype(str), t.player_id, t.opponent):
            versus.setdefault(mid, {})[player] = opponent
    return [(day, mid, comp, {**match, "versus": versus.get(mid, {})}) for day, mid, comp, match in played]


def extras(d, cutoff=CUTOFF, played=None):
    """Inputs for both batting orders of every fitted innings, and the state after the last match."""
    played = matches(cutoff) if played is None else played
    index = {g: i for i, g in enumerate(d.game_id)}
    forward = np.full((len(d), len(t20_inputs.NAMES)), np.nan)
    reverse = forward.copy()
    state, start = blank(), 0
    while start < len(played):
        day, end = played[start][0], start
        while end < len(played) and played[end][0] == day:
            end += 1
        if day - state["solved"] >= EVERY:
            solve(state, day)
        # Every game of a day is described before any of that day's results are applied.
        for _, mid, comp, _ in played[start:end]:
            i = index.get(mid)
            if i is not None:
                g = d.iloc[i]
                forward[i], reverse[i] = row(state, comp, g.a, g.b), row(state, comp, g.b, g.a)
        for _, _, comp, match in played[start:end]:
            update(state, comp, match)
        start = end
    solve(state, cutoff.toordinal())
    for table in state["cells"].values():  # three decimals are ample and keep the published file small
        for cells in table.values():
            for unit, cell in cells.items():
                cells[unit] = [round(v, 3) for v in cell]
    return forward, reverse, state


def observations(cutoff=CUTOFF):
    d, x, ok, reverse, ok_reverse, state, y = chase.observations(cutoff)
    forward, back, inputs = extras(d, cutoff)
    return d, np.column_stack([x, forward]), ok, np.column_stack([reverse, back]), ok_reverse, state, inputs, y


def build():
    return t20_inputs.build(observations())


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
            raise ValueError("Unexpected T20 scale snapshot")
        data = json.loads(raw)
    else:
        from ml import model_snapshot

        data = model_snapshot.read(PORTABLE, "cricket")
    if (
        data["sport"] != "cricket"
        or tuple(data["components"]) != refresh.NAMES
        or tuple(data["added_inputs"]) != t20_inputs.NAMES
        or "cells" not in data["inputs"]
    ):
        raise ValueError("Unexpected model structure")
    return data


def model(group):
    return t20_inputs.part(load(), group)


def weights():
    parts = load()["parts"]
    return {True: parts["international"]["weights"], False: parts["domestic"]["weights"]}


def compare(year, new=None, old=None):
    """Batting-first paths of one year against ``t20_inputs``. Both learn their mixture on earlier years."""
    new = observations() if new is None else new
    old = t20_inputs.observations() if old is None else old
    if not np.array_equal(new[0].game_id, old[0].game_id):
        raise ValueError("The two fits cover different innings")
    d, x, ok, y = new[0], new[1], new[2], new[-1]
    return t20_inputs.scores(d, ok, y, (("earlier", old[1], None), ("added", x, None)), year)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("fit", "compare", "study", "export", "verify"))
    args = parser.parse_args()
    with threadpool_limits(1):
        if args.command == "fit":
            STORE.mkdir(parents=True, exist_ok=True)
            corrected.save(STORE / "cricket.json", build())
            print(refresh.digest(STORE / "cricket.json"))
        elif args.command == "compare":
            REPORT.mkdir(parents=True, exist_ok=True)
            new, old = observations(), t20_inputs.observations()
            results = [t20_inputs.tables(compare(year, new, old), year) for year in (2025, 2026)]
            chase.publish(REPORT / "first_innings.csv", pd.concat([r[0] for r in results]))
            chase.publish(REPORT / "first_innings_groups.csv", pd.concat([r[1] for r in results]))
            print(pd.concat([r[0] for r in results]).to_string(index=False))
        elif args.command == "study":
            print(chase.run(REPORT, "scale").to_string(index=False))
        elif args.command == "export":
            from ml import model_snapshot

            if refresh.digest(STORE / "cricket.json") != reviewed()["cricket"]:
                raise ValueError("Only the reviewed snapshot can be exported")
            print(model_snapshot.export(STORE, PORTABLE, ["cricket"]))
        else:
            from ml import model_snapshot

            print(model_snapshot.verify(PORTABLE), engine.ENDPOINTS["cricket"])


if __name__ == "__main__":
    main()
