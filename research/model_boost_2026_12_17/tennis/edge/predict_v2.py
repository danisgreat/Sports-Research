"""Price-free tennis schedule challenger, using the baseline signature.

Use only prior days whose declared known date has passed. The committed legacy fit used
estimated match order. Until a strict refit, take only its separate development fatigue
variant and leave the base probabilities unchanged when availability is uncertain.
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
import tennis_schedule as TS  # noqa: E402

GROUPS = ["ITF/UTR", "Challenger/125", "Tour", "Slam main"]
SURF = {"Hard": 0, "Clay": 1, "Grass": 2, "Carpet": 3}
LEVEL_GROUP = {"ITF": 0, "UTR": 0, "CH": 1, "CHQ": 1, "W125": 1, "W125Q": 1, "T": 2, "TQ": 2, "GQ": 2, "D": 2,
               "O": 2, "F": 2, "G": 3}
LOG_START = date(2026, 8, 1).toordinal() + 60  # full retirement window


@lru_cache(maxsize=1)
def params_v2():
    pv = json.loads((HERE / "params_v2.json").read_text(encoding="utf8"))
    if pv.get("strict_known"):
        return pv
    # The old cal_all fit includes results earlier than their admissibility dates.
    # Its separate fatigue-only fit provides a reproducible research comparator.
    with (HERE / "results/edge_dev_betas_2022fit.csv").open(encoding="utf8") as fp:
        fatigue = {row["market"]: row for row in csv.DictReader(fp) if row["variant"] == "cal_fat"}
    for market in ("m", "t"):
        pv["beta_" + market] = {k: float(v) for k, v in fatigue[market].items()
                                if k not in {"market", "variant"} and v}
    pv["sched"] = list(TS.FIELDS)
    return pv


@lru_cache(maxsize=1)
def recent():
    out = {}
    with gzip.open(HERE / "recent_matches.csv.gz", "rt", encoding="utf8") as fp:
        for r in csv.DictReader(fp):
            out.setdefault(r["key"], []).append((date.fromisoformat(r["day"]).toordinal(),
                                                 date.fromisoformat(r["known"]).toordinal(), float(r["games"]),
                                                 float(r["n_tb"]), float(r["decider"]), r["wo"] == "1",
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
    return TS.features(recent().get(key, ()), opp, d)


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
    as_of = P0.forecast_date(game, as_of)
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
    if not fresh:
        return [dict(r, basis=r["basis"] + "; v2 edge correction neutral (base retained: "
                     + "; ".join(notes) + ")") for r in rows]
    fa, fb = schedule(ka, kb, day), schedule(kb, ka, day)
    tag = "v2 edge correction (research only; prior days gated by known date)"
    if pv.get("strict_known"):
        s = SURF.get(info.get("surface") or "", -1)
        sd = surface_dev(snap["date"])
        for f, k in ((fa, ka), (fb, kb)):
            f.update(unk_win=0.0, unk_gs=0.0, n_unk=0.0)
            v = sd.get(k) if s >= 0 else None
            f["sv_dev"], f["rt_dev"] = (v[2 * s], v[2 * s + 1]) if v else (0.0, 0.0)
    else:
        tag += "; legacy fatigue-only development coefficients, strict refit pending"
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
        if not pv["near"][0] < pdec < pv["near"][1]:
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
        r["p"] = round(min(max(q * (1 - push), 1e-6), 1 - 1e-6), 10)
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
