"""Ratings for basketball leagues that the main tables do not cover, or cover only with old results (23 December 2026).

Points of a side = league level +- half the home edge + its attack - the other side's defence, fitted by weighted least squares on the league's
own games before the day. League level, home edge and spread are pulled toward the average league; a new season starts from the last one.
Built from game results only: no line, price or closing number is read. This folder holds the ratings (params/extra_ratings.txt.gz), not the
results: some league sites do not allow their data to be passed on. `League` fits, extra_build.py saves, `rating()` reads back.
"""
from __future__ import annotations

import gzip
import json
import re
import unicodedata
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LAM, HALF_LIFE, CARRY = 5.0, 100.0, 0.9            # the free model's settings for its other leagues (tuned before 2016)
KEEP = (20.0, 200.0)                               # how firmly level and home edge are held to last season's
NEW_SEASON = 45                                    # days without a game in the league
MIN_LAST_18_MONTHS, MIN_SEASON, MIN_TEAM = 120, 30, 5


def seasons(days):
    """Season number of each game (days sorted): a new one starts after a long break."""
    out, k = [], 0
    for i, d in enumerate(days):
        k += i > 0 and d - days[i - 1] > NEW_SEASON
        out.append(k)
    return np.array(out, int)


def solve(h, a, neutral, hs, as_, w, n_teams, prior, reg):
    """Weighted ridge: x = [level, home edge, attack..., defence...], pulled toward `prior` with weights `reg`."""
    m, k = len(h), 2 + 2 * n_teams
    A, b = np.diag(reg.astype(float)), reg * prior
    e = np.where(neutral, 0.0, 0.5)
    rows = np.zeros((2 * m, k))
    i = np.arange(m)
    rows[:, 0] = 1.0
    rows[i, 1], rows[m + i, 1] = e, -e
    rows[i, 2 + h], rows[i, 2 + n_teams + a] = 1.0, -1.0
    rows[m + i, 2 + a], rows[m + i, 2 + n_teams + h] = 1.0, -1.0
    ww = np.concatenate([w, w])
    A += (rows * ww[:, None]).T @ rows
    b = b + rows.T @ (ww * np.concatenate([hs, as_]))
    return np.linalg.solve(A, b)


class League:
    """Games of one league, sorted by day: day, home, away, neutral, home points, away points and (optional) two past forecast errors and "no day known".
    A game without a day stands on the last day it can have been played: it moves the ratings after that day, and is never counted as history."""

    def __init__(self, rows, pooled, pull=True):
        rows = sorted(rows, key=lambda r: r[0])
        self.day = np.array([r[0] for r in rows], int)
        self.names = sorted({r[1] for r in rows} | {r[2] for r in rows})
        ix = {t: i for i, t in enumerate(self.names)}
        self.ix = ix
        self.h, self.a = np.array([ix[r[1]] for r in rows], int), np.array([ix[r[2]] for r in rows], int)
        self.neutral = np.array([bool(r[3]) for r in rows])
        self.hs, self.as_ = np.array([r[4] for r in rows], float), np.array([r[5] for r in rows], float)
        self.err = np.array([[float(v) if v not in ("", None) else np.nan for v in (list(r[6:8]) + ["", ""])[:2]] for r in rows], float).reshape(-1, 2)
        self.undated = np.array([len(r) > 8 and bool(r[8]) for r in rows])
        self.season = seasons(self.day)
        self.pooled, self.pull, self._end, self._day = pooled, pull, {}, {}

    def _start(self, s):
        """(prior, weights) at the start of season s."""
        n, p = len(self.names), self.pooled
        if s == 0:
            prior, reg = np.zeros(2 + 2 * n), np.full(2 + 2 * n, LAM)
            prior[:2] = p["level"], p["home"]
            reg[:2] = (p["level_games"], p["home_games"]) if self.pull else (1e-3, 1e-3)
            return prior, reg
        last = self._season_end(s - 1)
        prior, reg = CARRY * last, np.full(2 + 2 * n, LAM)
        prior[:2], reg[:2] = last[:2], KEEP
        return prior, reg

    def _season_end(self, s):
        if s not in self._end:
            i = np.flatnonzero(self.season == s)
            self._end[s] = self._fit(i, s, self.day[i[-1]] + 1)
        return self._end[s]

    def _fit(self, i, s, day):
        prior, reg = self._start(s)
        w = 0.5 ** ((day - self.day[i]) / HALF_LIFE)
        return solve(self.h[i], self.a[i], self.neutral[i], self.hs[i], self.as_[i], w, len(self.names), prior, reg)

    def fit(self, day):
        """Ratings from games before `day` (None without any), the season `day` belongs to, and that season's games so far."""
        if day not in self._day:
            n = int(np.searchsorted(self.day, day))
            if n == 0:
                return None
            s = int(self.season[n - 1]) + int(day - self.day[n - 1] > NEW_SEASON)
            i = np.flatnonzero((self.season == s) & (self.day < day))
            x = self._fit(i, s, day) if len(i) else np.where(np.arange(2 + 2 * len(self.names)) < 2, 1.0, CARRY) * self._season_end(s - 1)
            self._day = {day: (x, s, i)}
        return self._day[day]

    def spread(self, day):
        """Usual size of the forecast error (margin, total): the league's own past errors, pulled toward the average league."""
        e, p = self.err[: int(np.searchsorted(self.day, day))], self.pooled
        out = []
        for c, key in enumerate(("sd_margin", "sd_total")):
            v = e[:, c][~np.isnan(e[:, c])]
            k = p["spread_games"] if self.pull else 1e-3
            out.append(float(np.sqrt((np.sum(v * v) + k * p[key] ** 2) / (len(v) + k))))
        return out

    def rate(self, day, home, away, neutral=False, ratings=True):
        """Expected margin and total, games this season of each side, spread. None when nothing is known before `day`."""
        f = self.fit(day)
        if f is None:
            return None
        x, s, i = f
        n, h, a = len(self.names), self.ix[home], self.ix[away]
        k = 1.0 if ratings else 0.0
        o, d = k * x[2: 2 + n], k * x[2 + n:]
        e = 0.0 if neutral else x[1]
        margin, total = e + o[h] - d[a] - o[a] + d[h], 2 * x[0] + o[h] - d[a] + o[a] - d[h]
        i = i[~self.undated[i]]
        played = [int(np.sum((self.h[i] == t) | (self.a[i] == t))) for t in (h, a)]
        sd = self.spread(day)
        return dict(margin=float(margin), total=float(total), played=played, sd=sd, season_games=len(i), last=int(self.day[int(np.searchsorted(self.day, day)) - 1]))

    def counts(self, day, home, away):
        """(league games in the 18 months before `day`, league games this season, games of each side in those 18 months)"""
        r = (self.day < day) & (self.day >= day - 548) & ~self.undated
        f = self.fit(day)
        t = [int(np.sum(r & ((self.h == self.ix[x]) | (self.a == self.ix[x])))) for x in (home, away)]
        return int(r.sum()), 0 if f is None else int(np.sum(~self.undated[f[2]])), t


# ------------------------------------------------------------------------------------------------ served leagues
def plain(text):
    s = unicodedata.normalize("NFKD", str(text or "").replace("\u0131", "i").replace("\u0142", "l")).encode("ascii", "ignore").decode().lower().replace("'", "")
    return " ".join(re.findall(r"[a-z0-9]+", s))


@lru_cache(maxsize=1)
def info():
    f = HERE / "params/extra_leagues.json"
    return json.loads(f.read_text(encoding="utf8")) if f.is_file() else {"pooled": {}, "leagues": {}}


@lru_cache(maxsize=1)
def _alias():
    out = {}
    for key, v in info()["leagues"].items():
        for a in [key.split("/", 1)[1], *v["aliases"]]:
            out[plain(a)] = key
    return out


def league_of(text):
    """Exact name of a served extra league (any spelling listed in params/extra_leagues.json), else None. Never a guess."""
    t = plain(str(text or "").removeprefix("Basketball/"))
    t = re.sub(r"\b(play ?offs?|playoffs?|regular season|season|\d{4}( \d{2,4})?|quarter ?finals?|semi ?finals?|finals?|round \d+|relegation|promotion|first stage|second stage|top \d+|preliminary|additional match|winter showcase|showcase(?: cup)?|tip off tournament|group [a-h])\b", " ", t)
    return _alias().get(" ".join(t.split()))


def women_too(text):
    """The women's league of the same name, for a request that marks only the two sides: 'Sweden Basketligan' with 'Lulea (W)'. None when there is none on file."""
    return league_of(re.sub(r"\(w\)|\bw$", " ", str(text or ""), flags=re.I) + " women")


def club(key, name):
    """The name used here for a spelling another source uses ("EA7 Emporio Armani Milano"); any other name is returned as it is."""
    return info()["leagues"][key].get("names", {}).get(plain(name), name)


@lru_cache(maxsize=64)
def _states(key):
    """Saved ratings of one league: [day, level, home edge, sd margin, sd total, games in 18 months, games this season, {team: [attack, defence, last day, games]}].
    A row holds games before its day only; there is one for every day with games and one for the day after."""
    with gzip.open(HERE / "params/extra_ratings.txt.gz", "rt", encoding="utf8") as z:       # one league a line: name, tab, rows
        return next((json.loads(v) for k, v in (line.split("\t", 1) for line in z) if k == key), [])


def state(key, day):
    """The last saved row from `day` or before, else None."""
    rows = _states(key)
    n = bisect_right([r[0] for r in rows], day)
    return rows[n - 1] if n else None


def teams(key, day):
    """{name: [attack, defence, 0, 0, last day played, games]}, the layout predict_free's name matching reads."""
    r = state(key, day)
    return {t: [v[0], v[1], 0, 0, v[2], v[3]] for t, v in r[7].items()} if r else {}


def rating(key, home, away, day, neutral=False):
    """Expected margin and total, their usual error, and the day before which every result counted."""
    r = state(key, day)
    (oh, dh, _, nh), (oa, da, _, na) = r[7][home], r[7][away]
    return dict(margin=(0.0 if neutral else r[2]) + oh - da - oa + dh, total=2 * r[1] + oh - da + oa - dh, sd=(r[3], r[4]), before=r[0], recent=r[5], season=r[6], games=(nh, na))
