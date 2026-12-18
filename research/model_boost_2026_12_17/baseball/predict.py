"""Baseball predictions for the owner's request format (WINNER incl. extras, HANDICAP run line, TOTAL runs incl. extras).

    from predict import predict
    rows = predict(game, contracts, as_of=None)

`game` and `contracts` are what ml.one_chat_ops.parse_message / contracts_for return. Optional game keys
"home_starter" / "away_starter" (pitcher names) use that starter's rating; otherwise the mean of the team's last five
starters is used. Runs from committed files only: params/params.json and state/state_<date>.json.gz.

as_of: the latest committed state snapshot dated strictly before `as_of` is used (snapshots: season ends and
15 December 2026). If the private training table exists (research machine), as_of replays the ratings exactly from
games dated before as_of.
"""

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
sys.path.insert(0, str(HERE))
import model  # noqa: E402

COMP_RULES = [
    (r"salvador", None),
    (r"world baseball classic|\bwbc\b", "World Baseball Classic"),
    (r"caribbean", "Caribbean Series"),
    (r"pacific coast|\bpcl\b", "Triple-A Pacific Coast League"),
    (r"international league", "Triple-A International League"),
    (r"triple-?a", "Triple-A Pacific Coast League"),
    (r"pac[ií]fico|\blmp\b|mexican pacific", "Liga Mexicana del Pacifico"),
    (r"venezuela|\blvbp\b", "Liga Venezuela Beisbol Profesional"),
    (r"dominican|\blidom\b", "Liga de Beisbol Dominicano"),
    (r"puerto rico|roberto clemente|\blbprc\b", "Liga de Beisbol Profesional Roberto Clemente"),
    (r"australian baseball|\babl\b", "Australian Baseball League"),
    (r"arizona fall", "Arizona Fall League"),
    (r"\bkbo\b|korea", "KBO"),
    (r"\bnpb\b|japan|central league|pacific league|nippon", "NPB"),
    (r"\bcpbl\b|taiwan", "CPBL"),
    (r"mexican league|\blmb\b|liga mexicana de beisbol|mexico", "Mexico LMB"),
    (r"\bmlb\b|major league", "MLB"),
]
CITY = {"ny": "new york", "la": "los angeles", "sf": "san francisco", "sd": "san diego", "kc": "kansas city",
        "tb": "tampa bay", "stl": "st louis", "chi": "chicago", "wsh": "washington", "was": "washington",
        "phi": "philadelphia", "bal": "baltimore", "bos": "boston", "tor": "toronto", "sea": "seattle",
        "hou": "houston", "tex": "texas", "oak": "athletics", "ari": "arizona", "atl": "atlanta",
        "cin": "cincinnati", "cle": "cleveland", "col": "colorado", "det": "detroit", "mia": "miami",
        "mil": "milwaukee", "min": "minnesota", "pit": "pittsburgh", "nym": "new york mets",
        "nyy": "new york yankees", "lad": "los angeles dodgers", "laa": "los angeles angels"}


def norm(s: str) -> str:
    s = s.lower().replace(".", " ").replace("-", " ").replace("·", " ")
    s = re.sub(r"\(.*?\)", " ", s)
    words = [CITY.get(w, w) for w in re.findall(r"[\w\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]+", s)]
    return " " + " ".join(words) + " "


@lru_cache(maxsize=8)
def load_params():
    return json.loads((HERE / "params/params.json").read_text(encoding="utf8"))


@lru_cache(maxsize=8)
def load_state(tag: str):
    with gzip.open(HERE / f"state/state_{tag}.json.gz", "rt", encoding="utf8") as fp:
        return json.load(fp)


def snapshot_for(as_of: str | None):
    tags = sorted(p.name[6:-8] for p in (HERE / "state").glob("state_*.json.gz"))
    if as_of is None:
        return tags[-1]
    ok = [t for t in tags if t < as_of[:10]]
    if not ok:
        raise ValueError(f"No committed state before {as_of}; earliest is {tags[0]}")
    return ok[-1]


def resolve_comp(name: str):
    s = (name or "").lower()
    for pat, comp in COMP_RULES:
        if re.search(pat, s):
            return comp
    return None


def resolve_team(cs: dict, name: str):
    """Longest alias of a known team found in the typed name (within the competition)."""
    target = norm(name)
    best, blen = None, 0
    for team, aliases in cs["aliases"].items():
        for a in aliases:
            a2 = norm(a)
            if a2.strip() and (a2 in target or target in a2) and len(a2) > blen:
                best, blen = team, len(a2)
    return best


def resolve_pitcher(cs: dict, name: str | None):
    if not name:
        return None
    t = norm(name).strip()
    hits = [k for k, v in cs.get("sp_names", {}).items() if norm(v).strip() == t]
    if not hits:
        last = t.split()[-1] if t else ""
        hits = [k for k, v in cs.get("sp_names", {}).items() if last and norm(v).strip().endswith(" " + last)]
    hits = [h for h in hits if h in cs["sp"]]
    return hits[0] if len(hits) == 1 else None


def game_day(game, as_of, S):
    for v in (game.get("scheduled_start"), as_of, S["through"]):
        if v:
            try:
                return date.fromisoformat(str(v)[:10]).toordinal()
            except ValueError:
                continue
    return date.today().toordinal()


def means(game: dict, as_of: str | None = None):
    prm = load_params()
    tag = snapshot_for(as_of)
    S = load_state(tag)
    notes = [f"state {tag}"]
    comp = resolve_comp(game.get("competition", ""))
    cs = S["comps"].get(comp) if comp else None
    if cs is None:
        notes.append(f"competition '{game.get('competition')}' not modelled: pooled baseball prior")
        cs = S["pooled"]
        comp = "POOLED"
    h = resolve_team(cs, game.get("home", "")) if comp != "POOLED" else None
    a = resolve_team(cs, game.get("away", "")) if comp != "POOLED" else None
    for side, t, nm in (("home", h, game.get("home")), ("away", a, game.get("away"))):
        if t is None:
            notes.append(f"unknown {side} team '{nm}': competition-level prior")
    team = cs["teams"]
    th = team.get(h, {}) if h else {}
    ta = team.get(a, {}) if a else {}
    w_sp = prm["rating"]["w_sp"]

    def sp_val(t, tinfo, key):
        pid = resolve_pitcher(cs, game.get(key))
        if pid is not None:
            notes.append(f"{key}={cs['sp_names'].get(pid)} rating {cs['sp'][pid]:+.3f}")
            return cs["sp"][pid]
        if game.get(key):
            notes.append(f"{key} '{game.get(key)}' not found: rotation average")
        return tinfo.get("esp", 0.0)

    sh, sa = sp_val(h, th, "home_starter"), sp_val(a, ta, "away_starter")
    # New season (more than 90 days since the team's last game): regress ratings as the engine does.
    rho, rho_sp = prm["rating"]["rho"], prm["rating"]["rho_sp"]
    gday = game_day(game, as_of, S)
    th, ta = dict(th), dict(ta)
    for tinfo, key in ((th, "h"), (ta, "a")):
        if tinfo and gday - tinfo.get("last_day", gday) > 90:
            tinfo["off"], tinfo["def"] = tinfo.get("off", 0.0) * rho, tinfo.get("def", 0.0) * rho
            if key == "h" and not game.get("home_starter"):
                sh *= rho_sp
            if key == "a" and not game.get("away_starter"):
                sa *= rho_sp
            notes.append(f"{'home' if key == 'h' else 'away'} ratings regressed for a new season")
    neutral = bool(game.get("neutral"))
    hfa = 0.0 if neutral else cs["hfa"]
    park = 0.0 if neutral else th.get("park", 0.0)
    eta_h = cs["mu"] + hfa + th.get("off", 0.0) + ta.get("def", 0.0) + w_sp * sa + park
    eta_a = cs["mu"] + ta.get("off", 0.0) + th.get("def", 0.0) + w_sp * sh + park
    return comp, math.exp(eta_h), math.exp(eta_a), cs["dist"], notes


def joint(game, as_of=None):
    comp, lh, la, dd, notes = means(game, as_of)
    dp = model.DistParams(size=float(dd["size"]) if dd["size"] is not None else np.inf, s2=dd["s2"],
                          tie_keep=dd["tie_keep"], x_home=dd["x_home"], x_beta=dd.get("x_beta", 0.9),
                          extras=np.asarray(dd["extras"]),
                          w_margin=None if dd.get("w_margin") is None else np.asarray(dd["w_margin"]),
                          w_total=None if dd.get("w_total") is None else np.asarray(dd["w_total"]))
    J = model.joint_final(np.array([lh]), np.array([la]), dp)[0]
    return comp, lh, la, J, notes


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    comp, lh, la, J, notes = joint(game, as_of)
    k = np.arange(model.GRID)
    marg = k[:, None] - k[None, :]
    tot = k[:, None] + k[None, :]
    base = (f"baseball PRS {comp}: regulation means home {lh:.2f} away {la:.2f}; "
            f"E[total] {float((J * tot).sum()):.2f}; " + "; ".join(notes))
    out = []
    for c in contracts:
        fam, side = c.get("family"), c.get("side")
        line = float(c["line"]) if str(c.get("line", "")).strip() not in ("", "None") else 0.0
        row = dict(c)
        if fam == "WINNER":
            s = marg if side == "HOME" else -marg
            p, push = float((J * (s > 0)).sum()), float((J * (s == 0)).sum())
        elif fam == "HANDICAP":
            s = (marg if side == "HOME" else -marg) + line
            p, push = float((J * (s > 0)).sum()), float((J * (s == 0)).sum())
        elif fam == "TOTAL":
            s = (tot - line) if side == "OVER" else (line - tot)
            p, push = float((J * (s > 0)).sum()), float((J * (s == 0)).sum())
        elif fam == "TEAM_TOTAL" and (c.get("subject") or c.get("side_team")):
            subj = norm(str(c.get("subject") or c.get("side_team")))
            is_home = subj.strip() in norm(game.get("home", "")) or norm(game.get("home", "")).strip() in subj
            runs = np.broadcast_to(k[:, None] if is_home else k[None, :], J.shape)
            s = (runs - line) if side == "OVER" else (line - runs)
            p, push = float((J * (s > 0)).sum()), float((J * (s == 0)).sum())
        else:
            row.update(p=None, p_push=None, basis=f"family {fam} not supported for baseball")
            out.append(row)
            continue
        row["p"] = min(max(p, 1e-6), 1 - 1e-6)
        row["p_push"] = push
        row["basis"] = base
        out.append(row)
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))
    from ml.one_chat_ops import contracts_for, parse_message

    msg = Path(sys.argv[1]).read_text(encoding="utf8") if len(sys.argv) > 1 else sys.stdin.read()
    g = parse_message(msg)
    for r in predict(g, contracts_for(g)):
        print(r["family"], r["side"], r.get("line"), round(r["p"], 4), round(r["p_push"], 4), "|", r["basis"])
