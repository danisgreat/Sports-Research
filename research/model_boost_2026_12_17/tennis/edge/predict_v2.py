"""Tennis predictions v2: the boosted model (../predict.py, unchanged) plus the frozen edge correction of 18 Dec 2026.

    from predict_v2 import predict
    rows = predict(game, contracts, as_of=None)        # same signature and output as ../predict.py

What v2 adds (rule frozen on 2016-2022, tested once on 2023-2026; see REPORT_EDGE.md):
  * games HANDICAP: a logistic correction of P(cover | decided) from each player's schedule and recent form that the
    ratings have not absorbed yet (previous match within 3 days: games, tiebreaks, deciding set; games and matches in
    the last 7/14 days; days since the previous match; a lay-off of more than 45 days; a retirement/walkover given in
    the last 60 days; wins and game shares minus expectation in matches not yet in the ratings) and the player's
    surface-relative serve/return residuals, plus a slope recalibration by level group;
  * games TOTAL: the same family of features as sums (symmetric), with a level-group intercept and slope;
  * WINNER rows are returned unchanged.
Facts are read from committed files only: recent_matches.csv.gz (matches played from 1 Aug 2026 to the data end),
surface_dev.csv.gz (at each rating snapshot date) and params_v2.json. Only matches played on days BEFORE the playing
day enter. When the results data does not reach the playing day (more than 3 days after the data end for the
player's tour and level, or before 1 Sep 2026), the schedule/form features are set to their 2016-2022 averages for
both players, so the correction reduces to the recalibration and surface terms, and the basis says so.
Bookmaker prices are never read.
"""
from __future__ import annotations

import csv
import gzip
import json
import math
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import predict as P0  # noqa: E402

GROUPS = ["ITF/UTR", "Challenger/125", "Tour", "Slam main"]
SURF = {"Hard": 0, "Clay": 1, "Grass": 2, "Carpet": 3}
LEVEL_GROUP = {"ITF": 0, "UTR": 0, "CH": 1, "CHQ": 1, "W125": 1, "W125Q": 1, "T": 2, "TQ": 2, "GQ": 2, "D": 2,
               "O": 2, "F": 2, "G": 3}
LOG_START = date(2026, 9, 1).toordinal()  # the log starts 1 Aug; 30 days of history are needed


@lru_cache(maxsize=1)
def params_v2():
    return json.loads((HERE / "params_v2.json").read_text(encoding="utf8"))


@lru_cache(maxsize=1)
def recent():
    out = {}
    with gzip.open(HERE / "recent_matches.csv.gz", "rt", encoding="utf8") as fp:
        for r in csv.DictReader(fp):
            out.setdefault(r["key"], []).append((date.fromisoformat(r["day"]).toordinal(),
                                                 date.fromisoformat(r["known"]).toordinal(), float(r["games"]),
                                                 float(r["n_tb"]), float(r["decider"]), float(r["res_win"]),
                                                 float(r["res_gs"]), r["wo"] == "1", r["complete"] == "1",
                                                 r["gave_up"] == "1", r["opp"]))
    for v in out.values():
        v.sort(key=lambda x: x[0])
    return out


@lru_cache(maxsize=8)
def surface_dev(snapshot_date):
    out = {}
    with gzip.open(HERE / "surface_dev.csv.gz", "rt", encoding="utf8") as fp:
        for r in csv.DictReader(fp):
            if r["snapshot"] == snapshot_date:
                out[r["key"]] = [float(r[f"{a}{s}"]) for s in range(4) for a in ("sv", "rt")]
    return out


def schedule(key, opp, d):
    """Same definitions as edge.schedule_features, from matches played on days before d."""
    hist = [h for h in recent().get(key, []) if h[0] < d and d - h[0] <= 60]
    last_ret = max([h[0] for h in hist if h[9]], default=-10 ** 9)
    hh = [h for h in hist if d - h[0] <= 30 and not (h[10] == opp and d - h[0] <= 3)]
    g_prev = tb_prev = dec_prev = g7 = n7 = n14 = uw = ug = nu = 0.0
    if hh:
        h = hh[-1]
        if d - h[0] <= 3 and not h[7]:
            g_prev, tb_prev, dec_prev = h[2], h[3], h[4]
        rest = d - h[0]
    else:
        rest = 60
    for h in hh:
        dd = d - h[0]
        if h[7]:
            continue
        if dd <= 7:
            g7 += h[2]
            n7 += 1
        if dd <= 14:
            n14 += 1
        if h[1] > d and h[8]:
            uw += h[5]
            ug += h[6]
            nu += 1
    return {"g_prev": g_prev, "tb_prev": tb_prev, "dec_prev": dec_prev, "g7": g7, "n7": n7, "n14": n14,
            "lnrest": math.log1p(min(rest, 60)), "layoff": float(rest > 45 or not hh), "ret60": float(d - last_ret <= 60),
            "unk_win": uw, "unk_gs": ug, "n_unk": nu}


def _sig(x):
    return 1.0 / (1.0 + math.exp(-x))


def _logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _feat(fa, fb, c, market, pv):
    lim = pv["clip"].get(c, float("inf"))
    a = max(-lim, min(lim, fa[c])) / pv["scale"][c]
    b = max(-lim, min(lim, fb[c])) / pv["scale"][c]
    if market == "m":
        return {f"d_{c}": a - b}
    if c in ("unk_win", "unk_gs"):
        return {f"absd_{c}": abs(a - b)}
    if c == "sv_dev":
        return {"s_sv_dev": a + b}
    if c == "rt_dev":
        return {"s_rtneg_dev": -(a + b)}
    return {f"s_{c}": a + b}


def corrected(p, market, fa, fb, lg, pv):
    beta = pv[f"beta_{market}"]
    off = _logit(p)
    z = off
    for name, b in beta.items():
        if name.startswith("slope_"):
            z += b * off * (GROUPS[lg] == name[6:])
        elif name.startswith("icpt_"):
            z += b * (GROUPS[lg] == name[5:])
    vals = {}
    for c in pv["sched"]:
        vals.update(_feat(fa, fb, c, market, pv))
    for name, b in beta.items():
        if name in vals:
            z += b * vals[name]
    return _sig(z)


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    rows = P0.predict(game, contracts, as_of=as_of)
    pv = params_v2()
    snap = P0.pick_snapshot(as_of)
    R, index, by_token = P0.state(snap)
    info, keys, _ = P0.game_info_for(game, R, index, by_token)
    if as_of is not None:
        day = date.fromisoformat(str(as_of)[:10]).toordinal()
    elif game.get("scheduled_start"):
        day = date.fromisoformat(str(game["scheduled_start"])[:10]).toordinal()
    else:
        day = date.fromisoformat(snap["date"]).toordinal()
    day = max(day, date.fromisoformat(snap["date"]).toordinal())
    lg = LEVEL_GROUP.get(info["level"], 1)
    ka, kb = keys[0][0], keys[1][0]
    cov = pv["coverage_end"].get(f"{info['tour']}|{lg}")
    cov_ord = date.fromisoformat(cov).toordinal() if cov else 0
    notes = []
    if ka is None or kb is None:
        fresh = False
        notes.append("a player is unknown")
    elif day - cov_ord > 3:
        fresh = False
        notes.append(f"results data for {info['tour']} {GROUPS[lg]} ends {cov}")
    elif day < LOG_START:
        fresh = False
        notes.append("committed match log starts 1 Aug 2026")
    else:
        fresh = True
    neutral = pv["neutral_means_2016_2022"]
    if fresh:
        fa, fb = schedule(ka, kb, day), schedule(kb, ka, day)
    else:
        fa, fb = dict(neutral), dict(neutral)
    s = SURF.get(info.get("surface") or "", -1)
    sd = surface_dev(snap["date"])
    for f, k in ((fa, ka), (fb, kb)):
        v = sd.get(k) if (k and s >= 0) else None
        f["sv_dev"], f["rt_dev"] = (v[2 * s], v[2 * s + 1]) if v else (0.0, 0.0)
    tag = ("v2 edge correction (frozen 2016-2022): schedule/form features " +
           ("from matches before the playing day" if fresh else "neutral (" + "; ".join(notes) + ")") +
           f"; surface {'term on' if s >= 0 else 'unknown, term off'}")
    out = []
    for r in rows:
        r = dict(r)
        fam, side = str(r.get("family", "")).upper(), str(r.get("side", "")).upper()
        p, push = r.get("p"), r.get("p_push") or 0.0
        if p is None or fam not in ("HANDICAP", "TOTAL") or push >= 1:
            r["basis"] = (r.get("basis") or "") + "; v2: no correction for this contract"
            out.append(r)
            continue
        pdec = p / (1 - push)
        if not 0.03 < pdec < 0.97:
            r["basis"] = (r.get("basis") or "") + "; v2: far from the line, unchanged"
            out.append(r)
            continue
        if fam == "HANDICAP":
            a, b = (fa, fb) if side == "HOME" else (fb, fa)
            q = corrected(pdec, "m", a, b, lg, pv)
        else:
            pover = pdec if side == "OVER" else 1 - pdec
            qo = corrected(pover, "t", fa, fb, lg, pv)
            q = qo if side == "OVER" else 1 - qo
        r["p"] = round(min(max(q * (1 - push), 1e-6), 1 - 1e-6), 6)
        r["basis"] = (r.get("basis") or "") + "; " + tag
        out.append(r)
    return out


if __name__ == "__main__":
    ROOT = HERE.parents[3]
    sys.path.insert(0, str(ROOT))
    from ml.one_chat_ops import contracts_for, parse_message

    gm = parse_message(sys.stdin.read())
    res = predict(gm, contracts_for(gm))
    for r in res:
        print(r.get("request_excerpt"), "p=", r["p"], "push=", r["p_push"])
    print(res[-1]["basis"])
