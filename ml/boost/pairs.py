"""Two-pick probabilities from one shared score distribution, with a track-record correction. No price is read here.

Three numbers are kept apart, because mixing them up is what made earlier outputs look too sure:
  p          the model's own probability for the line (unchanged);
  p_record   the same probability after the correction learned from how past forecasts on the owner's own requested lines
             turned out (one slope on the log odds, fitted on earlier games only);
  range      where p_record would sit if that slope were estimated on other samples of the same size.
The correction reads the model's probability and past results. It never reads a price, and never reads the line itself. It can pull a
probability towards one half. It cannot change which side is ahead.

Pair sums are exact. Simulated draws from a fixed distribution would only repeat these sums with added noise.
"""

import json
import re
from itertools import combinations
from pathlib import Path

import numpy as np

RECORD = json.loads(Path(__file__).with_name("reliability.json").read_text("utf8"))
EPS = 1e-9
MAX_GAP = 0.05  # largest accepted difference between the simulated matches and the single forecast


def shrink(p, slope=None):
    """Track-record version of a probability that already leaves out pushes."""
    b = RECORD["slope"] if slope is None else slope
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return 1 / (1 + np.exp(-b * np.log(p / (1 - p))))


def corrected(p, family, slope=None, push=0.0):
    """Track-record version for one kind of pick, as the chance of a win with a push counted as no win. The record was learned with pushes left out,
    so the correction works on the chance given no push. A winner pick keeps the model's number: the record has only 4 winner lines above 65%, and on
    the rest the correction made no difference, so it says nothing about a heavy favourite."""
    live = max(1 - float(push), EPS)
    return float(p) if family == "WINNER" else float(shrink(min(float(p) / live, 1.0), slope)) * live


def odds_ratio(p1, p2, both, floor=1e-4):
    """Strength of the link between two picks, free of how likely each one is."""
    a, b, c, d = (max(v, floor) for v in (both, p1 - both, p2 - both, 1 - p1 - p2 + both))
    return a * d / (b * c)


def both_from(p1, p2, ratio):
    """Chance that both win, for two single chances and a link strength (Plackett 1965)."""
    if abs(ratio - 1) < 1e-7:
        return p1 * p2
    s = 1 + (p1 + p2) * (ratio - 1)
    out = (s - np.sqrt(max(s * s - 4 * ratio * (ratio - 1) * p1 * p2, 0.0))) / (2 * (ratio - 1))
    return float(np.clip(out, max(0.0, p1 + p2 - 1), min(p1, p2)))


def measure(contract, game, joint):
    """(name of the score measure, its value for each outcome), or None if this joint cannot price the contract."""
    fam, period = contract["family"], str(contract.get("period") or "").upper()
    x = {k: np.asarray(v, float) for k, v in (joint.get("extra") or {}).items()}
    h, a = np.asarray(joint["home"], float), np.asarray(joint["away"], float)
    sport = game["sport"]
    if sport == "Cricket":  # every line is on the named side's own innings, whichever half of the match it bats in
        m = re.fullmatch(r"FIRST_INNINGS_(.+?)(?:_OVER_(\d+)|_BALL_(\d+))?", period)
        words = lambda t: set(re.findall(r"[A-Z0-9]+", str(t).upper()))  # noqa: E731
        side = [k for k in ("home", "away") if m and words(m[1].replace("_", " ")) <= words(game[k])]
        if len(side) != 1:
            return None
        if fam == "TEAM_TOTAL":
            return f"{side[0]}_innings", h if side[0] == "home" else a
        key = f"{side[0]}_over{m[2]}" if m[2] else f"{side[0]}_ball{m[3]}"
        return (key, x[key]) if fam == "PERIOD" and key in x else None
    if fam == "CORNERS":
        return ("CORNERS", x["corners"]) if "corners" in x else None
    if fam == "PERIOD" or "HALF" in period:
        if fam in ("PERIOD", "TOTAL") and "FIRST_HALF" in period and {"fh_home", "fh_away"} <= set(x):
            return "HALF_TOTAL", x["fh_home"] + x["fh_away"]
        return None
    if fam == "TEAM_TOTAL":
        who = str(contract.get("subject") or "")
        return {game["home"]: ("HOME_TOTAL", h), game["away"]: ("AWAY_TOTAL", a)}.get(who)
    if fam == "TOTAL":
        return "TOTAL", h + a
    if fam == "WINNER":
        if "home_win" in x:
            return "WINNER", x["home_win"] - 0.5
        return "MARGIN", h - a
    if fam == "HANDICAP":
        return "MARGIN", h - a
    return None


def win_push(contract, game, value):
    side, line = contract["side"], float(contract.get("line") or 0)
    z = {"HOME": value + line, "AWAY": line - value, "OVER": value - line, "UNDER": line - value}[side]
    win, push = z > 0, np.abs(z) < 1e-9
    if contract["family"] == "WINNER" and game["sport"] == "Soccer":
        push = np.zeros_like(push)  # a draw loses a three-way winner pick
    return win, push


def combine(p1, p2, both, slope=None, families=("", ""), pushes=(0.0, 0.0)):
    """Track-record chances of at least one win and of both, from raw chances where a push counts as no win."""
    ratio = odds_ratio(p1, p2, both)
    q1, q2 = (corrected(p, f, slope, u) for p, f, u in zip((p1, p2), families, pushes))
    b = both_from(q1, q2, ratio)
    return {"either": q1 + q2 - b, "both": b, "first": q1, "second": q2}


def linked(a, b):
    """Two picks on the same score measure are not a pair (the owner's rule: two different measures)."""
    return a == b or {a, b} == {"MARGIN", "WINNER"}


def best_pair(game, rows, joint, count=1, *, raw=False, allow_record=True):
    """Supplied picks on two different measures, ranked by the track-record chance that at least one wins."""
    if not joint:
        return []
    w = np.asarray(joint["w"], float)
    if len(w) == 0 or not np.isfinite(w).all() or (w < 0).any() or abs(w.sum() - 1) > 1e-6:
        raise ValueError("joint weights must be non-negative and sum to 1")
    legs = []
    for r in rows:
        if not r.get("supplied", True) or r.get("p") is None:
            continue
        m = measure(r, game, joint)
        if m is None:
            continue
        win, push = win_push(r, game, m[1])
        # The single forecast is the reference. The joint supplies only the link between picks.
        single = float(r["p"])
        tie = r.get("p_push")
        legs.append((r, m[0], win, float(w @ win), single, float(w @ push) if tie is None else float(tie)))
    out = []
    for (r, m, i, pi, si, ui), (t, n, j, pj, sj, uj) in combinations(legs, 2):
        if linked(m, n):
            continue
        if max(abs(pi - si), abs(pj - sj)) > MAX_GAP:
            continue  # the simulated matches do not describe this forecast, so the link between the picks is not known
        both = both_from(si, sj, odds_ratio(pi, pj, float(w @ (i & j))))
        kinds = (r["family"], t["family"])
        adjusted = {}
        if allow_record:
            mid = combine(si, sj, both, None, kinds, (ui, uj))
            ends = [combine(si, sj, both, s, kinds, (ui, uj))["either"] for s in RECORD["slope_range"]]
            adjusted = dict(record_either=mid["either"], record_both=mid["both"],
                            record_range=[min(ends), max(ends)])
        out.append(
            {
                "first": [r["label"], r["side"]],
                "second": [t["label"], t["side"]],
                "p_either": si + sj - both,
                "p_both": both,
                **adjusted,
                "coin_flip_either": 1 - both_from(0.5, 0.5, odds_ratio(si, sj, both)),
                "joint_gap": max(abs(pi - si), abs(pj - sj)),
            }
        )
    prefix = "p_" if raw or not allow_record else "record_"
    out.sort(key=lambda x: (-x[prefix + "either"], -x[prefix + "both"], x["first"], x["second"]))
    return out[:count]
