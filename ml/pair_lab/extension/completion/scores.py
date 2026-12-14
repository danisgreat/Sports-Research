"""Use recorded scores only, with a sport-specific period reconciliation."""

import csv
import io
import re
from datetime import date
from time import strptime

from .match import dump, row


def pair(s):
    m = re.fullmatch(r"(\d{1,3}):(\d{1,3})", s or "")
    if m:
        return (int(m[1]), int(m[2]))


def valid_sets(sets, score, short=False):
    if (
        not sets
        or not score
        or min(score) < 0
        or max(score) not in (2, 3)
        or sum(score) != len(sets)
    ):
        return False
    wins = [0, 0]
    for j, t in enumerate(sets):
        if not t or max(wins) >= max(score):
            return False
        a, b = sorted(t)
        if short:
            if b != 4 or a >= 4:
                return False
        elif not (
            (b == 6 and a <= 4)
            or (b == 7 and a in (5, 6))
            or (j == len(sets) - 1 and (b >= 8 and b - a == 2 or b == 10 and a <= 8))
        ):
            return False
        wins[int(t[1] > t[0])] += 1
    return tuple(wins) == score


def observations(raw, sp, k, item, y):
    for n, r in enumerate(
        csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";"), 2
    ):
        try:
            day = date(*strptime(r["Event date"], "%d.%m.%Y")[:3])
        except ValueError:
            continue
        if day.year != y:
            continue
        extra = {}
        phase = (
            "preseason"
            if "preseason" in item
            else "summer_league"
            if "summer-league" in item
            else "unclassified"
        )
        if sp == "Basketball":
            if k == 8 and day < date(2016, 9, 22):
                continue
            if k == 12 and day < date(2016, 9, 1):
                continue
            if k == 3 and not date(2019, 8, 31) <= day <= date(2019, 9, 15):
                continue
            if k == 20 and y not in (2015, 2017, 2021):
                continue
            keys = [f"Period {i}" for i in range(1, 6)]
            basis = "final"
            target = pair(r["Final score"])
            required = 4
        elif sp == "Tennis":
            keys = [f"Set {i}" for i in range(1, 6)]
            target = pair(r["Match result (sets)"])
            basis = "sets"
            required = 2
        else:
            keys = (
                ["1st half", "2nd half"]
                if sp == "Soccer"
                else ["1st period", "2nd period", "3rd period"]
            )
            basis = "regulation"
            required = len(keys)
            target = pair(r["Score (regular time)"])
            extra["tiebreak"] = dump(
                {
                    v: r[v]
                    for v in ("Extra time", "Penalties", "Overtime", "Shootout")
                    if r.get(v)
                }
            )
        vs = [pair(r[key]) for key in keys if r[key]]
        if (
            not target
            or not all(vs)
            or len(vs) < required
            or not all(r[key] for key in keys[: len(vs)])
        ):
            continue
        if sp == "Tennis":
            a, b = r["Player 1"], r["Player 2"]
            if not valid_sets(vs, target, k == 14):
                continue
        else:
            a, b = r["Home team"], r["Away team"]
            if tuple(map(sum, zip(*vs))) != target:
                continue
            if sp == "Basketball":
                if min(target) < 25 or target[0] == target[1]:
                    continue
                if len(vs) == 5 and len(set(map(sum, zip(*vs[:4])))) != 1:
                    continue
        yield row(
            sp,
            k,
            item,
            day,
            a,
            b,
            *target,
            score_basis=basis,
            periods=dump(vs),
            phase=phase,
            start_utc=r["Event time (UTC)"],
            source_line=n,
            stage=r["Tournament"],
            **extra,
        )
