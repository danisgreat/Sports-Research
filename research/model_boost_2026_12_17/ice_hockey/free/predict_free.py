"""Ice hockey probabilities without any bookmaker number (22 December 2026).

    rows = predict(game, contracts, as_of=None)     # contracts from ml.one_chat_ops.contracts_for
    dist = joint(game, as_of=None)                  # one weight per possible final score

Two dynamic Poisson models of regulation goals are mixed, with weights fixed per league group on 2016-2022 games: the main model's
("v4") and the retuned one of the unfinished improve_model round ("tuned": slower gains, NHL xG and shot attempts in the updates,
league calibration shrunk toward all leagues). Each gives a grid of regulation scores with learnt weights for level games and for
one- and two-goal margins (empty net); a level game adds one goal for the overtime or shoot-out winner.
The contract line is only the threshold. Prices, openers, closers and free text in `game` are never read.

Schedule: rest is measured from the last game in the saved state only while that state is complete up to the day before the game.
Later games use the league's typical rest unless home_last_played / away_last_played (ISO dates, league-local) are given.
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import importlib.util
import io
import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

HERE = Path(__file__).resolve().parent
EPOCH = dt.date(1970, 1, 1)
GAP = "schedule since the saved state (last game dates)"
NORTH_AMERICA = ("NHL", "NHL Preseason", "AHL")
POOL = {"NHL Preseason": "NHL", "Winter Olympics (men)": "IIHF World Championship"}      # competitions of the same teams share one set of ratings
ZONE = {"KHL": "Europe/Moscow", "AIHL": "Australia/Sydney", "Kazakhstan Pro Hokei Ligasy": "Asia/Almaty",
        "Jastar Hokei Ligasy": "Asia/Almaty", **{c: "America/New_York" for c in NORTH_AMERICA}}

_spec = importlib.util.spec_from_file_location("_hockey_main_names", HERE.parent / "predict.py")
_main = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_main)         # only its name matching and regulation grid are used
G = _main.G


class Refuse(ValueError):
    missing = ()


# ------------------------------------------------------------------------------------------------ kind of side: never mixed
_WOMEN = re.compile(r"\b(women|womens|woman|ladies|girls|female|fem|femin\w*|femen\w*|femmin\w*|damen|frauen|dam|damer|kvinn\w*|kvinder|naiset|naisten"
                    r"|zeny|zen|zien|zenska|kobiet\w*|wnba|wnbl|wcba|wkbl|ncaaw|pwhl|sdhl|dfel|auroraliiga|жен\w*|жхл)\b")
_AGE = re.compile(r"\b(?:u|under|j)[ -]?(1[4-9]|2[0-3])s?\b|\b(1[4-9]|2[0-3])u\b")
_JUNIOR = re.compile(r"\b(junior\w*|jr|youth|jugend|juvenil|nuorten|jastar|elj|mhl|ohl|whl|qmjhl|ushl|молод\w*|юниор\w*|мхл)\b")
_RESERVE = re.compile(r"\b(g league|gleague|d league|summer league|development league|reserves?|2nd team|second team|farm)\b")


def _plain(text):
    s = "".join(c for c in unicodedata.normalize("NFKD", str(text or "")) if not unicodedata.combining(c)).lower()
    s = re.sub(r"\b(university|univ|u)\.? for women", " ", s.replace("'", "").replace("\u2019", "").replace(".", ""))
    return re.sub(r"[^\w ]+|_", " ", s).split()


def kind(text, side=False):
    """(women, age, reserve) of a side or competition name; age is None for seniors, a number for under-NN, 0 for 'junior' without one."""
    t = _plain(text)
    s = " ".join(t)
    women = bool(_WOMEN.search(s)) or (("w" in t[1:]) if side else "w" in t)
    m = _AGE.search(s)
    age = int(m.group(1) or m.group(2)) if m else 0 if _JUNIOR.search(" ".join(t[1:]) if side and t[:1] == ["junior"] else s) else None
    rest = [w for w in t[1:] if w not in ("w", "women", "ladies") and not _AGE.fullmatch(w)]
    reserve = bool(_RESERVE.search(s)) or (side and (bool({"ii", "iii", "2", "3"} & set(rest)) or rest[-1:] == ["b"]))
    return women, age, reserve


def _game_kind(text, sides):
    k = kind(text)
    return k[0] or sides[0][0] or sides[1][0], k[1], k[2]


def _join(comp, side):
    """Kind of a side inside a competition: what either of the two names says."""
    return comp[0] or side[0], comp[1] if side[1] is None else side[1], comp[2] or side[2]


def _same(a, b):
    return a[0] == b[0] and a[2] == b[2] and ((a[1] is None) == (b[1] is None)) and (not a[1] or not b[1] or a[1] == b[1])


def _word(k):
    return " ".join(w for w in ("women" if k[0] else "", "" if k[1] is None else f"under {k[1]}" if k[1] else "junior", "reserve or affiliate" if k[2] else "") if w) or "senior men"


_COUNTRY = {"czechia": "czech", "bohemia": "czech", "swiss": "switzerland", "finnish": "finland", "danish": "denmark", "german": "germany", "swedish": "sweden",
            "spanish": "spain", "italian": "italy", "greek": "greece", "israeli": "israel", "lithuanian": "lithuania", "australian": "australia",
            "chinese": "china", "mexican": "mexico", "philippine": "philippines", "austrian": "austria", "slovakian": "slovakia", "slovak": "slovakia",
            "polish": "poland", "norwegian": "norway", "belarusian": "belarus", "turkish": "turkey", "french": "france", "russian": "russia", "ukrainian": "ukraine",
            "british": "england", "uk": "england", "scotland": "england", "britain": "england", "latvian": "latvia", "kazakh": "kazakhstan", "algerian": "algeria",
            **{c: c for c in "czech switzerland finland denmark germany sweden spain italy greece israel lithuania australia china mexico philippines austria slovakia "
                             "poland norway belarus turkey france russia ukraine england latvia kazakhstan algeria estonia belgium netherlands portugal hungary romania "
                             "bulgaria croatia serbia slovenia bosnia montenegro macedonia kosovo albania cyprus iceland ireland georgia armenia azerbaijan iran iraq "
                             "lebanon jordan syria qatar bahrain kuwait egypt tunisia morocco senegal angola nigeria rwanda brazil argentina chile uruguay colombia "
                             "venezuela ecuador peru bolivia paraguay panama japan korea taiwan indonesia malaysia thailand vietnam mongolia india zealand canada "
                             "uzbekistan luxembourg".split()}}


def _accept(text, comp, home):
    """Is `comp`, found from the words of `text`, really that competition? Not when another country or a lower division is named."""
    t = _plain(text)
    named = {_COUNTRY[w] for w in t if w in _COUNTRY}
    return not (home and named and home not in named) and not _LOWER.search(" ".join(t))


_LOWER = re.compile(r"\b(del ?2|mestis|swiss league|chance liga|maxa liga|1 liga|2 liga|liga 1|(second|2nd) (division|league|liga|tier)|1 division|division (1|2|3|i|ii|iii)|hockeyettan)\b")
_HOME = {"DEL": "germany", "Swiss National League": "switzerland", "HockeyAllsvenskan": "sweden", "SHL": "sweden", "Liiga": "finland",
         "Czech Extraliga": "czech", "Denmark Metal Ligaen": "denmark", "Czech U20 Extraliga": "czech", "Finland U20 SM-sarja": "finland",
         "Kazakhstan Pro Hokei Ligasy": "kazakhstan", "Latvia Premjerliga": "latvia", "AIHL": "australia", "Jastar Hokei Ligasy": "kazakhstan"}


def _competition(text, sides):
    """(modelled competition of the same kind or None, kind of the game). A women's side makes it a women's game."""
    gk, comp = _game_kind(text, sides), next((c for c in params()["mix"] if c.lower() == text.strip().lower() and c != "_other"), None)
    if comp is None:
        comp = "Czech U20 Extraliga" if "elj" in _plain(text) else _main.resolve_comp(text)     # ELJ: Extraliga junioru, not the senior league
        comp = comp if comp and _accept(text, comp, _HOME.get(comp)) else None
    if comp is None or not _same(kind(comp), gk):
        return None, gk
    if all(k[1] is not None or k[2] for k in sides):         # two junior or reserve sides in a league that has none: another competition
        ck, pool = kind(comp), POOL.get(comp, comp)
        have = {_join(ck, kind(t, True)) for t in params()["final"]["v4"]["teams"].get(pool, {})}
        if not any(_same(_join(ck, k), h) for k in sides for h in have):
            return None, gk
    return comp, gk


# ------------------------------------------------------------------------------------------------ ratings (same rule as rate2)
class Rater:
    """Attack/defence ratings on regulation goals. State: teams[pool][name] = [att, dfn, last, n, since, ewt, ewm];
    pools[pool] = [mu, home, first_day, n, mbar, goals_per_attempt]. Games of one day never see each other."""

    def __init__(self, params, teams=None, pools=None):
        self.p, self.teams, self.pools = params, teams or {}, pools or {}

    def par(self, pool):
        return {**self.p, **(self.p.get("per_pool") or {}).get(pool, {})}

    def day(self, day, games):
        pend = []
        for g in games:
            pool, lo = POOL.get(g["comp"], g["comp"]), g.get("lo") or day         # lo: first possible day of a game whose day was not printed; it sits on its last possible one
            q = self.par(pool)
            pl = self.pools.setdefault(pool, [math.log(1.45), q["home0"], day, 0, None, None])
            tm = self.teams.setdefault(pool, {})
            for t in (g["home"], g["away"]):
                if t not in tm:
                    new = day - pl[2] > 200
                    tm[t] = [q["new_att"] if new else 0.0, q["new_def"] if new else 0.0, None, 0, 0, 0.0, 0.0]
                elif tm[t][2] is not None and lo - tm[t][2] > q["gap_days"] and g["comp"] != "NHL Preseason":
                    s = tm[t]
                    s[0], s[1], s[5], s[6], s[4] = s[0] * q["shrink"], s[1] * q["shrink"], s[5] * .5, s[6] * .5, 0
            h, a = tm[g["home"]], tm[g["away"]]
            sc = q["pre_scale"] if g["stage"] == "PRESEASON" else 1.0
            hadv = 0.0 if g["neutral"] else pl[1]
            eh = math.exp(pl[0] + sc * (hadv / 2 + h[0] - a[1]))
            ea = math.exp(pl[0] + sc * (-hadv / 2 + a[0] - h[1]))
            m = 0.5 * (math.log(eh) + math.log(ea))
            pl[4] = m if pl[4] is None else pl[4]
            pl[4] += 0.01 * (m - pl[4])
            kk = q["k"] * (q["k_pre"] if g["stage"] == "PRESEASON" else q["k_po"] if g["stage"] == "PLAYOFF" else 1.0)
            ks = [kk * (1.0 + q.get("k_early", 0.0)) if (q.get("k_early") and s[4] < q.get("n_early", 10)
                                                         and g["stage"] != "PRESEASON") else kk for s in (h, a)]
            gh, ga, raw = g["rh"], g["ra"], None
            if g["xh"] is not None and g["xa"] is not None:
                wx, ws = q["wx"], q.get("ws", 0.0)
                if g["sh"] is not None and g["sa"] is not None:
                    raw = (g["rh"] + g["ra"], g["sh"] + g["sa"])
                r = pl[5] if pl[5] is not None else 0.05
                sgh = g["sh"] * r if g["sh"] is not None else gh
                sga = g["sa"] * r if g["sa"] is not None else ga
                if wx > 0 or ws > 0:
                    gh = (1 - wx - ws) * g["rh"] + wx * g["xh"] + ws * sgh
                    ga = (1 - wx - ws) * g["ra"] + wx * g["xa"] + ws * sga
            pend.append((pl, q, h, a, gh, ga, eh, ea, ks, g["neutral"], raw))
            for s in (h, a):
                s[2] = max(lo, s[2] or lo)
                s[3] += 1
                s[4] += g["stage"] != "PRESEASON"
        for pl, q, h, a, gh, ga, eh, ea, (kh, ka), neu, raw in pend:
            w, rt, rm = q["ew"], (gh + ga) - (eh + ea), (gh - ga) - (eh - ea)
            h[5], a[5] = (1 - w) * h[5] + w * rt, (1 - w) * a[5] + w * rt
            h[6], a[6] = (1 - w) * h[6] + w * rm, (1 - w) * a[6] - w * rm
            h[0] += kh * (gh - eh)
            a[1] -= ka * (gh - eh)
            a[0] += ka * (ga - ea)
            h[1] -= kh * (ga - ea)
            pl[3] += 1
            pl[0] += max(q["k_mu"], 1.0 / (pl[3] + 10)) * math.log((gh + ga + 1.0) / (eh + ea + 1.0))
            if not neu:
                pl[1] += max(q["k_home"], 1.0 / (pl[3] + 30)) * ((gh - ga) - (eh - ea)) / (eh + ea + 1.0)
            if raw is not None:
                r = raw[0] / max(raw[1], 1)
                pl[5] = 0.995 * (r if pl[5] is None else pl[5]) + 0.005 * r


@lru_cache(maxsize=1)
def params():
    return json.loads(gzip.decompress((HERE / "params/hockey_free.json.gz").read_bytes()))


@lru_cache(maxsize=1)
def _recent():
    text = gzip.decompress((HERE / "params/hockey_recent.csv.gz").read_bytes()).decode("utf8")
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        g = {k: (float(r[k]) if r[k] != "" else None) for k in ("rh", "ra", "xh", "xa", "sh", "sa")}
        out.append({**g, "day": int(r["day"]), "comp": r["comp"], "stage": r["stage"], "home": r["home"], "away": r["away"],
                    "neutral": r["neutral"] == "1"})
    return out


@lru_cache(maxsize=24)
def _state(cut):
    """Both raters with every game dated before day `cut` (None: everything up to the state date)."""
    P = params()
    src = P["final"] if cut is None else P["snapshot"]
    conf = P["raters"] if cut is None else P.get("raters_replay", P["raters"])      # a replay uses the settings fitted before 2026
    out = {}
    for name in conf:
        s = json.loads(json.dumps(src[name]))
        out[name] = Rater(conf[name], s["teams"], s["pools"])
    if cut is not None:
        byday = {}
        for g in _recent():
            if g["day"] < cut:
                byday.setdefault(g["day"], []).append(g)
        for d in sorted(byday):
            for r in out.values():
                r.day(d, byday[d])
    return out


# ------------------------------------------------------------------------------------------------ request handling
def _day(d):
    return (d - EPOCH).days


def _date(text, what):
    try:
        return dt.date.fromisoformat(str(text).strip()[:10])
    except ValueError:
        raise Refuse(f"{what} '{str(text)[:20]}' is not a readable ISO date") from None


def _when(game, comp):
    """(UTC game day used by the ratings, league-local game date). No start time: the day after the saved state."""
    s = str(game.get("scheduled_start") or "").strip()
    if not s:
        return None, None
    try:
        t = dt.datetime.fromisoformat(s)
    except ValueError:
        raise Refuse(f"scheduled_start '{s[:30]}' is not a readable ISO time") from None
    if len(s) <= 10 or t.tzinfo is None:
        return _day(t.date()), t.date()
    return _day(t.astimezone(dt.timezone.utc).date()), t.astimezone(ZoneInfo(ZONE.get(comp, "Europe/Berlin"))).date()


def _side_name(game, side):
    v = game.get(side)
    return v.strip() if isinstance(v, str) else ""


def _setup(game, as_of):
    P = params()
    ctext = str(game.get("competition") or "")
    sides = [kind(_side_name(game, x), True) for x in ("home", "away")]
    comp, gk = _competition(ctext, sides)
    lines = game.get("lines")
    if comp == "NHL" and re.search(r"pre-?season", " ".join(x for x in lines if isinstance(x, str)) if isinstance(lines, (list, tuple))
                                   else "", re.I):
        comp = "NHL Preseason"
    text = f"{ctext} {game.get('stage') or ''}"
    stage = "PRESEASON" if comp == "NHL Preseason" else "PLAYOFF" if re.search(
        r"play-?off|\bfinals?\b|semi-?final|quarter-?final|stanley cup", text, re.I) else "REG"
    gday, local = _when(game, comp)
    missing, notes = [], []
    if gday is None:
        gday, local = P["state_day"] + 3, EPOCH + dt.timedelta(days=P["state_day"] + 3)
        missing.append("scheduled start")
    cut = gday
    if as_of is not None:
        cut = min(cut, _day(_date(as_of, "as_of")))
    if cut <= P["snapshot_day"]:
        raise Refuse(f"as_of/game date {EPOCH + dt.timedelta(days=cut)} is before the committed replay window "
                     f"(from {EPOCH + dt.timedelta(days=P['snapshot_day'] + 1)}); no probability given")
    replay = cut <= P["state_day"]
    through = (cut - 1) if replay else P.get("full_day", P["state_day"])            # the last day whose games are all in the state
    through = min(through, P.get("through", {}).get(comp, through))                 # a league whose source ends earlier
    st = _state(cut if replay else None)
    year = min(P["cal"]["v4"]) if replay else max(P["cal"]["v4"])       # replays: calibration fitted before 2026
    return dict(P=P, comp=comp, stage=stage, gday=gday, local=local, through=through, st=st, year=year, replay=replay, missing=missing, notes=notes, sides=sides, kind=gk)


def _rests(game, S, names):
    """Rest days per side. Supplied last_played dates win; else the saved state if it is complete to the day before; else typical."""
    P, typ = S["P"], S["P"]["typical_rest"].get(S["comp"], 3)
    pool = POOL.get(S["comp"], S["comp"])
    # Ratings use UTC days. A North American matinee shares its UTC day with the evening before, which the state cannot hold yet.
    fresh = S["gday"] - S["through"] <= 1 and (S["comp"] not in NORTH_AMERICA or _day(S["local"]) <= S["through"])
    out, stale = [], False
    for side, nm in zip(("home", "away"), names):
        given = game.get(f"{side}_last_played")
        if given not in (None, ""):
            d = _date(given, f"{side}_last_played")
            if d >= S["local"]:
                raise Refuse(f"{side}_last_played {d} is not before the game day {S['local']}")
            out.append(min((S["local"] - d).days, 30))
            continue
        t = S["st"]["v4"].teams.get(pool, {}).get(nm) if nm else None
        if fresh and t is not None and t[2] is not None:
            out.append(min(S["gday"] - t[2], 30))
        elif fresh and nm:
            out.append(30)
        else:
            out.append(typ)
            stale = True
    if stale:
        S["missing"].append(GAP)
        S["notes"].append(f"typical rest ({typ} days) used where the last game date is unknown")
    S["notes"].append(f"rest {out[0]} v {out[1]} days")
    return out


def _component(S, name, names, rest, neutral):
    P, comp, stage = S["P"], S["comp"], S["stage"]
    cal = P["cal"][name][S["year"]]
    c = cal.get(comp) or cal["_pooled"]
    R = S["st"][name]
    pool = POOL.get(comp, comp)
    pl = R.pools.get(pool)
    q = R.par(pool)
    mu, hadv = (pl[0], pl[1]) if pl else (math.log(P["generic_rate"]), P["generic_home"])
    sides = []
    for nm in names:
        t = R.teams.get(pool, {}).get(nm) if nm else None
        if t is None:
            now = [v for v in R.teams.get(pool, {}).values() if v[2] is not None and S["gday"] - v[2] < 400 and v[3] >= 10]
            sides.append([sum(v[i] for v in now) / len(now) if now else 0.0 for i in (0, 1)] + [30, 0.0, 0.0])     # no games known: average side
        else:
            brk = t[2] is not None and S["gday"] - t[2] > q["gap_days"] and comp != "NHL Preseason"
            s, e = (q["shrink"], .5) if brk else (1.0, 1.0)
            sides.append([t[0] * s, t[1] * s, t[3], t[5] * e, t[6] * e])
    h, a = sides
    sc = q["pre_scale"] if stage == "PRESEASON" else 1.0
    hadv = 0.0 if neutral else hadv
    lh, la = math.exp(mu + sc * (hadv / 2 + h[0] - a[1])), math.exp(mu + sc * (-hadv / 2 + a[0] - h[1]))
    x = _main._features(rest[0], rest[1], stage, h[2], a[2], h[3] + a[3], h[4] - a[4])
    lh, la = lh * math.exp(float(x @ np.array(c["gh"]))), la * math.exp(float(x @ np.array(c["ga"])))
    mref = pl[4] if pl else 0.5 * (math.log(lh) + math.log(la))
    grid = _main._grid(lh, la, c["theta"], mref)
    ot = 1 / (1 + math.exp(-(c["beta"][0] + c["beta"][1] * (math.log(lh) - math.log(la)))))
    return grid, ot, lh, la


_X, _Y = np.meshgrid(np.arange(G), np.arange(G), indexing="ij")
_TIE = _X == _Y


def _team(raw, look, day):
    """Same name first, the club seen last if it is stored under two spellings (a returning club keeps its old ratings), then the main matcher."""
    if not look:
        return None
    if raw in look and (look[raw]["last"] or 0) >= day - 500:
        return raw
    key = _main._norm(raw)
    same = [c for c in look if _main._norm(c) == key]
    if same:
        same += [c for c in look if c not in same and sorted(_main._toks(c)) == sorted(_main._toks(raw)) and (look[same[0]]["last"] or 0) < day - 500]
        return max(same, key=lambda c: look[c]["last"] or 0)
    return _main.resolve_team(raw, look, day)


def _outcomes(game, as_of):
    """Every possible final score: arrays home, away, weight, regulation home, regulation away; plus the setup record."""
    if not isinstance(game, dict):
        raise Refuse("the game record is not a dictionary")
    S = _setup(game, as_of)
    P, comp = S["P"], S["comp"]
    pool = POOL.get(comp, comp)
    known = S["st"]["v4"].teams.get(pool, {})
    ck, names = kind(comp) if comp else None, []
    for side, sk in zip(("home", "away"), S["sides"]):
        raw, nm = _side_name(game, side), None
        if comp and _main._norm(raw):
            want = _join(ck, sk)
            nm = _team(raw, {k: {"last": v[2]} for k, v in known.items() if _same(_join(ck, kind(k, True)), want)}, S["gday"])
        names.append(nm)
        if nm is None:
            S["missing"].append(f"{side} team not in the ratings: {raw[:60] or 'no name'}")
            S["notes"].append(f"{side} '{raw[:40]}' ({_word(_join(ck or S['kind'], sk))}) has no rated games: taken as an average side")
            if comp is not None:                            # 112 such sides lost their first rated game by 0.8 goals on average, so "average" is not right either
                no = Refuse(f"{side} '{raw[:40]}' ({_word(_join(ck, sk))}) has no rated games in this league, so no number is given (check the spelling)")
                no.missing = list(S["missing"])
                raise no
    if names[0] is not None and names[0] == names[1]:
        raise Refuse(f"home and away both match '{names[0]}'")
    if comp is None:
        S["missing"].append(f"competition not in the ratings: {str(game.get('competition') or 'not given')[:60]}")
        no = Refuse(f"competition '{str(game.get('competition'))[:40]}' ({_word(S['kind'])}) has no past results on file, so its scoring level is not known and no number is given")
        no.missing = list(S["missing"])
        raise no
    rest = _rests(game, S, names)
    mix = P.get("mix_replay", P["mix"]) if S["replay"] else P["mix"]
    w = mix.get(comp, mix["_other"])
    grid, tie_home, tie_draw, rates = np.zeros((G, G)), np.zeros(G), np.zeros(G), []
    for name, wt in (("v4", 1 - w), ("tuned", w)):
        if wt <= 0:
            continue
        g, ot, lh, la = _component(S, name, names, rest, bool(game.get("neutral")))
        cal = P["cal"][name][S["year"]]
        draw = 0.0 if S["stage"] == "PLAYOFF" else cal.get(comp, cal["_pooled"]).get("draw", 0.0)      # US colleges: level after overtime is an official tie
        grid += wt * g
        tie_home += wt * ot * (1 - draw) * np.diag(g)
        tie_draw += wt * draw * np.diag(g)
        rates.append((wt, lh, la))
    tie = np.diag(grid)
    x = np.arange(G)
    home = np.concatenate([_X[~_TIE], x + 1, x])
    away = np.concatenate([_Y[~_TIE], x, x + 1])
    weight = np.concatenate([grid[~_TIE], tie_home, tie - tie_draw - tie_home])
    rh, ra = np.concatenate([_X[~_TIE], x, x]), np.concatenate([_Y[~_TIE], x, x])
    if tie_draw.any():
        home, away, weight, rh, ra = (np.concatenate([u, v]) for u, v in ((home, x), (away, x), (weight, tie_draw), (rh, x), (ra, x)))
    S.update(names=names, tie=float(tie.sum()), ot=float(tie_home.sum() / max((tie - tie_draw).sum(), 1e-12)),
             lh=sum(r[0] * r[1] for r in rates), la=sum(r[0] * r[2] for r in rates), mix=w)
    return home, away, weight / weight.sum(), rh, ra, S


def _basis(S):
    return (f"{S['comp'] or 'unknown league'}: {S['names'][0] or '?'} v {S['names'][1] or '?'}, regulation rates {S['lh']:.2f}-{S['la']:.2f}, "
            f"level after 60 min {S['tie']:.3f}, tuned-model weight {S['mix']:.2f}; ratings through "
            f"{EPOCH + dt.timedelta(days=S['through'])}; " + "; ".join(S["notes"]) + (f"; training cutoff {S['P']['training_cutoff']}" if S["P"].get("training_cutoff") else ""))


def joint(game, as_of=None):
    try:
        h, a, w, rh, ra, S = _outcomes(game, as_of)
    except Refuse:
        return None
    return {"home": h.astype(float), "away": a.astype(float), "w": w, "extra": {"reg_home": rh.astype(float), "reg_away": ra.astype(float)},
            "basis": _basis(S), "note": "final score including overtime and the shoot-out goal; reg_* is the score after 60 minutes"}


def _line(c):
    s = str(c.get("line", "") if c.get("line") is not None else "").strip()
    if s in ("", "None"):
        return None
    try:
        v = float(s)
    except ValueError:
        return float("nan")
    return v if math.isfinite(v) else float("nan")


def predict(game, contracts, as_of=None):
    rows = [dict(c) for c in contracts]
    try:
        h, a, w, rh, ra, S = _outcomes(game, as_of)
    except Refuse as exc:
        for r in rows:
            r.update(p=None, p_push=None, basis=f"refused: {exc}", info_missing=list(exc.missing))
        return rows
    basis = _basis(S)
    for r in rows:
        fam, side, k = str(r.get("family") or "").upper(), str(r.get("side") or "").upper(), _line(r)
        end = str(r.get("endpoint") or "").upper()
        reg = "REG" in end and "OT" not in end
        x, y = (rh, ra) if reg else (h, a)
        r.update(p=None, p_push=None, info_missing=sorted(set(S["missing"])))
        if fam in ("WINNER", "MONEYLINE", "ML"):
            fam, k = "WINNER", 0.0
        if k is None or k != k:
            r["basis"] = "refused: no readable line"
            continue
        if fam in ("WINNER", "HANDICAP") and side in ("HOME", "AWAY"):
            v = ((x - y) if side == "HOME" else (y - x)) + (k if fam == "HANDICAP" else 0.0)
            val = x - y
        elif fam == "TOTAL" and side in ("OVER", "UNDER"):
            v = ((x + y) - k) * (1 if side == "OVER" else -1)
            val = x + y
        else:
            r["basis"] = f"refused: {fam or 'contract'} {side} is not modelled for ice hockey"
            continue
        m = float(w @ val)
        r.update(p=float(min(max(w[v > 1e-9].sum(), 1e-6), 1 - 1e-6)), p_push=float(w[np.abs(v) <= 1e-9].sum()), mean=m,
                 sd=float(math.sqrt(max(w @ (val - m) ** 2, 0.0))),
                 basis=basis + ("; 60-minute endpoint" if reg else "; final incl. overtime and shoot-out goal"))
    return rows
