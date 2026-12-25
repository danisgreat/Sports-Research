"""Baseball probabilities with no bookmaker number anywhere (22 Dec 2026, fully refitted 25 Dec 2026 on the completed data; research only).

    from predict_free import predict, joint
    rows = predict(game, contracts, as_of=None)     # WINNER (extras included), HANDICAP, TOTAL, TEAM_TOTAL
    J = joint(game, as_of=None)                     # every possible final score with its probability

One joint distribution of the final score serves every contract. Run means: the ratings (state/) x, for MLB, the pre-game run
factor of the 18 Dec round (starter K-BB / HR / walks with few-start shrinkage and layoff, bullpen quality, park, weather, first three
weeks); for the winter leagues a small residual correction. The contract line is only the threshold. Prices, openers, closers and
every free-text field (game["info"], notes, price keys) are never read; a test checks that p does not move.

Optional structured game keys: neutral, home_starter / away_starter, home_starter_last_start / away_starter_last_start (ISO dates),
home_last_played / away_last_played (checked and echoed; team rest was tested and does not enter p), scheduled_innings (7 or 9) or
doubleheader (True), temp_f or temp_c, wind_out_mph, wind_in_mph, roof_closed.
as_of / the game date picks the latest saved state before that day (season ends 2023-2025, 15 Dec 2026 and the last game on file, 20 Dec 2026). Small committed files only.
Training cutoff: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z. state/ and params/ are written by swarm_20261223/retrain.py final (table: completed.py); ../state holds the
release's files, which older studies read."""
from __future__ import annotations

import gzip
import json
import math
import re
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (str(HERE.parent), str(HERE)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import free_dist as FD  # noqa: E402
import free_mlb as MLB  # noqa: E402
import model  # noqa: E402
import predict as BASE  # noqa: E402

VERSION = "free v2, refitted 25 Dec 2026"
CUTOFF = "training cutoff 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z"
WINTER = {"Arizona Fall League", "Australian Baseball League", "Caribbean Series", "Liga Mexicana del Pacifico",
          "Liga Venezuela Beisbol Profesional", "Liga de Beisbol Dominicano", "Liga de Beisbol Profesional Roberto Clemente",
          "World Baseball Classic"}
IL, PCL = "Triple-A International League", "Triple-A Pacific Coast League"
SEVEN = {"Australian Baseball League", "Liga Mexicana del Pacifico", "Liga Venezuela Beisbol Profesional", "Mexico LMB", IL, PCL,
         "Liga de Beisbol Profesional Roberto Clemente"}      # doubleheader games are scheduled for 7 innings


class Refuse(ValueError):
    pass


@lru_cache(maxsize=1)
def params():
    return json.loads((HERE / "params/free_params.json").read_text(encoding="utf8"))


@lru_cache(maxsize=1)
def winter_state():
    f = HERE / "params/winter_state.json.gz"
    if not f.exists():
        return None
    with gzip.open(f, "rt", encoding="utf8") as fp:
        return json.load(fp)


@lru_cache(maxsize=8)
def load_state(tag):
    with gzip.open(HERE / f"state/state_{tag}.json.gz", "rt", encoding="utf8") as fp:
        return json.load(fp)


def snapshot_for(ref):
    """Tag of the latest saved state before the day `ref` (ISO text), or the last one."""
    tags = sorted(p.name[6:-8] for p in (HERE / "state").glob("state_*.json.gz"))
    ok = [t for t in tags if ref is None or t < ref]
    if not ok:
        raise Refuse(f"no saved ratings before {ref}; the earliest are of {tags[0]}")
    return ok[-1]


def _iso(raw, what):
    if raw in (None, ""):
        return None
    try:
        return date.fromisoformat(str(raw)[:10])
    except ValueError:
        raise Refuse(f"{what} {raw!r} is not a date") from None


def _before(game, key, day):
    d = _iso(game.get(key), key)
    if d is not None and d >= day:
        raise Refuse(f"{key} {d} is not before the game day {day}")
    return d


def _number(game, key, lo, hi):
    v = game.get(key)
    if v in (None, "") or isinstance(v, bool):
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise Refuse(f"{key} {game.get(key)!r} is not a number") from None
    if not lo <= v <= hi:
        raise Refuse(f"{key} {v:g} is outside {lo}..{hi}")
    return v


def pitcher(cs, name):
    """Exact name, else same surname and first initial, and unique. (predict.py also accepts a surname alone, which can pick another
    pitcher: 'Clay Holmes' was read as Grant Holmes.)"""
    t = BASE.norm(str(name)).strip() if name else ""
    if not t:
        return None
    names = cs.get("sp_names", {})
    hits = [k for k, v in names.items() if BASE.norm(v).strip() == t and k in cs["sp"]]
    if not hits:
        hits = [k for k, v in names.items() if k in cs["sp"] and BASE.norm(v).strip().split()[-1:] == t.split()[-1:]
                and BASE.norm(v).strip()[:1] == t[:1]]
    return hits[0] if len(hits) == 1 else None


def _comp(game, S):
    """Competition; a bare 'Triple-A' is the league both clubs are in (predict.py always reads it as the Pacific Coast League)."""
    name = str(game.get("competition") or "")
    comp = BASE.resolve_comp(name)
    if comp in (IL, PCL) and not re.search(r"pacific coast|\bpcl\b|international", name, re.I):
        score = {c: sum(BASE.resolve_team(S["comps"][c], str(game[s])) is not None for s in ("home", "away")) for c in (PCL, IL) if c in S["comps"]}
        comp = max(score, key=score.get)
    return comp


def _weather(game):
    t = _number(game, "temp_f", -10, 130)
    if t is None:
        c = _number(game, "temp_c", -25, 55)
        t = None if c is None else c * 9 / 5 + 32
    return {"temp_f": t, "wind_out_mph": _number(game, "wind_out_mph", 0, 60), "wind_in_mph": _number(game, "wind_in_mph", 0, 60),
            "roof_closed": game.get("roof_closed") is True}


def _winter(comp, h, a, park_key, gday, last):
    """Residual correction of both run means for a winter competition: ridge on lagged misses of the ratings (run_free.py, B4)."""
    W = winter_state()
    if W is None:
        return 1.0, 1.0
    R, st = W["ridge"], W["states"]

    def get(name, key, team=None):
        s = st[name].get(key)
        if not s:
            return 0.0
        f = 0.5 if team is not None and gday - last.get(team, gday) > 90 else 1.0
        return f * s[0] / (f * s[1] + W["spec"][name][1])
    out = []
    for b, f in ((h, a), (a, h)):
        z = np.array([get("cf", comp), get("cs", comp), get("bf", f"{comp}|{b}", b), get("bs", f"{comp}|{b}", b), get("df", f"{comp}|{f}", f),
                      get("ds", f"{comp}|{f}", f), get("pk", f"{comp}|{park_key}") if park_key else 0.0])
        x = (z - np.array(R["mu"])) / np.array(R["sd"])
        out.append(1 + float(np.clip(x @ np.array(R["coef"]) + R["b"], -0.2, 0.2)))
    return out[0], out[1]


def _build(game, as_of=None):
    """(joint pmf [41, 41] home x away, notes, missing)."""
    for s in ("home", "away"):
        if not str(game.get(s) or "").strip():
            raise Refuse("home and away team names are needed")
    when, cut = _iso(game.get("scheduled_start"), "scheduled_start"), _iso(as_of, "as_of")
    ref = min(x for x in (when, cut) if x is not None) if (when or cut) else None
    tag = snapshot_for(ref.isoformat() if ref else None)
    S = load_state(tag)
    through = date.fromisoformat(S["through"][:10])
    day = when or cut or date.fromordinal(through.toordinal() + 1)
    gday, stale = day.toordinal(), day.toordinal() > through.toordinal() + 1
    notes, missing = [f"ratings through {through}" + (f" ({CUTOFF})" if tag == params()["cutoff"] else "")], []
    if when is None:
        missing.append("scheduled_start")
    comp = _comp(game, S)
    cs = S["comps"].get(comp) if comp else None
    if cs is None:
        no = Refuse(f"competition {str(game.get('competition'))[:40]!r} has no past results on file, so its scoring level is not known and no number is given")
        no.missing = ["competition history"]
        raise no
    h, a = (BASE.resolve_team(cs, str(game[s])) for s in ("home", "away"))
    for s, t in (("home", h), ("away", a)):
        if t is None or not cs["teams"].get(t):
            no = Refuse(f"{str(game[s])[:40]!r} has no past results on file in this competition, so no number is given (check the spelling)")
            no.missing = [f"history of {game[s]}"]
            raise no
    if h is not None and h == a:
        raise Refuse(f"both teams were read as {h}")
    newest = max(x["last_day"] for x in cs["teams"].values())
    notes.append(f"newest result on file in this league: {date.fromordinal(newest)}, {gday - newest} days before the game")
    prm = S["params"]
    info, last, new = {}, {}, {}
    for s, t in (("home", h), ("away", a)):
        x = dict(cs["teams"].get(t, {})) if t else {}
        if not x:
            missing.append(f"history of {game[s]}")
        else:
            last[t] = x.get("last_day", gday)
        new[s] = bool(x) and gday - x.get("last_day", gday) > 90
        if new[s]:
            x["off"], x["def"], x["esp"] = x.get("off", 0.0) * prm["rho"], x.get("def", 0.0) * prm["rho"], x.get("esp", 0.0) * prm["rho_sp"]
            notes.append(f"{s} ratings pulled back for a new season")
        info[s] = x
        d = _before(game, f"{s}_last_played", day)
        if d is not None:
            notes.append(f"{s} last played {d} (team rest does not enter the baseball model)")
    # starting pitchers
    pit, sp, lst = {}, {}, {}
    rec = MLB.state(tag)["pitchers"] if comp == "MLB" else {}
    for s in ("home", "away"):
        nm = game.get(f"{s}_starter")
        lst[s] = _before(game, f"{s}_starter_last_start", day)
        pid = pitcher(cs, nm)
        pit[s] = None
        if pid is None:
            sp[s] = info[s].get("esp", 0.0)
            if cs["sp"]:
                missing.append(f"{s} starter" + (f" ({nm!r} has no rating)" if nm else "") + ": rotation average")
            continue
        r = cs["sp"][pid]
        if (int(rec[pid][-1]) < day.year) if pid in rec else new[s]:
            r *= prm["rho_sp"]
        pit[s], sp[s] = (pid, r), r
        notes.append(f"{s} starter {cs['sp_names'].get(pid)} {r:+.3f}")
    neutral = game.get("neutral") is True
    park = 0.0 if neutral else info["home"].get("park", 0.0)
    lh = math.exp(cs["mu"] + (0.0 if neutral else cs["hfa"]) + info["home"].get("off", 0.0) + info["away"].get("def", 0.0) + prm["w_sp"] * sp["away"] + park)
    la = math.exp(cs["mu"] + info["away"].get("off", 0.0) + info["home"].get("def", 0.0) + prm["w_sp"] * sp["home"] + park)
    grp = "MLB" if comp == "MLB" else "winter" if comp in WINTER else "summer"
    if comp == "MLB":
        fh, fa, n2, m2 = MLB.factors(tag, cs, h, a, day, neutral, pit, _weather(game), stale, lst)
        lh, la, notes, missing = lh * fh, la * fa, notes + n2, missing + m2
    elif grp == "winter" and tag == params()["cutoff"] and h and a:
        fh, fa = _winter(comp, h, a, None if neutral else h, gday, last)
        lh, la = lh * fh, la * fa
        notes.append(f"recent-miss correction x{fh:.3f} / x{fa:.3f}")
    inn = _number(game, "scheduled_innings", 5, 9)
    if inn is None:
        inn = 9.0
        if comp in SEVEN:
            if game.get("doubleheader") is True:
                inn = 7.0
            elif "doubleheader" not in game:
                missing.append("scheduled innings (doubleheader games are 7 innings in this league; 9 assumed)")
    dd = params()["dist"].get(comp, {}).get(tag) or cs["dist"]
    dp = model.DistParams(size=float(dd["size"]) if dd["size"] is not None else np.inf, s2=dd["s2"], tie_keep=dd["tie_keep"], x_home=dd["x_home"],
                          x_beta=dd.get("x_beta", 0.9), extras=np.asarray(dd["extras"]))
    c = params()["size_slope"].get(grp, 0.0)
    dp.w_margin, dp.w_total = (None if dd.get(k) is None else np.asarray(dd[k]) for k in ("w_margin", "w_total"))
    f = inn / 9.0
    J = FD.joint_final(np.array([lh * f]), np.array([la * f]), dp, np.array([inn]), c)[0]
    notes.insert(0, f"{VERSION}: {comp}, no bookmaker input; regulation runs home {lh * f:.2f} away {la * f:.2f}")
    if stale:
        missing.append(f"results since {through}")
    return J, notes, missing


K = np.arange(FD.GRID)
MAR = K[:, None] - K[None, :]
TOT = K[:, None] + K[None, :]


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    try:
        J, notes, missing = _build(game, as_of)
        err = None
    except Refuse as e:
        J, notes, missing, err = None, [], list(getattr(e, "missing", ())), str(e)
    out = []
    for c in contracts:
        r = dict(c)
        try:
            if err:
                raise Refuse(err)
            fam, side = c.get("family"), c.get("side")
            raw = c.get("line")
            if fam == "WINNER" and raw in (None, "", "None"):
                line = 0.0
            else:
                try:
                    line = float(raw)
                except (TypeError, ValueError):
                    raise Refuse(f"line {raw!r} is not a number") from None
                if not math.isfinite(line) or abs(line * 2 - round(line * 2)) > 1e-9:
                    raise Refuse(f"line {line!r} is not a whole or half number")
            ok = {"WINNER": ("HOME", "AWAY"), "HANDICAP": ("HOME", "AWAY"), "TOTAL": ("OVER", "UNDER"), "TEAM_TOTAL": ("OVER", "UNDER")}
            if fam not in ok:
                raise Refuse(f"family {fam} is not modelled for baseball")
            if side not in ok[fam]:
                raise Refuse(f"side {side!r} does not fit {fam}")
            if fam in ("WINNER", "HANDICAP"):
                x = MAR if side == "HOME" else -MAR
                s = x + (line if fam == "HANDICAP" else 0.0)
            else:
                if fam == "TOTAL":
                    x = TOT
                else:
                    who = _team_of(c, game)
                    x = np.broadcast_to(K[:, None] if who == "home" else K[None, :], J.shape)
                s = (x - line) if side == "OVER" else (line - x)
            p, push = float(J[s > 0].sum()), float(J[s == 0].sum())
            m = float((J * x).sum())
            r.update(p=min(max(p, 1e-6), 1 - 1e-6), p_push=push, mean=round(m, 3), sd=round(math.sqrt(float((J * (x - m) ** 2).sum())), 3),
                     basis="; ".join(notes), info_missing=list(missing))
        except Refuse as e:
            r.update(p=None, p_push=None, mean=None, sd=None, basis=f"refused: {e}", info_missing=list(missing))
        out.append(r)
    return out


def _team_of(c, game):
    t = BASE.norm(str(c.get("subject") or c.get("side_team") or "")).strip()
    hit = [s for s in ("home", "away") if t and (t in BASE.norm(str(game[s])) or BASE.norm(str(game[s])).strip() in t)]
    if len(hit) != 1:
        raise Refuse(f"cannot tell which team {t!r} is")
    return hit[0]


def joint(game: dict, as_of: str | None = None):
    """Every final score 0-40 x 0-40 (extra innings included) with its probability; None when there is no forecast."""
    try:
        J, notes, missing = _build(game, as_of)
    except Refuse:
        return None
    h, a = np.meshgrid(K, K, indexing="ij")
    w = J.ravel() / J.sum()
    return {"home": h.ravel().astype(float), "away": a.ravel().astype(float), "w": w, "extra": {}, "basis": "; ".join(notes),
            "note": "final runs, extra innings included; missing: " + (", ".join(missing) or "nothing")}


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))
    from ml.one_chat_ops import contracts_for, parse_message

    msg = Path(sys.argv[1]).read_text(encoding="utf8") if len(sys.argv) > 1 else sys.stdin.read()
    gm = parse_message(msg)
    for r_ in predict(gm, contracts_for(gm)):
        print(r_["family"], r_["side"], r_.get("line"), r_["p"], r_["p_push"], "|", r_["basis"])
