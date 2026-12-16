"""Research-only T20 forecasts for a side batting second, or before the toss. Never fill a live card.

The first-innings model answers "this side bats first". A request names a side, not an order, so the same
market also needs the side's innings when it chases: the powerplay is unaffected by the target, but the
innings ends when the target is passed. This module draws the opponent's first innings and the side's own
innings from the existing score paths and stops the chase at the target. Before the toss the two orders are
mixed equally. Every feature is lagged by date and the batting-first fit is not changed.
"""

import argparse
import heapq
import json
import math
from datetime import date

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm
from threadpoolctl import threadpool_limits

from . import cricket, engine
from .data import CUTOFF, ROOT, csv, load
from .refresh import fit as refresh

REPORT = ROOT / "research/sport_models/batting_order_2026_12_14"
BINS = 5
ORDERS = ("first", "second", "unknown")


def second_innings():
    """One row per normal T20 chase: powerplay runs, final runs and whether the innings reached its end."""
    inn = csv(cricket.DIR / "INNINGS.csv")
    inn = inn.loc[inn.innings.eq(2) & inn.format.eq("T20") & inn.super_over.eq("N") & inn.balls_per_over.eq(6)]
    m = csv(cricket.DIR / "MATCHES.csv")
    m = m.loc[m.method.isna() & m.result.isin(["win", "tie"]), ["match_id"]]
    s = inn.merge(m, on="match_id", validate="one_to_one")
    out = pd.DataFrame(
        {
            "game_id": s.match_id.astype(str),
            "chaser": s.batting_team,
            "s_six": s.p1_runs.where(s.p1_legal_balls.eq(36)),
            "s_total": s.runs,
            "s_balls": s.legal_balls,
            "s_out": s.all_out.eq("Y"),
        }
    )
    if out.game_id.duplicated().any():
        raise ValueError("Repeated chase")
    return out


def both_rows(d, fields):
    """Repeat engine.design for T20 and add the reversed order from the same earlier state."""
    state = {"teams": {}, "groups": {}}
    pending, forward, reverse, ok_forward, ok_reverse = [], [], [], [], []
    n = 3 + len(fields)

    def flush(day):
        while pending and pending[0][0] <= day:
            _, _, g, lg, a, b = heapq.heappop(pending)
            values = [g.v, g.u, g.v - g.u, *[getattr(g, "a_" + k) for k in fields]]
            engine.advance(a, values, g, engine.WINDOWS["cricket"], 0.0)
            engine.advance(b, values, g, engine.WINDOWS["cricket"], 0.0)
            engine.advance(lg, [g.u, g.v], g, 200, 0.0)

    for i, g in enumerate(d.itertuples(index=False)):
        flush(g.day)
        teams = state["teams"].setdefault(g.competition, {})
        a = teams.setdefault("bat/" + g.a, engine.blank(n))
        b = teams.setdefault("bowl/" + g.b, engine.blank(n))
        lg = state["groups"].setdefault(g.group, engine.blank(2))
        forward.append(engine.row("cricket", lg, a, b, g.day, g.group, g.neutral))
        ok_forward.append(engine.ready(lg, a, b))
        # The chasing side's batting record and the first side's bowling record. Never created here.
        ra = teams.get("bat/" + g.b, engine.blank(n))
        rb = teams.get("bowl/" + g.a, engine.blank(n))
        reverse.append(engine.row("cricket", lg, ra, rb, g.day, g.group, g.neutral))
        ok_reverse.append(engine.ready(lg, ra, rb))
        heapq.heappush(pending, (g.known, i, g, lg, a, b))
    return (np.asarray(forward, float), np.asarray(ok_forward), np.asarray(reverse, float), np.asarray(ok_reverse))


def source(inputs):
    """The module behind a fit with added inputs: ``t20_scale`` for "scale", otherwise ``t20_inputs``."""
    from . import t20_inputs, t20_scale

    return t20_scale if inputs == "scale" else t20_inputs


def observations(cutoff=CUTOFF, inputs=False):
    """``inputs`` (True or "scale") appends the added inputs of one later fit to both batting orders."""
    if inputs:
        d, x, ok, reverse, ready_reverse, state, _, y = source(inputs).observations(cutoff)
        return d, x, ok, reverse, ready_reverse, state, y
    d, x, ok, state, y = cricket.observations(cutoff)
    _, fields = load("cricket", cutoff)
    forward, ready, reverse, ready_reverse = both_rows(d, fields)
    if not np.array_equal(forward, x, equal_nan=True) or not np.array_equal(ready, ok):
        raise ValueError("Reversed rows no longer share the fitted design")
    d = d.merge(second_innings(), on="game_id", how="left", validate="one_to_one")
    if not (d.chaser.isna() | d.chaser.eq(d.b)).all():
        raise ValueError("Chasing side differs from the bowling side")
    target = d.v + 1
    won = d.s_total.ge(target)
    d["s_done"] = d.s_total.notna() & (won | d.s_balls.eq(120) | d.s_out)
    d["s_won"] = won
    # A winning hit can pass the target by up to five.
    if (d.s_total - target)[d.s_done & won].gt(5).any():
        raise ValueError("Impossible winning total")
    return d, x, ok, reverse, ready_reverse, state, y


def international(d):
    return d.group.str.endswith("T20I").to_numpy()


def projections(d, x, ok, reverse, ok_reverse, y):
    """Yearly forward fits, as in the corrected release, applied to both batting orders."""
    day, known = d.day.to_numpy(), d.known.to_numpy()
    first = np.full(y.shape, np.nan)
    second = np.full(y.shape, np.nan)
    for flag in (True, False):
        part = international(d) == flag
        for year in range(2023, 2027):
            start = date(year, 1, 1).toordinal()
            train = part & ok & (known <= start)
            test = part & (day >= start) & (day < date(year + 1, 1, 1).toordinal())
            if train.sum() < 100 or not test.any():
                continue
            model = refresh.fit("cricket", x[train], y[train], known[train], start)
            first[test & ok] = engine.predict(model, x[test & ok])
            second[test & ok_reverse] = engine.predict(model, reverse[test & ok_reverse])
    return first, second


def totals(q):
    return q[..., 0] + q[..., 2] + q[..., 3]


def law(d, first, second, rows, six_carry=False):
    """Second-innings shifts from earlier chases. A censored normal fit: a won chase only bounds the total.

    With ``six_carry`` the six-over shift also moves with the first innings' surprise: a side chasing a bigger
    target than projected scores faster early (Davis, Perera and Swartz 2015 tie chase aggression to the target)."""
    use = rows & d.s_done.to_numpy() & np.isfinite(first[:, 0]) & np.isfinite(second[:, 0])
    six = use & d.s_six.notna().to_numpy()
    if use.sum() < 200:
        raise ValueError("Too few earlier chases")
    target = d.v.to_numpy()[use] + 1
    seen = d.s_total.to_numpy()[use]
    won = d.s_won.to_numpy()[use]
    base = totals(second[use])
    surprise = d.v.to_numpy()[use] - totals(first[use])

    def loss(p):
        mean = base + p[0] + p[1] * surprise
        sd = math.exp(p[2])
        open_ = norm.logpdf(seen, mean, sd)
        closed = norm.logsf(target - 0.5, mean, sd)
        return -np.where(won, closed, open_).sum()

    opt = minimize(loss, [0.0, 0.0, math.log(30)], method="Nelder-Mead", options={"xatol": 1e-4, "fatol": 1e-6})
    if not opt.success:
        raise ValueError(opt.message)
    over = (seen - target)[won].astype(int)
    gap = d.s_six.to_numpy()[six] - second[six, 0]
    early = [float(gap.mean()), 0.0]
    if six_carry:
        design = np.column_stack([np.ones(six.sum()), d.v.to_numpy()[six] - totals(first[six])])
        early = np.linalg.lstsq(design, gap, rcond=None)[0].tolist()
    return {
        "chases": int(use.sum()),
        "six_shift": early[0],
        "six_carry": early[1],
        "total_shift": float(opt.x[0]),
        "carry": float(opt.x[1]),
        "sd": float(math.exp(opt.x[2])),
        "overshoot": (np.bincount(over, minlength=6) / len(over)).tolist(),
    }


ZERO = {"six_shift": 0.0, "total_shift": 0.0, "carry": 0.0, "overshoot": [1.0, 0, 0, 0, 0, 0]}


def sign_mass(values, line):
    return np.sign(values - line).astype(int) + 1


def first_mass(w, values, six, twenty):
    """Loss, push and win mass for the powerplay (rows) and the innings (columns), batting first."""
    return np.bincount(3 * sign_mass(values[:, 0], six) + sign_mass(values[:, 1], twenty), weights=w, minlength=9).reshape(3, 3)


def second_mass(w_first, w_second, values, first_mean, six, twenty, rule, bins=BINS):
    """The same nine cells when the side chases a target drawn from the opponent's first innings.

    ``values`` holds the reference paths' powerplay and innings runs. ``first_mean`` is the opponent's projected
    first-innings total: a first innings above it carries part of the surprise into the chase (same pitch)."""
    runs = values[:, 1]
    order = np.argsort(runs, kind="stable")
    edges = np.searchsorted(np.cumsum(w_first[order]), np.linspace(0, 1, bins + 1)[1:-1])
    out = np.zeros((3, 3))
    extra = np.asarray(rule["overshoot"], float)
    for chunk in np.split(order, edges) if bins > 1 else [order]:
        share = w_first[chunk].sum()
        if share <= 0:
            continue
        target = runs[chunk] + 1
        mass = w_first[chunk] / share
        sort = np.argsort(target, kind="stable")
        target, cumulative = target[sort], np.cumsum(mass[sort])

        def reached(x):
            # P(target <= x): the chase needs at most x runs.
            ix = np.searchsorted(target, x, side="right")
            return np.where(ix > 0, cumulative[np.maximum(ix - 1, 0)], 0.0)

        surprise = float(mass @ runs[chunk]) - first_mean
        potential = runs + round(rule["total_shift"] + rule["carry"] * surprise)
        early = values[:, 0] + round(rule["six_shift"] + rule.get("six_carry", 0.0) * surprise)
        done = reached(potential)
        above = (potential > twenty) * (1 - done)
        level = (potential == twenty) * (1 - done)
        for o, share_o in enumerate(extra):
            if share_o:
                # A won chase finishes on target + o. Runs are whole, so only a whole line can be matched.
                cut = reached(np.minimum(potential, twenty - o))
                above += share_o * np.maximum(done - cut, 0)
                if float(twenty).is_integer():
                    level += share_o * (cut - reached(np.minimum(potential, twenty - o - 1)))
        cells = np.column_stack([1 - above - level, level, above])
        row = sign_mass(early, six)
        for k in range(3):
            out[k] += share * (w_second[row == k] @ cells[row == k])
    if not np.isclose(out.sum(), 1, atol=1e-9) or (out < -1e-12).any():
        raise ValueError("Invalid chase distribution")
    return out.clip(0)


def mass(order, w_first, w_second, values, first_mean, six, twenty, rule):
    """``w_second`` always weighs the named side's own paths; ``w_first`` the opponent's first innings."""
    if order not in ORDERS:
        raise ValueError("Order is first, second or unknown")
    if order == "first":
        return first_mass(w_second, values, six, twenty)
    chase = second_mass(w_first, w_second, values, first_mean, six, twenty, rule)
    if order == "second":
        return chase
    return 0.5 * first_mass(w_second, values, six, twenty) + 0.5 * chase


def quadrants(m):
    """Under/under, under/over, over/under, over/over. Half-run lines cannot push."""
    return np.array([m[0, 0], m[0, 2], m[2, 0], m[2, 2]])


def weights(inputs=False):
    """Mixture weights of the reviewed corrected fit, by part, or of the fit with added inputs."""
    if inputs:
        return source(inputs).weights()
    from ml import model_snapshot

    from . import corrected

    parts = model_snapshot.read(corrected.PORTABLE, "cricket")["parts"]
    return {True: parts["international"]["weights"], False: parts["domestic"]["weights"]}


def lines(values):
    return [
        (a, b)
        for a in np.floor(np.quantile(values[:, 0], [0.25, 0.5, 0.75])) + 0.5
        for b in np.floor(np.quantile(values[:, 1], [0.25, 0.5, 0.75])) + 0.5
    ]


def study(year, alpha=None, *, bins=BINS, inputs=False):
    """Score every chase of one calendar year from reference paths and shifts dated before it."""
    alpha = alpha or weights(inputs)
    d, x, ok, reverse, ok_reverse, _, y = observations(inputs=inputs)
    first, second = projections(d, x, ok, reverse, ok_reverse, y)
    start = date(year, 1, 1).toordinal()
    day, known = d.day.to_numpy(), d.known.to_numpy()
    past = (known <= start) & np.isfinite(first[:, 0])
    intl = international(d)
    rules = {flag: law(d, first, second, past & (intl == flag), bool(inputs)) for flag in (True, False)}
    played = d.s_done.to_numpy() & d.s_six.notna().to_numpy()
    rows = []
    for group, ix in d.groupby("group").indices.items():
        ref = ix[past[ix]]
        test = ix[
            (day[ix] >= start)
            & (known[ix] <= date(year + 1, 1, 1).toordinal())
            & np.isfinite(first[ix, 0])
            & np.isfinite(second[ix, 0])
            & played[ix]
        ]
        chased = d.iloc[ref[played[ref]]][["s_six", "s_total"]].to_numpy(float)
        if len(ref) < 80 or len(chased) < 60 or not len(test):
            continue
        flag = bool(intl[ix[0]])
        rule = rules[flag]
        pool = refresh.Paths("cricket", np.column_stack([first[ref], y[ref]]), known[ref], start)
        v = pool.values
        both = np.vstack([v, chased])
        even = {len(a): np.full(len(a), 1 / len(a)) for a in (chased, both)}
        for i in test:
            g = d.iloc[i]
            # Each side's own paths as if it batted first against the other.
            w = {"a": pool.weights(first[i], alpha[flag])[0], "b": pool.weights(second[i], alpha[flag])[0]}
            mean = {"a": float(totals(first[i])), "b": float(totals(second[i]))}
            seen = {"a": (g.u, g.v), "b": (g.s_six, g.s_total)}
            # View "second": the toss is known and the named side chases. View "unknown": before the toss.
            for view, side, flat, cuts in (
                ("second", "b", chased, lines(chased)),
                ("unknown", "a", both, lines(both)),
                ("unknown", "b", both, lines(both)),
            ):
                other = "b" if side == "a" else "a"
                for six, twenty in cuts:
                    naive = first_mass(w[side], v, six, twenty)
                    plain = second_mass(w[other], w[side], v, mean[other], six, twenty, ZERO, 1)
                    full = second_mass(w[other], w[side], v, mean[other], six, twenty, rule, bins)
                    if view == "unknown":
                        plain, full = 0.5 * naive + 0.5 * plain, 0.5 * naive + 0.5 * full
                    models = {
                        "flat": first_mass(even[len(flat)], flat, six, twenty),
                        "as_if_first": naive,
                        "chase_plain": plain,
                        "chase": full,
                    }
                    truth = np.eye(4)[2 * int(seen[side][0] > six) + int(seen[side][1] > twenty)]
                    row = dict(view=view, group=group, game_id=g.game_id, day=int(g.day), side=side, six=six,
                               twenty=twenty, over6=int(seen[side][0] > six), over20=int(seen[side][1] > twenty))
                    for name, m in models.items():
                        q = quadrants(m)
                        row[name] = float(((q - truth) ** 2).sum())
                        row[name + "_p6"] = float(q[2] + q[3])
                        row[name + "_p20"] = float(q[1] + q[3])
                    rows.append(row)
    return pd.DataFrame(rows), rules


MODELS = ("flat", "as_if_first", "chase_plain", "chase")
RULE_FIELDS = ("fit", "part", "chases", "six_shift", "six_carry", "total_shift", "carry", "sd",
               *[f"overshoot_{k}" for k in range(6)])


def summary(table, year):
    """Four-way Brier by view, with weekly block intervals for the paired differences."""
    from ml.pair_lab.train import interval

    rows = []
    intl = table.group.str.endswith("T20I")
    scopes = [("all", table), ("international", table[intl]), ("domestic", table[~intl])]
    for part, view, q in [(part, view, q) for part, t in scopes for view, q in t.groupby("view")]:
        row = {"year": year, "part": part, "view": view, "games": q.game_id.nunique(), "side_games": len(q) // 9}
        for name in MODELS:
            row[name] = q[name].mean()
        for other in ("flat", "as_if_first", "chase_plain"):
            low, high = interval((q.chase - q[other]).to_numpy(), q.day.to_numpy())
            row.update({f"chase_minus_{other}": (q.chase - q[other]).mean(), f"{other}_low": low, f"{other}_high": high})
        for leg, seen in (("p6", "over6"), ("p20", "over20")):
            row["observed_" + seen] = q[seen].mean()
            for name in ("as_if_first", "chase"):
                row[f"{name}_{leg}"] = q[f"{name}_{leg}"].mean()
        rows.append(row)
    return pd.DataFrame(rows)


def by_group(table, year):
    out = table.groupby(["view", "group"]).agg(
        games=("game_id", "nunique"), **{name: (name, "mean") for name in MODELS},
        chase_p20=("chase_p20", "mean"), observed_over20=("over20", "mean"),
    ).reset_index()
    out.insert(0, "year", year)
    return out


def rule_rows(rules, fit):
    return [
        {"fit": fit, "part": "international" if flag else "domestic", "chases": r["chases"],
         **{k: r[k] for k in ("six_shift", "six_carry", "total_shift", "carry", "sd")},
         **{f"overshoot_{k}": v for k, v in enumerate(r["overshoot"])}}
        for flag, r in rules.items()
    ]


def publish(path, frame):
    raw = frame.to_csv(index=False, lineterminator="\n", float_format="%.6f").encode()
    if path.exists() and path.read_bytes() != raw:
        raise ValueError(f"{path.name} differs from the published run. Use a fresh folder")
    if not path.exists():
        with path.open("xb") as fp:
            fp.write(raw)


def against(new, old, year):
    """The chase forecast with added inputs against the earlier one, on the same games and lines."""
    from ml.pair_lab.train import interval

    keys = ["view", "group", "game_id", "side", "six", "twenty"]
    both = new.merge(old[[*keys, "chase"]], on=keys, validate="one_to_one", suffixes=("", "_earlier"))
    if len(both) != len(new) or len(new) != len(old):
        raise ValueError("The two chase studies cover different games")
    intl = both.group.str.endswith("T20I")
    rows = []
    for part, t in (("all", both), ("international", both[intl]), ("domestic", both[~intl])):
        for view, q in t.groupby("view"):
            delta = (q.chase - q.chase_earlier).to_numpy()
            low, high = interval(delta, q.day.to_numpy())
            rows.append({"year": year, "part": part, "view": view, "games": q.game_id.nunique(),
                         "earlier": q.chase_earlier.mean(), "added": q.chase.mean(),
                         "difference": delta.mean(), "low": low, "high": high})
    return pd.DataFrame(rows)


def run(folder=REPORT, inputs=False):
    """Validation year, test year and the shifts for later games. Writes CSV only."""
    folder.mkdir(parents=True, exist_ok=True)
    alpha = weights(inputs)
    totals_, groups, rules_, paired = [], [], [], []
    for year in (2025, 2026):
        table, rules = study(year, alpha, inputs=inputs)
        totals_.append(summary(table, year))
        groups.append(by_group(table, year))
        rules_ += rule_rows(rules, f"before {year}")
        if inputs:
            # The common-scale fit is compared with the added-inputs fit, and that one with the first fit.
            paired.append(against(table, study(year, inputs=inputs == "scale")[0], year))
    d, x, ok, reverse, ok_reverse, _, y = observations(inputs=inputs)
    first, second = projections(d, x, ok, reverse, ok_reverse, y)
    held = np.isfinite(first[:, 0])
    rules_ += rule_rows({f: law(d, first, second, held & (international(d) == f), bool(inputs)) for f in (True, False)},
                        f"through {CUTOFF}")
    fields = [k for k in RULE_FIELDS if inputs or k != "six_carry"]
    publish(folder / ("chase_summary.csv" if inputs else "summary.csv"), pd.concat(totals_))
    publish(folder / ("chase_groups.csv" if inputs else "groups.csv"), pd.concat(groups))
    publish(folder / "second_innings_shifts.csv", pd.DataFrame(rules_)[fields])
    if inputs:
        publish(folder / "chase_against_earlier.csv", pd.concat(paired))
    return pd.concat(paired if inputs else totals_)


def rules(folder=REPORT):
    """The published shifts fitted through the cutoff, by part."""
    table = pd.read_csv(folder / "second_innings_shifts.csv")
    table = table.loc[table.fit.eq(f"through {CUTOFF}")]
    if sorted(table.part) != ["domestic", "international"]:
        raise ValueError("Missing second-innings shifts")
    return {
        r.part == "international": {
            "six_shift": r.six_shift, "six_carry": getattr(r, "six_carry", 0.0),
            "total_shift": r.total_shift, "carry": r.carry,
            "overshoot": [getattr(r, f"overshoot_{k}") for k in range(6)],
        }
        for r in table.itertuples()
    }


def describe(m):
    cells = dict(zip(("under/under", "under/over", "over/under", "over/over"), quadrants(m).tolist()))
    best = max(cells, key=cells.get)
    return {
        "six": {"under": float(m[0].sum()), "push": float(m[1].sum()), "over": float(m[2].sum())},
        "twenty": {"under": float(m[:, 0].sum()), "push": float(m[:, 1].sum()), "over": float(m[:, 2].sum())},
        "both_win_6_then_20": cells,
        "any_push": float(1 - sum(cells.values())),
        "best_pair": best,
        "best_pair_p": cells[best],
    }


FITS = ("scale", "added", "earlier")


def latest(group):
    """The common player scale helped internationals on held-out games and did not help domestic leagues."""
    return "scale" if group.endswith("T20I") else "added"


def fitted(group, fit=None):
    """One of the three research fits for a competition: the part, its digest and its second-innings shifts."""
    from . import shadow

    fit = fit or latest(group)
    if fit not in FITS:
        raise ValueError("Fit is scale, added or earlier")
    if fit != "earlier":
        made = source(fit)
        blob, sha = made.model(group)
        return blob, sha, rules(made.REPORT)[group.endswith("T20I")]
    blob, sha = shadow.model("cricket", group)
    return blob, sha, rules()[group.endswith("T20I")]


def sides(blob, group, team, opponent, day):
    """Reference paths, the named side's weights, the opponent's first-innings weights and projected total."""
    from . import forecast as base
    from . import t20_inputs

    data = dict(blob, report={"cutoff": blob["through"]})
    own, info = base.features(data, "cricket", group, team, opponent, day, True)
    other, _ = base.features(data, "cricket", group, opponent, team, day, True)
    held = blob["archive"][group]
    pool = refresh.Paths("cricket", held["paths"], held["known"], day.toordinal())
    q_own = engine.predict(blob["model"], t20_inputs.extend(blob, group, team, opponent, own))
    q_other = engine.predict(blob["model"], t20_inputs.extend(blob, group, opponent, team, other))
    w_own = pool.weights(q_own, blob["weights"])[0]
    w_other = pool.weights(q_other, blob["weights"])[0]
    return info, pool, w_own, w_other, float(totals(q_other))


def forecast(group, team, opponent, day, six, twenty, order="unknown", fit=None):
    """One named side's powerplay and innings lines for a later game. Research only."""
    from . import roll

    if order not in ORDERS:
        raise ValueError("Order is first, second or unknown")
    for v in (six, twenty):
        if not (np.isfinite(v) and v >= 0 and float(2 * v).is_integer()):
            raise ValueError("Expected nonnegative whole or half-run lines")
    blob, sha, rule = fitted(group, fit)
    blob, carried = roll.forward(blob, day)
    info, pool, w_own, w_other, other_mean = sides(blob, group, team, opponent, day)
    args = (w_other, w_own, pool.values, other_mean, six, twenty, rule)
    age = (day - date.fromisoformat(info["last_group_game"])).days
    return {
        **info,
        "status": "RESEARCH_ONLY",
        "decision": "PASS",
        "fit": fit or latest(group),
        "side": team,
        "opponent": opponent,
        "order": order,
        "lines": [six, twenty],
        "model_sha256": sha,
        "carried_forward": carried,
        "history_games": len(blob["archive"][group]["known"]),
        "age_days": age,
        "stale_over_three_days": age > 3,
        "requested": describe(mass(order, *args)),
        "by_order": {o: describe(mass(o, *args)) for o in ORDERS},
        "assumptions": "Full 20 overs, no reduction. Unknown order mixes the two orders equally. "
                       "A chase ends at the target. Team news does not move these numbers.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("study").add_argument("--inputs", action="store_true", help="use the fit with added inputs")
    p = sub.add_parser("forecast")
    p.add_argument("group")
    p.add_argument("team")
    p.add_argument("opponent")
    p.add_argument("date", type=date.fromisoformat)
    p.add_argument("--six", type=float, required=True)
    p.add_argument("--twenty", type=float, required=True)
    p.add_argument("--order", choices=ORDERS, default="unknown")
    p.add_argument("--fit", choices=FITS, help="default: scale for internationals, added for leagues")
    args = parser.parse_args()
    with threadpool_limits(1):
        if args.command == "study":
            if args.inputs:
                from . import t20_inputs

                print(run(t20_inputs.REPORT, True).to_string(index=False))
            else:
                print(run().to_string(index=False))
        else:
            print(json.dumps(forecast(args.group, args.team, args.opponent, args.date, args.six, args.twenty,
                                      args.order, args.fit), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
