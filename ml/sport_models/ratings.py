"""Research-only fits with opponent-adjusted attack and defence ratings, nine sports. Never fill a live card.

The earlier fits describe a side by averages of its recent games, whoever it played. Here every side's scoring
and conceding are solved together, so a result counts against the strength of the opponent:

    points = competition level + home edge + own attack + opponent's conceding

Four sets are solved once a week from results already known, with half-lives from 50 to 730 days. A fifth is
updated game by game. Tennis adds a set for each surface. A side keeps one rating across competitions, so a cup
or European game uses its league results. The ratings join the earlier inputs. The regression, reference paths
and mixture are those of the earlier fits, which are unchanged. T20 cricket has its own fit (``t20_scale``).
"""

import argparse
import heapq
import json
import math
import re
import unicodedata
from datetime import date

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.linalg import cg
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from . import corrected, engine
from .data import CUTOFF, PRIVATE, ROOT
from .refresh import fit as refresh
from .refresh.intake import expand, normalize

STORE = PRIVATE / "models/ratings-20261215"
PORTABLE = ROOT / "research/training_releases/ratings_2026_12_15"
REPORT = ROOT / "research/sport_models/ratings_2026_12_15"
SPORTS = (
    "basketball", "soccer", "ice_hockey", "american_football", "rugby_league", "rugby_union", "baseball", "afl", "tennis",
)
SETS = ((50, 2.0), (120, 2.0), (365, 2.0), (730, 8.0))  # half-life in days, pull towards average in games
SURFACE = (730, 2.0)
EVERY = 7
GAINS = (0.04, 0.12)
PRIOR = 4.0
WOMEN = re.compile(r"women|NRLW|FLW\b|WNBA|WNBL|\bWTA\b|WPL|WBBL", re.IGNORECASE)


LETTERS = str.maketrans({"ø": "o", "đ": "d", "ł": "l", "ß": "ss", "æ": "ae", "ı": "i"})
UMLAUTS = str.maketrans({"ö": "oe", "ä": "ae", "ü": "ue"})


def fold(name, umlauts=False):
    """A name without accents, punctuation or capitals. ``umlauts`` writes them out (Möller as moeller)."""
    text = unicodedata.normalize("NFC", name).lower()
    text = (text.translate(UMLAUTS) if umlauts else text).translate(LETTERS)
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", text))


def respell(s, d):
    """Join the records of one side or player stored under two spellings, under the latest one.

    The sources spell some names with and without accents, so one player's history was split in two."""
    tour = d.competition.map(lambda c: "ATP" if "ATP" in c else "WTA") if s == "tennis" else d.competition
    latest = {}
    for where, a, b, day in zip(tour, d.a, d.b, d.day):
        for name in (a, b):
            latest.setdefault(where, {})[name] = day
    spelling = {}
    for where, names in latest.items():
        plain = {fold(n) for n in names}
        same = {}
        for n in names:
            long = fold(n, True)
            same.setdefault(long if long in plain else fold(n), []).append(n)
        for group in same.values():
            best = max(group, key=lambda n: (names[n], n))
            spelling.update({(where, n): best for n in group if n != best})
    if not spelling:
        return d
    out = d.copy()
    for k in ("a", "b"):
        out[k] = [spelling.get((where, n), n) for where, n in zip(tour, d[k])]
    if out.a.eq(out.b).any():
        raise ValueError("Two opponents share one name")
    return out


def pool(s, competition):
    """Sides are matched by name inside one pool. Men's and women's sides can share a name or code (CHI, MIN)."""
    if s == "afl":  # Second-tier and junior sides reuse club names.
        return competition + "|"
    return "W|" if WOMEN.search(competition) else ""


def keys(s, d, surface=False):
    prefix = {c: pool(s, c) for c in d.competition.unique()}
    head = d.competition.map(prefix).to_numpy(object)
    if surface:
        head = head + (d.group.str.rsplit("|", n=1).str[-1] + "|").to_numpy(object)
    return head + d.a.to_numpy(object), head + d.b.to_numpy(object)


def solve(d, a, b, half, pull, cutoff=CUTOFF):
    """Expected score difference and sum for each game from the last weekly checkpoint, and the final ratings."""
    n = len(d)
    teams, t = np.unique(np.concatenate([a, b]).astype(str), return_inverse=True)
    groups, g = np.unique(d.group.to_numpy(str), return_inverse=True)
    T, G = len(teams), len(groups)
    ia, ib = t[:n], t[n:]
    home = np.where(d.neutral.to_numpy(bool), 0.0, 0.5)
    r = np.tile(np.arange(n), 4)

    def rows(bat, bowl, sign):
        columns = np.concatenate([bat, T + bowl, 2 * T + g, 2 * T + G + g])
        return sparse.csr_matrix((np.concatenate([np.ones(3 * n), sign * home]), (r, columns)), shape=(n, 2 * T + 2 * G))

    A, B = rows(ia, ib, 1), rows(ib, ia, -1)
    ya, yb = d.pf.to_numpy(float), d.pa.to_numpy(float)
    day, known = d.day.to_numpy(), d.known.to_numpy()
    penalty = np.concatenate([np.full(2 * T, pull), np.full(2 * G, 0.5)])

    def at(when, beta):
        u = np.flatnonzero((known <= when) & (known > when - 5 * half))
        if len(u) < 50:
            return None, None
        # The centre is the average score of the same results, so nothing later sets the scale.
        centre = float((ya[u] + yb[u]).mean() / 2)
        w = np.exp2(-(when - known[u]) / half)
        Au, Bu, W = A[u], B[u], sparse.diags(w)
        normal = (Au.T @ W @ Au + Bu.T @ W @ Bu + sparse.diags(penalty)).tocsr()
        z = Au.T @ (w * (ya[u] - centre)) + Bu.T @ (w * (yb[u] - centre))
        beta, failed = cg(normal, z, x0=beta, rtol=1e-6, maxiter=2000, M=sparse.diags(1 / normal.diagonal()))
        if failed:
            raise ValueError("Ratings did not converge")
        return beta, centre

    out, beta = np.full((n, 2), np.nan), np.zeros(2 * T + 2 * G)
    order = np.argsort(day, kind="stable")
    for when in range(int(day.min()) + 60, int(day.max()) + 1, EVERY):
        q = order[np.searchsorted(day[order], when) : np.searchsorted(day[order], when + EVERY)]
        if not len(q):
            continue
        new, centre = at(when, beta)
        if new is None:
            continue
        beta = new
        ea, eb = A[q] @ beta + centre, B[q] @ beta + centre
        out[q] = np.column_stack([ea - eb, ea + eb])
    beta, centre = at(cutoff.toordinal(), beta)
    if beta is None:
        raise ValueError("Too few recent results")
    beta = np.round(beta, 5)
    return out, {
        "centre": round(centre, 5),
        "sides": {k: [float(beta[i]), float(beta[T + i])] for i, k in enumerate(teams) if beta[i] or beta[T + i]},
        "groups": {k: [float(beta[2 * T + i]), float(beta[2 * T + G + i])] for i, k in enumerate(groups)},
    }


def solved(state, a, b, group, neutral):
    """The same two numbers for one later game. A side with no rating counts as average."""
    (oa, da), (ob, db) = (state["sides"].get(k, [0.0, 0.0]) for k in (a, b))
    level, home = state["groups"][group]
    home = 0.0 if neutral else home / 2
    ea, eb = state["centre"] + oa + db + level + home, state["centre"] + ob + da + level - home
    return [ea - eb, ea + eb]


def blank():
    return {"mu": None, "home": 0.0, "n": 0, "sides": {}}


def running(P, a, b, neutral):
    if P["mu"] is None:
        return [math.nan] * (2 * len(GAINS))
    empty = [0, *[0.0] * (2 * len(GAINS))]
    A, B = P["sides"].get(a, empty), P["sides"].get(b, empty)
    home = 0.0 if neutral else P["home"] / 2
    out = []
    for j in range(len(GAINS)):
        ea, eb = P["mu"] + home + A[1 + 2 * j] + B[2 + 2 * j], P["mu"] - home + B[1 + 2 * j] + A[2 + 2 * j]
        out += [ea - eb, ea + eb]
    return out


def update(P, a, b, pf, pa, neutral):
    """Move both sides towards one result. A new side moves faster."""
    if P["mu"] is None:
        P["mu"] = (pf + pa) / 2
    A, B = (P["sides"].setdefault(k, [0, *[0.0] * (2 * len(GAINS))]) for k in (a, b))
    expected = running(P, a, b, neutral)
    for j, gain in enumerate(GAINS):
        diff, total = expected[2 * j : 2 * j + 2]
        ra, rb = pf - (total + diff) / 2, pa - (total - diff) / 2
        ka, kb = max(gain, 1 / (A[0] + PRIOR)), max(gain, 1 / (B[0] + PRIOR))
        A[1 + 2 * j] += ka * ra / 2
        B[2 + 2 * j] += kb * ra / 2
        B[1 + 2 * j] += kb * rb / 2
        A[2 + 2 * j] += ka * rb / 2
    P["n"] += 1
    P["mu"] += max(1 / 400, 1 / P["n"]) * ((pf + pa) / 2 - P["mu"])
    if not neutral:
        P["home"] += max(1 / 600, 1 / P["n"]) * (pf - pa - P["home"])
    A[0] += 1
    B[0] += 1


def online(s, d):
    state, pending, out = {}, [], []

    def flush(day):
        while pending and pending[0][0] <= day:
            _, _, comp, g = heapq.heappop(pending)
            update(state.setdefault(comp, blank()), g.a, g.b, g.pf, g.pa, g.neutral)

    for i, g in enumerate(d.itertuples(index=False)):
        flush(g.day)
        comp = engine.keys(s, g.competition, g.a, g.b)[0]
        out.append(running(state.get(comp, blank()), g.a, g.b, g.neutral))
        heapq.heappush(pending, (g.known, i, comp, g))
    flush(math.inf)
    for P in state.values():
        P["sides"] = {k: [v[0], *(round(x, 5) for x in v[1:])] for k, v in P["sides"].items()}
    return np.asarray(out, float), state


def extras(s, d, cutoff=CUTOFF):
    """Rating columns for every game (differences first, sums second) and the state after the last result."""
    a, b = keys(s, d)
    columns, sets = [], []
    for half, pull in SETS:
        x, state = solve(d, a, b, half, pull, cutoff)
        columns.append(x)
        sets.append(state)
    x, game = online(s, d)
    columns.append(x)
    state = {"sets": sets, "online": game}
    if s == "tennis":
        x, state["surface"] = solve(d, *keys(s, d, True), *SURFACE, cutoff)
        columns.append(x)
    return np.column_stack(columns), state


def width(s):
    return 2 * len(SETS) + 2 * len(GAINS) + 2 * (s == "tennis")


def row(state, s, group, a, b, neutral):
    """The rating inputs for one later game, in the fitted column order."""
    comp = group.split("|")[0]
    head = pool(s, comp)
    out = [v for one in state["sets"] for v in solved(one, head + a, head + b, group, neutral)]
    out += running(state["online"].get(engine.keys(s, comp, a, b)[0], blank()), a, b, neutral)
    if s == "tennis":
        head += group.rsplit("|", 1)[-1] + "|"
        out += solved(state["surface"], head + a, head + b, group, neutral)
    return out


def extend(blob, s, group, a, b, neutral, x):
    """Append the ratings when the fit has them. Earlier fits pass through unchanged."""
    return np.r_[x, row(blob["ratings"], s, group, a, b, neutral)] if "ratings" in blob else x


def observations(s, joined=True):
    if s not in SPORTS:
        raise ValueError("Unsupported sport")
    d, fields = engine.load(s)
    if s in corrected.SPORTS:
        d, _ = corrected.reconcile(s, d, fields)
    d = normalize(expand(s, d))
    if joined:
        d = respell(s, d)
    x, ok, state = engine.design(s, d, fields)
    added, ratings = extras(s, d)
    return d, np.column_stack([x, added]), ok, state, ratings, d[["u", "v"]].to_numpy(float)


def fit(s, x, y, known, cut, added):
    """``refresh.fit``. The mirrored copy of a tennis match also turns the rating differences round."""
    if s != "tennis":
        return refresh.fit(s, x, y, known, cut)
    if (known > cut).any():
        raise ValueError("Invalid training slice")
    base = x.shape[1] - added
    flipped = np.column_stack([engine.reverse(x[:, :base]), x[:, base:] * np.tile([-1.0, 1.0], added // 2)])
    x, y = np.vstack([x, flipped]), np.vstack([y, y * [-1, 1]])
    w = np.tile(np.exp2((known - cut) / (2 * 365.25)), 2)
    w /= w.mean()
    mask = np.isfinite(x)
    count = np.maximum(1e-9, w @ mask)
    mean = w @ np.where(mask, x, 0) / count
    scale = np.sqrt(w @ np.where(mask, (x - mean) ** 2, 0) / count)
    scale[scale < 1e-6] = 1
    reg = Ridge(alpha=120).fit(np.nan_to_num((x - mean) / scale).clip(-5, 5), y, sample_weight=w)
    return {"avg": mean.tolist(), "scale": scale.tolist(), "coef": reg.coef_.tolist(), "offset": reg.intercept_.tolist()}


def projections(s, d, x, ok, y, added):
    """Yearly forward fits, as in the earlier releases. Projections are kept to four decimals."""
    day, known = d.day.to_numpy(), d.known.to_numpy()
    pred = np.full(y.shape, np.nan)
    for year in range(2023, 2027):
        start = date(year, 1, 1).toordinal()
        train = ok & (known <= start)
        test = ok & (day >= start) & (day < date(year + 1, 1, 1).toordinal())
        if train.sum() >= 100 and test.any():
            pred[test] = engine.predict(fit(s, x[train], y[train], known[train], start, added), x[test])
    keep = np.isfinite(pred).all(axis=1)
    return d.loc[keep].reset_index(drop=True), np.column_stack([np.round(pred, 4), y, d.y])[keep]


def folds(s, base, values, year):
    from ml.pair_lab.train import grid

    start, end = date(year, 1, 1).toordinal(), date(year + 1, 1, 1).toordinal()
    known, day = base.known.to_numpy(), base.day.to_numpy()
    for group, ix in base.groupby("group").indices.items():
        past, test = ix[known[ix] <= start], ix[(day[ix] >= start) & (known[ix] <= end)]
        if len(past) >= 80 and len(test):
            yield group, test, *grid(refresh.Paths(s, values[past], known[past], start), values[test], refresh.NAMES)


def mixture(s, base, values, year):
    """Weights from the years since 2024 that precede ``year``."""
    from ml.pair_lab.mixture import learn

    training = [r for yr in range(2024, year) for r in folds(s, base, values, yr)]
    return learn(*(np.concatenate([r[k] for r in training]) for k in (2, 3)))


def build(s):
    files = corrected.sources(s) if s in corrected.SPORTS else refresh.inputs(s)
    d, x, ok, state, ratings, y = observations(s)
    added = width(s)
    base, values = projections(s, d, x, ok, y, added)
    archive = {
        g: {"paths": values[ix].tolist(), "known": base.known.to_numpy()[ix].tolist()}
        for g, ix in base.groupby("group").indices.items()
        if len(ix) >= 80
    }
    model = fit(s, x[ok], y[ok], d.known.to_numpy()[ok], CUTOFF.toordinal(), added)
    if files != (corrected.sources(s) if s in corrected.SPORTS else refresh.inputs(s)):
        raise ValueError("Training sources changed")
    return {
        "sport": s, "through": str(CUTOFF), "endpoint": engine.ENDPOINTS[s], "components": list(refresh.NAMES),
        "rating_sets": [list(v) for v in SETS], "model": model, "weights": mixture(s, base, values, 2026).tolist(),
        "state": state, "ratings": ratings, "archive": archive, "training_rows": int(ok.sum()), "last": d.date.max(),
    }


def reviewed():
    with (REPORT / "models.csv").open(encoding="utf8") as fp:
        table = pd.read_csv(fp)
    if set(table.sport) != set(SPORTS) or table.sport.duplicated().any():
        raise ValueError("Incomplete reviewed snapshot list")
    return dict(zip(table.sport, table.sha256))


def load(s):
    """The private snapshot when it is the reviewed one, otherwise the published copy. Australian rules is private."""
    local = STORE / (s + ".json")
    if local.exists():
        raw = local.read_bytes()
        if refresh.hashlib.sha256(raw).hexdigest() != reviewed()[s]:
            raise ValueError("Unexpected ratings snapshot")
        blob = json.loads(raw)
    elif s == "afl":
        raise ValueError("This fit requires local private data")
    else:
        from ml import model_snapshot

        blob = model_snapshot.read(PORTABLE, s)
    if blob["sport"] != s or tuple(blob["components"]) != refresh.NAMES or len(blob["ratings"]["sets"]) != len(SETS):
        raise ValueError("Unexpected model structure")
    return blob


def model(s, group):
    """The fit for one competition and its digest."""
    from ml.pair_lab import trial

    blob = load(s)
    if group not in blob["archive"]:
        raise ValueError("No exact group archive")
    return blob, trial.digest(trial.encode(blob))


def compare(s, year, data=None):
    """The earlier fit against this one on every game of one year, each with its own mixture.

    The earlier fit reads names as they were stored. ``data`` is the pair (earlier, this fit)."""
    from ml.pair_lab.train import grade

    old, new = data or (observations(s, False), observations(s))
    out = []
    for name, (d, x, ok, _, _, y), added in (("earlier", old, 0), ("ratings", new, width(s))):
        matrix = x if added else x[:, : -width(s)]
        base, values = projections(s, d, matrix, ok, y, added)
        alpha = mixture(s, base, values, year)
        for group, test, p, t in folds(s, base, values, year):
            loss, hit, stated = grade(p @ alpha, t)
            q = values[test]
            out.append(pd.DataFrame({
                "fit": name, "group": group, "game_id": base.game_id.to_numpy()[test], "day": base.day.to_numpy()[test],
                "brier": loss, "both_won": hit.mean(1), "stated": stated.mean(1),
                "first_error": q[:, 0] - q[:, 2], "second_error": q[:, 1] - q[:, 3],
            }))
    return pd.concat(out)


def tables(s, frame, year):
    from ml.pair_lab.train import interval

    metrics = ["brier", "both_won", "stated", "first_error", "second_error"]
    wide = frame.pivot(index=["group", "game_id", "day"], columns="fit", values=metrics).dropna().reset_index()
    delta = (wide["brier"]["ratings"] - wide["brier"]["earlier"]).to_numpy()
    low, high = interval(delta, wide["day"].to_numpy())
    one = {"sport": s, "year": year, "games": len(wide)}
    for k in metrics[:3]:
        one.update({f"{k}_{f}": wide[k][f].mean() for f in ("earlier", "ratings")})
    one.update(difference=delta.mean(), low=low, high=high)
    for k in metrics[3:]:
        one.update({f"{k}_{f}": float(np.sqrt((wide[k][f] ** 2).mean())) for f in ("earlier", "ratings")})
    rows = []
    for group, q in wide.groupby("group"):
        rows.append({"sport": s, "year": year, "group": group, "games": len(q),
                     "earlier": q["brier"]["earlier"].mean(), "ratings": q["brier"]["ratings"].mean()})
    return pd.DataFrame([one]), pd.DataFrame(rows)


def main():
    from . import chase

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("fit", "compare", "collect", "export", "verify"))
    parser.add_argument("sports", nargs="*")
    args = parser.parse_args()
    chosen = args.sports or SPORTS
    parts = PRIVATE / "models/ratings-20261215-tables"
    with threadpool_limits(1):
        if args.command == "fit":
            STORE.mkdir(parents=True, exist_ok=True)
            for s in chosen:
                corrected.save(STORE / (s + ".json"), build(s))
                print(s, refresh.digest(STORE / (s + ".json")), flush=True)
        elif args.command == "compare":
            parts.mkdir(parents=True, exist_ok=True)
            for s in chosen:
                data = observations(s, False), observations(s)
                for year in (2025, 2026):
                    for name, frame in zip(("sports", "groups"), tables(s, compare(s, year, data), year)):
                        frame.to_csv(parts / f"{name}-{s}-{year}.csv", index=False)
                        if name == "sports":
                            print(frame.to_string(index=False), flush=True)
        elif args.command == "collect":
            REPORT.mkdir(parents=True, exist_ok=True)
            for name in ("sports", "groups"):
                frames = [pd.read_csv(parts / f"{name}-{s}-{y}.csv") for y in (2025, 2026) for s in SPORTS]
                chase.publish(REPORT / (name + ".csv"), pd.concat(frames))
        elif args.command == "export":
            from ml import model_snapshot

            if any(refresh.digest(STORE / (s + ".json")) != h for s, h in reviewed().items()):
                raise ValueError("Only reviewed snapshots can be exported")
            print(model_snapshot.export(STORE, PORTABLE, [s for s in SPORTS if s != "afl"]))
        else:
            from ml import model_snapshot

            print(model_snapshot.verify(PORTABLE))


if __name__ == "__main__":
    main()
