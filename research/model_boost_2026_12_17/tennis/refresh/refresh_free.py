"""Weekly refresh of the served tennis model: new results, rankings and players into ../free/params.   One command:

    python refresh/refresh_free.py                 # fetch, check, add
    python refresh/refresh_free.py --dry-run       # the same, but nothing is written to params
    python refresh/refresh_free.py --offline       # use only files already saved for today
    options: --params DIR   --work DIR (raw files)   --date YYYY-MM-DD

Running it twice changes nothing.  Exit code 0 = complete; 1 = a file was refused, and the end date it stands for was not moved;
2 = no permitted source answered: nothing was changed.  Fitted parameters are never touched; only results, rankings, names and the
saved rating state are.

One source: TennisMyLife's year files (ATP, ATP Challenger, WTA), offered as free CSV downloads for "personal, educational and
non-commercial research use only"; commercial use needs their written permission and the files may not be passed on
(https://stats.tennismylife.org/tennis-match-database, read 23 December 2026).  Each file goes through tools/polite_fetch.py: robots.txt,
one request at a time, and a site that refuses is not asked again.
NOT covered, because no permitted source is known: ITF events (men and women), WTA 125 events, ATP and WTA 125 qualifying, team cups.  Their
results stay as they are in the shipped files, and every forecast of such an event says so.  Flashscore must not be added again: its
terms of use forbid scraping and automated requests.
Safety: a file that is cut off, has other columns or holds fewer matches than last time is refused as a whole.  A match is added once
(same two players, same winner, same games, at most 16 days apart).  Files are written to a temporary name and then swapped, all at the end.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
for _p in (str(TENNIS / "free"), str(TENNIS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import data as D  # noqa: E402
import served  # noqa: E402

TML = "https://stats.tennismylife.org/data/"
# file name, tour, kind for data.level_label, and the groups (tour + level group of ../free/free_core.py) whose results it completes
FILES = (("", "M", "main", ("M2", "M3")), ("_challenger", "M", "qual_chall", ("M1",)), ("_wta", "W", "main", ("W2", "W3")))
GAP = 16
EVENT_COLS = ["known", "day", "a", "b", "surface", "level", "aw", "ga", "gb", "ns", "tb", "wa", "na", "wb", "nb", "f"]


class Refused(ValueError):
    """The file is not good enough to use; the text says why."""


class NoSource(RuntimeError):
    """The only permitted source does not answer or does not want to be read by a program."""


# ------------------------------------------------------------------------------------------------ one match
def match_facts(sets, status, best_of, level, event, year):
    """(legal finished score?, tiebreaks, deciding set played?).  A 10-point match tiebreak in place of the last set is not a set: such a match is kept for the schedule but never rated, as in the training table."""
    ntb = sum(max(s) == 7 and min(s) == 6 for s in sets)
    mtb = status == "OK" and len(sets) == best_of and best_of == 3 and (max(sets[-1]) <= 1 or max(sets[-1]) >= 10)
    nw, nl = sum(a > b for a, b in sets), sum(b > a for a, b in sets)
    tb_at = D.final_rule(event, year, level)
    ok = (status == "OK" and not mtb and nw == (best_of + 1) // 2 and nl < nw and len(sets) == nw + nl
          and all(D.legal_set(a, b, i == best_of - 1, tb_at) for i, (a, b) in enumerate(sets)))
    return bool(ok), ntb, len(sets) == best_of


# ------------------------------------------------------------------------------------------------ the saved files
def _read(path):
    if not path.exists():
        return []
    with gzip.open(path, "rt", encoding="utf8", newline="") as fp:
        return list(csv.DictReader(fp))


def _pack(rows, cols):
    buf = io.StringIO()
    w = csv.DictWriter(buf, cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    out = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=out, mtime=0, compresslevel=9) as z:
        z.write(buf.getvalue().encode("utf8"))
    return out.getvalue()


class Store:
    """The served files, changed in memory and written together."""

    def __init__(self, params):
        self.dir = Path(params)
        self.events = _read(self.dir / "free_events.csv.gz")
        self.people = {r["key"]: r for r in _read(self.dir / "free_people.csv.gz")}
        self.alias = {f"{r['tour']}|{r['alias']}": f"{r['tour']}|{r['key']}" for r in _read(self.dir / "free_alias.csv.gz")}
        self.places = {(r["tour"], r["cls"], r["word"], r["surface"]): [int(r["n"]), int(r["last"])] for r in _read(self.dir / "free_places.csv.gz")}
        self.meta = json.loads((self.dir / "free_params.json").read_text(encoding="utf8"))
        f = self.dir / "free_refresh.json"
        self.log = json.loads(f.read_text(encoding="utf8")) if f.exists() else {"end": "2026-12-15", "complete": {}, "runs": []}
        self.snap = max(s["ord"] for s in self.meta["snapshots"])
        self.doubt = []
        newest = max(self.meta["snapshots"], key=lambda s: s["ord"])["file"]
        self.keys = {r["key"]: int(r["last"]) for f in ("free_state_quiet.csv.gz", newest) for r in _read(self.dir / f)}
        for e in self.events:
            for k in (e["a"], e["b"]):
                self.keys[k] = max(self.keys.get(k, 0), int(e["day"]))
        self.pair, self.mine = {}, {}
        for i, e in enumerate(self.events):
            self._index(i, e)
        self.how = {f"{r['tour']}|{r['alias']}": r for r in _read(self.dir / "free_alias.csv.gz")}

    def _index(self, i, e):
        self.pair.setdefault(frozenset((e["a"], e["b"])), []).append(i)
        for k in (e["a"], e["b"]):
            self.mine.setdefault(k, []).append(i)

    # -------- players
    def key(self, tour, norm):
        k = f"{tour}|{norm}"
        return self.alias.get(k, k)

    def twin(self, w, l, d, gw, gl, ns):  # noqa: E741
        """Is this match already held under another spelling of one of the two names?  -> (this key, the held key) or None.
        The other player, the winner, the games and the number of sets must agree, the days be close and the names match."""
        from identity import words_match
        for me, other, won in ((w, l, True), (l, w, False)):
            for i in reversed(self.mine.get(me, ())):
                e = self.events[i]
                if abs(int(e["day"]) - d) > GAP or int(e["ns"]) != ns:
                    continue
                a = e["a"] == me
                them = e["b"] if a else e["a"]
                if them != other and (str(e["aw"]) == "1") == (a == won) and ns >= 2 and words_match(them.split("|")[1], other.split("|")[1]):
                    x, y = (int(e["ga"]), int(e["gb"])) if a == won else (int(e["gb"]), int(e["ga"]))
                    if (x, y) == (gw, gl):
                        return other, them
        return None

    # -------- matches
    def add(self, w, l, day, known, m, stats=None, exact=True):  # noqa: E741
        """Add a match once.  -> 'new', 'held', 'dated' (a tournament-dated copy got its real date), 'counts' (serve counts
        added), 'conflict' (another score for the same two players within three days: the held one stays) or 'two_spellings'
        (the match is held under another spelling and both spellings have a history: left out and listed)."""
        if w == l:
            return "conflict"
        gw, gl = sum(a for a, _ in m["sets"]), sum(b for _, b in m["sets"])
        ok, ntb, dec = match_facts(m["sets"], m["status"], m["best_of"], m["level"], m["event"], day.year)
        d, got = day.toordinal(), None
        for i in self.pair.get(frozenset((w, l)), ()):
            e = self.events[i]
            gap = abs(int(e["day"]) - d)
            win_a = e["aw"] in ("1", 1)
            same = (e["a"] if win_a else e["b"]) == w and [int(e["ga"]), int(e["gb"])] == ([gw, gl] if win_a else [gl, gw])
            if same and gap <= GAP:
                got = i
                break
            if gap <= 3:
                return "conflict"
        if got is None:
            t = self.twin(w, l, d, gw, gl, len(m["sets"]))
            if t and self.keys.get(t[0], 0) == 0:         # a spelling never seen before: it becomes an alias of the held player
                self.alias[t[0]] = t[1]
                if " " in t[0]:                                   # one word ("Anna") is never a served spelling
                    self.how[t[0]] = dict(tour=t[0][0], alias=t[0].split("|")[1], key=t[1].split("|")[1], votes=1, sim="",
                                          how="same match, weekly refresh", proof="the names match")
                return self.add(*(t[1] if k == t[0] else k for k in (w, l)), day, known, m, stats, exact)
            if t:
                self.doubt.append([*t, day.isoformat()])
                return "two_spellings"
        if got is not None:
            e, res = self.events[got], "held"
            if int(e["known"]) > self.snap:      # not yet inside a saved state, so it can still be improved
                if exact and int(e["known"]) > max(known, self.snap + 1):
                    e["day"], e["known"], res = d, max(known, self.snap + 1), "dated"
                if stats and e["wa"] == "":
                    x, y = (stats[:2], stats[2:]) if e["a"] == w else (stats[2:], stats[:2])
                    e["wa"], e["na"], e["wb"], e["nb"] = *x, *y
                    res = "counts"
            return res
        flip = int(hashlib.md5(f"{w}|{l}|{day}".encode()).hexdigest()[:8], 16) % 2 == 1
        a, b = (l, w) if flip else (w, l)
        s = ["", "", "", ""] if not stats else list(stats[2:] + stats[:2] if flip else stats)
        gave = m["status"] in ("RET", "WO", "DEF")
        f = "".join(str(int(x)) for x in (ok, m["status"] == "WO", gave and flip, gave and not flip, dec))
        self.events.append(dict(zip(EVENT_COLS, [max(known, self.snap + 1), d, a, b, m["surface"], m["level"], int(not flip), gl if flip else gw,
                                                 gw if flip else gl, len(m["sets"]), ntb, *s, f])))
        self._index(len(self.events) - 1, self.events[-1])
        for k in (w, l):
            self.keys[k] = max(self.keys.get(k, 0), d)
            self.people.setdefault(k, {"key": k, "birth": "", "ranks": ""})
        self._place(m, day)
        return "new"

    def _place(self, m, day):
        from predict_free import words
        cls = {"ITF": "I", "UTR": "I", "CH": "C", "CHQ": "C", "W125": "C", "W125Q": "C"}.get(m["level"], "T")
        if m["surface"] and m["level"] != "D":
            for w in set(words(m["event"])):
                v = self.places.setdefault((m["tour"], cls, w, m["surface"]), [0, 0])
                v[0], v[1] = v[0] + 1, max(v[1], day.year)

    def rank(self, k, day, rank, birth):
        p = self.people.setdefault(k, {"key": k, "birth": "", "ranks": ""})
        r = dict(q.split(":") for q in p["ranks"].split(";")) if p["ranks"] else {}
        r[str(day.toordinal())] = str(rank)
        p["ranks"] = ";".join(f"{a}:{r[a]}" for a in sorted(r, key=int))
        if not p["birth"] and birth:
            p["birth"] = f"{birth:.2f}"

    # -------- writing
    def files(self):
        ev = sorted(self.events, key=lambda e: (int(e["known"]), int(e["day"]), e["a"], e["b"]))
        out = {"free_events.csv.gz": _pack(ev, EVENT_COLS),
               "free_people.csv.gz": _pack([self.people[k] for k in sorted(self.people)], ["key", "birth", "ranks"]),
               "free_alias.csv.gz": _pack([self.how[k] for k in sorted(self.how)], ["tour", "alias", "key", "votes", "sim", "how", "proof"]),
               "free_places.csv.gz": _pack([dict(tour=a, cls=b, word=w, surface=s, n=v[0], last=v[1]) for (a, b, w, s), v in sorted(self.places.items())],
                                           ["tour", "cls", "word", "surface", "n", "last"]),
               "free_refresh.json": json.dumps(self.log, indent=0, sort_keys=True).encode("utf8")}
        return out

    def write(self):
        new = self.files()
        for n, b in new.items():
            (self.dir / (n + ".tmp")).write_bytes(b)
        for n in new:
            os.replace(self.dir / (n + ".tmp"), self.dir / n)


# ------------------------------------------------------------------------------------------------ TennisMyLife files
TML_COLS = {"tourney_id", "tourney_name", "surface", "tourney_level", "tourney_date", "winner_name", "loser_name", "score", "best_of", "round",
            "w_svpt", "w_1stWon", "w_2ndWon", "l_svpt", "l_1stWon", "l_2ndWon", "winner_rank", "loser_rank", "winner_age", "loser_age"}


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def read_tml(text, least=0):
    if not text.endswith("\n") and text.count("\n") < 2:
        raise Refused("empty file")
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows or not TML_COLS <= set(rows[0]):
        raise Refused("unexpected columns")
    if any(v is None for v in rows[-1].values()):
        raise Refused("the last line is cut off")
    if len(rows) < least:
        raise Refused(f"only {len(rows)} matches, {least} last time")
    return rows


def complete_to(rows, today):
    """Last day up to which the events in a year file are finished: the day before the first event that still has no final (events without
    a final in the draw, such as team cups, stop counting after 16 days); never later than yesterday."""
    ev = {}
    for r in rows:
        try:
            td = datetime.strptime(str(r["tourney_date"])[:8], "%Y%m%d").date()
        except ValueError:
            continue
        e = ev.setdefault((r["tourney_id"], r["tourney_name"]), [td, td, False])
        rnd = D.canonical_round(r["round"])
        off = (D.SLAM_OFFSET if r["tourney_level"] == "G" else D.ROUND_OFFSET).get(rnd, 2)
        e[0], e[1] = min(e[0], td), max(e[1], td + timedelta(days=int(off)))
        e[2] |= rnd == "F" and any(D.parse_score(r["score"])[0])
    going = [e[0] for e in ev.values() if not e[2] and (today - e[0]).days <= 16]
    last = max((e[1] for e in ev.values() if e[2]), default=date(1900, 1, 1))
    return min([last, today - timedelta(days=1)] + [d - timedelta(days=1) for d in going])


def add_tml(store, rows, tour, kind, since, count, today):
    """Matches of tournaments that began on or after `since`.  The files give the tournament's start only, so the playing day is
    estimated from the round, and the result counts as known on the day it was fetched, at the latest 21 days after the start (as in training)."""
    for r in rows:
        try:
            td = datetime.strptime(str(r["tourney_date"])[:8], "%Y%m%d").date()
        except ValueError:
            count["tml_bad"] = count.get("tml_bad", 0) + 1
            continue
        if td < since:
            continue
        w, l = (store.key(tour, D.norm_name(r[x + "_name"])) for x in ("winner", "loser"))  # noqa: E741
        sets, status = D.parse_score(r["score"])[:2]
        if status in ("BAD", "MTB") and not sets:         # not played yet, or no usable score
            count["tml_no_score"] = count.get("tml_no_score", 0) + 1
            continue
        rnd = D.canonical_round(r["round"])
        level = D.level_label(tour, r["tourney_level"], rnd, kind)
        st = [_f(r[x]) for x in ("w_1stWon", "w_2ndWon", "w_svpt", "l_1stWon", "l_2ndWon", "l_svpt")]
        stats = None
        if None not in st and st[2] >= 20 and st[5] >= 20 and st[0] + st[1] <= st[2] and st[3] + st[4] <= st[5]:
            stats = [int(st[0] + st[1]), int(st[2]), int(st[3] + st[4]), int(st[5])]
        off = D.SLAM_OFFSET.get(rnd, D.ROUND_OFFSET.get(rnd, 2)) if level == "G" else D.ROUND_OFFSET.get(rnd, 2)
        day = min(td + timedelta(days=int(off)), today - timedelta(days=1))
        known = max(day.toordinal() + 1, min(td.toordinal() + 21, today.toordinal()))
        m = dict(tour=tour, level=level, event=r["tourney_name"], surface=D.surface_of(r["surface"]) or "", status=status, sets=sets,
                 best_of=int(_f(r["best_of"]) or 3))
        res = store.add(w, l, day, known, m, stats, exact=False)
        count["tml_" + res] = count.get("tml_" + res, 0) + 1
        y = td.year + (td.timetuple().tm_yday - 1) / 365.25
        for k, x in ((w, "winner"), (l, "loser")):
            v, age = _f(r[x + "_rank"]), _f(r[x + "_age"])
            store.rank(k, td, int(v) if v and v > 0 else -1, y - age if age and 12 <= age <= 55 else None)


# ------------------------------------------------------------------------------------------------ one run
def polite():
    """tools/polite_fetch.py from the nearest folder above; there is no other way to the network in this file."""
    for p in HERE.parents:
        if (p / "tools/polite_fetch.py").exists():
            sys.path.insert(0, str(p / "tools"))
            import polite_fetch

            def fetch(url, out):
                try:
                    return polite_fetch.get(url, out)
                except polite_fetch.Blocked as e:
                    raise NoSource(str(e)) from None
            return fetch
    raise NoSource("tools/polite_fetch.py was not found above this folder; copy it there, or run with --offline")


def run(params, work, today, fetch, say=print):
    """-> (store, report).  Nothing is written here."""
    s, day_dir = Store(params), Path(work) / today.isoformat()
    rep = {"date": today.isoformat(), "count": {}, "refused": [], "uncertain": [], "notes": []}
    done, got = s.log.setdefault("complete", {}), 0
    for y in [today.year] + ([today.year - 1] if today.month <= 2 else []):
        for suffix, tour, kind, groups in FILES:
            name = f"{y}{suffix}.csv"
            try:
                st, body, _ = fetch(TML + name, day_dir / "tml" / name)
                if st == 404 and today.month == 1 and y == today.year:
                    rep["notes"].append(f"{name} does not exist yet")
                    continue
                if st != 200:
                    raise Refused(f"status {st}")
                rows = read_tml(body.decode("utf-8-sig", "replace"), s.log.get("tml", {}).get(name, 0))
            except Refused as e:
                rep["refused"].append([name, str(e)])
                continue
            got += 1
            old = min(date.fromisoformat(done.get(g, s.log["end"])) for g in groups)
            add_tml(s, rows, tour, kind, old - timedelta(days=28), rep["count"], today)
            s.log.setdefault("tml", {})[name] = len(rows)
            for g in groups:
                done[g] = max(done.get(g, s.log["end"]), complete_to(rows, today).isoformat())
    if not got:
        raise NoSource("none of TennisMyLife's year files could be read: " + "; ".join(": ".join(x) for x in rep["refused"]))
    rep["uncertain"] += [["two spellings", *x] for x in s.doubt]
    s.log["end"] = rep["end"] = max([s.log["end"], *done.values()])
    if any(k.startswith("tml_") and k.split("_", 1)[1] in ("new", "dated", "counts") for k in rep["count"]):
        s.log["known"] = f"the refresh of {today}"
    s.log["runs"] = [r for r in s.log["runs"] if r["date"] != rep["date"]][-60:] + [{k: rep[k] for k in ("date", "end", "count", "refused", "uncertain")}]
    for k in ("count", "refused", "uncertain", "notes"):
        if rep[k]:
            say(f"{k}: {json.dumps(rep[k])}")
    say("results complete to: " + ", ".join(f"{NAMES[g]} {done.get(g, s.log['end'])}" for g in NAMES))
    say("ITF and WTA 125 events have no permitted source: their results do not move")
    return s, rep


NAMES = {"M2": "ATP", "M1": "ATP Challenger", "W2": "WTA", "W1": "WTA 125", "M0": "ITF men", "W0": "ITF women"}


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--params", default=str(served.folder()))
    a.add_argument("--work", default=str(Path.home() / "sports_private_data/model_boost_2026_12_17/tennis/refresh"))
    a.add_argument("--date", default=datetime.now(timezone.utc).date().isoformat())
    for x in ("--dry-run", "--offline"):
        a.add_argument(x, action="store_true")
    v = a.parse_args(argv)

    def saved(url, out):
        return (200, Path(out).read_bytes(), out) if Path(out).exists() else (0, b"", out)
    try:
        s, rep = run(v.params, v.work, date.fromisoformat(v.date), saved if v.offline else polite())
    except NoSource as e:
        print(f"STOPPED, nothing was changed: {e}\nThere is no other permitted source for tennis results; see refresh/README.md.")
        return 2
    if v.dry_run:
        print("dry run: nothing written")
    else:
        s.write()
        print("written to", v.params)
    return 1 if rep["refused"] else 0


if __name__ == "__main__":
    sys.exit(main())
