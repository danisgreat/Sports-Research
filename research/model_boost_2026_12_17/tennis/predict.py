"""Tennis predictions for the owner's request format, from committed files only.

    from predict import predict
    rows = predict(game, contracts, as_of=None)

game / contracts are what ml.one_chat_ops.parse_message / contracts_for return. Each contract row comes back with
"p" (probability the side wins; for integer lines the push probability is returned separately as "p_push", so
p(side) + p(other side) + p_push = 1) and "basis". Families: HANDICAP (games, completed match), TOTAL (games,
completed match), WINNER (match). Retirements and walkovers are outside the model (completed matches only).

as_of (ISO date): use the newest committed rating snapshot taken on or before that date (every result in it was
known by the snapshot date). A supplied start date also bounds the snapshot. The legacy live snapshot
shortens the reporting delay and is excluded. variant="schedule" selects the experimental price-free correction.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import math
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
import sys  # noqa: E402

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import markov  # noqa: E402
import model as M  # noqa: E402
import resolve  # noqa: E402
import stage2  # noqa: E402
import stage3  # noqa: E402
from stage2 import Stage2, nodes  # noqa: E402


@lru_cache(maxsize=1)
def params():
    return json.loads((HERE / "params.json").read_text(encoding="utf8"))


@lru_cache(maxsize=1)
def surfaces():
    out = {}
    with (HERE / "surfaces.csv").open(encoding="utf8") as fp:
        for r in csv.DictReader(fp):
            out[(r["tour"], r["token"])] = (r["surface"], int(r["last_year"]), r.get("level", ""))
    return out


@lru_cache(maxsize=8)
def load_snapshot(fname):
    with gzip.open(HERE / fname, "rt", encoding="utf8") as fp:
        rows = list(csv.DictReader(fp))
    return rows


def forecast_date(game, as_of=None):
    """A clock later than the scheduled day cannot turn a historical request into a live-state forecast."""
    limits = [date.fromisoformat(str(v)[:10]) for v in (as_of, game.get("scheduled_start")) if v]
    return min(limits).isoformat() if limits else None


def pick_snapshot(as_of):
    snaps = params()["snapshots"]
    cutoff = date(2026, 12, 15)
    day = min(cutoff, date.fromisoformat(str(as_of)[:10])) if as_of else cutoff
    ok = [s for s in snaps if date.fromisoformat(s["date"]) <= day
          and (not s["live"] or s.get("strict_known"))]
    if not ok:
        raise ValueError(f"No rating snapshot on or before {as_of}; earliest is "
                         f"{min(s['date'] for s in snaps)}")
    return max(ok, key=lambda s: s["date"])


def ratings_from(snap):
    R = M.Ratings(params()["elo"])
    rows = load_snapshot(snap["file"])
    index, by_token = {}, {}
    f = lambda x: None if x in ("", "None", "nan") else float(x)  # noqa: E731
    for r in rows:
        p = M.Player(elo=float(r["elo"]), gelo=float(r["gelo"]), n=int(float(r["n"])))
        p.elo_s = [f(r[f"e{i}"]) for i in range(4)]
        p.gelo_s = [f(r[f"g{i}"]) for i in range(4)]
        p.n_s = [int(float(r[f"n{i}"])) for i in range(4)]
        p.sv, p.rt, p.n_st = float(r["sv"]), float(r["rt"]), int(float(r["n_st"]))
        p.gps, p.tbr, p.n_set, p.last = float(r["gps"]), float(r["tbr"]), int(float(r["n_set"])), int(float(r["last"]))
        R.players[r["key"]] = p
        index[r["key"]] = (r["key"], p.last)
        for tkn in r["key"].split("|")[1].split():
            by_token.setdefault(tkn, []).append(r["key"])
    ctx = snap["ctx"]

    def back(d):
        out = {}
        for k, v in d.items():
            t, s = k.split("|")
            out[(t, None if s == "None" else int(s))] = v
        return out

    R.ctx_sv, R.ctx_gps, R.ctx_tbr = back(ctx["sv"]), back(ctx["gps"]), back(ctx["tbr"])
    return R, index, by_token


_CACHE = {}


def state(snap):
    if snap["file"] not in _CACHE:
        _CACHE[snap["file"]] = ratings_from(snap)
    return _CACHE[snap["file"]]


def distribution(game_info, R, ka, kb, day):
    """Joint PMF of (games A, games B), and the part where A wins the match, mixed over rating uncertainty."""
    P = params()
    tour, level, surface = game_info["tour"], game_info["level"], game_info["surface"]
    feats = dict(zip(M.FEATURES, R.features(ka, kb, tour, surface, level, day)))
    model = Stage2(**P["variant"])
    model.theta = np.asarray(P["theta"], float)
    meta = {"tour": np.array([1 if tour == "W" else 0]),
            "surf": np.array([M.SURF.get(surface, 4)]),
            "lg": np.array([M.LEVEL_GROUP.get(level, 1)]),
            "nmin": np.array([min(math.expm1(feats["ln_n_a"]), math.expm1(feats["ln_n_b"]))])}
    Fd = {k: np.array([v]) for k, v in feats.items()}
    stage2.add_interactions(Fd, meta)
    Xd, Xs, inexp = model.design(Fd, meta)
    pa, pb, W = model.node_probs(Xd, Xs, inexp)
    s3 = stage3.Stage3.from_json(P["stage3"]) if P.get("stage3") else None
    group = stage3.group_of(meta)[0]
    joint, a_wins = stage3.calibrated_joint(pa[0], pb[0], W, game_info["best_of"], game_info["tb_at"], s3, group)
    return joint, a_wins, feats, (float(pa[0] @ W), float(pb[0] @ W))


def game_info_for(game, R, index, by_token):
    event = " ".join(str(game.get(k) or "") for k in ("competition", "round", "stage"))
    comp = resolve.competition(event, surfaces())
    notes = []
    names = (game.get("home", ""), game.get("away", ""))
    tours = [comp["tour"]] if comp["tour"] else ["M", "W"]
    best = None
    for tr in tours:
        keys = [resolve.resolve_player(n, index, by_token, tr) for n in names]
        found = sum(k is not None or how.startswith(resolve.UNCLEAR) for k, how in keys)
        if best is None or found > best[0]:
            best = (found, tr, keys)
    _, tour, keys = best
    for k, how in keys:
        if how.startswith(resolve.UNCLEAR):
            raise ValueError(how)
    if not comp["tour"]:
        notes.append(f"tour {tour} chosen from the player names")
    level = comp["level"]
    surface = game.get("surface") or comp["surface"]
    if not surface:
        notes.append("surface unknown (competition-average serve level used)")
    else:
        notes.append(f"surface {surface} ({'given' if game.get('surface') else comp['surface_basis']})")
    bo = int(game.get("best_of") or resolve.best_of(tour, level))
    info = {"tour": tour, "level": level, "surface": surface, "best_of": bo, "tb_at": 6}
    return info, keys, notes


def predict(game: dict, contracts: list[dict], as_of: str | None = None, *, variant="base") -> list[dict]:
    if variant == "schedule":
        edge_dir = str(HERE / "edge")
        if edge_dir not in sys.path:
            sys.path.insert(0, edge_dir)
        import predict_v2
        return predict_v2.predict(game, contracts, as_of=as_of)
    if variant != "base":
        raise ValueError(f"Unknown tennis variant: {variant}")
    as_of = forecast_date(game, as_of)
    snap = pick_snapshot(as_of)
    R, index, by_token = state(snap)
    info, keys, notes = game_info_for(game, R, index, by_token)
    ka, kb = [], []
    for (k, how), nm, side in zip(keys, (game.get("home", ""), game.get("away", "")), ("home", "away")):
        if k is None:
            k = f"{info['tour']}|__unknown__{side}"
            notes.append(f"{nm}: not in the ratings, competition-level prior used")
        else:
            p = R.players[k]
            notes.append(f"{nm} -> {k.split('|')[1]} ({how}; {p.n} matches)")
        (ka if side == "home" else kb).append(k)
    ka, kb = ka[0], kb[0]
    if as_of is not None:
        day = date.fromisoformat(str(as_of)[:10]).toordinal()
    elif game.get("scheduled_start"):
        day = date.fromisoformat(str(game["scheduled_start"])[:10]).toordinal()
    else:
        day = date.fromisoformat(snap["date"]).toordinal()
    day = max(day, date.fromisoformat(snap["date"]).toordinal())
    joint, a_wins, feats, (pa, pb) = distribution(info, R, ka, kb, day)
    for k in (ka, kb):  # do not keep placeholder players in the cached state
        if "__unknown__" in k:
            R.players.pop(k, None)
    g = np.arange(joint.shape[0])
    margin = g[:, None] - g[None, :]
    total = g[:, None] + g[None, :]
    base = (f"tennis model_boost_2026_12_17 ({params().get('winner', params()['variant_name'])}); snapshot {snap['date']}; "
            f"{info['tour']} {info['level']} best of {info['best_of']}; serve-point p {pa:.3f}/{pb:.3f}; "
            + "; ".join(notes))
    out = []
    for c in contracts:
        row = dict(c)
        fam, side = str(c.get("family", "")).upper(), str(c.get("side", "")).upper()
        try:
            line = float(c.get("line")) if str(c.get("line", "")).strip() not in ("", "None") else None
        except ValueError:
            line = None
        p = push = None
        if fam == "HANDICAP" and line is not None and side in ("HOME", "AWAY"):
            m = margin if side == "HOME" else -margin
            p = float(joint[m + line > 0].sum())
            push = float(joint[m + line == 0].sum())
        elif fam == "TOTAL" and line is not None and side in ("OVER", "UNDER"):
            p = float(joint[total > line].sum() if side == "OVER" else joint[total < line].sum())
            push = float(joint[total == line].sum())
        elif fam == "WINNER" and side in ("HOME", "AWAY"):
            pw = float(a_wins.sum() / joint.sum())
            p, push = (pw if side == "HOME" else 1 - pw), 0.0
        if p is None:
            row.update(p=None, p_push=None, basis="unsupported contract for the tennis model; " + base)
        else:
            row.update(p=round(min(max(p, 1e-6), 1 - 1e-6), 10), p_push=round(push, 10), basis=base)
        out.append(row)
    return out


if __name__ == "__main__":
    ROOT = HERE.parents[2]
    sys.path.insert(0, str(ROOT))
    from ml.one_chat_ops import contracts_for, parse_message

    text = sys.stdin.read()
    gm = parse_message(text)
    for r in predict(gm, contracts_for(gm)):
        print(r["request_excerpt"], "p=", r["p"], "push=", r["p_push"])
    print(r["basis"])
