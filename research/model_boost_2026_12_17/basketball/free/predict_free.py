"""Basketball probabilities without any bookmaker number (refitted 25 December 2026 on the completed results table; training cutoff 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00:00Z).

    rows = predict(game, contracts, as_of=None)     # contracts from ml.one_chat_ops.contracts_for
    dist = joint(game, as_of=None)                  # weighted final scores, same numbers as predict()

Expected margin and total come from five team ratings, stacked per class (NBA, college, other pro leagues): the main model's three
online ratings, a whole-season ridge rating, and the same ridge on points per possession with part of the 3-point and free-throw
luck taken out, times an expected pace. A small tree model adds rest, form and context. WNBA keeps the main model's mean.
The spread is the league's past error size, wider early in the season; shapes come from past errors, not from a normal curve.
The contract line is only the threshold. Prices, openers, closers and free text in `game` are never read.

Dates are read in the league's own time zone. Rest is measured from the last game in the saved state only while that state is
complete up to the day before the game. Later games use the league's typical rest unless home_last_played / away_last_played
(ISO dates, league-local; optionally home_games_7d, home_road_games, home_last_city and the away twins) are given.
"""
from __future__ import annotations

import csv
import gzip
import importlib.util
import io
import json
import math
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
GAP = "schedule since the saved state (last game dates)"
GENERIC = "Basketball/__generic__"
ZONES = (("NBA", "America/New_York"), ("NCAA", "America/New_York"), ("Mexico", "America/Mexico_City"), ("China", "Asia/Shanghai"),
         ("NBL", "Australia/Sydney"), ("Asian", "UTC"), ("African", "UTC"), ("World", "UTC"), ("PBA", "Asia/Manila"), ("Japan", "Asia/Tokyo"),
         ("KBL", "Asia/Seoul"), ("Israel", "Asia/Jerusalem"))


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = sys.modules[name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_main = _module("_basketball_main_model", SPORT / "predict.py")              # ratings state, name matching, tree reader
_feat = _module("_basketball_free_places", SPORT / "improve_data/features.py")   # college venues, B.LEAGUE and KBL ratings
_extra = _module("_basketball_free_extra", HERE / "extra.py")                # leagues rated from their own official site
pools = _module("_basketball_free_pools", HERE / "pools.py")                 # which competitions share team ratings
M = _main.M = _module("_basketball_free_ratings", SPORT / "model.py")        # a private copy: the older model keeps its own pools
M.pool_of = pools.pool_of
_main.PAR = HERE / "params/state"                                           # this model's own ratings and trees (refit.py); ../params belongs to the older model
CUTOFF = "2026-12-21T13:00:00Z"                                             # 22 December 2026, 12:00 AM AEDT: nothing that finished later was used in training


class Refuse(ValueError):
    missing = ()


# ------------------------------------------------------------------------------------------------ kind of side: never mixed
_WOMEN = re.compile(r"\b(women|womens|woman|ladies|girls|female|fem|femin\w*|femen\w*|femmin\w*|damen|frauen|dam|damer|kvinn\w*|kvinder|naiset|naisten"
                    r"|zeny|zen|zien|zenska|kobiet\w*|wnba|wnbl|wcba|wkbl|ncaaw|pwhl|sdhl|dfel|auroraliiga|жен\w*|жхл)\b")
_AGE = re.compile(r"\b(?:u|under|j)[ -]?(1[4-9]|2[0-3])s?\b|\b(1[4-9]|2[0-3])u\b")
_JUNIOR = re.compile(r"\b(junior\w*|jr|youth|jugend|juvenil|nuorten|jastar|mhl|ohl|whl|qmjhl|ushl|молод\w*|юниор\w*|мхл)\b")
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


@lru_cache(maxsize=8192)
def _kind(name):
    return kind(name, True)


def _game_kind(text, sides):
    """A women's side makes it a women's game, whatever the competition is called."""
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


_LOWER = re.compile(r"\b(a2|b2|b3|serie [bc]|pro ?[ab]|leb|primera feb|segunda feb|(second|2nd) (division|league|liga|tier)|2 ?bundesliga|2 liga|1 liga|nationale"
                    r"|division (2|3|ii|iii)|d(2|3|ii|iii)|naia|juco|mpbl|cibacopa|leumit|national league|elite 2|divisioona b)\b")
_HOME = {"Basketball/NBL": "australia", "Basketball/WNBL": "australia", "Basketball/China NBL": "china", "Basketball/LBA Serie A": "italy",
         "Basketball/Liga ACB": "spain", "Basketball/Germany Bundesliga": "germany", "Basketball/Greek Basket League": "greece",
         "Basketball/Israel Super League": "israel", "Basketball/Lithuania LKL": "lithuania", "Basketball/Lithuania NKL": "lithuania",
         "Basketball/Finland Korisliiga": "finland", "Basketball/Finland Men's I Divisioona A": "finland", "Basketball/Mexico LNBP": "mexico",
         "Basketball/PBA Governors' Cup": "philippines", "Basketball/PBA Philippine Cup": "philippines", "Basketball/PBA Commissioner's Cup": "philippines", "Basketball/Turkish Super League": "turkey", "Basketball/Czech women's 1. liga": "czech", "Basketball/Algeria Super Division": "algeria",
         "Basketball/El Salvador LMB": "salvador", "Basketball/Japan B.LEAGUE": "japan", "Basketball/KBL": "korea"}


@lru_cache(maxsize=1)
def params():
    return json.loads(gzip.decompress((HERE / "params/basketball_free.json.gz").read_bytes()))


STATE = _main.STATE_DATE = params()["state_date"]                            # last game day in the saved ratings; the older model keeps its own date


def _complete(comp):
    """The day up to which every finished game of this competition is in the ratings. Leagues differ: some sources stop on 15 December 2026."""
    c = params()["complete_to"]
    return date.fromisoformat(c.get(comp, c["*"]))


# asked for by the owner and still refused: what is on file and what is missing
NOT_SERVED = ((r"\blmkl\b|baltic.*(women|wbbl)|lithuania.*women", "the Lithuanian women's league (LMKL, also sold as Baltic WBBL) has only this season's results on file, 64 of its top division; "
               "120 since July 2025 and 30 tested games are needed. Missing: the dated results of season 2025-26 from a source that allows it"),
              (r"commissioner", "the forecasts for the PBA Commissioner's Cup were not proven better than its average (90 games since July 2025)"),
              (r"turk", "the Turkish league has 4 dated games of this season on file; 30 are needed. Missing: this season's game dates from a source that allows it"),
              (r"\btpbl\b", "the Taiwanese TPBL has 19 dated games of this season on file, the last of 2 December 2026; 30 are needed"),
              (r"gree(k|ce)|\bgbl\b", "the Greek league has 7 dated games since July 2025 on file; 120 are needed. Missing: game dates of its season from a source that allows it"))
MEN_QUALIFIERS = "forecast totals of men's national-team qualifiers were 3.9 points too low on 502 games since July 2025; 3 points is the limit"


def _held(text):
    """Why a competition with results on file gets no number."""
    c = pools.competition_of(text)
    return next((w for rx, w in NOT_SERVED if re.search(rx, text, re.I)), MEN_QUALIFIERS if c and pools.is_qualifier(c) and "Women" not in c else None)


@lru_cache(maxsize=1)
def _bank():
    with np.load(HERE / "params/basketball_shapes.npz") as z:
        return {k: z[k].astype(float) for k in z.files}


@lru_cache(maxsize=1)
def _recent():
    """{(pool, season): list of (day, home, away, neutral, weight, home pts, away pts, pace, home and away points per 100)}"""
    text = gzip.decompress((HERE / "params/basketball_recent.csv.gz").read_bytes()).decode("utf8")
    pools, out, num = params()["pools"], {}, (lambda s: float(s) if s else math.nan)
    for r in csv.reader(io.StringIO(text)):
        out.setdefault((pools[int(r[0])], int(r[1])), []).append(
            (int(r[2]), r[3], r[4], r[5] == "1", float(r[6])) + tuple(num(x) for x in r[7:12]))
    return out


# ------------------------------------------------------------------------------------------------ whole-season ratings
def _solve(rows, prior, lam, hl, day, two, kind):
    """Ridge solution with exponential time decay. rows: (day, home, away, neutral, weight, y_home, y_away or None)."""
    names = sorted({r[1] for r in rows} | {r[2] for r in rows})
    ix = {t: i for i, t in enumerate(names)}
    k = 2 if two else 1
    c = 2 if two else 1
    n = c + k * len(names)
    pr, reg = np.zeros(n), np.full(n, float(lam))
    pr[:c], reg[:c] = prior["base"][:c] if two else [prior["base"]], [20.0, 200.0][:c]
    for t, i in ix.items():
        pr[c + k * i:c + k * i + k] = _prior(prior, t, kind)
    a, b = np.diag(reg), reg * pr
    for d, h, w_, neu, w, *y in rows:
        wt = w * 0.5 ** ((day - d) / hl)
        i, j = c + k * ix[h], c + k * ix[w_]
        if two:
            e = 0.0 if neu else 0.5
            obs = (((0, 1, i, j + 1), (1.0, e, 1.0, -1.0), y[0]), ((0, 1, j, i + 1), (1.0, -e, 1.0, -1.0), y[1]))
        else:
            obs = (((0, i, j), (1.0, 1.0, 1.0), y[0]),)
        for p, v, val in obs:
            p, v = np.array(p), np.array(v)
            a[np.ix_(p, p)] += wt * np.outer(v, v)
            b[p] += wt * v * val
    x = np.linalg.solve(a, b)
    return x, ix


def _prior(prior, team, kind):
    v = prior["prior"].get(team)
    c = params()["ratings"][kind]["carry"]
    if kind.endswith("tempo"):
        return [c * v] if v is not None else [0.0]
    if v is not None:
        return [c * v[0], c * v[1]]
    return list(prior["newc"]) if prior.get("known", True) else [0.0, 0.0]


@lru_cache(maxsize=64)
def _fit(pool, season, cut, day, what, joined=False):
    """joined: clubs that changed their name count as one club, with last season's rating under the old name."""
    P = params()
    kind = f"{M.klass(pool)}|{what}"
    if pool not in P["priors"] or what not in P["priors"][pool]:
        return None
    pri = P["priors"][pool][what]
    prior = pri.get(str(season)) or pri["next"]
    same = _main._joins()[1] if joined else {}
    if joined:
        now = {c: next((prior["prior"][n] for n in names if n in prior["prior"]), None) for c, names in _main._joins()[0].get(pool, {}).items()}
        prior = {**prior, "prior": {**prior["prior"], **{c: v for c, v in now.items() if v is not None}}}
    col = {"batch": (5, 6), "tempo": (7,), "luck": (8, 9)}[what]
    club = lambda t: same.get((pool, t), (t,))[0]
    rows = [(r[0], club(r[1]), club(r[2])) + r[3:5] + tuple(r[c] for c in col) for r in _recent().get((pool, season), []) if r[0] < cut and all(r[c] == r[c] for c in col)]
    q = P["ratings"][kind]
    x, ix = _solve(rows, prior, q["lam"], q["hl"], day, what != "tempo", kind)
    return x, ix, prior, kind


def _expect(pool, season, cut, day, home, away, neutral, what, usual):
    """usual: this year's teams; their average stands for a side without rated games (name None)."""
    f = _fit(pool, season, cut, day, what)
    if f is None:
        return None
    x, ix, prior, kind = f
    k, c = (1, 1) if what == "tempo" else (2, 2)
    take = lambda t, x, ix, prior: x[c + k * ix[t]:c + k * ix[t] + k] if t in ix else _prior(prior, t, kind)
    one = lambda t: take(t, x, ix, prior)

    def side(t):                                                              # a renamed club takes its own rating from the joined season; nobody else's changes
        now = _main._joins()[1].get((pool, t))
        return take(now[0], *_fit(pool, season, cut, day, what, True)[:3]) if now else one(t)
    vec = lambda t: side(t) if t is not None else np.mean([one(u) for u in usual], axis=0) if usual else np.zeros(k)
    if what == "tempo":
        return x[0] + vec(home)[0] + vec(away)[0]
    (oh, dh), (oa, da) = vec(home), vec(away)
    e = 0.0 if neutral else 0.5
    return x[0] + e * x[1] + oh - da, x[0] - e * x[1] + oa - dh


# ------------------------------------------------------------------------------------------------ request handling
def _date(text, what):
    try:
        return date.fromisoformat(str(text).strip()[:10])
    except ValueError:
        raise Refuse(f"{what} '{str(text)[:20]}' is not a readable ISO date") from None


def _count(game, key, top):
    v = game.get(key)
    if v in (None, ""):
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise Refuse(f"{key} '{str(v)[:20]}' is not a number") from None
    if not 0 <= v <= top:
        raise Refuse(f"{key} {v:g} is outside 0 to {top}")
    return v


def local_day(start, comp, zone=None):
    """The league-local calendar date of a start time: 11:30 am in Sydney is the evening before in New York."""
    s = str(start or "").strip()
    if not s:
        return None
    try:
        t = datetime.fromisoformat(s)
    except ValueError:
        raise Refuse(f"scheduled_start '{s[:30]}' is not a readable ISO time") from None
    if t.tzinfo is None:
        return t.date()
    zone = zone or next((z for k, z in ZONES if k in comp.split("/")[-1] or k in comp), "Europe/Berlin")
    return t.astimezone(ZoneInfo(zone)).date()


def _name(game, side):
    v = game.get(side)
    return v.strip() if isinstance(v, str) else ""


NBA_NAMES = {"la lakers": "los angeles lakers", "sixers": "philadelphia 76ers", "blazers": "portland trail blazers", "cavs": "cleveland cavaliers",
             "mavs": "dallas mavericks", "wolves": "minnesota timberwolves"}
COLLEGE_NAMES = _main.colleges.COLLEGE_NAMES                                  # short names: the last field of each line in ../colleges.py


def _tokens(name):
    return _main.norm_tokens("".join(c for c in unicodedata.normalize("NFKD", name.replace("ı", "i")) if not unicodedata.combining(c)))


@lru_cache(maxsize=64)
def _names(names):
    """Tokens of every team of a pool, and how rare each word is (a word shared by many clubs says little)."""
    tok = {c: _tokens(c) for c in names}
    many = {}
    for t in tok.values():
        for w in set(t):
            many[w] = many.get(w, 0) + 1
    return tok, {w: math.log(1 + len(tok) / n) for w, n in many.items()}


@lru_cache(maxsize=64)
def _former(pool):
    """{club: its other names since July 2023, newest first}"""
    out = {}
    for n, (c, last) in sorted(params().get("aliases", {}).get(pool, {}).items(), key=lambda x: -x[1][1]):
        if last >= date(2023, 7, 1).toordinal():
            out.setdefault(c, []).append(n)
    return out


def _club(raw, pool, teams, day, want=None):
    """_team over every name a club has had (params "aliases": the source's own club id, or club and city on the league's site), returned as the one name its ratings are kept under."""
    old = {n: v for n, v in params().get("aliases", {}).get(pool, {}).items() if v[0] in teams.get(pool, {})}
    if not old:
        return _team(raw, pool, teams, day, want)
    now = teams[pool]
    c = _team(raw, pool, {pool: {**now, **{n: [*now[v[0]][:4], v[1], now[v[0]][5]] for n, v in old.items() if n not in now}}}, day, want, {n: v[0] for n, v in old.items()})
    return old[c][0] if c in old else c


def _team(raw, pool, teams, day, want=None, same=None):
    """Team name to rated team. Exact first (also names without Latin letters). Colleges: the strict rule of ../colleges.py. Otherwise the candidate whose words cover the
    request best: rare words count more, clubs seen in the last 400 days come first. None when a word of the request does not belong to that club (_main.agrees), or
    when two current clubs fit: a name is right or refused, never the nearest one."""
    cands = teams.get(pool, {})
    pk = kind(pool)
    want = _join(pk, kind(raw, True)) if want is None else want
    cands = {c: v for c, v in cands.items() if c == raw or _same(_join(pk, _kind(c)), want)}
    if pool.endswith("Division I Men"):
        return _main.colleges.find(raw, cands)[0]
    if pool.endswith("/NBA") and " ".join(_tokens(raw)) == "los angeles clippers":
        return "LA Clippers"  # the saved history keeps a second, stale entry under the long name
    if raw in cands:
        return raw
    q = _tokens(raw)
    if not q:
        return None
    if pool.endswith("/NBA"):
        q = _main.norm_tokens(_main.NBA_ABBR.get(q[0], q[0])) + q[1:] if q[0] in _main.NBA_ABBR else q
        q = _main.norm_tokens(NBA_NAMES.get(" ".join(q), " ".join(q)))
    elif len(q) == 1 and q[0] in _main.FIBA_CODES and not pool.endswith("/WNBA"):
        q = _main.norm_tokens(_main.FIBA_CODES[q[0]])
    q = list(dict.fromkeys(q))
    tok, rare = _names(tuple(cands))
    top = max(rare.values(), default=1.0)
    want, found = sum(rare.get(w, top) for w in q), []
    for c, ct in tok.items():
        got = 0.0
        for w in q:
            if w in ct:
                got += rare[w]
            elif len(w) >= 4 and any(_main._alike(w, x) for x in ct):
                got += 0.6 * rare.get(w, top)
        if "".join(q) == "".join(ct):
            got = want
        if not got or not _main.agrees(q, ct, tok.values()):
            continue
        lead = 0.15 * (ct[:1] == q[:1]) + 0.15 * (ct[:len(q)] == q)
        found.append((bool(day - cands[c][4] < 400), set(ct) == set(q), round(got / want + lead - 0.02 * abs(len(ct) - len(q)), 6), c))
    found.sort(key=lambda r: (-r[0], -r[1], -r[2]))
    if not found:
        return None
    same = same or {}
    clubs, rivals = set(same.values()), {}                                                              # the same words twice ('KKZ Crvena Zvezda', 'KKZ Crvena zvezda'): the entry that played last
    for r in found:
        if r[:2] == found[0][:2]:
            k = same.get(r[3]) or (r[3] if r[3] in clubs else tuple(sorted(tok[r[3]])))   # two names of one club are not rivals
            rivals[k] = max(rivals.get(k, r), r, key=lambda x: cands[x[3]][4])
    rivals = sorted(rivals.values(), key=lambda r: (-r[2], -cands[r[3]][4]))
    last = sorted((cands[r[3]][4] for r in rivals), reverse=True)
    if len(rivals) > 1 and last[0] - last[1] < 100:                          # two clubs that both play now, such as 'Nagoya' in a league with two clubs of that city
        full = [r[3] for r in rivals if all(any(_main._alike(w, x) for x in tok[r[3]]) for w in q)]
        return full[0] if len(full) == 1 else None
    return rivals[0][3]                                                      # one club, or one club under an old and a new sponsor's name


def _city(text):
    """Coordinates of a college game city: 'Durham' or 'Durham, NC'."""
    parts = [_feat.norm_name(x) for x in str(text).split(",")]
    table = params()["cities"]
    return table.get(", ".join(parts[:2])) or (table.get(parts[0]) if len(parts) == 1 else None)


def _setup(game, as_of):
    if not isinstance(game, dict):
        raise Refuse("the game record is not a dictionary")
    text = str(game.get("competition") or "").strip().rstrip(",")
    models = _main._models()
    known = {c.split("/", 1)[1].lower(): c for c in models["sigma"]["final"]["comp"]}
    known.update({c.split("/", 1)[1].lower(): c for c in params()["competitions"]})
    sides = [kind(_name(game, x), True) for x in ("home", "away")]
    gk = _game_kind(text, sides)

    def find(t):
        low = t.lower().removeprefix("basketball/")
        if low in known:
            return known[low]
        if "fiba europe cup" in low:                                            # a club cup without results on file; not the national teams' European Qualifiers
            return None
        own = pools.competition_of(t)
        if own is not None:                                                     # national teams, Champions League, PBA: that very competition, or no number
            return own if own in known.values() else None
        c = known.get(low.split(":")[-1].strip()) or ("Basketball/Finland Men's I Divisioona A" if "i divisioona a" in low else _main.competition_of(t))
        return c if c and _accept(t, c, _HOME.get(c)) else None
    comp = find(text)
    comp = comp if comp in known.values() else None                             # a competition on file that did not pass the test is refused
    if gk[0] and re.search(r"international.*friendl|friendl.*international", text, re.I):
        comp = "Basketball/Women's international friendly"
    if comp and not _same(kind(comp), gk):           # 'EuroLeague' with two women's sides is EuroLeague Women
        comp = next((c for c in [find(text + " women") if gk[0] else None] if c and _same(kind(c), gk)), None)
    if comp and all(k != (gk[0], None, False) for k in sides) and any(k[1] is not None or k[2] for k in sides):
        pool = M.pool_of(comp)                       # two junior or reserve sides in a league that has none: another competition
        have = {_join(kind(comp), _kind(t)) for t in _main._state(None)[0]["main"].teams.get(pool, {})}
        if not any(_same(_join(kind(comp), k), h) for k in sides for h in have):
            comp = None
    league = None
    if not comp and gk == (False, None, False):
        league = _feat.league_of(text) or _feat.league_of(text.split(":")[-1].strip())
        league = league if league and _accept(text, league, _HOME.get(league)) else None
    added = _extra.league_of(text)
    if gk[0] and not (added and kind(added)[0]):                                # women's sides under the men's name of the league
        added = _extra.women_too(text) or added
    if added and kind(added)[0] and not gk[0]:                                  # a name only the women's league has ("LF Endesa")
        gk = (True,) + gk[1:]
    added = added if added and _same(kind(added), gk) else comp if comp in _extra.info()["leagues"] else None
    S = dict(comp=comp, league=league, added=added, missing=[], notes=[], neutral=bool(game.get("neutral")), sides=sides, kind=gk)
    day = local_day(game.get("scheduled_start"), comp or league or text, added and _extra.info()["leagues"][added]["tz"])
    if day is None:
        day = date.fromisoformat(STATE) + timedelta(days=3)
        S["missing"].append("scheduled start")
    cut = day if as_of is None else min(day, _date(as_of, "as_of"))
    if cut.isoformat() < "2026-01-01":
        raise Refuse(f"as_of/game date {cut} is before the committed replay window (from 2026-01-01); no probability given")
    S.update(day=day, cut=cut, final=cut.isoformat() > STATE, through=min(cut - timedelta(days=1), _complete(comp)))
    S["fresh"] = (day - S["through"]).days <= 1
    if comp in params()["neutral_ground"] and not S["neutral"]:                 # tournaments and one-city rounds: "home" is only the side named first, unless the request gives its own country or city as the venue
        S["neutral"] = not set(_tokens(_name(game, "home"))) & set(_tokens(str(game.get("venue") or "")))
        if S["neutral"]:
            S["notes"].append("played mostly on neutral courts: no home edge given (add the venue if the first side is the host)")
    return S


def _schedule(game, S, row, names, pool):
    """Overwrite rest, back-to-back, games in 7 days and road run in the feature row (positions 3-10) where they are known or stale."""
    typ = params()["typical"].get(S["comp"]) or params()["typical"]["_other"]
    stale, last = False, {}
    for off, side in ((0, "home"), (1, "away")):
        given = game.get(f"{side}_last_played")
        g7, road = _count(game, f"{side}_games_7d", 7), _count(game, f"{side}_road_games", 30)
        if given not in (None, ""):
            d = _date(given, f"{side}_last_played")
            if d >= S["day"]:
                raise Refuse(f"{side}_last_played {d} is not before the game day {S['day']}")
            rest = (S["day"] - d).days
            last[side] = d
            row[3 + off], row[5 + off] = min(rest, 10), float(rest == 1)
            if not S["fresh"]:
                row[7 + off] = 0.0 if rest > 7 else max(1.0, typ["g7"][off])
                row[9 + off] = typ["road"][off]
        elif not S["fresh"]:
            stale = True
            row[3 + off], row[5 + off], row[7 + off], row[9 + off] = typ["rest"][off], 0.0, typ["g7"][off], typ["road"][off]
        if g7 is not None:
            row[7 + off] = g7
        if road is not None:
            row[9 + off] = road
    if stale:
        S["missing"].append(GAP)
        S["notes"].append(f"typical rest ({typ['rest'][0]:g} v {typ['rest'][1]:g} days) used where the last game date is unknown")
    S["notes"].append("rest " + " v ".join("?" if v != v else f"{v:g}{'+' if v >= 10 else ''}" for v in (row[3], row[4])) + " days")
    return last


def _availability(S, names, last, ctx):
    """NBA: minutes, game score and points missing from each side's last box score. Used only while that box score is each side's last game. The saved line-ups end on
    params "line_ups_to"; when a side has played since, nobody is taken to be in or out: no adjustment, and the answer lists it as missing."""
    zero = dict.fromkeys(("min", "gs", "pts"), 0.0)
    if S["comp"] not in ("Basketball/NBA", M.PRESEASON):
        return zero, zero
    out = []
    for side, nm in zip(("home", "away"), names):
        v, seen = params()["availability"].get(nm), ctx.get(("Basketball/NBA", nm))
        played = last[side].isoformat() if last.get(side) else date.fromordinal(int(seen["last"])).isoformat() if seen and S["fresh"] else None
        if not S["final"] or v is None or played != v["last"]:
            S["missing"].append(f"who is available: saved NBA line-ups end on {params()['line_ups_to']}")
            S["notes"].append(f"who is available is NOT known (saved line-ups end on {params()['line_ups_to']}): no player is assumed in or out, check the injury report")
            return zero, zero
        out.append(v)
    return out[0], out[1]


def _travel(game, S, names):
    """College only: trip length, time zones and altitude, home minus away. Unknown last site: each side is taken to start from campus."""
    d = S["day"].isoformat()
    hist = []
    if S["fresh"] and (S["day"] - min(S["through"], date.fromisoformat(params()["travel_to"]))).days <= 1:      # game sites are on file to that day only
        hist = [h for h in _feat.ncaa_recent_history(d) if h[0] < S["cut"].isoformat() and (names[0] in h[1:3] or names[1] in h[1:3])]
    for side, nm in zip(("home", "away"), names):
        if game.get(f"{side}_last_city"):
            at = _city(game[f"{side}_last_city"])
            if at is None:
                S["notes"].append(f"{side}_last_city not recognised: ignored")
            else:
                prev = str(game.get(f"{side}_last_played") or (S["day"] - timedelta(days=3)))[:10]
                hist = [h for h in hist if nm not in h[1:3] or h[0] < prev] + [(prev, nm, "", 1, at[0], at[1])]
    r = _feat.ncaa_rest_travel(names[0] or "", names[1] or "", d, neutral=S["neutral"], history=hist)
    return [math.nan if r[k] is None else float(r[k]) for k in ("diff_travel_km", "diff_tz_abs", "alt_edge", "diff_km_home")]


def _tree(gm, x):
    return _main._tree_predict(gm["trees"], gm["base"], x)


def _added(game, S):
    """Rating of a league with results from its own official site. False, with the reason in S["why"], when a side is not known there or there are too few games."""
    key, cut = S["added"], S["cut"].toordinal()
    teams, names = _extra.teams(key, cut), []
    for side, sk in zip(("home", "away"), S["sides"]):
        raw = _name(game, side)
        # "Lakers" or "Boston Celtics" in the G League is the NBA club's name, not the name of a G League side
        nba = key.endswith("/NBA G League") and set(_tokens(raw)) <= {w for t in _main._state(None)[0]["main"].teams["Basketball/NBA"] for w in _tokens(t)}
        known = _extra.club(key, raw)
        if known == raw and kind(key)[0]:                                       # "Famila Schio (W)": the saved spellings of a women's league carry no mark
            bare = re.sub(r"\s*(\((w|women|ladies)\)|\b(w|women|ladies))\s*$", "", raw, flags=re.I)
            known = _extra.club(key, bare) if _extra.club(key, bare) != bare else raw
        names.append(None if nba else _team(known, key, {key: teams}, cut, _join(kind(key), sk)))
    if None in names or names[0] == names[1]:
        who = " and ".join(f"'{_name(game, s)[:40]}'" for s, n in zip(("home", "away"), names) if n is None) or f"'{names[0]}' twice"
        S["why"], S["unknown"] = f"{who} is not a side with results on file in {key.split('/')[1]}, or the name fits two sides (check the spelling)", [n is None for n in names]
        return False
    r = _extra.rating(key, *names, cut, S["neutral"])
    # a league that was served before keeps its number in the first weeks of a season, as in the test of 23 December
    if r["recent"] < _extra.MIN_LAST_18_MONTHS or r["season"] < (0 if key in (S["comp"], S["league"]) else _extra.MIN_SEASON) or min(r["games"]) < _extra.MIN_TEAM:
        S["why"], S["unknown"] = (f"too few results on file in {key.split('/')[1]}: {r['recent']} games in 18 months, {r['season']} this season, {min(r['games'])} for one side "
                                  f"(at least {_extra.MIN_LAST_18_MONTHS}, {_extra.MIN_SEASON} and {_extra.MIN_TEAM} are needed)"), [False, False]
        return False
    through, mark = date.fromordinal(r["before"] - 1), _extra.info()["leagues"][key]
    old = (S["cut"] - through).days
    if old > 14:
        S["missing"].append(f"results of this league after {through}")
    if mark.get("new"):                                                         # leagues added on 25 December 2026
        if old > _extra.NEW_SEASON:                                             # counts as a new season without games, which was not tested
            S["why"], S["unknown"] = f"the newest result on file in {key.split('/')[1]} is of {through}, {old} days before this game (at most {_extra.NEW_SEASON})", [False, False]
            return False
        if old > 7:
            S["notes"].append(f"newest result of this league on file: {through}, {old} days before the game")
    if mark.get("total") == "not proven":
        S["notes"].append("its total is not proven better than the league average")
    S["no_total"] = mark.get("total") == "refused"
    _say_names(S, game, names)
    S["notes"].append("season rating from this league's results; rest is not modelled for this league")
    S.update(kl="other", names=tuple(names), mu=(r["margin"], r["total"]), sd=r["sd"], label=key, which="final" if S["cut"].isoformat() > params()["last_result"] else "y2026", through=through)
    return True


def _say_names(S, game, names):
    """Say it whenever the priced team is written differently from the request, so the reader can check it."""
    S["notes"] += [f"'{_name(game, s)[:40]}' read as {n}" for s, n in zip(("home", "away"), names) if n is not None and n != _name(game, s)]


def _means(game, as_of):
    S = _setup(game, as_of)
    if S["added"] and _added(game, S):
        return S
    P, comp = params(), S["comp"]
    if S["added"] and comp != S["added"]:
        comp = None                                                         # the older list has only a look-alike: FIBA Europe Cup is not the World Cup European Qualifiers
    if comp is None and S["league"] and S["league"] not in _extra.info()["leagues"] and S["cut"].isoformat() > _feat.league_ratings()["leagues"][S["league"]]["state_date"]:
        h, a = (_name(game, s) if k == (False, None, False) else "" for s, k in zip(("home", "away"), S["sides"]))
        known = list(_feat.league_ratings()["leagues"][S["league"]]["r"])
        tok = {c: _tokens(c) for c in known}                                # the matcher there accepts a shared last word: 'Changwon Thunders' is not the Seoul Thunders
        h, a = (x if (t := x if x in tok else _feat.team_match(x, known)) and _main.agrees(_tokens(x), tok[t], tok.values()) else "" for x in (h, a))
        r = _feat.league_rating(S["league"], h, a, S["day"].isoformat(), S["neutral"])
        S["missing"] += [f"{s} team not in the ratings: {_name(game, s)[:60] or 'no name'}" for s in ("home", "away") if r[s] is None]
        _say_names(S, game, (r["home"], r["away"]))
        S["notes"] += ["simple league rating; rest is not modelled for this league; its total is not proven better than the league average"]
        S.update(kl="other", names=(r["home"], r["away"]), mu=(r["mu_margin"], r["mu_total"]), sd=(r["sd_margin"], r["sd_total"]), label=S["league"], which="final",
                 through=date.fromisoformat(r["state_date"]))
        return S
    if comp is None:
        if not (S["added"] and any(S["unknown"])):                                # a rated league with a side it does not know: only the side is missing
            S["missing"].append(f"competition not in the ratings: {str(game.get('competition') or 'not given')[:60]}" + (" with these two sides" if S["added"] else ""))
        if S["added"]:
            no = Refuse(f"{S['why']}, so no number is given")
            no.missing = S["missing"] + [f"{side} team not in the ratings: {_name(game, side)[:60] or 'no name'}" for side, u in zip(("home", "away"), S["unknown"]) if u]
            raise no
        text = str(game.get("competition") or "")
        why = _held(text)
        no = Refuse(f"competition '{text[:40]}' ({_word(S['kind'])}): {why}. No number is given" if why else
                    f"competition '{text[:40]}' ({_word(S['kind'])}) has no past results on file, so its scoring level is not known and no number is given")
        no.missing = S["missing"] + [f"{side} team not in the ratings: {_name(game, side)[:60] or 'no name'}" for side in ("home", "away")]
        raise no
    key = comp or GENERIC
    pool, kl = M.pool_of(key), M.klass(key) if comp else "other"
    raters, ctx, _ = _main._state(None if S["final"] else S["cut"].isoformat())
    names = []
    for side, sk in zip(("home", "away"), S["sides"]):
        raw = _name(game, side)
        nm = _club(raw, pool, raters["main"].teams, S["day"].toordinal(), _join(kind(comp), sk)) if comp else None
        names.append(nm)
        if nm is None:
            S["missing"].append(f"{side} team not in the ratings: {raw[:60] or 'no name'}")
            S["notes"].append(f"{side} '{raw[:40]}' ({_word(_join(kind(comp) if comp else S['kind'], sk))}) unknown or fits two teams: taken as an average side")
            if kl == "ncaa":  # 813 first games since 2012: lost by 37 on average, won 1.7%
                why = _main.colleges.find(raw, raters["main"].teams.get(pool, {}))[1]
                no = Refuse(f"{why}. No number is given: check the spelling" if " could be " in why or " fits several " in why else f"{side} '{raw[:40]}' has no rated game. College sides like this are usually small schools that lose by about 37 points, so no number is given")
                no.missing = list(S["missing"])
                raise no
            if comp:
                no = Refuse(f"{side} '{raw[:40]}' has no rated games in this league, or the name fits two teams, so no number is given (check the spelling)")
                no.missing = list(S["missing"])
                raise no
    _say_names(S, game, names)
    if names[0] is not None and names[0] == names[1]:
        raise Refuse(f"home and away both match '{names[0]}'")
    played = max((v[4] for v in raters["main"].teams.get(pool, {}).values()), default=0)
    if comp and S["day"].toordinal() - played > 1096:                       # the Greek league: 951 games, the last in December 2020
        no = Refuse(f"{names[0]} v {names[1]}: the last result on file for {comp.split('/', 1)[1]} is of {date.fromordinal(played).isoformat() if played else 'no date'}, more than three years before this game, so no number is given")
        no.missing = S["missing"] + [f"current results of {comp.split('/', 1)[1]}"]
        raise no
    season = pools.season_of(key, S["day"])
    hn, an = names[0] or "__unknown_home__", names[1] or "__unknown_away__"
    day, stage = S["day"].toordinal(), "PLAYOFF" if any(
        w in f"{game.get('competition') or ''} {game.get('stage') or ''}".lower() for w in ("playoff", "play-off", "finals", "semifinal")) else "REG"
    if key == GENERIC or key not in raters["main"].comps:
        for r in raters.values():
            r.comps[key] = list(_main._models()["generic_comp"])
            if S["kind"][0]:                          # unseen women's league: scoring level and home edge of the rated women's leagues
                w = [v for c, v in r.comps.items() if kind(c)[0] and c != "Basketball/WNBA" and v[2] >= 50]
                r.comps[key][:2] = [sum(v[i] for v in w) / len(w) for i in (0, 1)]
    keep = {k: [None if (v := r.teams.get(pool, {}).get(t)) is None else list(v) for t in (hn, an)] for k, r in raters.items()}
    # A side without rated games gets the average of this year's teams, not the prior for a team's first game (college: 19 points down).
    usual = [t for t, v in raters["main"].teams.get(pool, {}).items() if day - v[4] < 400 and v[5] >= (200 if kl == "ncaa" else 10)]
    for r in raters.values():
        tp = r.teams.setdefault(pool, {})
        for t, nm in zip((hn, an), names):
            if nm is None:
                now = [(v[i] * (1.0 if v[3] == season else r.p[M.klass(pool)].carry) for i in (0, 1)) for v in (tp[u] for u in usual)]
                o, d = np.mean([list(v) for v in now], axis=0) if now else (0.0, 0.0)
                tp[t] = [float(o), float(d), 20, season, 0, 100]
    back = _main.use_joined(raters, ctx, pool, (hn, an), None if S["final"] else S["cut"].isoformat())
    _, _, row = M.make_row(raters["main"], ctx, key, hn, an, S["neutral"], season, day, stage, S["day"].month)
    back()
    ext = []
    for k in ("fast", "slow"):
        a, b, *_ = raters[k].expect(key, pool, hn, an, S["neutral"], season)
        ext += [a - b, a + b]
    for k, r in raters.items():                      # expect() may have created or carried team entries: put them back
        for t, old in zip((hn, an), keep[k]):
            if old is None:
                r.teams.get(pool, {}).pop(t, None)
            else:
                r.teams[pool][t] = old
    for nm in names:
        club = _main._joins()[1].get((pool, nm))
        if club:
            S["notes"].append(f"{nm} rated together with its games as {next(n for n in _main._joins()[0][pool][club[0]] if n != nm)}")
    S["notes"] += [f"{nm} rated together with its games as {', '.join(old[:3])}" for nm in names if not pools.is_national(pool) and (old := _former(pool).get(nm))]
    last = _schedule(game, S, row, names, pool)
    which = "final" if S["cut"].isoformat() > P["last_result"] else "y2026"  # weights that never saw a result of the game's own day or later
    cut = S["cut"].toordinal()
    b = _expect(pool, season, cut, day, *names, S["neutral"], "batch", usual)
    bm, bt = (b[0] - b[1], b[0] + b[1]) if b else (row[0], row[1])
    lm, lt, tempo = bm, bt, math.nan
    if kl != "other":
        tempo = _expect(pool, season, cut, day, *names, S["neutral"], "tempo", usual)
        u = _expect(pool, season, cut, day, *names, S["neutral"], "luck", usual)
        lm, lt = (u[0] - u[1]) * tempo / 100, (u[0] + u[1]) * tempo / 100
    A, B = _availability(S, names, last, ctx)
    av = [f(A[k], B[k]) for k in ("min", "gs", "pts") for f in (lambda p, q: p - q, lambda p, q: p + q)]
    tr = _travel(game, S, names) if kl == "ncaa" else [math.nan] * 4
    x = {**dict(zip(P["features_main"], list(row) + ext)), "bm": bm, "bt": bt, "lm": lm, "lt": lt, "tempo": tempo}
    mu = {}
    for i, fam in enumerate("mt"):
        w, v = P["mix"][kl], 0.0
        if w["main"]:
            v += w["main"] * (row[i] + _tree(_main._models()["gbm"][which][("margin", "total")[i]], list(row) + ext))
        if w["lin"] or w["g2"]:
            lin = float(np.dot(P["stack"][which][f"{kl}|{fam}"], [1.0] + _design(kl, fam, x, av, tr)))
            v += (w["lin"] + w["g2"]) * lin
            if w["g2"]:
                boxes = [0.0] * 6 if kl == "nba" else [math.nan] * 6      # who played last game is an NBA input only
                v += w["g2"] * _tree(P["trees"][which][fam], [x[c] for c in P["features_tree"]] + boxes + (tr if fam == "m" else []) + [lin])
        mu[fam] = v
    sg = P["sigma"][which]
    nmin = min(0.0 if v != v else v for v in (row[11], row[12]))
    band = str(sum(nmin >= e for e in P["edges"]) - 1)
    wide = (1.25, 1.15) if None in names else (1.0, 1.0)
    sd = [sg[f]["comp"].get(key, sg[f]["class"][kl]) * sg[f]["mult"][kl][band] * w * _spread(sg[f].get("spread", {}).get(kl), x, mu)
          for f, w in zip("mt", wide)]
    S.update(kl=kl, names=tuple(names), mu=(mu["m"], mu["t"]), sd=tuple(sd), label=key, which=which)
    return S


def _spread(w, x, mu):
    if not w:
        return 1.0
    m, tp = abs(mu["m"]) / 10, 0.0 if x["tempo"] != x["tempo"] else x["tempo"]
    f = [m, max(m - 1.5, 0), (mu["t"] - 2 * x["comp_mu"]) / 20, 3 * (tp / 70 - 1) if tp > 0 else 0.0, x["playoff"],
         float(x["rest_h"] == 1 or x["rest_a"] == 1)]
    e = w["w"][0] + sum(a * (v - c) for a, v, c in zip(w["w"][1:], f, w["mean"]))
    return math.exp(min(max(e, -0.6), 0.6))


def _design(kl, fam, x, av, tr):
    """Same columns, same order, as the fitted stack (agents' bkb_fit.design)."""
    z = lambda v: 0.0 if v != v else v
    s = (lambda a, b: z(a) - z(b)) if fam == "m" else (lambda a, b: z(a) + z(b))
    r = lambda k: s(float(x["rest_h"] == k), float(x["rest_a"] == k))
    out = [x["rm"], x["rm_fast"], x["rm_slow"], x["bm"], x["lm"]] if fam == "m" else [x["rt"], x["rt_fast"], x["rt_slow"], x["bt"], x["lt"]]
    first = out[0]
    out += [r(1), r(2), r(3), s(x["g7_h"], x["g7_a"]), s(x["road_h"], x["road_a"])]
    if kl == "nba":
        out += [v / 10 for v in av[0 if fam == "m" else 1::2]]
    if kl == "ncaa" and fam == "m":
        out += [z(tr[0]) / 1000, z(tr[1]), z(tr[2]) / 1000, z(tr[3]) / 1000]
    out.append(first * float(min(x["n_h"], x["n_a"]) < 8) if fam == "m" else z(x["playoff"]))
    return out


@lru_cache(maxsize=256)
def _atoms(kl, which, mum, mut, sdm, sdt):
    """Equal-weight final scores: rank-matched past errors, whole points, no ties, total and margin of the same parity."""
    B = _bank()
    m, t = np.rint(mum + sdm * B[f"{which}_{kl}_m"]), mut + sdt * B[f"{which}_{kl}_t"]
    tie = np.flatnonzero(m == 0)
    if len(tie):                                     # overtime decides: winner in the ratio of the two sides, usual overtime margins
        up, dn = (m > 0).sum(), (m < 0).sum()
        u = (np.arange(len(tie)) + 0.5) / len(tie)
        size = B["ot"][(np.arange(len(tie)) * 7) % len(B["ot"])]
        m[tie] = np.where((u * 0.6180339887 * len(tie)) % 1 < up / max(up + dn, 1), size, -size)
    t = 2 * np.rint((t - m) / 2) + m                 # nearest total with the margin's parity
    h, a = (t + m) / 2, (t - m) / 2
    return np.maximum(h, 0), np.maximum(a, 0)


def _outcomes(game, as_of):
    S = _means(game, as_of)
    h, a = _atoms(S["kl"], S["which"], *(round(float(v), 4) for v in (*S["mu"], *S["sd"])))
    return h, a, S


def _basis(S):
    return (f"{S['label']}: {S['names'][0] or '?'} v {S['names'][1] or '?'}, margin {S['mu'][0]:+.1f} (sd {S['sd'][0]:.1f}), total {S['mu'][1]:.1f} "
            f"(sd {S['sd'][1]:.1f}), game day {S['day']}; ratings through {S['through']}; training cutoff 22 December 2026, 12:00 AM AEDT ({CUTOFF}); " + "; ".join(dict.fromkeys(S["notes"])))


def joint(game, as_of=None):
    try:
        h, a, S = _outcomes(game, as_of)
    except Refuse:
        return None
    if S.get("no_total"):                                                       # a full score would carry the refused total
        return None
    return {"home": h.copy(), "away": a.copy(), "w": np.full(len(h), 1 / len(h)), "extra": {}, "basis": _basis(S),
            "note": "final score including overtime; half and quarter scores are not modelled"}


def _line(c):
    s = str(c.get("line") if c.get("line") is not None else "").strip()
    if s in ("", "None"):
        return None
    try:
        v = float(s)
    except ValueError:
        return math.nan
    return v if math.isfinite(v) else math.nan


def predict(game, contracts, as_of=None):
    rows = [dict(c) for c in contracts]
    try:
        h, a, S = _outcomes(game, as_of)
    except Refuse as exc:
        for r in rows:
            r.update(p=None, p_push=None, basis=f"refused: {exc}", info_missing=list(exc.missing))
        return rows
    basis, margin, total = _basis(S), h - a, h + a
    for r in rows:
        fam, side, k = str(r.get("family") or "").upper(), str(r.get("side") or "").upper(), _line(r)
        r.update(p=None, p_push=None, info_missing=sorted(set(S["missing"])))
        if fam in ("WINNER", "MONEYLINE", "ML"):
            fam, k = "WINNER", 0.0
        if k is None or k != k:
            r["basis"] = "refused: no readable line"
            continue
        if fam in ("WINNER", "HANDICAP") and side in ("HOME", "AWAY"):
            v, i = (margin if side == "HOME" else -margin) + (k if fam == "HANDICAP" else 0.0), 0
        elif fam == "TOTAL" and S.get("no_total"):
            r["basis"] = f"refused: totals of {S['label'].split('/')[1]} were not better than the league average, so no total is given"
            continue
        elif fam == "TOTAL" and side in ("OVER", "UNDER"):
            v, i = (total - k) * (1 if side == "OVER" else -1), 1
        else:
            r["basis"] = f"refused: {fam or 'contract'} {side} is not modelled for basketball (full game only)"
            continue
        r.update(p=float(min(max((v > 1e-9).mean(), 1e-6), 1 - 1e-6)), p_push=float((np.abs(v) <= 1e-9).mean()), mean=float(S["mu"][i]),
                 sd=float(S["sd"][i]), basis=basis)
    return rows
