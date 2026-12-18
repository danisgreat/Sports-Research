"""Local inference from refit score models and the retained joint histories."""

import json
import re
from datetime import date
from functools import lru_cache
from itertools import combinations
from types import SimpleNamespace

from ml.boost import FOLDER
from ml.one_chat_ops import _side
from ml.sport_models import engine

from .evaluate import ALIASES, covered, distribution, masks, outcome
from .refit import CUT, ROOT, STORE, sport


@lru_cache(None)
def state(lane, trained=False, reviewed=False, specific=False):
    root, store = ROOT, STORE
    if trained:
        root, store = ROOT / "training", STORE.parent / "training"
    if reviewed:
        root, store = ROOT / "training" / "review", STORE.parent / "review"
    if specific:
        root, store = (
            ROOT / "training" / "review" / "specific",
            STORE.parent / "specific",
        )
    model = json.loads((root / "coefficients" / f"{lane}.json").read_text())
    data = json.loads((store / f"{lane}_state.json").read_text())
    if model["cut"] != str(CUT) or model["lane"] != lane:
        raise ValueError("refit identity or cutoff mismatch")
    return model["model"], data


def query(lane, group, game, day, *, trained=False, reviewed=False, specific=False):
    # The final state is usable only after its availability boundary.
    if day < CUT.toordinal() or (lane == "cricket" and not covered(lane, group, day)):
        return None
    model, data = state(lane, trained, reviewed, specific)
    comp = group.split("|")[0]
    pool, ka, kb = engine.keys(sport(lane), comp, game["home"], game["away"])
    teams = data["teams"].get(pool, {})
    lg = data["groups"].get(group)
    if (
        not lg
        or ka not in teams
        or kb not in teams
        or not engine.ready(lg, teams[ka], teams[kb])
    ):
        return None
    vector = engine.row(
        sport(lane),
        lg,
        teams[ka],
        teams[kb],
        day,
        group,
        game.get("neutral", False) or lane == "tennis",
    )
    return engine.predict(model, vector)


def scope(game):
    name = game["sport"]
    lane = FOLDER[name]
    if lane == "australian_rules":
        lane = "afl"
        name = "Australian Football"
    group = name + "/" + game["competition"]
    group = ALIASES.get(group, group)
    if lane == "tennis" and "|" not in group:
        best = game.get("best_of")
        if not best and group.startswith("Tennis/WTA"):
            best = 3
        if not best:
            raise ValueError("Specify Best of: 3 or 5 for the refit tennis model")
        group += f"|{best}|{game.get('surface', 'Unknown')}"
    if group == "Rugby Union/In Extenso SuperSevens":
        lane = "sevens"
    return lane, group


def predict(
    game, contracts, as_of=None, *, trained=False, reviewed=False, specific=False
):
    from . import selection

    day = min(
        date.fromisoformat(str(v)[:10]) for v in (game["scheduled_start"], as_of) if v
    ).toordinal()
    cutoff = min(CUT.toordinal(), day)
    lane, group = scope(game)
    if (
        lane == "soccer"
        and not covered(lane, group, cutoff)
        and covered("soccer_ft", group, cutoff)
    ):
        lane = "soccer_ft"
    # The first-innings contract itself specifies the conditional batting team.
    # Never infer that choice from the realized batting order in training records.
    subjects = set()
    if lane == "cricket":
        subjects = {
            _side(
                re.split(r"\s+1st Innings", c["request_excerpt"], flags=re.IGNORECASE)[
                    0
                ],
                game["home"],
                game["away"],
            )
            for c in contracts
        }
        if subjects == {"AWAY"}:
            game = {**game, "home": game["away"], "away": game["home"]}
    history_table = None
    if trained:
        from .training.rank import ensemble_table

        history_table = ensemble_table
    if reviewed:
        from .training.review.extract import table

        history_table = table
    if specific:
        from .training.review.specific.extract import table

        history_table = table
    pools = {}
    rows = []
    candidates = []
    for c in contracts:
        key = "corners" if c["family"] == "CORNERS" else lane
        if key == "soccer_ft" and c["family"] == "PERIOD":
            key = "soccer"
        if key not in pools:
            point = (
                None
                if key == "cricket" and len(subjects) != 1
                else query(
                    key,
                    group,
                    game,
                    day,
                    trained=trained,
                    reviewed=reviewed,
                    specific=specific,
                )
            )
            names = (
                (game["home"], game["away"])
                if day == date.fromisoformat(game["scheduled_start"][:10]).toordinal()
                else ("", "")
            )
            pools[key] = distribution(
                key, group, *names, cutoff, query=point, history_table=history_table
            )
        row = {
            **c,
            "p": None,
            "p_push": None,
            "basis": "unavailable for this format or endpoint",
            "bet": "NO BET",
        }
        rows.append(row)
        if pools[key] is None:
            continue
        hist, w, basis = pools[key]
        contract = SimpleNamespace(
            **{**game, **c, "contract": c["request_excerpt"], "subject": ""}
        )
        result = outcome(contract, key, hist)
        if not result:
            continue
        axis, v = result
        win, push = masks(c["side"], float(c["line"] or 0), v)
        if c["family"] == "WINNER" and game["sport"] == "Soccer":
            push[:] = False
        if basis == "TEAM_REPLAY" and day >= CUT.toordinal():
            basis = "TEAM_REFIT"
        row.update(
            p=float(w @ win),
            p_push=float(w @ push),
            basis=f"{basis} | {key} | raw win | as of {date.fromordinal(cutoff)}",
        )
        if not c.get("supplied", True):
            continue
        candidates.append((key, axis, row, win))
    ranked = []
    best = None
    for (k, a, x, h), (j, b, y, t) in combinations(candidates, 2):
        if k != j or a == b:
            continue
        if (
            lane == "cricket"
            and x["period"].split("_OVER_")[0] != y["period"].split("_OVER_")[0]
        ):
            continue
        scores = selection.masses(pools[k][1], h, t)
        if trained or reviewed or specific:
            from .training.rank import attributes

            ranked.append(
                {
                    "first": [x["label"], x["side"]],
                    "second": [y["label"], y["side"]],
                    **scores,
                    **attributes(
                        game["sport"],
                        pools[k][2],
                        a,
                        b,
                        x["side"],
                        y["side"],
                        x["p"],
                        y["p"],
                    ),
                }
            )
            continue
        if best is None or (scores["p_either"], scores["p_both"]) > (
            best["p_either"],
            best["p_both"],
        ):
            best = {
                "first": [x["label"], x["side"]],
                "second": [y["label"], y["side"]],
                **scores,
            }
    if specific:
        from .training.review.specific import model

        return rows, model.live(ranked, date.fromordinal(cutoff))
    if reviewed:
        from .training.review import joint

        return rows, joint.live(ranked, date.fromordinal(cutoff))
    if trained:
        from .training.rank import live

        return rows, live(ranked, date.fromordinal(cutoff))
    return rows, selection.live(best, date.fromordinal(cutoff)) if best else None
