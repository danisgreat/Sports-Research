"""Save the ratings of the added leagues for predict_free.py.   python extra_build.py DATA_FOLDER
Reads the private results table (all_games.csv), pooled.json and served.json {league: note}; writes params/extra_ratings.txt.gz and params/extra_leagues.json.
Only ratings are written, never results. A row dated D holds games before D, so a replay cannot see the game it is asked about."""
import gzip, json, sys
from datetime import date
from pathlib import Path
import numpy as np, pandas as pd
import extra
import extra_eval as E
from extra_names import L as NAMES

HERE, D = Path(__file__).resolve().parent, Path(sys.argv[1])
E.D = D
FIRST = E.od("2026-01-01")                                                      # predict_free replays from here


def rows_of(key, g, P):
    out, L = E.walk_league(key, g, P, 10 ** 9)                                  # fills the past forecast errors, day by day
    days = sorted({d for x in np.unique(L.day) for d in (int(x), int(x) + 1) if d >= FIRST})
    n, res = len(L.names), []
    for d in days:
        f = L.fit(d)
        if f is None:
            continue
        x, _, i = f; sd = L.spread(d); recent = (L.day < d) & (L.day >= d - 548) & ~L.undated; T = {}
        for t, name in enumerate(L.names):
            mine = recent & ((L.h == t) | (L.a == t))
            if mine.any():
                T[name] = [round(float(x[2 + t]), 3), round(float(x[2 + n + t]), 3), int(L.day[mine].max()), int(mine.sum())]
        res.append([d, round(float(x[0]), 3), round(float(x[1]), 3), round(sd[0], 3), round(sd[1], 3), int(recent.sum()), int((~L.undated[i]).sum()), T])
    return res


def spellings(key, now):
    """Other names of clubs playing now, from the training table: the league site's own spellings of one club -> the newest one."""
    c = pd.read_csv(D / "spellings.csv", encoding="utf8"); c = c[(c.league == key) & c.club.isin(now) & (c.spelling != c.club)]
    out = {}
    for a, b in zip(c.spelling, c.club): out.setdefault(extra.plain(a), set()).add(b)
    return {a: min(b) for a, b in sorted(out.items()) if a and len(b) == 1 and a not in {extra.plain(t) for t in now}}


def main():
    P, served = json.loads((D / "pooled.json").read_text()), json.loads((D / "served.json").read_text(encoding="utf8"))
    g = E.games(); g = g[g.date >= E.START]                                      # no game that finished after the training cutoff is in this file
    with open(HERE / "params/extra_ratings.txt.gz", "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as z:
        info = {}; more = json.loads((D / "marks.json").read_text(encoding="utf8")) if (D / "marks.json").is_file() else {}      # how a league added on 25 December is answered
        for key in sorted(served):
            r = rows_of(key, g[g.competition == key], P)
            z.write((key + "\t" + json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf8"))
            info[key] = dict(tz=NAMES[key]["tz"], aliases=NAMES[key]["aliases"], source=NAMES[key]["source"], through=date.fromordinal(r[-1][0] - 1).isoformat(), note=served[key],
                             names=spellings(key, set(r[-1][7])), **more.get(key, {})); print(key, len(r), "rows, through", info[key]["through"], flush=True)
    (HERE / "params/extra_leagues.json").write_text(json.dumps(dict(training_cutoff=json.loads((D / "settings.json").read_text())["cutoff"], pooled=P, leagues=info), indent=1, ensure_ascii=False), encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
