"""Cricket probabilities with no bookmaker number anywhere (research only; final refit on the completed data 25 Dec 2026).

    from predict_free import predict, joint
    rows = predict(game, contracts)          # game / contracts from ml.one_chat_ops.parse_message / contracts_for
    J = joint(game)                          # both innings totals plus early-overs runs on the same simulated matches

Families: TEAM_TOTAL (the named side's innings at 20 / 50 overs or all out) and PERIOD (its runs after over n; The Hundred: n sets
of five balls). The contract is on the NAMED side's own innings, whether it bats first or second. So `p` is:
  * batting order unknown (the usual pre-toss request): 0.5 * P(if it bats first) + 0.5 * P(if it chases);
  * batting order given in game["batting_first"] (home / away / a team name), or game["toss_winner"] + game["toss_decision"]:
    the matching one of the two.
`p_if_first`, `p_if_chasing`, `p_pre_toss` are always returned. The contract line is only the threshold. Prices, openers, closers and
every free-text field (game["info"], notes, price keys) are never read; a test checks that p does not move.

Schedule: optional game["home_last_played"] / ["away_last_played"] (ISO dates). For a game after the ratings in use
without them, the competition's typical rest is used instead of the false long gap, and info_missing says so.
Training cutoff: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z. Games that start after it use params/retrain.json: every mean model, spread,
chase setting, correction and rating refitted on matches finished by then (build_retrain.py, plan_20261223.md). Games before it use the 17 Dec
models with ratings through 15 Dec 2026 (../params, params/free_params.json), so a game never meets its own result; dates up to 15 Dec are refused.
CRICKET_RETRAIN=0 goes back to the 17 Dec models with the ratings of params/refresh.json (same cutoff); CRICKET_REFRESH=0 to the 15 Dec ratings.
Committed files only."""
from __future__ import annotations

import copy
import json
import math
import os
import re
import sys
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (str(HERE.parent), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import free_fit as FF  # noqa: E402
import free_lab as L  # noqa: E402
import model as M  # noqa: E402
import predict as BASE  # noqa: E402

VERSION = "free v1, 22 Dec 2026"
VERSION_NEW = "free v3, final refit of 25 Dec 2026"
TRAINED_TO = datetime.fromisoformat("2026-12-22T00:00:00+11:00")             # = 2026-12-21T13:00Z, the owner's training cutoff
TRAINED_TEXT = "results known by 22 Dec 2026 12:00 AM AEDT = 2026-12-21T13:00Z"
CUTOFF = BASE.CUTOFF
N_JOINT = 2 ** 14


@lru_cache(maxsize=1)
def params():
    return json.loads((HERE / "params" / "free_params.json").read_text(encoding="utf8"))


USE_REFRESH = os.environ.get("CRICKET_REFRESH") != "0"      # newer ratings (params/refresh.json, build_refresh.py); CRICKET_REFRESH=0 switches them off


@lru_cache(maxsize=1)
def refresh():
    p = HERE / "params" / "refresh.json"
    return json.loads(p.read_text(encoding="utf8")) if p.exists() else None


USE_RETRAIN = os.environ.get("CRICKET_RETRAIN") != "0"      # the full retrain (params/retrain.json, build_retrain.py); CRICKET_RETRAIN=0 switches it off


@lru_cache(maxsize=1)
def retrain():
    p = HERE / "params" / "retrain.json"
    return json.loads(p.read_text(encoding="utf8")) if p.exists() else None


def _after_cutoff(game, day, undated, as_of):
    """True when neither the game nor as_of is earlier than the training cutoff, so the newest files hold nothing the game could not know."""
    if as_of is not None and date.fromisoformat(str(as_of)[:10]) <= date(2026, 12, 21):
        return False
    if undated:
        return True
    try:
        start = datetime.fromisoformat(str(game.get("scheduled_start")).strip().replace("Z", "+00:00"))
    except ValueError:
        start = None
    if start is not None and start.tzinfo is not None:
        return start >= TRAINED_TO
    return day > date(2026, 12, 21)                              # no time zone given: 21 December stays with the older files


def _newest(game, day, undated, as_of):
    """The newest switched-on file a game may read: the full retrain, else the refresh, else None (the saved 15 Dec ratings)."""
    if not USE_REFRESH or not _after_cutoff(game, day, undated, as_of):
        return None
    return (retrain() if USE_RETRAIN else None) or refresh()


class Refuse(ValueError):
    missing = ()


MIN_INNINGS = 60           # settled first innings a competition needs on file before any number is given (plan_20261223.md)


@lru_cache(maxsize=1)
def comp_teams():
    """Which sides have played in which competition up to the saved ratings (build_comps.py; names, dates and counts only)."""
    return json.loads((HERE / "params" / "comp_teams.json").read_text(encoding="utf8"))


def _no(text, missing):
    e = Refuse(text)
    e.missing = [missing]
    return e


def _open_name(game):
    """Any other unknown event name stays refused: sixes, ten-over and warm-up events are played by national sides too."""
    return "tournament" in str(game.get("competition")).lower()


def settle_comp(game, comp, fmt, gender, intl, note, team):
    """The competition the forecast may use, checked against who has played in it. team: the two resolved names.

    A name alone is not enough: "One-Day Cup" is an English and an Australian competition, and a domestic tournament can read like an
    international. Returns (comp, intl, note) or refuses."""
    C, f = comp_teams(), "ODI" if fmt == "ODI" else "T20"
    asked = str(game.get("competition"))[:60]
    nations = set(C["nations"][gender])
    if all(M.canon(t) in nations for t in team):
        if "not in the history" in note and _open_name(game):    # a "tournament" between two national sides is an international
            sex = "Women's" if gender == "female" else "Men's"
            comp, intl, note = f"{sex} {'ODI' if f == 'ODI' else 'T20I'}", True, f"competition read as {sex} {f} international from the two sides"
        if intl and f == "ODI":                                  # nations without ODI status score at their own level
            g = {C["one_day_group"][gender].get(M.canon(t)) for t in team}
            if len(g) == 1 and None not in g and g != {comp} and C["innings_other"].get(next(iter(g)), 0) >= MIN_INNINGS:
                comp = next(iter(g))
                note = f"competition read as {comp} (the last one-day matches of both sides)"
        if intl:
            return comp, intl, note
    if intl or comp == "Eng One-Day Cup" or comp == "Aus One-Day Cup":   # clubs under a general name: the league both last shared
        t2 = [M.canon(t) for t in team]
        hit = {k: min(v["teams"][t] for t in t2) for k, v in C["comps"].items()
               if v["fmt"] == f and v["gender"] == gender and all(t in v["teams"] for t in t2)}
        if not hit:
            raise _no(f"'{asked}' does not fit the two sides: no competition on file has both {game['home']} and {game['away']}", f"history of this competition: {asked}")
        if comp not in hit:
            comp = max(hit, key=hit.get)
            note = f"competition read as {comp}, the one both sides have played in"
        intl = False
    if "not in the history" in note:
        raise _no(f"competition '{asked[:40]}' has no past results on file, so its scoring level is not known and no number is given", f"history of this competition: {asked}")
    if comp in C.get("refused", {}):
        raise _no(f"competition {comp} {C['refused'][comp]}, so no number is given", f"a forecast better than the average level of {comp}")
    rec = C["comps"].get(comp, {"innings": 0, "teams": {}})
    if rec["innings"] < MIN_INNINGS:
        raise _no(f"only {rec['innings']} settled matches of {comp} are on file and {MIN_INNINGS} are needed, so no number is given", f"history of this competition: {asked}")
    for t in team:
        if M.canon(t) not in rec["teams"]:
            raise _no(f"{t[:40]!r} has never played in {comp} on file, so the competition or the name is wrong and no number is given", f"history of {t} in {comp}")
    return comp, intl, note


def _day(game, as_of):
    raw = game.get("scheduled_start")
    try:
        when = date.fromisoformat(str(raw)[:10]) if raw else None
    except ValueError:
        raise Refuse(f"scheduled_start {raw!r} is not a date") from None
    if as_of is not None:
        try:
            a = date.fromisoformat(str(as_of)[:10])
        except ValueError:
            raise Refuse(f"as_of {as_of!r} is not a date") from None
        if a <= CUTOFF:
            raise Refuse(f"as_of {a}: the saved ratings already hold results up to {CUTOFF}; no replay from committed files")
    if when is not None and when <= CUTOFF:
        raise Refuse(f"game on {when}: the saved ratings already hold results up to {CUTOFF}")
    return when or CUTOFF + timedelta(days=1), when is None


def _last_played(game, side, day):
    raw = game.get(f"{side}_last_played")
    if raw in (None, ""):
        return None
    try:
        d = date.fromisoformat(str(raw)[:10])
    except ValueError:
        raise Refuse(f"{side}_last_played {raw!r} is not a date") from None
    if d >= day:
        raise Refuse(f"{side}_last_played {d} is not before the game day {day}")
    return d


def _order(game):
    """'home' / 'away' = the side that bats first, or None. Structured fields only."""
    def side(x):
        w = set(re.findall(r"[a-z0-9]+", str(x).lower()))
        if w in ({"home"}, {"away"}):
            return next(iter(w))
        hit = [s for s in ("home", "away") if w and w <= set(re.findall(r"[a-z0-9]+", str(game.get(s, "")).lower()))]
        return hit[0] if len(hit) == 1 else None
    b = game.get("batting_first")
    if b:
        return side(b)
    w, dec = game.get("toss_winner"), str(game.get("toss_decision") or "").lower()
    s = side(w) if w else None
    if s and re.search(r"\bbat", dec):
        return s
    if s and re.search(r"\b(field|bowl)", dec):
        return "away" if s == "home" else "home"
    return None


@lru_cache(maxsize=64)
def _table(dist):
    return L.dist_table(json.loads(dist))


class Match:
    """Everything the two contracts of one match need, for one competition format (n_total = 20 or 50)."""

    def __init__(self, game, n_total, as_of=None):
        self.game = game
        if not str(game.get("home") or "").strip() or not str(game.get("away") or "").strip():
            raise Refuse("home and away team names are needed")
        self.date, undated = _day(game, as_of)
        self.params, state = BASE.committed()
        self.P, self.cut, self.version, self.tabs = params(), CUTOFF, VERSION, {}
        newer = _newest(game, self.date, undated, as_of)
        if newer:
            state, self.cut = newer["state"], date.fromisoformat(newer["cutoff"])
            if "model" in newer:                                 # the full retrain: its own models, spreads, corrections and ratings
                self.params, self.P, self.version = newer["model"], newer["free"], VERSION_NEW
            else:                                                # the 17 Dec models with newer ratings
                self.P = dict(self.P, phases=newer["phases"], targets={k: dict(v, **newer["targets"].get(k, {})) for k, v in self.P["targets"].items()})
            if undated:
                self.date = self.cut + timedelta(days=1)
        self.day = self.date.toordinal()
        self.comp, self.fmt, self.gender, self.intl, cnote = BASE.resolve_comp(game, n_total, state)
        self.notes, self.missing = [], []
        names = [BASE.resolve_team(str(game[s]), self.fmt, self.gender, state)[0] for s in ("home", "away")]
        if "not in the history" in cnote and not (_open_name(game) and all(M.canon(t) in comp_teams()["nations"][self.gender] for t in names)):
            # one unseen 50-over competition scored about 50 runs an innings above the average used for it
            why = "failed its serving test (its scoring level changes too much between seasons)" if "vijay hazare" in str(game.get("competition")).lower() else "has no past results on file"
            raise _no(f"competition '{str(game.get('competition'))[:40]}' {why}, so its scoring level is not known and no number is given",
                      f"history of this competition: {str(game.get('competition'))[:60]}")
        self.team, last = {}, {}
        for s in ("home", "away"):
            self.team[s], n = BASE.resolve_team(str(game[s]), self.fmt, self.gender, state)
            if n:
                self.notes.append(n)
                if "unknown" in n:
                    self.missing.append(f"history of {game[s]}")
                    no = Refuse(f"{str(game[s])[:40]!r} has no past results on file in {self.gender} {self.fmt} cricket, so no number is given (check the spelling)")
                    no.missing = list(self.missing)
                    raise no
            last[s] = _last_played(game, s, self.date)
        self.comp, self.intl, cnote = settle_comp(game, self.comp, self.fmt, self.gender, self.intl, cnote, [self.team["home"], self.team["away"]])
        self.notes.insert(0, cnote)
        self.venue, self.city = str(game.get("venue") or ""), str(game.get("city") or "")
        if not self.venue:
            self.missing.append("venue")
        elif M.venue_key(self.venue) not in state["venue"]:
            self.missing.append(f"history of the ground {self.venue!r}")
        if undated:
            self.missing.append("scheduled_start")
        # rest days: given dates, else the state when it is current, else the competition's typical value
        self.state = dict(state, team=dict(state["team"]))
        stale = self.date > self.cut + timedelta(days=1)
        typ = self.P["rest"].get(self.comp, self.P["rest"]["*"])
        self.rest, self.assumed = {}, []
        for s in ("home", "away"):
            k = M.team_key(self.team[s], self.fmt, self.gender)
            rec = self.state["team"].get(k)
            if rec is None:
                continue
            if last[s] is not None:
                rec = dict(rec, last=last[s].toordinal())
            elif stale:
                rec = dict(rec, last=self.day - typ)
                self.assumed.append(s)
            self.state["team"][k] = rec
            self.rest[s] = min(self.day - rec["last"], 60)
        if self.assumed:
            self.missing.append(f"schedule since {self.cut.day} {self.cut:%b} (last game dates)")
        self.stale = stale
        self.first = _order(game)
        if self.first is None:
            self.missing.append("batting order (toss)")
        self.missing.append(f"results since {self.cut}") if stale else None
        self.cache = {}

    def saved_as(self, newer, r, day):
        """A match on record (row r of the research table) with the files `newer`: build_retrain.py checks the serving code against the tested forecasts."""
        self.params, self.P, self.state = newer["model"], newer["free"], newer["state"]
        self.comp, self.fmt, self.gender, self.intl = r.comp, r.fmt, r.gender, r.team_type == "international"
        self.team, self.venue, self.city, self.date, self.day = {"home": r.bat, "away": r.bowl}, r.venue, r.city, day, day.toordinal()
        self.stale, self.cache, self.tabs, self.notes = False, {}, {}, []

    def other(self, s):
        return "away" if s == "home" else "home"

    def x(self, s):
        """Base feature row: side s batting, the other side bowling."""
        g = dict(fmt=self.fmt, gender=self.gender, comp=self.comp, bat=self.team[s], bowl=self.team[self.other(s)], venue=self.venue,
                 city=self.city, day=self.day, intl=self.intl)
        return np.array(M.features(self.state, g) + [0.0], float)

    def mean(self, key, s, chasing):
        """Mean runs of side s for target key (batting first, or chasing for early overs)."""
        k = (key, s, bool(chasing))
        if k in self.cache:
            return self.cache[k]
        m = self.params["targets"][key]
        x = self.x(s)
        x[-1] = float(chasing)
        mu = float(M.predict_mean(m, x[None, :len(m["cols"])])[0])
        rec = self.P["targets"].get(key, {})
        if rec.get("ridge"):
            z = self._z(rec, s) + ([] if key.endswith("total") else [float(chasing)])
            r = {a: np.asarray(b, float) for a, b in rec["ridge"].items()}
            mu *= 1 + float(FF.ridge_apply(r, np.array([z]))[0])
        self.cache[k] = mu
        return mu

    def _z(self, rec, s):
        f = "ODI" if self.fmt == "ODI" else "T20"
        ids = {"comp": self.comp, "fam": f"{f}|{self.gender}|{int(self.intl)}", "venue": M.venue_key(self.venue),
               "bat": f"{M.canon(self.team[s])}|{f}|{self.gender}", "bowl": f"{M.canon(self.team[self.other(s)])}|{f}|{self.gender}"}
        st = rec["state"]
        gap = None
        se = st["season"].get(self.comp)
        if self.stale and se and self.day - se[0] <= FF.SEASON_GAP:
            gap = self.P["gap"].get(self.comp, self.P["gap"]["*"])      # the competition kept playing after the saved state
        z = FF.state_row(st, ids, self.day, gap)
        if "joint" in rec:
            g = f"{f}|{self.gender}"
            j = rec["joint"].get(g, {})
            z += [j.get(e, {}).get(ids[e], 0.0) for e in FF.LAM]
            for ph in self.P["phases"]:
                z.append(sum(ph.get(g, {}).get(e, {}).get(ids[e], 0.0) for e in FF.LAM))
        return z

    # ---- distributions of one side
    def dist(self, key):
        return self.P["targets"][key]["dist"] if key in self.P["targets"] else self.params["targets"][key]["dist"]

    def tab(self, key):
        if key not in self.tabs:
            self.tabs[key] = _table(json.dumps(self.dist(key), sort_keys=True))
        return self.tabs[key]

    def total_key(self):
        return "ODI_total" if self.fmt == "ODI" else "T20_total"

    def chase(self):
        rec = self.P["targets"][self.total_key()]
        par = rec["chase"]
        if self.fmt != "ODI" and not self.intl:                  # T20 leagues keep the 17 Dec chase (groups_free.py says why)
            c = self.params["chase"]["T20"]
            par = [float(c["shift"]), float(c["rho"]), 1.0]
        return par, np.array(rec["overshoot"], float)

    def over_total(self, s, lines):
        """P(total > line) if side s bats first, and if it chases (half-point lines)."""
        key = self.total_key()
        d, tab = self.dist(key), self.tab(key)
        LL = np.asarray(lines, float)[None, :]
        u, t = np.array([self.mean(key, s, False)]), np.array([self.mean(key, self.other(s), False)])
        (sh, rho, sp), ov = self.chase()
        a = L.p_first(tab, u, L.sd_of(d, u), LL)[0]
        b = L.p_chase(tab, t, L.sd_of(d, t), u + sh, L.sd_of(d, u + sh) * sp, rho, ov, LL)[0]
        return a, b

    def period_target(self, n):
        key, nk, note = BASE.period_key(self.fmt, n, self.params["targets"])
        return key, n / nk, note

    def over_period(self, s, n, lines):
        key, scale, note = self.period_target(n)
        if note and note not in self.notes:
            self.notes.append(note)
        return self.over_key(key, s, lines, scale)

    def over_key(self, key, s, lines, scale=1.0):
        d, tab = self.dist(key), self.tab(key)
        LL = np.asarray(lines, float)[None, :]
        out = []
        for ch in (False, True):
            mu = np.array([self.mean(key, s, ch) * scale])
            out.append(L.p_first(tab, mu, L.sd_of(d, mu), LL)[0])
        return out

    def basis(self):
        r = ", ".join(f"{self.game[s]} {v:g} days since last match" + (" (assumed: typical for the competition)" if s in self.assumed else "")
                      for s, v in self.rest.items())
        known = f" ({TRAINED_TEXT})" if self.cut > CUTOFF else ""
        return (f"{self.version}: no bookmaker input; ratings through {self.cut}{known}; " + "; ".join(x for x in self.notes if x)
                + (f"; {r}" if r else ""))


def _win_push(f, line, side):
    """(p, push) of OVER / UNDER at a line from f(half-point lines) = P(runs > line)."""
    if line == int(line):
        hi, lo = f([line + 0.5, line - 0.5])
        push = max(float(lo - hi), 0.0)
        return (float(hi) if side == "OVER" else float(1 - lo)), push
    q = float(f([line])[0])
    return (q if side == "OVER" else 1 - q), 0.0


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    out, cache = [], {}
    for c in contracts:
        r = dict(c)
        try:
            fam, side = c.get("family"), c.get("side")
            if fam not in ("TEAM_TOTAL", "PERIOD"):
                raise Refuse(f"family {fam} is not modelled for cricket")
            if side not in ("OVER", "UNDER"):
                raise Refuse(f"side {side!r} is not OVER or UNDER")
            try:
                line = float(c["line"])
            except (KeyError, TypeError, ValueError):
                raise Refuse("the contract has no numeric line") from None
            if not math.isfinite(line) or abs(line * 2 - round(line * 2)) > 1e-9:
                raise Refuse(f"line {line!r} is not a whole or half number")
            end, per = str(c.get("endpoint", "")), str(c.get("period", ""))
            n_total = 50 if "50_OVERS" in end or game.get("overs") == 50 or re.search(r"\bodi\b|one[- ]day", str(game.get("competition", "")), re.I) else 20
            mt = cache.get(n_total)
            if mt is None:
                mt = cache[n_total] = Match(game, n_total, as_of)
            try:
                named = BASE.named_side(c, game)
            except (ValueError, KeyError) as e:
                raise Refuse(str(e)) from None
            s = "home" if named == game["home"] else "away"
            if fam == "TEAM_TOTAL":
                fs = [lambda q, i=i: mt.over_total(s, q)[i] for i in (0, 1)]
                key, scale = mt.total_key(), 1.0
                what = f"{'50' if mt.fmt == 'ODI' else '20'}-over innings total"
                mu = (mt.mean(key, s, False), None)
            else:
                m = re.search(r"OVER_(\d+)", per)
                n = int(m[1]) if m else 0
                if not 1 <= n <= (50 if mt.fmt == "ODI" else 20):
                    raise Refuse(f"period {per!r} has no usable over number")
                fs = [lambda q, i=i: mt.over_period(s, n, q)[i] for i in (0, 1)]
                key, scale, _ = mt.period_target(n)
                what = f"runs after {n * 5} balls" if mt.fmt == "HUN" else f"runs after over {n}"
                mu = (mt.mean(key, s, False) * scale, mt.mean(key, s, True) * scale)
            (p1, u1), (p2, u2) = (_win_push(f, line, side) for f in fs)
            w = 0.5 if mt.first is None else float(mt.first == s)
            p, push = w * p1 + (1 - w) * p2, w * u1 + (1 - w) * u2
            sd = float(L.sd_of(mt.dist(key), mu[0]))
            mean, spread = _moments(fs, w, mu[0], sd)
            how = ("batting order unknown: average of batting first and chasing" if mt.first is None else
                   f"{named} bats {'first' if mt.first == s else 'second'} (given)")
            r.update(p=float(min(max(p, 1e-6), 1 - 1e-6)), p_push=float(push), p_if_first=p1, p_if_chasing=p2,
                     p_pre_toss=0.5 * (p1 + p2), mean=round(mean, 2), sd=round(spread, 2),
                     basis=f"{what} of {named}'s own innings; {how}; mean {mu[0]:.1f} if first"
                           + (f", {mu[1]:.1f} if chasing" if mu[1] is not None else "") + f"; {mt.basis()}",
                     info_missing=list(mt.missing))
        except Refuse as e:
            r.update(p=None, p_push=None, mean=None, sd=None, basis=f"refused: {e}", info_missing=list(e.missing))
        out.append(r)
    return out


def _moments(fs, w, mu, sd):
    """Mean and sd of the contract's own measure (the served mixture), from its survival function on whole runs."""
    k = np.arange(0, int(mu + 7 * sd) + 2) + 0.5
    S = np.clip(w * np.asarray(fs[0](k)) + (1 - w) * np.asarray(fs[1](k)), 0, 1)
    m = float(S.sum() + 0.5 * 0)
    m2 = float(((2 * (k - 0.5) + 1) * S).sum())
    return m, math.sqrt(max(m2 - m * m, 0.0))


def joint(game: dict, as_of: str | None = None):
    """Both innings on the same simulated matches (quasi-random, fixed seed): home / away = innings totals at 20 or 50 overs or all
    out. extra: home_over6, away_over6, home_over10, away_over10 (T20), over 5 and 10 (ODI), home_bats_first (1 / 0) and
    first_innings (runs of whichever side batted first). None when the model has no forecast for the game."""
    try:
        n_total = int(game["overs"]) if game.get("overs") in (20, 50) else 50 if re.search(r"\bodi\b|one[- ]day|50[- ]over", str(game.get("competition", "")), re.I) else 20
        mt = Match(game, n_total, as_of)
    except Refuse:
        return None
    from scipy.special import ndtr, ndtri
    from scipy.stats import qmc
    n = N_JOINT
    # T20: over 6 and over 10; The Hundred: 25 balls only; ODI: over 5 and over 10
    overs = [6, 10] if mt.fmt == "T20" else [5] if mt.fmt == "HUN" else [5, 10]
    keys = [mt.period_target(k)[0] for k in overs]
    tk = mt.total_key()
    C = mt.P["corr"]
    R = np.eye(len(keys) + 1)
    names = [*keys, tk]
    for i in range(len(names)):
        for j in range(i):
            R[i, j] = R[j, i] = C[f"{names[j]}|{names[i]}"][0]
    ch = np.linalg.cholesky(R)
    m = len(names)
    # two more dimensions choose who bats first and how far a won chase overshoots (index parity would be tied to dimension 1)
    S = qmc.Sobol(2 * m + 2, seed=20261222).random_base2(14)
    U = ndtri(np.clip(S[:, :2 * m], 1e-6, 1 - 1e-6))
    # first innings: total normal score e_T, early overs given it; second innings: rho links the two totals
    order = np.arange(m)[::-1]                              # total first, then the early overs
    Ro = np.linalg.cholesky(R[np.ix_(order, order)])
    A = (U[:, :m] @ Ro.T)[:, ::-1]
    (sh, rho, sp), ov = mt.chase()
    B0 = U[:, m:].copy()
    B0[:, 0] = rho * A[:, -1] + math.sqrt(max(1 - rho * rho, 0)) * B0[:, 0]
    B = (B0 @ Ro.T)[:, ::-1]
    d, tab = mt.dist(tk), mt.tab(tk)
    if mt.first is None:
        home_first = S[:, -1] < 0.5
    else:
        home_first = np.full(n, mt.first == "home")
    res = {f"{s}_over{k}": np.zeros(n) for s in ("home", "away") for k in overs}
    tot = {"home": np.zeros(n), "away": np.zeros(n)}
    for f, g in (("home", "away"), ("away", "home")):       # f bats first, g chases
        q = home_first if f == "home" else ~home_first
        if not q.any():
            continue
        early = {}
        for i, (k, key) in enumerate(zip(overs, keys)):
            dk, tb = mt.dist(key), mt.tab(key)
            for s, e, c in ((f, A, False), (g, B, True)):
                mu = mt.mean(key, s, c)
                v = np.rint(np.maximum(mu + L.sd_of(dk, mu) * L.Q(tb, ndtr(e[q, i])), 0))
                early[(s, k)] = np.maximum(v, early[(s, overs[i - 1])]) if i else v
        mf, mg = mt.mean(tk, f, False), mt.mean(tk, g, False) + sh
        T = np.rint(np.maximum(mf + L.sd_of(d, mf) * L.Q(tab, ndtr(A[q, -1])), 0))
        V = np.rint(np.maximum(mg + L.sd_of(d, mg) * sp * L.Q(tab, ndtr(B[q, -1])), 0))
        ovs = np.searchsorted(np.cumsum(ov), S[q, -2]).clip(max=len(ov) - 1)
        G = np.where(V > T, T + 1 + ovs, V)
        tot[f][q], tot[g][q] = T, G
        for (s, k), v in early.items():
            res[f"{s}_over{k}"][q] = np.minimum(v, tot[s][q])
    first = np.where(home_first, tot["home"], tot["away"])
    extra = dict(res, home_bats_first=home_first.astype(float), first_innings=first)
    if mt.fmt == "HUN":                                      # sets of five: over 5 = 25 balls
        extra = {k.replace("_over5", "_25_balls"): v for k, v in extra.items()}
    return {"home": tot["home"], "away": tot["away"], "w": np.full(n, 1 / n), "extra": extra, "basis": mt.basis(),
            "note": ("innings totals of both sides at the full allocation or all out (a chase stops at the target); batting order "
                     + ("unknown: half the matches each way" if mt.first is None else f"given: {game[mt.first]} first")
                     + "; missing: " + ", ".join(mt.missing))}


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))
    from ml.one_chat_ops import contracts_for, parse_message

    msg = Path(sys.argv[1]).read_text(encoding="utf8") if len(sys.argv) > 1 else sys.stdin.read()
    gm = parse_message(msg)
    for r_ in predict(gm, contracts_for(gm)):
        print(r_["family"], r_["period"], r_["side"], r_["line"], r_["p"], "|", r_["basis"])
