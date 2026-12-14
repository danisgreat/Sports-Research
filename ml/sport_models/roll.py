"""Carry a fitted T20 snapshot forward with completed innings stored after its data ended. Research only.

A snapshot's team and league form stops at its last training game. ``python -m ml.slate --refresh`` stores later
completed innings, but a stored fit never read them, so a new season was forecast from last season's form. This
module repeats the fitted update rule (``engine.design``) for those innings, in date order, on a copy of the
snapshot: team form, league form and one more reference path per innings, each projected from the form before
it. The coefficients and mixture weights are not refitted and the stored snapshot is not changed.
"""

import copy
import hashlib
import heapq
import json
from datetime import date
from types import SimpleNamespace

from ml import cricket_history

from . import engine
from .data import ROOT

FIELDS = 3  # early wickets, boundary runs and dot balls, as in data.special


def number(text):
    return float(text) if text not in ("", None) else 0.0


def innings(root=ROOT):
    """Normal completed first innings from the stored updates, with the fitted filters. Oldest first."""
    rows = []
    for path in cricket_history.additions(root):
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != path.stem:
            raise ValueError("Changed slate supplement")
        for r in json.loads(raw)["innings"]:
            if (
                r["innings"] != "1"
                or r["format"] != "T20"
                or r["super_over"] != "N"
                or r["balls_per_over"] != "6"
                or r["p1_label"] != "overs 1-6"
                or r["reduced"] != "N"
                or r["result_type"] not in ("win", "tie")
                or not (r["legal_balls"] == "120" or (r["all_out"] == "Y" and int(r["legal_balls"]) < 120))
                or r["p1_runs"] in ("", None)
            ):
                continue
            six, runs = float(r["p1_runs"]), float(r["runs"])
            middle, death, wickets = number(r["p2_runs"]), number(r["p3_runs"]), number(r["p1_wickets"])
            if six + middle + death != runs or not 0 <= wickets <= 10:
                continue
            group = "Cricket/" + r["competition"].split("/", 1)[1]
            day = date.fromisoformat(r["start_date"]).toordinal()
            rows.append(
                SimpleNamespace(
                    group=group, competition=group, day=day, known=day + 1, date=r["start_date"],
                    game_id=str(r["match_id"]), a=r["batting_team"], b=r["bowling_team"], u=six, v=runs,
                    y=[six, wickets, middle, death],
                    fields=[wickets, 4 * number(r["fours"]) + 6 * number(r["sixes"]), number(r["dots"])],
                    file=path.stem,
                )
            )
    keys = [(g.group, g.game_id) for g in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("Repeated stored innings")
    return sorted(rows, key=lambda g: (g.day, g.group, g.game_id))


def forward(blob, day, later=None):
    """A copy of one fitted part with every stored innings played before ``day`` applied. Returns it and a receipt.

    Only innings dated after the snapshot's last game in their competition are applied, so a later rebuild that
    already contains them cannot count them twice."""
    later = innings() if later is None else later
    state = copy.deepcopy(blob["state"])
    archive = dict(blob["archive"])
    pending, used, skipped = [], [], 0

    def flush(limit):
        while pending and pending[0][0] <= limit:
            _, _, g, lg, a, b = heapq.heappop(pending)
            values = [g.v, g.u, g.v - g.u, *g.fields]
            engine.advance(a, values, g, engine.WINDOWS["cricket"], 0.0)
            engine.advance(b, values, g, engine.WINDOWS["cricket"], 0.0)
            engine.advance(lg, [g.u, g.v], g, 200, 0.0)

    ends = {group: lg["last"] for group, lg in blob["state"]["groups"].items()}
    for i, g in enumerate(later):
        if g.group not in ends or g.known > day.toordinal():
            continue
        if g.day <= ends[g.group]:
            skipped += 1
            continue
        flush(g.day)
        teams = state["teams"].setdefault(g.group, {})
        a = teams.setdefault("bat/" + g.a, engine.blank(3 + FIELDS))
        b = teams.setdefault("bowl/" + g.b, engine.blank(3 + FIELDS))
        lg = state["groups"][g.group]
        if g.group in archive and engine.ready(lg, a, b):
            if archive[g.group] is blob["archive"][g.group]:
                held = blob["archive"][g.group]
                archive[g.group] = {"paths": list(held["paths"]), "known": list(held["known"])}
            projected = engine.predict(blob["model"], engine.row("cricket", lg, a, b, g.day, g.group, True))
            archive[g.group]["paths"].append([*map(float, projected), *g.y])
            archive[g.group]["known"].append(g.known)
        heapq.heappush(pending, (g.known, i, g, lg, a, b))
        used.append(g)
    flush(day.toordinal())
    receipt = {
        "innings": len(used),
        "not_after_snapshot": skipped,
        "through": max((g.date for g in used), default=None),
        "by_group": {k: sum(g.group == k for g in used) for k in sorted({g.group for g in used})},
        "files": sorted({g.file for g in used}),
        "coefficients_refitted": False,
    }
    return {**blob, "state": state, "archive": archive}, receipt
