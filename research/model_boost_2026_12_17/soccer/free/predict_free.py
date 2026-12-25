"""Soccer: the best bookmaker-free probabilities (22 December 2026). Families PERIOD (first-half goals), TOTAL (90-minute
goals), CORNERS (90-minute corners).

    predict(game, contracts, as_of=None) -> one row per contract: p, p_push, mean, sd, basis, info_missing
    joint(game, as_of=None)              -> weighted sample of whole results, or None (see its docstring)

What it reads from `game`: home, away, competition, scheduled_start, neutral and, optionally, home_last_played /
away_last_played (ISO dates of each team's last match before this one). Nothing else is read: prices, odds, openers,
closers, lineups and notes cannot change p. The contract line is only the threshold that is asked about.

p is P(the side wins); at a whole-number line p leaves out the push, which is p_push, so OVER + UNDER + push = 1. A
request that cannot be answered honestly comes back with p = None and the reason in `basis`; nothing is guessed.
Sides and competitions are matched only inside their own kind (senior men, women, an age group, reserves: kinds.py, identity.py).
What has no history is named in info_missing ("history of this competition", "history of X"), and a family is refused where
earlier games show that its p would say nothing about the game (params/identity.json, REPORT_FREE.md).
The committed state (params/, and params/base/ for ratings and trees) holds results known by the training cutoff, 22 December 2026, 12:00 AM AEDT
(2026-12-21T13:00Z), which params/free.json names. A game that started before it is refused. Numbers and evidence: REPORT_FREE.md.
"""
from __future__ import annotations

import csv
import gzip
import json
import math
import re
import sys
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy import special

HERE = Path(__file__).resolve().parent
SOC = HERE.parent
for _p in (str(SOC), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import dist as D  # noqa: E402
import identity as ID  # noqa: E402
import kinds as K  # noqa: E402
import predict as BASE  # noqa: E402
if str(HERE.parents[3]) not in sys.path:
    sys.path.append(str(HERE.parents[3]))
try:
    from ml.boost import schedule as SCHEDULE, travel as TRAVEL  # noqa: E402    last-played dates and club altitudes, no price
except ImportError:                        # joint() then says that altitude was not applied
    SCHEDULE = TRAVEL = None

PARAMS = HERE / "params"
FAMILY = {"PERIOD": "fh", "TOTAL": "ft", "CORNERS": "corners"}
UNIT = {"fh": "first-half goals", "ft": "90-minute goals", "corners": "corners"}
ENDPOINTS = {"", "REGULATION_90", "FIRST_HALF_INCL_STOPPAGE"}
EPOCH = date(1970, 1, 1)
_META = json.loads((PARAMS / "free.json").read_text())
STATE = date.fromisoformat(_META["state_date"])                       # day of the last game in the saved ratings
CUTOFF = datetime.fromisoformat(_META["cutoff_utc"])                  # nothing that was known later is in them
KNOWN = f"22 Dec 2026, 12:00 AM AEDT ({CUTOFF:%Y-%m-%dT%H:%MZ})"
assert CUTOFF == datetime(2026, 12, 21, 13, tzinfo=timezone.utc)       # the text above says so
SCHEDULE_FLAG = f"schedule since {STATE:%d %b} (last game dates)"
DRAWS = 20_000
OLD_DAYS = 120                             # a league without a stored result for this long before the saved state: its ratings are old, and the answer says how old
REFUSAL = {"does ": "was no better than the usual over rate", "fewer": "could not be checked (too few competitions of this kind)",
           "too f": "could not be checked (too few games of this kind)", "": "could not be checked"}
# Altitude moves the home/away split of joint() only: the total distributions, and so predict(), stay as they are.
UP_PER_KM, DOWN_PER_KM = 0.234, 0.216      # goals of home margin per 1,000 m the away side climbs / comes down (travel/replicate.py)
HIGH = {"bolivia": "BO", "ecuador": "EC", "peru": "PE", "colombia": "CO"}
COPAS = {"Soccer/Copa Libertadores", "Soccer/Copa Sudamericana"}


def _tie(keys, xteams):
    """How two sides of a domestic cup tie compare: by the league each played in last, during the 400 days to the saved state."""
    own = [(xteams.get(k) or {}).get("league", "") if k else "" for k in keys]
    if "" in own:
        return "both sides without a league on file" if own == ["", ""] else "one side without a league on file"
    return "same division" if own[0] == own[1] else "across divisions"


class Refuse(ValueError):
    """The request cannot be answered honestly; the text says why."""


# --------------------------------------------------------------------------------------------- committed state
def _rows(name):
    with (gzip.open if name.endswith(".gz") else open)(PARAMS / name, "rt", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def base_params():
    """../predict.py's loader on the free model's own ratings and trees; ../params/ belongs to the older models and stays as it was."""
    keep, BASE.PARAMS = BASE.PARAMS, PARAMS / "base"
    try:
        return BASE.load_params.__wrapped__()
    finally:
        BASE.PARAMS = keep


@lru_cache(maxsize=1)
def load():
    meta = json.loads((PARAMS / "free.json").read_text())
    off = {}
    for r in _rows("offsets.csv.gz"):
        off[(r["family"], r["kind"], r["key"])] = (float(r["sy"]), float(r["sm"]), float(r["sn"]), int(r["last"]))
    comps = {r["comp"]: r for r in _rows("comps.csv")}
    teams = {r["key"]: r for r in _rows("teams.csv.gz")}
    base = base_params()
    if base["meta"]["state_date"] != meta["state_date"]:
        raise RuntimeError(f"state dates differ: base {base['meta']['state_date']}, free {meta['state_date']}")
    return meta, off, comps, teams, base


@lru_cache(maxsize=1)
def finder():
    """(identity.Finder, params/identity.json)."""
    base, info = load()[4], json.loads((PARAMS / "identity.json").read_text())
    return ID.Finder(base["teams"], base["comps"], info), info


@lru_cache(maxsize=4)
def _average(group):
    """Parameters of an unseen competition: the average of the known competitions of its kind group, weighted by games."""
    F, base = finder()[0], load()[4]
    rows = [c for c in base["comps"] if c["comp"] in F.comps and K.group(F.comps[c["comp"]][0]) == group] or \
        [c for c in base["comps"] if c["comp"] in F.comps]
    out = dict(comp=f"average of {len(rows)} {group} competitions", cn=0, ccn=0, fhn=0)
    for k, w in (("mu", "cn"), ("home", "cn"), ("fh", "fhn"), ("cm", "ccn"), ("chome", "ccn")):
        n = [float(c[w]) for c in rows]
        out[k] = float(np.average([float(c[k]) for c in rows], weights=n if sum(n) else None))
    return out


def _offset(key, day, tau, K, g):
    """log((sum y + K g) / (sum m + K g)) of one entity, decayed to `day`; and its effective number of games."""
    s = load()[1].get(key)
    if s is None:
        return 0.0, 0.0
    d = math.exp(-(day - s[3]) / tau) if s[3] > 0 else 1.0
    return math.log((s[0] * d + K * g) / (s[1] * d + K * g)), s[2] * d


# --------------------------------------------------------------------------------------------- dates
def _iso(v, what):
    try:
        s = str(v).strip()
        if not re.match(r"^\d{4}-\d{2}-\d{2}", s):
            raise ValueError
        return date.fromisoformat(s[:10])
    except ValueError:
        raise Refuse(f"{what} {v!r} is not an ISO date (YYYY-MM-DD)") from None


def _kickoff(game):
    """UTC time of kick-off; None when the request has no start."""
    s = game.get("scheduled_start")
    if s is None or not str(s).strip():
        return None
    try:
        t = datetime.fromisoformat(str(s).strip())
    except ValueError:
        raise Refuse(f"scheduled_start {s!r} is not an ISO date-time") from None
    return (t - (t.utcoffset() or timedelta(0))).replace(tzinfo=timezone.utc)


# --------------------------------------------------------------------------------------------- one game
@lru_cache(maxsize=16)
def _schedule(country):
    """{side: [(day it played, opponent)]} from the recent-schedule table, for competitions of `country` and its neighbours, international ones
    and unknown ones. A side is its rating row, or (name, kind) without one: the table writes a club as its source did
    ("Man United" to 15 December 2026, "Manchester United" after it), so its rows are found by identity, not by spelling."""
    F, out, known = finder()[0], {}, {}
    near = {country}.union(*(s for s in ID.NEAR if country in s))
    with open(SCHEDULE.TABLE, encoding="utf8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["sport"] != "Soccer":
                continue
            c = r["competition"]
            if c not in known:
                known[c] = F.competition(c)[:3]
            comp, kind, ctry = known[c]
            if country is not None and ctry not in (None, "intl") and ctry not in near:
                continue
            for x in (r["home"], r["away"]):
                if (c, x) not in known:
                    i, _, k = F.side(x, comp, kind, ctry, c)
                    known[c, x] = (K.plain(x), k) if i is None else i
            h, a, d = known[c, r["home"]], known[c, r["away"]], date.fromisoformat(r["date"])
            out.setdefault(h, []).append((d, a))
            out.setdefault(a, []).append((d, h))
    return out


def _last_played(name, i, kind, country, kick, given, other=None):
    """(the date this side last played, the day of this very game if the table already holds it). `given` stands when it is the owner's own:
    only a date that ml/boost/schedule.py read from the table under this one spelling (or a missing one) is replaced by the latest date under
    any spelling of the same side. `other`: the opponent, as in _schedule. Two clubs do not meet twice in three days, so a row against this
    very opponent one or two days before the requested day is this game, not an earlier one."""
    if SCHEDULE is None or kick <= SCHEDULE.SAVED or not SCHEDULE.TABLE.is_file():
        return given, None
    through = SCHEDULE.table()[1].get("Soccer")
    if through is None or (kick - through).days > SCHEDULE.REACH.get("Soccer", 3):
        return given, None
    if i is not None:
        country = finder()[0].country[i]
    rows = [r for r in _schedule(None if country == "intl" else country).get((K.plain(name), kind) if i is None else i, ()) if r[0] < kick]
    same = max((d for d, x in rows if other is not None and x == other and (kick - d).days <= 2), default=None)
    read = [d for d, _, _ in SCHEDULE.team_rows("Soccer", name) if d < kick and d != same]
    if given is not None and given != same and (not read or given != read[-1]):
        return given, same
    return max((d for d, _ in rows if d != same), default=None), same


def _team(row, P, day, state_day, played, typical):
    """Ratings of a team as BASE.team_state, with honest rest days. `played`: the last-played day given, or None.

    Rest: the given date if there is one; the saved state while it is still complete (kick-off the day after it ends);
    otherwise the competition's typical rest. The rating shrink for a long break uses only idle time that is known."""
    if row is None:
        return dict(att=P.new_att, dfn=P.new_att, fht=0.0, catt=0.0, cdef=0.0, ng=0, cng=0, form=[float("nan")] * 10, pool=None,
                    rest=min(day - played, 30) if played is not None else typical if day > state_day + 1 else 30.0, f=1.0)
    last = int(row["last"])
    if played is not None:
        gaps, rest = [min(played, state_day) - last, day - played], day - played
    elif day <= state_day + 1:
        gaps, rest = [day - last], day - last
    else:
        gaps, rest = [state_day - last], typical
    f = 1.0
    for g in gaps:
        if last > 0 and g > 60:
            f *= math.exp(-(g - 60) / P.tau_break)
    v = {k: float(row[k]) * f for k in ("att", "dfn", "fht", "catt", "cdef")}
    return dict(v, ng=int(row["ng"]), cng=int(row["cng"]), rest=float(min(rest, 30)), pool=row["pool"], f=f,
                form=[BASE._f(row["f_" + k]) for k in BASE.M.FORM])


def _stage(comp, keys, day, state_day):
    """(early, new): exp(-days since the season began / 45) and how many of the two teams are newcomers (under 5 games in
    this league in 400 days). After the state ends, next season's start is taken as 51 weeks after the last one."""
    _, _, comps, teams, _ = load()
    c = comps.get(comp)
    if c is None or not c["starts"] and not int(c["last"]):
        return 0.0, 0
    first, last = int(c["first"]), int(c["last"])
    starts = [int(s) for s in c["starts"].split(";") if s] or [first]
    known = list(starts)
    if day <= state_day + 1:
        if day - last >= 45:
            known.append(day)
    else:
        known += [s + 357 for s in starts if s + 357 > state_day]
        if state_day - last >= 45:
            known.append(state_day)
    st = max(s for s in known if s <= day)
    early = math.exp(-(day - st) / 45.0) if st > first else 0.0
    if int(c["cup"]) or day - first < 400:
        return early, 0
    new = 0
    for k in keys:
        g = dict(x.rsplit("=", 1) for x in teams[k]["games"].split(";") if x) if k in teams else {}
        new += int(g.get(comp, 0)) + max(0, day - max(state_day, st)) / 7 < 5
    return early, new


def _altitude(row):
    """Home altitude (m) of a club in the four Andean countries, or None."""
    code = HIGH.get(row["key"].split("|", 1)[0]) if row else None
    if code is None or TRAVEL is None:
        return None
    for nm in [row["name"], *row["names"].split("|")]:
        p = TRAVEL.find("Soccer", "team:" + code, nm)
        if p is not None:
            return float(p.alt)
    return None


def altitude_shift(up, down, mean):
    """Goals of home margin from the away side's climb and descent (km), net of what the league's learned home edge holds."""
    return UP_PER_KM * up + DOWN_PER_KM * down - mean


def _climb(comp, home, away, neutral):
    """(home-margin shift in goals, note). Home games in the four leagues; Copa games in which the visitor climbs."""
    centre = load()[0]["altitude_mean"]
    if neutral or comp not in centre or home is None or home["key"].split("|", 1)[0] not in HIGH:
        return 0.0, ""
    h, a = _altitude(home), _altitude(away)
    if a is None and comp in COPAS and away is not None and away["key"].split("|", 1)[0] not in HIGH:
        a = 100.0                                   # visitors from the lowland leagues, as in travel/replicate.py
    if h is None or a is None:
        return 0.0, "Altitude not applied: a club's altitude is not in the travel table."
    up, down = max(h - a, 0.0) / 1000, max(a - h, 0.0) / 1000
    if comp in COPAS and not up:
        return 0.0, ""
    x = altitude_shift(up, down, centre[comp])
    return x, (f"Altitude: the away side goes {'up' if up else 'down'} {1000 * (up + down):,.0f} m; home margin {x:+.2f} goals against "
               "the league's usual home edge; totals unchanged.")


def _context(game, as_of):
    """Everything the two public functions need, or Refuse."""
    if not isinstance(game, dict):
        raise Refuse("the game must be a dict")
    meta, off, comps, xteams, base = load()
    P, state_day = base["P"], meta["state_day"]
    home, away = (game.get(k) for k in ("home", "away"))
    if not all(isinstance(x, str) and x.strip() for x in (home, away)):
        raise Refuse("both team names are needed")
    asof = None if as_of is None else _iso(as_of, "as_of")
    if asof is not None and (asof - EPOCH).days <= state_day:
        raise Refuse(f"as_of {asof} is not after {meta['state_date']}: the saved ratings already contain results from that "
                     "day on, so an honest replay is not possible from the committed files")
    missing, notes = [], []
    start = _kickoff(game)
    if start is not None and start < CUTOFF:
        raise Refuse(f"kick-off {start:%Y-%m-%dT%H:%MZ} is before the training cutoff, {KNOWN}: this result may already be in the saved data")
    kick = start.date() if start is not None else None
    if kick is None:
        kick = max(asof or date.today(), EPOCH + timedelta(days=state_day + 1))
        missing.append("scheduled_start")
    day = (kick - EPOCH).days
    if day <= state_day:
        raise Refuse(f"kick-off {kick} is not after {meta['state_date']}, the last day in the saved ratings")
    played = {}
    for side in ("home", "away"):
        v = game.get(side + "_last_played")
        if v is None or not str(v).strip():
            continue
        d = _iso(v, side + "_last_played")
        if d >= kick:
            raise Refuse(f"{side}_last_played {d} is not before kick-off {kick}")
        played[side] = d
    # --- who is playing: matched only inside one kind of side and competition
    ctext = str(game.get("competition") or "")
    (F, info), rows = finder(), base["teams"]
    comp, ckind, country, _ = F.competition(ctext)
    women = ckind.startswith("women") or any(K.of_side(x).startswith("women") for x in (home, away))
    if women and not ckind.startswith("women"):          # "Chelsea W" in "Club Friendly": a women's game, not the men's competition
        ctext += " Women"
        comp, ckind, country, _ = F.competition(ctext)
    (hi, hb, hk), (ai, ab, ak) = (F.side(x, comp, ckind, country, ctext) for x in (home, away))
    if comp is None and ckind == "men":                  # "Sapin La Liga": the one league it can mean, if both sides played in it in the last 400 days
        c, word = F.misspelt(ctext)
        if c and not ID.cup_text(ctext):
            kind_, ctry_ = F.comps[c]
            pair = [F.side(x, c, kind_, ctry_, c) for x in (home, away)]
            if all(i is not None and k == ckind and f"{c}=" in xteams.get(rows[i]["key"], {}).get("games", "") for i, _, k in pair):
                comp, ckind, country = c, kind_, ctry_
                (hi, hb, hk), (ai, ab, ak) = pair
                missing.append(f"correct name of this competition ({ctext.strip()!r} read as {c.replace('Soccer/', '')})")
                notes.append(f"competition {ctext.strip()!r} read as {c.replace('Soccer/', '')}: one misspelt word ({word}), and both clubs played in it in the last 400 days")
    if ckind == "men" and hk == ak and re.match(r"u\d|youth", hk):                # two under-age sides are not a senior men's game
        comp, ckind = None, hk
    if home.strip().casefold() == away.strip().casefold() or hi is not None and hi == ai:
        raise Refuse(f"{home!r} and {away!r} are the same team in the data")
    if comp is None and hi is not None and ai is not None and country not in (None, "intl"):
        own = {F.league.get(rows[i]["key"]) for i in (hi, ai)}        # another name of the league both sides play in ("Serbia top tier")
        c = own.pop() if len(own) == 1 else None
        if c and F.comps.get(c) == (ckind, country) and ID.same_league(ctext, c, info["league"][c]["active"]):
            comp = c
            missing.append("name of this competition (read from the league both sides play in)")
    unseen = comp is None
    group = K.group(ckind)
    row = _average(group) if unseen else next(c for c in base["comps"] if c["comp"] == comp)
    if unseen:
        missing.append("history of this competition")
        notes.append(f"no history of {ctext.strip() or 'the competition'!r} ({ckind}), {row['comp']} used")
    for nm, i, how, kind in ((home, hi, hb, hk), (away, ai, ab, ak)):
        if i is None:
            missing.append(f"history of {nm}")
            notes.append(f"{nm}: no history of this side ({kind}), new-team rating")
            continue
        if how != "exact":
            notes.append(f"{nm} read as {rows[i]['name']} ({how})")
        n, last = int(rows[i]["ng"]), EPOCH + timedelta(days=int(rows[i]["last"]))
        if n < 15 or (kick - last).days > 400:
            missing.append(f"recent results of {nm} ({n} on file, last {last})")
        mix = info["mixed"].get(rows[i]["key"])
        if mix:
            missing.append(f"clean history of {nm} ({mix[0]} of its last {mix[1]} stored games are its {mix[2]} side's)")
    nun = (hi is None) + (ai is None)
    comp = "" if unseen else comp
    ids = [(K.plain(nm), k) if i is None else i for nm, i, k in ((home, hi, hk), (away, ai, ak))]
    same = None
    for side, nm, i, kind, other in (("home", home, hi, hk, ids[1]), ("away", away, ai, ak, ids[0])):
        played[side], d = _last_played(nm, i, kind, country, kick, played.get(side), other)
        same = same or d
    if same:
        notes.append(f"the table lists these two sides against each other on {same}: read as this game, not as an earlier one. Check the start time")
    played = {k: (d - EPOCH).days for k, d in played.items() if d is not None}
    typical = 7.0 if unseen else float(comps.get(comp, comps["__global__"])["rest"])
    if not unseen and row.get("cup") not in ("1", "True", "true") and state_day - int(comps[comp]["last"]) > OLD_DAYS:
        by = comps[comp].get("last_by") or ""
        aged = [f"{nm} {'by ' if rows[i].get('last_by') == '1' else ''}{EPOCH + timedelta(days=int(rows[i]['last']))}" for nm, i in ((home, hi), (away, ai)) if i is not None]
        end = EPOCH + timedelta(days=int(comps[comp]["last"]))
        old, name = day - int(comps[comp]["last"]), comp.replace("Soccer/", "")
        seen = EPOCH + timedelta(days=int(by)) if by else None      # games without a known day, played by this day at the latest, moved the ratings too
        missing.append(f"recent results of this competition (the last one on file is of {end}, {old} days before this game"
                       + (f"; games without a known day, played by {seen} at the latest, count too)" if by else ")"))
        notes.append((f"old ratings: the last result of {name} with a known day is of {end}; games without one, played by {seen} at the latest, count too, "
                      f"so its level is {day - int(by)} to {old} days old" if by else
                      f"old ratings: no result of {name} after {end} is on file, so its level is {old} days old")
                     + (f"; last game on file: {', '.join(aged)}" if aged else ""))
    if day > state_day + 1:
        missing.append(f"results since {KNOWN}")
        if len(played) < 2:
            missing.append(SCHEDULE_FLAG)
            notes.append(f"typical rest of {typical:g} days used where no last-played date was given")
    hs = _team(rows[hi] if hi is not None else None, P, day, state_day, played.get("home"), typical)
    as_ = _team(rows[ai] if ai is not None else None, P, day, state_day, played.get("away"), typical)
    neutral = 1 if game.get("neutral") is True else 0
    flags = dict(women=women, intl=country == "intl", cup=ID.cup_text(ctext)) if unseen else \
        dict(women=women, intl=row.get("intl") in ("1", "True", "true"), cup=row.get("cup") in ("1", "True", "true"))
    nogoals = not unseen and comps.get(comp, {}).get("nogoals") == "1"

    def view(r):
        o, feats = BASE.means(None, r, P, base["pools"], hs, as_, neutral, kick.month, flags)
        m1 = {"ft": o["lh"] + o["la"], "fh": o["lfh"], "corners": o["lch"] + o["lca"]}
        x = [feats[n] for n in base["meta"]["feature_names"]]
        return o, m1, {f: BASE.tree_predict(base["trees"][f], x) if f in base["trees"] else m1[f] for f in m1}

    by = dict.fromkeys(("ft", "fh", "corners"), view(row))
    if nogoals:                                             # its stored ties leave out every one that went to extra time: goals as for an unseen cup
        by["ft"] = by["fh"] = view(_average(group))
        missing.append("90-minute goals of this competition")
        notes.append(f"the stored {comp.replace('Soccer/', '')} ties leave out those that went to extra time, so their goals are not used: goals as in an average cup of this kind")
    o = by["ft"][0]
    tie = _tie([rows[i]["key"] if i is not None else None for i in (hi, ai)], xteams) if flags["cup"] and country not in (None, "intl", "nat") and not unseen else None
    keys = [rows[i]["key"] if i is not None else None for i in (hi, ai)]
    # --- the layer
    early, new = _stage(comp, keys, day, state_day)
    out = {}
    for f in ("ft", "fh", "corners"):
        why = None
        _, m1, m2 = by[f]
        blind = unseen or nogoals and f != "corners"
        if blind or nun:
            c = info["classes"].get(f"{'unseen' if blind else 'seen'}|{nun}|{group}|{f}", {})
            if not c.get("serve"):
                lack = (["this competition"] if unseen else []) + [n for n, i in ((home, hi), (away, ai)) if i is None]
                why = f"{UNIT[f]}: no history of {' or '.join(lack)}; tested on earlier games, such a p {REFUSAL[c.get('why', '')[:5]]}"
        no = meta["refused"].get(comp)                      # one reason, or one per family
        no = no.get(f) if isinstance(no, dict) else no
        if no:
            why = f"{UNIT[f]}: {no}"
        if why is None and nogoals and f == "corners" and not meta["cup_ties"][f]["corners of cups without goals"]:
            why = f"{UNIT[f]}: on earlier ties of the cups whose goals cannot be used, such a p was not shown to beat the usual cup rate"
        if why is None and comp == "Soccer/Coupe de France" and f != "corners" and tie and not meta["cup_ties"][f][tie]:
            why = f"{UNIT[f]}: a cup tie with {tie.replace('same division', 'both sides in one division').replace('across divisions', 'the sides in different divisions')}; on earlier cup ties of this kind such a p was not shown to beat the usual cup rate"
        if why is None and group == "women" and not unseen and f != "ft" and comps.get(comp, {}).get("n_" + f) == "0":
            why = f"{UNIT[f]}: no {'half-time scores' if f == 'fh' else 'corners'} of this competition on file, and for women's competitions such a p could not be checked"
        s, g, fit = meta["settings"][f], meta["gbar"][f], meta["fits"][f]
        co, cn = _offset((f, "comp", comp), day, s["tau_c"], s["k_c"], g)
        (th, nh), (ta, na) = (_offset((f, "team", k), day, s["tau_t"], s["k_t"], g) for k in keys)
        if blind:                                           # as tested in unknown_lab.py
            th = ta = 0.0
        v = {"lm1": math.log(m1[f]), "lm2": math.log(m2[f]), "co": co, "to": th + ta,
             "co_n": co * math.log1p(cn) / 6, "to_n": (th + ta) * math.log1p(min(nh, na)) / 4,
             "early": early, "new": new, "early_new": early * new, "early_to": early * (th + ta)}
        v.update({"x" + q: math.log(m2[q]) for q in m2})
        if "spf" in fit["cols"] or "sps" in fit["cols"]:
            c = comps.get(comp, comps["__global__"])
            for t in "fs":
                th_, ta_ = (xteams.get(k) for k in keys)
                hc, hd = (float(th_[q + t]) * hs["f"] if th_ else 0.0 for q in ("catt_", "cdef_"))
                ac, ad = (float(ta_[q + t]) * as_["f"] if ta_ else 0.0 for q in ("catt_", "cdef_"))
                cm, ch = float(c["cm_" + t]), float(c["ch_" + t]) * (1 - neutral)
                v["sp" + t] = math.log(math.exp(cm + ch + hc - ad) + math.exp(cm + ac - hd))
        mu = math.exp(fit["b"][0] + sum(b * v[c] for b, c in zip(fit["b"][1:], fit["cols"])))
        if "alpha" in fit:
            disp, _ = _offset((f, "disp", comp), day, 1460.0, 100.0, g)
            a = fit["alpha"]
            alpha = max(0.0, a[0] + a[1] * disp + a[2] * abs(math.log(o["lh"] / o["la"])))
        else:
            alpha = 0.0 if fit["r"] > 1e6 else 1 / fit["r"]
        cur = D.curve(mu, alpha, fit["platt"], f)
        pm = D.pmf(cur)[0]
        k = np.arange(len(pm))
        mean = float((pm * k).sum())
        out[f] = dict(mu=mu, curve=cur[0], pmf=pm, mean=mean, sd=float(np.sqrt((pm * (k - mean) ** 2).sum())), co=co, refused=why)
    where = (f"soccer free model, results known by {KNOWN}, {comp or 'unseen competition'}; ratings {home} {o['lh']:.2f} - {o['la']:.2f} {away}"
             f"; rest {hs['rest']:g}/{as_['rest']:g} days" + ("; " + "; ".join(notes) if notes else ""))
    shift, alt = _climb(comp, rows[hi] if hi is not None else None, rows[ai] if ai is not None else None, neutral)
    share = o["lh"] / (o["lh"] + o["la"]) + shift / (2 * out["ft"]["mean"])
    return dict(fam=out, share=min(max(share, 0.02), 0.98), altitude=alt, basis=where, missing=missing, meta=meta)


# --------------------------------------------------------------------------------------------- public
def _line(v):
    if isinstance(v, bool) or v is None or str(v).strip() == "":
        raise Refuse(f"line {v!r} is not a number")
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise Refuse(f"line {v!r} is not a number") from None
    if not math.isfinite(x) or x < 0:
        raise Refuse(f"line {v!r} is not a possible total")
    if abs(2 * x - round(2 * x)) > 1e-9:
        raise Refuse(f"line {v!r} is a split line; ask for the two nearest half lines")
    return round(2 * x) / 2


def _price(c, ctx):
    fam = FAMILY.get(c.get("family"))
    if fam is None:
        raise Refuse(f"family {c.get('family')!r} is not modelled for soccer")
    side = str(c.get("side") or "").strip().upper()
    if side not in ("OVER", "UNDER"):
        raise Refuse(f"side {c.get('side')!r} must be OVER or UNDER")
    if str(c.get("endpoint") or "") not in ENDPOINTS:
        raise Refuse(f"settlement {c['endpoint']!r} is not modelled (90 minutes or first half only)")
    line = _line(c.get("line"))
    F = ctx["fam"][fam]
    if F["refused"]:
        raise Refuse(F["refused"] + "; " + ctx["basis"])
    cur = np.r_[1.0, F["curve"], 0.0]                      # cur[j] = P(X >= j)
    if line >= len(F["curve"]):
        raise Refuse(f"line {line:g} is outside the modelled range (up to {len(F['curve']) - .5:g})")
    j = int(math.floor(line))
    over = float(cur[j + 1])
    push = float(cur[j] - cur[j + 1]) if line == j else 0.0
    under = 1.0 - over - push
    return dict(p=round(min(max(over if side == "OVER" else under, 0.0), 1.0), 6), p_push=round(push, 6),
                mean=round(F["mean"], 3), sd=round(F["sd"], 3),
                basis=f"expected {UNIT[fam]} {F['mean']:.2f} (sd {F['sd']:.2f}); " + ctx["basis"], info_missing=list(ctx["missing"]))


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    why, ctx = None, None
    try:
        ctx = _context(game, as_of)
    except Refuse as e:
        why = str(e)
    out = []
    for c in contracts:
        r = dict(c) if isinstance(c, dict) else {}
        none = dict(p=None, p_push=None, mean=None, sd=None, info_missing=list(ctx["missing"]) if ctx else [])
        try:
            r.update(_price(r, ctx) if ctx else dict(none, basis="refused: " + why))
        except Refuse as e:
            r.update(none, basis=f"refused: {e}")
        out.append(r)
    return out


def _binom_ppf(u, n, s):
    """Number of n goals that go to the home side for uniform u (n small)."""
    out = np.zeros(len(n), int)
    for m in np.unique(n[n > 0]):
        q = n == m
        k = np.arange(m + 1)
        cdf = np.cumsum(special.binom(m, k) * s ** k * (1 - s) ** (m - k))
        out[q] = np.minimum(np.searchsorted(cdf, u[q]), m)
    return out


def joint(game: dict, as_of: str | None = None) -> dict | None:
    """20,000 weighted whole results of one game, or None when predict() would refuse the game or either goal family.
    When only corners are refused, "extra" has no "corners".

    {"home", "away": 90-minute goals; "w": weights, sum 1; "extra": {"fh_home", "fh_away": first-half goals, "corners"};
     "basis", "note"}. Index i is one result. For a contract pair, add w where both sides win. Fixed draws, no random seed to
    set. The weights reproduce predict() for all three families."""
    try:
        ctx = _context(game, as_of)
    except Refuse:
        return None
    F, meta = ctx["fam"], ctx["meta"]
    if F["ft"]["refused"] or F["fh"]["refused"]:
        return None
    pf, pt, pc = (F[f]["pmf"][None] for f in ("fh", "ft", "corners"))
    Q = D.goals_grid(np.array([F["fh"]["mu"]]), np.array([F["ft"]["mu"]]), meta["theta"], pf, pt)[0]     # [h1 goals, goals]
    R = D.corner_grid(pt, pc, meta["phi"])[0] / np.maximum(pt[0], 1e-300)[:, None]                       # corners | goals
    # systematic sample of (first-half goals, goals, corners); home goals split binomially by the ratings
    a, t = np.nonzero(Q > 0)
    n = np.arange(DRAWS)
    cdf = np.cumsum(Q[a, t]); cdf /= cdf[-1]
    g = np.minimum(np.searchsorted(cdf, (n + .5) / DRAWS), len(a) - 1)
    a, t = a[g], t[g]
    u = [(n * c + .5) % 1 for c in (0.7548776662466927, 0.5698402909980532, 0.6180339887498949)]
    cc = np.cumsum(R / R.sum(1, keepdims=True), axis=1)
    c = np.minimum((cc[t] < u[0][:, None]).sum(1), cc.shape[1] - 1)
    h1, h2 = _binom_ppf(u[1], a, ctx["share"]), _binom_ppf(u[2], t - a, ctx["share"])
    w = np.full(DRAWS, 1 / DRAWS)
    for _ in range(25):
        for x, p in ((t, pt[0]), (a, pf[0]), (c, pc[0])):
            w = w * (p / np.maximum(np.bincount(x, w, len(p)), 1e-300))[x]
            w /= w.sum()
    extra, note = dict(fh_home=h1, fh_away=a - h1, corners=c), CORNERS[meta["phi"] == 0]
    if F["corners"]["refused"]:
        del extra["corners"]
        note = "Corners are left out: refused for this game."
    return dict(home=h1 + h2, away=t - h1 - h2, w=w, extra=extra, basis=ctx["basis"],
                note=" ".join(x for x in (NOTE.format(note), ctx["altitude"]) if x))


NOTE = ("90-minute result, first half including stoppage. First-half and 90-minute goals are strongly linked, because the "
        "second contains the first. {0} The home/away split comes from the ratings and was not selected or tested as a winner or "
        "handicap model.")
CORNERS = {True: "Corners are drawn independently of goals: the measured link is tiny (correlation about -0.03, up to half a point on a pair).",
           False: "Corners and goals carry their small measured link."}


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[3]))
    from ml.one_chat_ops import contracts_for, parse_message
    gm = parse_message(sys.stdin.read())
    for r in predict(gm, contracts_for(gm)):
        print(r["label"], r["family"], r["side"], r["line"], r["p"], r["p_push"], r["basis"], r["info_missing"])
