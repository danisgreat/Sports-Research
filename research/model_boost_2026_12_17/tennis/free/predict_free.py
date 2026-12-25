"""Tennis probabilities from results and public facts only: no price, odds, opener, closer or market blend.

    from predict_free import predict, joint
    rows = predict(game, contracts, as_of=None)   # p, p_push, basis, info_missing, mean, sd per contract
    J = joint(game, as_of=None)                   # {"home", "away", "w", "extra", "basis", "note"} or None

One distribution of (games won by each player, sets, winner) is built per match and every contract is summed from it, so
two contracts of the same match are always consistent. The contract line is only the threshold. Completed matches only.

Optional game keys (facts, all may be missing): surface, best_of, home_rank / away_rank (official ranking),
home_last_played / away_last_played (ISO date of the last match), home_matches_7d / away_matches_7d (matches in the 7
days before this one; the other sports' key home_games_7d is read as matches too). Anything else in the game or the contracts, including any price text, is ignored.
"""
from __future__ import annotations

import csv
import gzip
import json
import math
import re
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (str(HERE.parent), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import free_core as C  # noqa: E402
import markov  # noqa: E402
import model as M  # noqa: E402
import resolve  # noqa: E402
import served  # noqa: E402

PARAMS = served.folder()


def _log():
    """How far the saved results go; ../refresh/refresh_free.py keeps it.  end: newest day; complete: last complete day by tour and level group
    ("M1" = men's Challenger); partly: groups in which matches are missing since a day; known: what the newest results were known at."""
    f = PARAMS / "free_refresh.json"
    return json.loads(f.read_text(encoding="utf8")) if f.exists() else {"end": "2026-12-15", "known": "2026-12-16"}


def _end():
    return date.fromisoformat(_log()["end"])


END = _end()
END_TEXT = f"{END.day} {END:%b}"
FACTS = ("competition", "round", "stage", "home", "away", "scheduled_start", "surface", "best_of", "home_rank", "away_rank",
         "home_last_played", "away_last_played", "home_matches_7d", "away_matches_7d", "home_games_7d", "away_games_7d")


class Refusal(ValueError):
    """The request cannot be priced; the text says why, `missing` what would help."""

    def __init__(self, text, missing=None):
        super().__init__(text)
        self.missing = missing or [text]


@lru_cache(maxsize=1)
def params():
    return json.loads((PARAMS / "free_params.json").read_text(encoding="utf8"))


def _rows(name):
    with gzip.open(PARAMS / name, "rt", encoding="utf8", newline="") as fp:
        yield from csv.DictReader(fp)


NOT_A_PLACE = resolve.GENERIC | {"davis", "billie", "jean", "king", "next", "gen", "presented", "powered", "grand", "prix",
                                "world", "group", "trophy", "classic", "indoors", "indoor", "hard", "clay", "grass", "last", "main", "draw"}


def words(name):
    return [w for w in resolve.tokens(name) if len(w) > 2 and w not in NOT_A_PLACE and not w.isdigit()]


@lru_cache(maxsize=1)
def places():
    out = {}
    for r in _rows("free_places.csv.gz"):
        out.setdefault((r["tour"], r["cls"], r["word"]), {})[r["surface"]] = (int(r["n"]), int(r["last"]))
    return out


def event(text, tour):
    """Level, surface and how they were found. ../resolve.py reads the text; its name lookup is replaced because it gives a
    town's most recent event of ANY level ("ATP Madrid Masters" and "ATP Brisbane" came out as Challengers)."""
    comp = resolve.competition(text)
    if comp["slam"]:
        return comp["level"], comp["surface"], "slam"
    if re.search(r"\b(atp|wta)\b.*\bfinals\b", " ".join(resolve.tokens(text))) and not words(text):
        return "F", "Hard", "tour finals"
    own = {"ITF": "I", "UTR": "I", "CH": "C", "CHQ": "C", "W125": "C", "W125Q": "C"}.get(comp["level"], "T")
    for tr in (tour, "W" if tour == "M" else "M"):
        for cls in [own] + [c for c in "TCI" if c != own]:
            vote = {}
            for w in words(text):
                hit = places().get((tr, cls, w), {})
                n = sum(q[0] for q in hit.values())
                for s, (m, last) in hit.items():
                    vote[s] = vote.get(s, 0.0) + m / n * (1.0 if last >= 2026 else 0.5 if last == 2025 else 0.25)
            if vote:
                level, how = comp["level"], "tournament name lookup"
                if own == "T" and cls != "T" and tr == tour and comp["tour"]:  # "WTA Limoges" is a WTA 125 event
                    level = {"C": "CH" if tour == "M" else "W125", "I": "ITF"}[cls]
                    level += "Q" if comp["qual"] and cls == "C" else ""
                    how += f"; level {level} from the same lookup"
                return level, max(vote, key=vote.get), how
    return comp["level"], "", "unknown"


@lru_cache(maxsize=1)
def place_files():
    import place_free
    return place_free.parse(_rows("free_place.csv.gz"), _rows("free_place_events.csv.gz"), {r["key"]: r["country"] for r in _rows("free_home.csv.gz")})


@lru_cache(maxsize=4)
def place_state(day):
    """Facts of the places from results known by `day` (place_free.py); used only by a design that has them."""
    import place_free
    return place_free.Places(place_files(), day)


@lru_cache(maxsize=1)
def events():
    """Results since the first saved state, plus the 90 days before it for the schedule facts, by known date."""
    out = []
    for r in _rows("free_events.csv.gz"):
        st = [int(x) if x else None for x in (r["wa"], r["na"], r["wb"], r["nb"])]
        out.append((int(r["known"]), (
            r["a"], r["b"], r["a"][0], r["surface"], r["level"], int(r["day"]), int(r["aw"]), int(r["ga"]), int(r["gb"]),
            int(r["ns"]), int(r["tb"]), (st[0], st[1]) if st[0] is not None else None,
            (st[2], st[3]) if st[2] is not None else None, r["f"][0] == "1", r["f"][1] == "1", r["f"][2] == "1",
            r["f"][3] == "1", int(r["f"][4]))))
    out.sort(key=lambda x: x[0])
    return out


@lru_cache(maxsize=1)
def spellings():
    """Other spellings of a player -> the key that holds the whole history (built by identity.py)."""
    if not (PARAMS / "free_alias.csv.gz").exists():
        return {}
    return {f"{r['tour']}|{r['alias']}": f"{r['tour']}|{r['key']}" for r in _rows("free_alias.csv.gz")}


def find_player(name, index, tok, tour, matches=None):
    """resolve.resolve_player after replacing a known other spelling by the player's own key.  matches(key): number of results; a record under
    exactly the requested name with an initial ("M Rifqi Fitriadi") is kept when it is the longer one."""
    nk = f"{tour}|{resolve.norm_name(name)}"
    k = spellings().get(nk)
    if k in index:
        return k, "other spelling of the same player"
    k, why = resolve.resolve_player(name, index, tok, tour)
    if matches and k and k != nk and nk in index and matches(nk) > matches(k):
        return nk, "exact name"
    return k, why


SET_TIEBREAK = {"m15", "m25", "w15", "w35"}  # ITF qualifying: a 10-point tie-break instead of a third set
FULL_SET = {"w50", "w75", "w100"}


def third_set(text, comp):
    """'set', 'tie-break' or '' (not known): how ITF qualifying decides a match at one set all.  Other matches: 'set'."""
    if comp["level"] != "ITF" or not comp["qual"]:
        return "set"
    t = set(resolve.tokens(text))
    return "tie-break" if t & SET_TIEBREAK else "set" if t & FULL_SET else ""


def tiebreak10(pa, pb):
    """P(A wins a tie-break to ten points, two clear), A or B serving first with equal chance; pa, pb = serve points won (arrays)."""
    pa, pb = np.asarray(pa, float), np.asarray(pb, float)
    out = 0.0
    for first in (True, False):
        S = {(0, 0): np.ones_like(pa)}
        win = np.zeros_like(pa)
        for n in range(18):
            a_serves = ((n + 1) // 2 % 2 == 0) == first
            p, T = pa if a_serves else 1 - pb, {}
            for (x, y), q in S.items():
                for z, r in (((x + 1, y), q * p), ((x, y + 1), q * (1 - p))):
                    if z[0] == 10:
                        win = win + r
                    elif z[1] < 10:
                        T[z] = T.get(z, 0.0) + r
            S = T
        two, none = pa * (1 - pb), (1 - pa) * pb  # from 9-9 each pair of points has one serve of each
        out = out + (win + S[9, 9] * two / (two + none)) / 2
    return out


@lru_cache(maxsize=1)
def people():
    birth, ranks = {}, {}
    for r in _rows("free_people.csv.gz"):
        if r["birth"]:
            birth[r["key"]] = float(r["birth"])
        if r["ranks"]:
            ranks[r["key"]] = [tuple(int(x) for x in q.split(":")) for q in r["ranks"].split(";")]
    return birth, ranks


@lru_cache(maxsize=4)
def state(day):
    """Ratings and facts from every result whose known date is on or before `day` (ordinal)."""
    P = params()
    snaps = [s for s in P["snapshots"] if s["ord"] <= day]
    if not snaps:
        first = min(P["snapshots"], key=lambda s: s["ord"])["date"]
        raise Refusal(f"no saved rating state on or before {date.fromordinal(day)}; the earliest is {first}")
    snap = max(snaps, key=lambda s: s["ord"])
    O = C.Online(P["elo"])
    for name in ("free_state_quiet.csv.gz", snap["file"]):
        for r in _rows(name):
            O.load_row(r)
    O.load_context(snap["ctx"])
    for known, ev in events():
        if known > day:
            break
        if known > snap["ord"]:
            O.apply(ev)
        elif snap["ord"] - ev[5] <= 90:
            O.remember(ev)
    index = {k: (k, p.last) for k, p in O.R.players.items()}
    tok = {}
    for k in index:
        for t in k.split("|")[1].split():
            tok.setdefault(t, []).append(k)
    return O, index, tok, snap


def _day(v, what):
    m = re.match(r"\s*(\d{4}-\d{2}-\d{2})(?:$|[T\s])", str(v))
    try:
        return date.fromisoformat(m[1]).toordinal()
    except (TypeError, ValueError):
        raise Refusal(f"{what} is not an ISO date (YYYY-MM-DD): {str(v)[:30]!r}") from None


def _given(game, key):
    v = game.get(key)
    return None if v is None or str(v).strip() == "" else v


def _number(v, what, lo, hi):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise Refusal(f"{what} is not a number: {str(v)[:30]!r}") from None
    if not (lo <= x <= hi) or x != int(x):
        raise Refusal(f"{what} must be a whole number from {lo} to {hi}, not {str(v)[:30]!r}")
    return int(x)


def _setup(game, as_of):
    """Everything the chain needs for one match -> (features dict of length-1 arrays, info, notes, missing)."""
    if not isinstance(game, dict):
        raise Refusal("the game is not a dictionary of facts")
    game = {k: game.get(k) for k in FACTS}
    P, notes, missing = params(), [], []
    names = [str(_given(game, k) or "").strip() for k in ("home", "away")]
    if not all(resolve.norm_name(n) for n in names):
        raise Refusal("both player names are needed")
    if any("/" in n or "&" in n for n in names):
        raise Refusal("doubles are not modelled")
    if resolve.norm_name(names[0]) == resolve.norm_name(names[1]):
        raise Refusal("home and away are the same player")
    start, asof = _given(game, "scheduled_start"), as_of if as_of not in (None, "") else None
    mday = _day(start, "scheduled_start") if start is not None else None
    aday = _day(asof, "as_of") if asof is not None else None
    if mday is None:
        mday = aday if aday is not None else END.toordinal() + 1
        missing.append("match date")
    sday = min(mday, aday) if aday is not None else mday
    O, index, tok, snap = state(min(sday, max(END.toordinal(), *(s["ord"] for s in P["snapshots"])) + 60))

    text = " ".join(str(_given(game, k) or "") for k in ("competition", "round", "stage"))
    comp = resolve.competition(text)
    best = None
    for tr in ([comp["tour"]] if comp["tour"] else ["M", "W"]):
        ks = [find_player(n, index, tok, tr, lambda k: O.R.players[k].n) for n in names]
        if best is None or sum(k is not None or why.startswith(resolve.UNCLEAR) for k, why in ks) > best[0]:
            best = (sum(k is not None or why.startswith(resolve.UNCLEAR) for k, why in ks), tr, ks)
    _, tour, found = best
    if not comp["tour"]:
        notes.append(f"tour {tour} chosen from the player names")
    for (k, why), nm in zip(found, names):
        if why.startswith(resolve.UNCLEAR):
            raise Refusal(why, [f"full name of {nm}"])
        if k is None:                                       # a newcomer and a misspelt name look the same here
            raise Refusal(f"{nm[:40]!r} has no past results on file, so no number is given; check the spelling" + resolve.suggestion(nm, index, tok, tour), [f"results history of {nm}"])
    if found[0][0] is not None and found[0][0] == found[1][0]:
        raise Refusal(f"both names match the same rated player ({found[0][0].split('|')[1]}); give full names")
    level, looked, looked_how = event(text, tour)
    surface, how = str(_given(game, "surface") or "").strip().title(), "given"
    if surface:
        word = next((s for s in C.SURF if s.lower() in surface.lower()), None)
        if word is None:
            raise Refusal(f"surface {surface[:30]!r} is not hard, clay, grass or carpet")
        surface = word
    else:
        surface, how = looked, looked_how
        if how != "slam":
            missing.append("surface" if not surface else "surface (taken from the tournament name)")
    notes.append(f"surface {surface} ({how})" if surface else "surface unknown, average serve level used")
    bo = _given(game, "best_of")
    bo = resolve.best_of(tour, level) if bo is None else _number(bo, "best_of", 3, 5)
    if bo not in (3, 5):
        raise Refusal("best_of must be 3 or 5")

    third = third_set(text, dict(comp, level=level))
    if third != "set":
        notes.append("ITF qualifying: " + ("10-point tie-break instead of a third set" if third else "third set or tie-break not known, tie-break assumed for the winner"))
        if not third:
            missing.append("tier of the ITF event (M15, W35 ...): it decides whether a third set is played")
    keys, f = [], {}
    lg, W = C.LEVEL_GROUP.get(level, 1), int(tour == "W")
    birth, ranks = people()
    for (k, basis), nm, s in zip(found, names, ("home", "away")):
        notes.append(f"{nm} -> {k.split('|')[1]} ({basis}; {O.R.players[k].n} matches)")
        held = max([O.R.players[k].last, *(h[0] for h in O.hist.get(k, ()))])
        if held and mday - held > 60:
            d0 = date.fromordinal(held)
            missing.append(f"results of {nm} after {d0.day} {d0:%B %Y}: the last match on file is {mday - held} days before this one")
        keys.append(k)
    ka, kb = keys
    x = O.R.features(ka, kb, tour, surface, level, mday)
    f.update(zip(M.FEATURES, x))
    typ = P["typical_load"][f"{W}{lg}"]
    log = _log()
    upto = date.fromisoformat(log.get("complete", {}).get(f"{tour}{lg}", str(END)))  # of this kind of event
    stale = mday > upto.toordinal() + 1
    for side, s, k, o in (("a", "home", ka, kb), ("b", "away", kb, ka)):
        v = dict(zip(C.EXT + C.SCHED, O.side(k, o, mday, surface, prune=False)))
        last, week = _given(game, s + "_last_played"), _given(game, s + "_matches_7d")
        if week is None and _given(game, s + "_games_7d") is not None:  # the other sports' key: 0-9 can only mean matches
            week = _number(game[s + "_games_7d"], s + "_games_7d (matches; or use " + s + "_matches_7d)", 0, 9)
        if last is not None:
            d = _day(last, s + "_last_played")
            if d >= mday:
                raise Refusal(f"{s}_last_played {date.fromordinal(d)} is not before the match day {date.fromordinal(mday)}")
        if week is not None:
            week = _number(week, s + "_matches_7d", 0, 14)
            if last is not None and week > 0 and mday - d > 7:
                raise Refusal(f"{s}_matches_7d is {week} but {s}_last_played is more than 7 days before the match")
            if last is not None and week == 0 and mday - d <= 7:
                raise Refusal(f"{s}_matches_7d is 0 but {s}_last_played is within 7 days of the match")
        if last is not None or week is not None or stale:
            same = last is not None and math.log1p(mday - d) == v["lnrest"]
            if last is not None:
                rest = min(mday - d, 60)
            elif week is not None:
                rest = 20 if week == 0 else min(typ["rest"], 7)
            else:
                rest = typ["rest"]
            if week is None:
                week = v["n7"] if same else (0 if rest > 7 else max(typ["n7"], 1))
            if not same:  # the last match is not in the saved state: its length and result are unknown
                v.update(g_prev=0.0, tb_prev=0.0, dec_prev=0.0, ret_prev=0.0, opp_ret_prev=0.0, surf_switch=0.0)
            if not (same and week == v["n7"]):
                v["g7"] = 21.0 * week
            v.update(lnrest=math.log1p(rest), layoff=float(rest > 45), n7=float(week),
                     streak=max(v["streak"], 1.0) if rest <= 7 else v["streak"] if same else typ["streak"])
            if last is None and stale:
                missing.append(f"schedule since {upto.day} {upto:%b} (last match date of {names[side == 'b']})")
        f.update({f"{side}_{c}": q for c, q in v.items()})
        r = _given(game, s + "_rank")
        if r is not None:
            f[side + "_rank"] = _number(r, s + "_rank", 1, 5000)
        else:
            old = [q for q in ranks.get(k, ()) if q[0] <= sday and mday - q[0] <= 60]
            f[side + "_rank"] = max(old)[1] if old else 0
            if not old:
                missing.append(f"current ranking of {names[side == 'b']}")
        y = date.fromordinal(mday)
        b = birth.get(k)
        f[side + "_age"] = y.year + (y.timetuple().tm_yday - 1) / 365.25 - b if b else math.nan
    # a ranking gap is used only when both rankings are known facts (0 = no ranking on file, -1 = listed as unranked)
    f["rank_known"] = float(f["a_rank"] != 0 and f["b_rank"] != 0)
    if not f["rank_known"]:
        f["a_rank"] = f["b_rank"] = -1
    f.update(W=W, lg=lg, surf=C.SURF.get(surface, 4), bo5=int(bo == 5))
    if "place" in P["spec"]:
        at, where = place_state(min(sday, END.toordinal() + 1)).facts(_given(game, "competition") or "", tour, surface, level, ka, kb, mday)
        f.update(at)
        notes.append(f"place {where}" if where else "place not recognised, its facts are not used")
    f = {k: np.array([v]) for k, v in f.items()}
    late = f"; results known by {date.fromordinal(sday) if sday <= END.toordinal() else log['known']}"
    info = {"tour": tour, "level": level, "third": third, "best_of": bo, "surface": surface, "state": late, "stale": stale,
            "day": mday, "snapshot": snap["date"]}
    if stale:
        missing.append(f"results since {upto.day} {upto:%b} {upto.year}")
    since = log.get("partly", {}).get(f"{tour}{lg}")
    if since and mday > date.fromisoformat(since).toordinal():
        missing.append(f"some {'ITF' if lg == 0 else 'WTA 125'} results since {date.fromisoformat(since):%B %Y} (no permitted source lists them all)")
    return f, info, notes, missing


def distribution(f, best_of, third="set"):
    """-> dict (winner 'A'/'B', sets played) -> PMF over (games A, games B), all cells summing to 1, and the serve chances.
    third not "set": a 10-point tie-break decides at one set all; the cells of three sets then hold the winner only, no games."""
    P = params()
    spec, th = set(P["spec"]), np.asarray(P["theta"], float)
    if "gbm" in spec:
        import free_trees
        f = dict(f, **free_trees.serve_inputs(f, PARAMS))
    d, s, t = C.designs(f, spec)
    mud, mus, sd = C.moments(th, C.matrix(d, P["names"][0])[0], C.matrix(s, P["names"][1])[0], C.matrix(t, P["names"][2])[0])
    pa, pb = C.serve_probs(mud, mus, sd)
    _, _, parts, parts_a = markov.match_dist(pa[0], pb[0], best_of, 6, split=True, by_sets=True)
    need = (best_of + 1) // 2
    out, lam = {}, {need: 0.0}
    tot = {c: float(np.tensordot(C.WEIGHTS, parts[c], axes=1).sum()) for c in parts}
    for j, c in enumerate(range(need + 1, best_of + 1)):
        q = min(max(tot[c], 1e-6), 1 - 1e-6)
        X = C.sets_design(mud, mus, f["W"], f["lg"], np.array([math.log(q / (1 - q))]), "sided" in spec)
        lam[c] = float(np.clip(X @ np.asarray(P["sets"][str(best_of)][j]), -4, 4)[0])
    Z = sum(tot[c] * math.exp(lam[c]) for c in parts)
    for c in parts:
        if c == 3 and best_of == 3 and third != "set":
            q = parts[c].sum(axis=(1, 2)) * C.WEIGHTS * math.exp(lam[c]) / Z
            m = tiebreak10(pa[0], pb[0])
            out["A", c], out["B", c] = np.array([[float(q @ m)]]), np.array([[float(q @ (1 - m))]])
            continue
        A = np.tensordot(C.WEIGHTS, parts_a[c], axes=1)
        B = np.tensordot(C.WEIGHTS, parts[c], axes=1) - A
        out["A", c], out["B", c] = A * math.exp(lam[c]) / Z, B * math.exp(lam[c]) / Z
    return out, (float(pa[0] @ C.WEIGHTS), float(pb[0] @ C.WEIGHTS), float(sd[0]))


def _outcomes(game, as_of):
    f, info, notes, missing = _setup(game, as_of)
    D, (pa, pb, sd) = distribution(f, info["best_of"], info["third"])
    need = (info["best_of"] + 1) // 2
    h, a, w, sh, sa = [], [], [], [], []
    for (who, sets), Q in D.items():
        i, j = np.nonzero(Q > 1e-12)
        h.append(i), a.append(j), w.append(Q[i, j])
        x, y = (need, sets - need) if who == "A" else (sets - need, need)
        sh.append(np.full(len(i), x)), sa.append(np.full(len(i), y))
    h, a, w, sh, sa = map(np.concatenate, (h, a, w, sh, sa))
    w = np.clip(w, 0, None) / w.sum()
    basis = (f"tennis free model ({params()['name']}, no prices){info['state']}; {info['tour']} {info['level']} best of "
             f"{info['best_of']}; serve-point p {pa:.3f}/{pb:.3f}, gap sd {sd:.2f}; " + "; ".join(notes))
    return h, a, w, sh, sa, basis, sorted(set(missing), key=missing.index), info["third"]


def joint(game: dict, as_of: str | None = None) -> dict | None:
    """Joint distribution of the completed match: home / away = games won. None when the match cannot be priced."""
    try:
        h, a, w, sh, sa, basis, missing, third = _outcomes(game, as_of)
    except Refusal:
        return None
    if third != "set":  # the games of a match decided by a tie-break to ten are not modelled
        return None
    return {"home": h.astype(float), "away": a.astype(float), "w": w,
            "extra": {"home_sets": sh.astype(float), "away_sets": sa.astype(float), "home_win": (sh > sa).astype(float)},
            "basis": basis, "note": "exact grid from the point-game-set chain; games of a completed match, tiebreak = 1 game; "
            "the winner is home_win, not home > away" + ("; missing: " + ", ".join(missing) if missing else "")}


def _num(v):
    try:
        x = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    """One row per contract with p (the side wins its line), p_push, basis, info_missing, mean and sd of the measure."""
    contracts = [c if isinstance(c, dict) else {} for c in (contracts or [])]
    empty = dict(p=None, p_push=None, mean=None, sd=None)
    try:
        h, a, w, sh, sa, basis, missing, third = _outcomes(game, as_of)
    except Refusal as e:
        return [dict(c, **empty, basis=f"refused by the tennis free model: {e}", info_missing=list(e.missing)) for c in contracts]
    out = []
    for c in contracts:
        fam, side, line = str(c.get("family", "")).upper(), str(c.get("side", "")).upper(), _num(c.get("line"))
        unit = str(c.get("unit") or "GAMES").upper()
        x = None
        if fam == "WINNER" and side in ("HOME", "AWAY"):
            x, line = np.where((sh > sa) == (side == "HOME"), 1.0, -1.0), 0.0
            v = (sh > sa) == (side == "HOME")
        elif third != "set" and fam in ("HANDICAP", "TOTAL"):
            out.append(dict(c, **empty, basis="not answered by the tennis free model: in ITF qualifying a tie-break to ten points can replace the third set, "
                                              "and its games are not modelled; only the winner is given; " + basis, info_missing=missing))
            continue
        elif unit == "GAMES" and line is not None and fam == "HANDICAP" and side in ("HOME", "AWAY"):
            v = (h - a if side == "HOME" else a - h).astype(float)
            x = v + line
        elif unit == "GAMES" and line is not None and fam == "TOTAL" and side in ("OVER", "UNDER"):
            v = (h + a).astype(float)
            x = v - line if side == "OVER" else line - v
        if x is None:
            out.append(dict(c, **empty, basis="unsupported contract for the tennis free model (HANDICAP or TOTAL games with a "
                                              "line, or WINNER); " + basis, info_missing=missing))
            continue
        m = float(w @ v)
        out.append(dict(c, p=round(min(max(float(w[x > 0].sum()), 0.0), 1.0), 10), p_push=round(float(w[x == 0].sum()), 10),
                        basis=basis, info_missing=missing, mean=round(m, 4), sd=round(math.sqrt(max(float(w @ v ** 2) - m * m, 0)), 4)))
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[3]))
    from ml.one_chat_ops import contracts_for, parse_message

    gm = parse_message(sys.stdin.read())
    for r in predict(gm, contracts_for(gm)):
        print(r["request_excerpt"], r["side"], "p=", r["p"], "push=", r["p_push"])
    print(r["basis"], "| missing:", r["info_missing"])
