"""Helpers of the bookmaker-free models (same file in the four football codes). numpy only.

No price, odds, opener, closer, bookmaker name or note is ever read: `info` below drops those keys before a model sees them.
The contract line is used in one place only: as the threshold in P(margin or total beats the line)."""
import datetime as dt
import re
import unicodedata

import numpy as np

SCORE_KEYS = {"qb", "qbs", "starters", "weather", "venue", "lineups", "lineup", "out", "injuries", "round"}
EPOCH0 = dt.date(1970, 1, 1).toordinal()


class Refuse(ValueError):
    """The request cannot be answered honestly; the reason goes to the user, `missing` names what would be needed."""

    def __init__(self, why, missing=()):
        super().__init__(why)
        self.missing = list(missing)


def plain(s):
    """Lower case, no accents, only letters, digits, brackets and single spaces."""
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().replace("'", "")
    return " ".join(re.sub(r"[^a-z0-9()&]+", " ", s).split())


WOMEN = r"\b(womens?|ladies|girls|femenin[oa]s?|feminin[ea]?s?|femminile|frauen|dames|aflw|nrlw|vflw|wsl|wxv|aupiki|valkyries?)\b|\(\s*[wf]\s*\)|(?<=\w) w$|\bfarah palmer\b|\bpremier 15s\b|\bpwr\b" \
        r"|\bceltic challenge\b|\bblack ferns\b|\bred roses\b|\bwallaroos\b|\bjillaroos\b|\bkiwi ferns\b|\borchids\b"
UNDER = r"\b(?:u|under|sub) ?(1[4-9]|2[0-3])s?\b"
YOUTH = r"\b(juniors?|youth|espoirs|crabos|schoolboys|schools|jersey flegg|s ?g ball|harold matthews|talent league|colts cup)\b|(?<!force )(?<!guard )(?<!marine )\bacademy\b(?! of)"
RESERVE = r"\b((?<!case western )reserves?|reserve grade|development|emerging|saxons|jv|junior varsity|2nd xv|second xv|2nds|xxiii)\b|(?<=\w) (a|b|ii|iii|2|res|select)$|\((a|b|res)\)"


def kind(name, competition="", reserve=""):
    """Which kind of side this is: "men" (senior), "women", "under 20", "youth", "reserve or select", or a mix. Read from the side's name and the competition;
    history sides are read the same way, and a request only ever meets history of its own kind. `reserve`: more reserve-side words of a sport."""
    n, c = plain(name), plain(competition)
    out = ["women"] if re.search(WOMEN, n) or re.search(WOMEN, c) else []
    m = re.search(UNDER, n) or re.search(UNDER, c)
    if m:
        out.append(f"under {m[1]}")
    elif re.search(YOUTH, n) or re.search(YOUTH, c):
        out.append("youth")
    if re.search(RESERVE + (f"|{reserve}" if reserve else ""), n) or re.search(r"\breserves?\b", c):
        out.append("reserve or select")
    return " ".join(out) or "men"


def no_history(name, what="men", n=0, need=1, within="in the last three years"):
    """Refusal for a side the stored results do not cover."""
    if what != "men":
        return Refuse(f"{name!r} is not a senior men's side ({what}) and no results of such sides are stored for it; the senior men's results are not used instead",
                      [f"results of {what} sides ({name})"])
    return Refuse(f"{name!r} is not a side of the stored results or has too few games there ({n} {within}, {need} needed); a side the results do not cover gets no forecast",
                  [f"earlier results of {name} ({n} stored {within}, {need} needed)"])


def info(game):
    """Score information of the request only, as {key: [text]}; market keys never get through."""
    out = {}
    for k, v in (game.get("info") or {}).items() if isinstance(game.get("info"), dict) else ():
        k = str(k).strip().lower()
        if k in SCORE_KEYS:
            v = v if isinstance(v, (list, tuple)) else [v]
            out.setdefault(k, []).extend(str(x) for x in v if x is not None and str(x).strip())
    return {k: v for k, v in out.items() if v}


def side_of(name, game):
    """HOME / AWAY for a team name as written in the request, else None."""
    w = lambda s: re.findall(r"[a-z0-9]+", str(s).lower())  # noqa: E731
    n, h, a = w(name), w(game.get("home", "")), w(game.get("away", ""))
    if not n:
        return None
    if n == h or n == a:
        return "HOME" if n == h else "AWAY"
    fh, fa = all(x in h for x in n), all(x in a for x in n)
    return None if fh == fa else ("HOME" if fh else "AWAY")


def team_map(values, game, seps="=:"):
    out = {}
    for v in values:
        for part in re.split(r"[;\n]", v):
            for sep in seps:
                if sep in part:
                    t, p = part.split(sep, 1)
                    s = side_of(t, game)
                    if s and p.strip():
                        out[s] = p.strip()
                    break
    return out


def people(values, game):
    return {s: [x.strip() for x in t.split(",") if x.strip() and x.strip().lower() != "none"] for s, t in team_map(values, game).items()}


def weather(values):
    """temp_c, wind_kmh, rain_mm, wet and roof from a weather line."""
    w, x = " ".join(values).lower(), {}
    if not w.strip():
        return x
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*°?\s*([cf])\b", w)
    if m:
        x["temp_c"] = float(m[1]) if m[2] == "c" else (float(m[1]) - 32) / 1.8
    m = re.search(r"wind\D{0,12}?(\d+(?:\.\d+)?)\s*(km/?h|kph|kmh|mph|m/s|knots?|kt)?", w) or re.search(r"(\d+(?:\.\d+)?)\s*(km/?h|kph|kmh|mph|knots?)\s*wind", w)
    if m:
        u = m[2] or "km/h"
        x["wind_kmh"] = float(m[1]) * (1.609 if u == "mph" else 3.6 if u == "m/s" else 1.852 if u.startswith("k") and u[1] in "nt" else 1.0)
    m = re.search(r"(\d+(?:\.\d+)?)\s*mm", w)
    if m:
        x["rain_mm"] = float(m[1])
    dry = bool(re.search(r"\bno rain|\bdry\b|\bwithout rain|\b0\s*%", w))
    x["wet"] = bool(re.search(r"rain|shower|\bwet\b|storm|drizzle|thunder|downpour|snow", w)) and not dry
    if re.search(r"\b(dome|indoors?|roof closed|closed roof|roofed)\b", w):
        x["roof"] = "dome"
    return x


def day_of(value, what):
    try:
        return dt.date.fromisoformat(str(value).strip()[:10]).toordinal()
    except (TypeError, ValueError):
        raise Refuse(f"{what} {value!r} is not a date (YYYY-MM-DD)") from None


def when(game, as_of, state_day, offset_h=None):
    """(game day, as_of day or None for the saved state, last day the state knows about). Days are ordinals. A game on or before the saved state is always
    answered from results before that game, never from the later state."""
    s = str(game.get("scheduled_start") or "").strip()
    if s and offset_h is not None and "T" in s:
        try:
            t = dt.datetime.fromisoformat(s)
            s = str((t.astimezone(dt.timezone.utc) + dt.timedelta(hours=offset_h)).date()) if t.tzinfo else s
        except ValueError:
            raise Refuse(f"scheduled_start {game.get('scheduled_start')!r} is not a date and time") from None
    if not s and as_of is None:
        raise Refuse("no game date given")
    day = day_of(s, "scheduled_start") if s else day_of(as_of, "as_of")
    cut = None if as_of is None else day_of(as_of, "as_of")
    if cut is None or cut > day:
        cut = day
    cut = cut if cut <= state_day else None
    return day, cut, state_day if cut is None else cut - 1


def last_played(game, day, through, typical):
    """Last-played days of both sides for the schedule-load inputs; `through` is the last day the state knows about.

    Returns ({HOME: day or None, AWAY: ...}, notes, missing). None means: the state's own last game is known to be the latest
    one. Given dates win. If the game is more than one day after `through` and no date is given, a team may have played since;
    then the competition's typical rest is used, the same for both, never the false long gap."""
    out, notes, missing = {}, [], []
    for side, key in (("HOME", "home_last_played"), ("AWAY", "away_last_played")):
        v = game.get(key)
        if v not in (None, ""):
            d = day_of(v, key)
            if d >= day:
                raise Refuse(f"{key} {v} is not before the game day {dt.date.fromordinal(day)}")
            out[side] = d
            notes.append(f"{side.lower()} rest {day - d} days (given)")
        elif day > through + 1:
            out[side] = day - int(typical)
            missing.append(side.lower())
        else:
            out[side] = None
    if missing:
        notes.append(f"last game date not given for {' and '.join(missing)}: typical rest of {int(typical)} days assumed")
        t = dt.date.fromordinal(through)
        missing = [f"schedule since {t.day} {t:%b} (last game dates)"]
    return out, notes, missing


def games_7d(game, day, last):
    """Days of each side's games in the last seven days, for models that count them: from `home_games_7d` / `away_games_7d` when given, else the last game."""
    out = {}
    for side, key in (("HOME", "home_games_7d"), ("AWAY", "away_games_7d")):
        v = game.get(key)
        out[side] = [] if last[side] is None else [last[side]]
        if v not in (None, ""):
            if not re.fullmatch(r"[0-7]", str(v).strip()):
                raise Refuse(f"{key} {v!r} is not a number of games from 0 to 7")
            out[side] = [day - 7] * int(v)
    return out


def tpdf(z, nu):
    return (1 + z * z / nu) ** (-(nu + 1) / 2)


def pmf(mu, s, nu, w, sup):
    f = tpdf((sup - mu) / s, nu) * w
    return f / f.sum()


def moments(p, sup):
    m = float(p @ sup)
    return m, float(np.sqrt(p @ (sup - m) ** 2))


def price(c, pm, MR, pt, TR):
    """(p, p_push, measure) of one contract, or (None, None, reason). p + p_push + p(other side) = 1 in every family."""
    fam, side = str(c.get("family") or "").upper(), str(c.get("side") or "").upper()
    per = str(c.get("period") or "").upper()
    if re.search(r"HALF|QUARTER|PERIOD_|FIRST_|SECOND_", per):
        return None, None, f"period {per} is not modelled"
    if fam not in ("HANDICAP", "TOTAL", "WINNER"):
        return None, None, f"family {fam or '(none)'} is not modelled"
    if side not in (("OVER", "UNDER") if fam == "TOTAL" else ("HOME", "AWAY")):
        return None, None, f"side {side or '(none)'} does not fit {fam}"
    L = 0.0
    if fam != "WINNER":
        try:
            L = float(str(c.get("line")).replace("−", "-"))
        except (TypeError, ValueError):
            return None, None, f"line {c.get('line')!r} is not a number"
        if not np.isfinite(L):
            return None, None, f"line {c.get('line')!r} is not a number"
    if fam == "TOTAL":
        x, p, z = TR, pt, (TR - L if side == "OVER" else L - TR)
    else:
        x, p, z = MR, pm, (MR if side == "HOME" else -MR) + L
    del x
    if abs(L * 4 - round(L * 4)) < 1e-9 and abs(L * 2 - round(L * 2)) > 1e-9:
        return None, None, "quarter lines are not modelled"
    return float(p[z > 1e-9].sum()), float(p[np.abs(z) < 1e-9].sum()), fam


def rows(contracts, pm, MR, pt, TR, basis, missing=()):
    mm, sm = moments(pm, MR)
    mt, st = moments(pt, TR)
    out = []
    for c in contracts:
        r = dict(c)
        p, push, why = price(c, pm, MR, pt, TR)
        if p is None:
            r.update(p=None, p_push=None, basis="refused: " + why, info_missing=list(missing))
        else:
            tot = why == "TOTAL"
            r.update(p=min(max(p, 1e-6), 1 - 1e-6), p_push=push, basis=basis, info_missing=list(missing), mean=round(mt if tot else mm, 2), sd=round(st if tot else sm, 2))
        out.append(r)
    return out


def refused(contracts, why, missing=()):
    return [dict(c, p=None, p_push=None, basis=f"refused: {why}", info_missing=list(missing)) for c in contracts]


def couple(pm, MR, pt, TR, seed, iters=200, cap=20000):
    """Final scores whose margin and total follow pm and pt exactly (up to parity): iterative fitting of `seed(h, a)`.

    A margin and a total of different parity cannot happen together, so both marginals are first given the same share of
    even values (their average); this moves each by well under 0.02."""
    ev_m, ev_t = pm[MR % 2 == 0].sum(), pt[TR % 2 == 0].sum()
    e = (ev_m + ev_t) / 2
    pm = np.where(MR % 2 == 0, pm * e / ev_m, pm * (1 - e) / (1 - ev_m))
    pt = np.where(TR % 2 == 0, pt * e / ev_t, pt * (1 - e) / (1 - ev_t))
    im, it = np.flatnonzero(pm > 1e-7), np.flatnonzero(pt > 1e-7)
    m, t = (x.ravel() for x in np.meshgrid(MR[im], TR[it], indexing="ij"))
    a_, b_ = (x.ravel() for x in np.meshgrid(im, it, indexing="ij"))
    k = ((m + t) % 2 == 0) & (np.abs(m) <= t)
    m, t, a_, b_ = m[k], t[k], a_[k], b_[k]
    h, a = (t + m) // 2, (t - m) // 2
    w = np.maximum(seed(h, a), 1e-12)
    w /= w.sum()
    for _ in range(iters):
        q = np.bincount(a_, w, len(MR))
        w *= np.divide(pm, q, out=np.zeros(len(MR)), where=q > 0)[a_]
        q = np.bincount(b_, w, len(TR))
        w *= np.divide(pt, q, out=np.zeros(len(TR)), where=q > 0)[b_]
        if np.abs(np.bincount(a_, w, len(MR)) - pm).sum() < 1e-4:
            break
    w /= w.sum()
    if len(w) > cap:                                   # an even-spaced sample keeps every probability within about 0.001
        o = np.lexsort((t, m))
        c = np.cumsum(w[o])
        j = o[np.minimum(np.searchsorted(c, (np.arange(cap) + .5) / cap), len(o) - 1)]
        j, n = np.unique(j, return_counts=True)
        h, a, w = h[j], a[j], n / cap
    return h.astype(int), a.astype(int), w


def joint_dict(h, a, w, basis, note):
    return dict(home=h, away=a, w=w, extra={}, basis=basis, note=note)
