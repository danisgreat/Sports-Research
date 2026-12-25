"""One simple reference for every sport: league average plus team ratings, earlier games only. Settings were fixed before any scoring.

State changes only after a day is finished: every game of day D is forecast from games known before D."""
import numpy as np

KMIN, KNEW, WIN = 0.04, 4.0, 500  # smallest step for a team, extra steadiness for a new team, games in the league average


def rate_totals(day, comp, a, b, y, start, known=None):
    """Forecast of a total: league mean + both teams' tendencies. Returns the forecast and the league's past mean."""
    f, mean = _run(day, comp, a, b, y, np.zeros(len(day)), start, known, -1)
    return f, mean


def rate_margins(day, comp, a, b, y, home, known=None):
    """Forecast of home minus away: league home edge (when `home` is 1) + rating difference."""
    return _run(day, comp, a, b, y, home, 0.0, known, +1)[0]


def _run(day, comp, a, b, y, home, start, known, sign):
    n = len(day)
    day = np.asarray(day).tolist(); known = day if known is None else np.asarray(known).tolist()
    assert all(day[i] <= day[i + 1] for i in range(n - 1)), "games must be in day order"
    comp, a, b, y, home = (np.asarray(v).tolist() for v in (comp, a, b, y, home))
    shift = 1 if known is day else 0  # a normal game is known the day after it is played
    order = sorted(range(n), key=lambda i: known[i])
    r, cnt, lm, ln = {}, {}, {}, {}
    out, avg = [0.0] * n, [0.0] * n
    q = 0
    for i in range(n):
        d = day[i]
        while q < n and known[order[q]] + shift <= d:
            j = order[q]; q += 1
            if y[j] != y[j]:
                continue
            c, ta, tb = comp[j], a[j], b[j]
            base = lm.get(c, start); ra, rb = r.get(ta, 0.0), r.get(tb, 0.0)
            if sign < 0:
                e = y[j] - (base + ra + rb); use = 1.0
            else:
                e = y[j] - (base * home[j] + ra - rb); use = home[j]
            na, nb = cnt.get(ta, 0), cnt.get(tb, 0)
            r[ta] = ra + 0.5 * e * max(KMIN, 1 / (na + KNEW)); r[tb] = rb - sign * 0.5 * e * max(KMIN, 1 / (nb + KNEW))
            cnt[ta], cnt[tb] = na + 1, nb + 1
            if use:
                k = ln.get(c, 0); ln[c] = k + 1; lm[c] = base + e * 1 / min(k + 5, WIN)
        c = comp[i]; base = lm.get(c, start); ra, rb = r.get(a[i], 0.0), r.get(b[i], 0.0)
        out[i] = base + ra + rb if sign < 0 else base * home[i] + ra - rb
        avg[i] = base
    return np.array(out), np.array(avg)


def past_mean(day, comp, y):
    """Plain mean of the league's games before that day (last 1,000 games). Sets the fixed lines in ice hockey and baseball."""
    from collections import deque
    n = len(day); out = np.full(n, np.nan); s, w = {}, {}
    day = np.asarray(day).tolist(); comp = np.asarray(comp).tolist(); y = np.asarray(y, float).tolist(); q = 0
    for i in range(n):
        while q < n and day[q] < day[i]:
            c = comp[q]
            if y[q] == y[q]:
                h = w.setdefault(c, deque()); h.append(y[q]); s[c] = s.get(c, 0.0) + y[q]
                if len(h) > 1000: s[c] -= h.popleft()
            q += 1
        h = w.get(comp[i])
        if h and len(h) >= 50: out[i] = s[comp[i]] / len(h)
    return out


def half_point(x):
    """Nearest line ending in .5"""
    return np.floor(np.asarray(x, float)) + 0.5
