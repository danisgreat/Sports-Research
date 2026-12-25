"""Basketball predictions from committed files only (model boost, 17 December 2026).

    from predict import predict
    rows = predict(game, contracts)              # game/contracts from ml.one_chat_ops.parse_message / contracts_for
    rows = predict(game, contracts, as_of="2026-11-20")   # replay: only games dated before 20 Nov 2026

Each contract row comes back with "p" (probability the named side wins, ties counted separately), "p_push" (integer
lines) and "basis". Endpoint: full game including overtime. No bookmaker price is read or used; the supplied line is
only the threshold being priced.
"""
from __future__ import annotations

import csv
import difflib
import gzip
import json
import math
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PAR = HERE / "params"
sys.path.insert(0, str(HERE))
import colleges  # noqa: E402
import model as M  # noqa: E402

STATE_DATE = "2026-12-15"   # last game date inside the committed state (known 16 Dec 2026)
SNAP_DATE = "2025-07-01"    # replay snapshot for as_of runs

COMP_ALIASES = [
    (r"\bnba\b.*pre-?season|pre-?season.*\bnba\b", "Basketball/NBA Preseason"),
    (r"\bwnba\b", "Basketball/WNBA"),
    (r"\bnba\b|in-season tournament|emirates nba cup", "Basketball/NBA"),
    (r"ncaa|ncab|college basketball|march madness", "Basketball/NCAA Division I Men"),
    (r"\bwnbl\b", "Basketball/WNBL"),
    (r"euro ?league women", "Basketball/EuroLeague Women"),
    (r"euro ?league", "Basketball/EuroLeague"),
    (r"euro ?cup", "Basketball/EuroCup"),
    (r"australia.*nbl|\bnbl\b(?!.*china)|national basketball league", "Basketball/NBL"),
    (r"china.*nbl|nbl.*china", "Basketball/China NBL"),
    (r"adriatic|\baba\b", "Basketball/ABA League"),
    (r"\blba\b|lega basket|italy|serie a", "Basketball/LBA Serie A"),
    (r"\bacb\b|liga endesa|spain", "Basketball/Liga ACB"),
    (r"bundesliga|germany|\bbbl\b", "Basketball/Germany Bundesliga"),
    (r"greek|greece|basket league", "Basketball/Greek Basket League"),
    (r"israel|winner league|super league", "Basketball/Israel Super League"),
    (r"\blkl\b|lithuania(?!.*nkl)", "Basketball/Lithuania LKL"),
    (r"\bnkl\b", "Basketball/Lithuania NKL"),
    (r"korisliiga|finland", "Basketball/Finland Korisliiga"),
    (r"lnbp|mexico", "Basketball/Mexico LNBP"),
    (r"\bpba\b|philippine", "Basketball/PBA Governors' Cup"),
    (r"champions league", "Basketball/Basketball Champions League Qualification"),
    (r"fiba.*europe|european qualifiers", "Basketball/FIBA World Cup European Qualifiers"),
    (r"fiba.*asia.*qualif|asian qualifiers", "Basketball/FIBA World Cup Asian Qualifiers"),
    (r"fiba.*africa|african qualifiers", "Basketball/FIBA World Cup African Qualifiers"),
    (r"women.*world cup", "Basketball/FIBA Women's World Cup"),
    (r"asian games", "Basketball/Asian Games Men"),
]
STOP = {"fc", "bc", "bk", "kk", "the", "of", "w", "basketball", "club", "team", "and"}
NBA_NICK = {"cavs": "cavaliers", "sixers": "76ers", "mavs": "mavericks", "wolves": "timberwolves", "blazers": "trail blazers", "dubs": "warriors", "pels": "pelicans", "nugs": "nuggets",
            "grizz": "grizzlies", "clips": "clippers", "celts": "celtics", "wiz": "wizards", "knickerbockers": "knicks"}
NBA_ABBR = {"atl": "atlanta", "bkn": "brooklyn", "bos": "boston", "cha": "charlotte", "chi": "chicago",
            "cle": "cleveland", "dal": "dallas", "den": "denver", "det": "detroit", "gs": "golden state",
            "gsw": "golden state", "hou": "houston", "ind": "indiana", "lac": "la clippers", "lal": "los angeles lakers",
            "mem": "memphis", "mia": "miami", "mil": "milwaukee", "min": "minnesota", "no": "new orleans",
            "nop": "new orleans", "ny": "new york", "nyk": "new york", "okc": "oklahoma city", "orl": "orlando",
            "phi": "philadelphia", "phx": "phoenix", "por": "portland", "sac": "sacramento", "sa": "san antonio",
            "sas": "san antonio", "tor": "toronto", "uta": "utah", "utah": "utah", "was": "washington",
            "wsh": "washington"}


FIBA_CODES = {"usa": "united states", "chn": "china", "esp": "spain", "mli": "mali", "pur": "puerto rico",
              "iri": "iran", "nzl": "new zealand", "aus": "australia", "jpn": "japan", "kor": "south korea",
              "phi": "philippines", "fra": "france", "ger": "germany", "srb": "serbia", "ita": "italy",
              "can": "canada", "bra": "brazil", "arg": "argentina", "gre": "greece", "tur": "turkey", "lat": "latvia",
              "ltu": "lithuania", "slo": "slovenia", "cro": "croatia", "mne": "montenegro", "pol": "poland",
              "cze": "czech republic", "bel": "belgium", "ned": "netherlands", "gbr": "great britain",
              "fin": "finland", "est": "estonia", "isr": "israel", "jor": "jordan", "leb": "lebanon", "ksa": "saudi arabia",
              "qat": "qatar", "brn": "bahrain", "syr": "syria", "ind": "india", "kaz": "kazakhstan", "tpe": "chinese taipei",
              "hkg": "hong kong", "ina": "indonesia", "gum": "guam", "ngr": "nigeria", "sen": "senegal", "egy": "egypt",
              "ang": "angola", "civ": "cote d ivoire", "cmr": "cameroon", "tun": "tunisia", "rsa": "south africa",
              "uga": "uganda", "rwa": "rwanda", "cod": "dr congo", "mex": "mexico", "dom": "dominican republic",
              "ven": "venezuela", "col": "colombia", "uru": "uruguay", "chi": "chile", "cub": "cuba", "bah": "bahamas",
              "geo": "georgia", "ukr": "ukraine", "bih": "bosnia and herzegovina", "mkd": "north macedonia",
              "hun": "hungary", "aut": "austria", "swe": "sweden", "den": "denmark", "por": "portugal", "bul": "bulgaria",
              "rou": "romania", "svk": "slovakia", "isl": "iceland", "irl": "ireland", "swi": "switzerland"}


def competition_of(text: str) -> str | None:
    t = (text or "").lower()
    for pat, comp in COMP_ALIASES:
        if re.search(pat, t):
            return comp
    return None


def norm_tokens(name: str) -> list[str]:
    s = re.sub(r"\((w|women)\)", " ", name.lower())
    s = re.sub(r"[^a-z0-9 ]+", " ", s.replace("-", " ").replace(".", ""))
    return [w for w in s.split() if w not in STOP]


@lru_cache(maxsize=4)
def _load(final: bool):
    blob = json.loads(gzip.decompress((PAR / ("state_final.json.gz" if final else "state_snapshot.json.gz")).read_bytes()))
    return blob


@lru_cache(maxsize=1)
def _models():
    return json.loads(gzip.decompress((PAR / "models.json.gz").read_bytes()))


def _rater_from(blob, key, params):
    r = M.ScoreRater(params)
    r.teams = {p: {t: list(v) for t, v in tp.items()} for p, tp in blob[key]["teams"].items()}
    r.comps = {c: list(v) for c, v in blob[key]["comps"].items()}
    r.newc = {p: list(v) for p, v in blob[key]["newc"].items()}
    return r


def _ctx_from(blob):
    out = {}
    for k, v in blob["ctx"].items():
        pool, team = k.split("|", 1)
        out[(pool, team)] = {"last": v[0], "recent": list(v[1]), "road": v[2], "form": v[3],
                             "pace": float("nan") if v[4] is None else v[4],
                             "three": float("nan") if v[5] is None else v[5]}
    return out


def _params(models, which):
    return {k: M.Params(**v) for k, v in models[which].items()}


@lru_cache(maxsize=16)
def _state(as_of: str | None):
    """(raters dict, ctx) with games dated before as_of (or the committed final state)."""
    models = _models()
    p = _params(models, "rating_params")
    if as_of is None or as_of > STATE_DATE:
        blob = _load(True)
        return {k: _rater_from(blob, k, _scaled(p, f)) for k, f in (("main", 1), ("fast", 2.5), ("slow", 0.4))}, \
            _ctx_from(blob), blob["last_date"]
    return _replay(as_of)


def _replay(as_of: str):
    """Snapshot of 1 July 2025 plus the committed games dated before as_of."""
    if as_of <= SNAP_DATE:
        raise ValueError(f"as_of {as_of} is before the committed replay window (games from {SNAP_DATE})")
    p = _params(_models(), "rating_params")
    blob = _load(False)
    raters = {k: _rater_from(blob, k, _scaled(p, f)) for k, f in (("main", 1), ("fast", 2.5), ("slow", 0.4))}
    ctx = _ctx_from(blob)
    games = _recent_games(as_of)
    import pandas as pd
    df = pd.DataFrame(games)
    if len(df):
        df["day"] = [date.fromisoformat(x).toordinal() for x in df.date]
        df["season"] = df.season.astype(int)
        df["hs"] = df.hs.astype(float)
        df["as_"] = df.as_.astype(float)
        df["neutral"] = df.neutral.astype(int)
        if "undated" in df:
            df["undated"] = df.undated.astype(int)
        box = {}
        for g in games:
            for side in ("home", "away"):
                if g[side + "_poss"]:
                    box[(g["game_id"], g[side])] = (float(g[side + "_poss"]), float(g[side + "_three"]))
        M.run(df, None, box=box, rater=raters["main"], ctx=ctx)
        M.run(df, None, collect=False, rater=raters["fast"])
        M.run(df, None, collect=False, rater=raters["slow"])
    last = max((g["date"] for g in games), default=SNAP_DATE)
    return raters, ctx, last


@lru_cache(maxsize=1)
def _joins():
    """Clubs that changed their name since 1 July 2025 (free/extra_joins.py): {pool: {club: [its names, newest first]}}, {(pool, any of its names): (club, rows by day)}."""
    f = PAR / "joined_teams.json.gz"
    if not f.is_file():
        return {}, {}
    z = json.loads(gzip.decompress(f.read_bytes()))
    return z["names"], {(p, n): (c, z["rows"][p][c]) for p, v in z["names"].items() for c, names in v.items() for n in names}


@lru_cache(maxsize=64)
def _old_names(pool):
    """{name a club gave up before July 2025: the name it plays under}, proven by the club id of the results feed (free/extra_joins.py)."""
    f = PAR / "joined_teams.json.gz"
    return json.loads(gzip.decompress(f.read_bytes())).get("old", {}).get(pool, {}) if f.is_file() else {}


def use_joined(raters, ctx, pool, names, cut):
    """Give a renamed side the rating of all its names together (games before `cut`, None: all). Returns a function that puts the context back; the caller restores the ratings."""
    day, old = None if cut is None else date.fromisoformat(cut).toordinal(), {}
    for t in names:
        rows = [r for r in _joins()[1].get((pool, t), (None, []))[1] if day is None or r[0] <= day]
        if not rows:
            continue
        old[t] = ctx.get((pool, t))
        for k, v in zip(("main", "fast", "slow"), rows[-1][1:4]):
            raters[k].teams[pool][t] = list(v)
        v = rows[-1][4]
        if v is not None:
            ctx[(pool, t)] = {"last": v[0], "recent": list(v[1]), "road": v[2], "form": v[3], "pace": float("nan") if v[4] is None else v[4], "three": float("nan") if v[5] is None else v[5]}

    def back():
        for t, v in old.items():
            if v is None:
                ctx.pop((pool, t), None)
            else:
                ctx[(pool, t)] = v
    return back


def _scaled(p, f):
    out = {}
    for k, v in p.items():
        q = M.Params(**v.as_dict())
        q.k0, q.kmin = v.k0 * f, v.kmin * f
        out[k] = q
    return out


def _read_recent():
    with gzip.open(PAR / "recent_games.csv.gz", "rt", encoding="utf8", newline="") as fh:
        return list(csv.DictReader(fh))


def _recent_games(as_of: str):
    return [r for r in _read_recent() if r["date"] < as_of]  # date + 1 day <= as_of


_FILLER = {"basket", "basketbol", "baloncesto", "pallacanestro", "basquet", "basquetbol", "bbc", "bball", "sport", "sports", "sporting", "women", "ladies", "damen", "city"}
_CITY = {x: i for i, names in enumerate((                                      # one city, two names
    "philly philadelphia", "prague praha", "vienna wien", "moscow moskva", "belgrade beograd", "warsaw warszawa", "cracow krakow", "cologne koln", "munich munchen", "rome roma", "turin torino",
    "naples napoli", "venice venezia", "florence firenze", "athens athina", "bucharest bucuresti", "lisbon lisboa", "seville sevilla", "kiev kyiv", "gothenburg goteborg", "copenhagen kobenhavn",
    "antwerp antwerpen", "geneva geneve", "pilsen plzen", "nuremberg nurnberg", "saragossa zaragoza", "piraeus pireas", "salonica thessaloniki", "jerusalem yerushalayim")) for x in names.split()}


def _alike(a: str, b: str) -> bool:
    """One word, two spellings: 'Milan' and 'Milano', 'Fenerbahce' and 'Fenerbahche'. Not a shared beginning such as 'Roma' and 'Romania'."""
    if a == b or a in _CITY and _CITY[a] == _CITY.get(b):
        return True
    if min(len(a), len(b)) < 4 or a[0] != b[0]:
        return False
    return (a.startswith(b) or b.startswith(a)) and abs(len(a) - len(b)) <= 2 or min(len(a), len(b)) >= 5 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.87


def agrees(q: list[str], ct: list[str], others) -> bool:
    """May the club with words `ct` be the one asked for with words `q`? Every word of the request that says something must be a word of the club. One exception: a sponsor,
    when the club's whole name is in the request and no other club on file (`others`: their words) has the extra word. So 'New York Rangers' is not the New York Knicks."""
    if "".join(q) == "".join(ct):
        return True
    says = lambda ws: [w for w in ws if len(w) > 2 and w not in _FILLER]
    extra = [w for w in says(q) if not any(_alike(w, x) for x in ct)]
    if not extra:
        return bool(says(q)) or set(q) <= set(ct)                          # 'KR Basket' says nothing but 'KR'
    own = says(ct)
    return bool(own) and all(any(_alike(x, w) for w in q) for x in own) and not any(_alike(w, x) for w in extra for o in others if o != ct for x in o)


_FAMILY = _FILLER | {"maccabi", "hapoel", "ironi", "azs", "real", "union", "olimpia", "virtus", "fiatc", "new", "san", "north", "south", "east", "west"}      # words that many clubs share


def _same_club(q, name, best, cands, pool) -> bool:
    """NBA, WNBA and the Australian NBL have fixed names: every word must agree. Elsewhere sponsors come and go: at least one word that names the club must be shared."""
    if "".join(q) == "".join(norm_tokens(best)):
        return True
    if pool.endswith(("/NBA", "/WNBA", "Basketball/NBL")):
        return agrees(q, norm_tokens(best), [norm_tokens(c) for c in cands])
    plain = lambda t: norm_tokens("".join(c for c in unicodedata.normalize("NFKD", t.replace("ı", "i").replace("'", "")) if not unicodedata.combining(c)))
    ct = plain(best)
    ask = q if name.strip().lower() in FIBA_CODES else plain(name)
    return any(_alike(w, x) for w in ask if len(w) > 2 and w not in _FAMILY for x in ct) or set(ask) <= set(ct) or "".join(ask) == "".join(ct)


def resolve(name: str, pool: str, teams: dict, day: int) -> tuple[str | None, str]:
    if not name:
        return None, "no name"
    cands = teams.get(pool, {})
    newer = _old_names(pool).get(name)                                     # "Olympiacos" last played under that name in 2008: its rating is kept as Olympiacos Piraeus
    if newer in cands:
        return newer, f"matched '{name}' -> '{newer}'"
    if pool.endswith("Division I Men"):                                    # colleges share most of their words: one strict rule (colleges.py)
        team, why = colleges.find(name, cands)
        return team, why if team is None or why == "exact" else f"matched '{name}' -> '{team}'"
    if pool.endswith("/NBA") and " ".join(norm_tokens(name)) == "los angeles clippers" and "LA Clippers" in cands:
        return "LA Clippers", f"matched '{name}' -> 'LA Clippers'"          # the history keeps a second, old entry under the long name
    if name in cands:
        return name, "exact"
    q = norm_tokens(name)
    if pool.endswith("/NBA"):
        q = norm_tokens(" ".join(NBA_NICK.get(w, w) for w in q))
        if q[:1] == ["la"] and q[1:] != ["clippers"]:
            q = ["los", "angeles", *q[1:]]
    if q and q[0] in NBA_ABBR and pool.endswith("/NBA"):
        q = norm_tokens(NBA_ABBR[q[0]]) + q[1:]
    elif len(q) == 1 and q[0] in FIBA_CODES and not pool.endswith(("/NBA", "/WNBA", "Division I Men")):
        q = norm_tokens(FIBA_CODES[q[0]])
    qs = "".join(q)
    best, key = None, None
    for c, st in cands.items():
        ct = norm_tokens(c)
        cs = "".join(ct)
        if not ct:
            continue
        # a whole word counts fully, a shared beginning a little less: "Lakers" is not LA Clippers, "Duke" is not the Duquesne Dukes
        overlap = sum(1 if w in ct else 0.9 if len(w) >= 4 and any(x.startswith(w) or len(x) >= 4 and w.startswith(x) for x in ct) else 0 for w in q)
        cover = overlap / max(len(q), 1)
        joined = 1.0 if (qs and (qs in cs or cs in qs)) else 0.0
        if cover < 0.5 and not joined:
            continue
        active = 1.0 if day - st[4] < 400 else 0.0
        k = (max(cover, 0.9 * joined), active, ct[0] == q[0] if q else False, -abs(len(ct) - overlap), difflib.SequenceMatcher(None, qs, cs).ratio())
        if key is None or k > key:
            best, key = c, k
    if best is None:
        return None, "unmatched"
    if not _same_club(q, name, best, cands, pool):
        return None, f"a word of '{name}' does not belong to '{best}'"
    return best, f"matched '{name}' -> '{best}'"


def _tree_predict(trees, base, x):
    out = base
    for t in trees:
        f, thr, ml, left, right, leaf, val = t
        i = 0
        while not leaf[i]:
            v = x[f[i]]
            if v != v:
                i = left[i] if ml[i] else right[i]
            else:
                i = left[i] if v <= thr[i] else right[i]
        out += val[i]
    return out


def _cdf(q, z):
    """Empirical CDF from a quantile table q (sorted) evaluated at z."""
    return float(np.interp(z, q, np.linspace(0, 1, len(q)), left=0.0, right=1.0))


def season_of(comp: str, d: date) -> int:
    summer = comp in ("Basketball/WNBA",) or any(k in comp for k in ("Korisliiga", "LNBP", "El Salvador", "Algeria",
                                                                       "China NBL", "PBA"))
    return d.year if summer or d.month >= 7 else d.year - 1


def distribution(game: dict, as_of: str | None = None) -> dict:
    """Mean and spread of the final margin (home minus away, incl. OT) and the total, plus how it was built."""
    models = _models()
    start = str(game.get("scheduled_start") or "")[:10] or STATE_DATE
    gday = date.fromisoformat(start)
    cut = as_of or (gday.isoformat() if gday.isoformat() <= STATE_DATE else None)
    raters, ctx, last = _state(cut)
    known = {c.split("/", 1)[1].lower(): c for c in raters["main"].comps if "/" in c}
    text = str(game.get("competition", "")).strip().rstrip(",")
    comp = known.get(text.lower()) or competition_of(text) or "unknown"
    notes = []
    if comp == "unknown":
        notes.append(f"competition '{game.get('competition')}' not in history: generic other-league prior")
        comp_key = "Basketball/__generic__"
    else:
        comp_key = comp
    pool = M.pool_of(comp_key)
    teams = raters["main"].teams
    home, why_h = resolve(str(game.get("home", "")), pool, teams, gday.toordinal())
    away, why_a = resolve(str(game.get("away", "")), pool, teams, gday.toordinal())
    for side, t, why in (("home", home, why_h), ("away", away, why_a)):
        if t is None:
            notes.append(f"{side} '{game.get(side)}' unknown in {comp}: competition-level prior")
        elif why != "exact":
            notes.append(why)
    neutral = bool(game.get("neutral"))
    season = season_of(comp_key, gday)
    if comp_key not in raters["main"].comps:
        generic = models["generic_comp"]
        for r in raters.values():
            r.comps[comp_key] = list(generic)
    hname = home or "__unknown_home__"
    aname = away or "__unknown_away__"
    row_args = (comp_key, hname, aname, neutral, season, gday.toordinal(), "REG", gday.month)
    # Unknown teams must not be inserted into the cached state: work on copies of the touched entries.
    def _copy(v):
        return None if v is None else list(v)

    snap = {k: (_copy(r.teams.get(pool, {}).get(hname)), _copy(r.teams.get(pool, {}).get(aname)))
            for k, r in raters.items()}
    back = use_joined(raters, ctx, pool, (hname, aname), cut)
    _, _, row = M.make_row(raters["main"], ctx, *row_args)
    back()
    ext = []
    for k in ("fast", "slow"):
        a, b, *_ = raters[k].expect(comp_key, pool, hname, aname, neutral, season)
        ext += [a - b, a + b]
    for k, r in raters.items():  # restore (expect() may have created / carried entries)
        for t, s0 in zip((hname, aname), snap[k]):
            if s0 is None:
                r.teams.get(pool, {}).pop(t, None)
            else:
                r.teams[pool][t] = s0
    x = list(row) + ext
    which = "final" if cut is None else ("y2026" if cut >= "2026-01-01" else None)
    if which is None:
        raise ValueError("as_of before 2026-01-01 is outside the committed model set")
    gm = models["gbm"][which]
    mu_m = row[0] + _tree_predict(gm["margin"]["trees"], gm["margin"]["base"], x)
    mu_t = row[1] + _tree_predict(gm["total"]["trees"], gm["total"]["base"], x)
    sg = models["sigma"][which]
    kl = M.klass(comp_key) if comp != "unknown" else "other"
    sm, st = sg["comp"].get(comp_key, sg["class"][kl])
    nmin = min(row[11] if row[11] == row[11] else 0, row[12] if row[12] == row[12] else 0)
    b = sum(nmin >= e for e in sg["edges"]) - 1
    fm, ft = sg["mult"][kl][max(b, 0)]
    if home is None or away is None:
        fm, ft = fm * 1.25, ft * 1.15
    bank = models["bank"][which][kl]
    return {"competition": comp_key, "home": home, "away": away, "mu_margin": mu_m, "mu_total": mu_t,
            "sd_margin": sm * fm, "sd_total": st * ft, "qz_margin": bank["m"], "qz_total": bank["t"],
            "state_through": last, "notes": notes, "rating_margin": row[0], "rating_total": row[1]}


def prob_over(mu, sd, q, k):
    """P(X > k) and P(X == k) for an integer-valued outcome X = round(mu + sd * z)."""
    if float(k).is_integer():
        hi = 1 - _cdf(q, (k + 0.5 - mu) / sd)
        push = _cdf(q, (k + 0.5 - mu) / sd) - _cdf(q, (k - 0.5 - mu) / sd)
        return hi, push
    return 1 - _cdf(q, (k - mu) / sd), 0.0


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    dist = distribution(game, as_of)
    base = (f"{dist['competition']}: margin {dist['mu_margin']:+.1f} (sd {dist['sd_margin']:.1f}), total "
            f"{dist['mu_total']:.1f} (sd {dist['sd_total']:.1f}); ratings through {dist['state_through']}")
    if dist["notes"]:
        base += "; " + "; ".join(dist["notes"])
    out = []
    for c in contracts:
        r = dict(c)
        fam, side = str(c.get("family", "")).upper(), str(c.get("side", "")).upper()
        line = float(c["line"]) if str(c.get("line", "")).strip() not in ("", "None") else 0.0
        push = 0.0
        if fam == "TOTAL":
            over, push = prob_over(dist["mu_total"], dist["sd_total"], dist["qz_total"], line)
            p = over if side == "OVER" else 1 - over - push
        elif fam in ("HANDICAP", "WINNER", "MONEYLINE", "ML"):
            # side wins if side_margin + line > 0; WINNER uses line 0 (no ties once overtime is included)
            if fam != "HANDICAP":
                line = 0.0
            if side == "HOME":
                over, push = prob_over(dist["mu_margin"], dist["sd_margin"], dist["qz_margin"], -line)
                p = over
            else:
                over, push = prob_over(dist["mu_margin"], dist["sd_margin"], dist["qz_margin"], line)
                p = 1 - over - push
            if fam != "HANDICAP":
                p, push = p / max(1 - push, 1e-9), 0.0
        else:
            r["p"], r["p_push"], r["basis"] = None, None, f"family {fam} not modelled for basketball"
            out.append(r)
            continue
        r["p"] = float(min(max(p, 1e-6), 1 - 1e-6))
        r["p_push"] = float(push)
        r["basis"] = base
        out.append(r)
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))
    from ml.one_chat_ops import contracts_for, parse_message
    text = Path(sys.argv[1]).read_text(encoding="utf8") if len(sys.argv) > 1 else sys.stdin.read()
    blocks = [b.strip() for b in re.split(r"\n-{3,}\s*\n", text) if "Upcoming Basketball" in b]
    g = parse_message(blocks[0] if blocks else text)
    for row in predict(g, contracts_for(g), sys.argv[2] if len(sys.argv) > 2 else None):
        print(row["family"], row["side"], row["line"], round(row["p"], 4) if row["p"] is not None else None,
              round(row["p_push"] or 0, 4))
    print(row["basis"])
