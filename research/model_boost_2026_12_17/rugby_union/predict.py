"""Rugby union predictions from committed files only (runs on Windows/Linux with numpy, pandas, scipy).

    from predict import predict
    rows = predict(game, contracts, as_of=None)

`game` and `contracts` are what ml.one_chat_ops.parse_message / contracts_for return. Each contract row comes back with
"p" (probability the named side wins), "p_push" (probability of a push: integer handicap/total lines, and the 80-minute
draw for WINNER rows) and "basis". For WINNER rows p is P(side wins | not drawn at 80 minutes); a draw is reported as
p_push because settlement of a two-way line on a draw is operator-specific (if a draw loses, multiply p by 1 - p_push).
For HANDICAP/TOTAL rows p is the unconditional P(side covers); p + p_push + p(other side) = 1.

as_of=None uses the committed team state (results through 15 Dec 2026). as_of="YYYY-MM-DD" replays the committed results
history using only games dated before as_of (leakage-safe backtests).
"""
from __future__ import annotations

import gzip
import json
import re
import sys
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]))
import model as M  # noqa: E402

PARAMS = HERE / "params"

COMP_ALIASES = [
    (r"\bsevens\b|\b7s\b|supersevens", "7s", None),
    (r"united rugby|\burc\b|pro ?14|pro ?12|celtic", "15s", "United Rugby Championship"),
    (r"premiership|\bprem\b|gallagher|aviva", "15s", "Premiership"),
    (r"top ?14", "15s", "Top 14"),
    (r"pro ?d2", "15s", "Pro D2"),
    (r"champions cup|heineken", "15s", "Champions Cup"),
    (r"challenge cup", "15s", "Challenge Cup"),
    (r"super rugby", "15s", "Super Rugby"),
    (r"six nations|6 nations", "15s", "Six Nations"),
    (r"rugby championship|tri.?nations", "15s", "The Rugby Championship"),
    (r"world cup", "15s", "Rugby World Cup"),
    (r"\bnpc\b|mitre 10|bunnings|national provincial", "15s", "NPC"),
    (r"currie cup", "15s", "Currie Cup"),
    (r"league one|top league|japan", "15s", "Japan League One"),
    (r"major league rugby|\bmlr\b", "15s", "Major League Rugby"),
    (r"test|bledisloe|nations championship|autumn|end.of.year|summer|lions|international|friendly", "15s", "Tests"),
]
TEAM_ALIASES = {"lou": "lyon", "ubb": "bordeaux begles", "rct": "toulonnais", "toulon": "toulonnais",
                "stade francais": "stade francais paris", "usap": "perpignan", "bayonne": "bayonnais",
                "pau": "section paloise", "toulouse": "toulousain", "clermont auvergne": "clermont",
                "cardiff": "cardiff blues", "treviso": "benetton treviso", "benetton": "benetton treviso",
                "waratahs": "new south wales waratahs", "reds": "queensland reds", "force": "western force",
                "usa": "united states", "newcastle red bulls": "newcastle falcons", "newcastle": "newcastle falcons",
                "red bulls": "newcastle falcons", "bristol bears": "bristol rugby", "bristol": "bristol rugby", "the lions": "british and irish lions", "b&i lions": "british and irish lions"}
DROP = {"rc", "rugby", "sevens", "7s", "club", "fc", "the", "de", "xv", "football"}


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9& ]+", " ", s)
    s = " ".join(s.split())
    s = TEAM_ALIASES.get(s, s)
    return s


def _tokens(s):
    toks = set(_norm(s).split()) - DROP
    for k, v in TEAM_ALIASES.items():
        if k in toks:
            toks = (toks - {k}) | set(v.split())
    return toks


@lru_cache(maxsize=1)
def _load():
    P = json.loads((PARAMS / "params.json").read_text(encoding="utf8"))
    S = json.loads(gzip.decompress((PARAMS / "state.json.gz").read_bytes()).decode("utf8"))
    return P, S


@lru_cache(maxsize=1)
def _history():
    return pd.read_csv(PARAMS / "history.csv.gz", dtype={"home_key": str, "away_key": str}, keep_default_na=False,
                       na_values=[""])


def resolve_competition(name):
    n = _norm(name)
    for pat, lane, comp in COMP_ALIASES:
        if re.search(pat, n):
            return lane, (comp if comp else ("SuperSevens" if "super" in n else "Olympic Sevens"))
    return "15s", None


def resolve_team(name, lane, comp, teams):
    """teams: dict key -> {"name", "comps": {comp: last_day}, "last"}; returns (key or None, how)."""
    cand = {k: v for k, v in teams.items() if k.startswith(lane + ":")}
    if comp == "Currie Cup":
        cand = {k: v for k, v in cand.items() if ":cc:" in k} or cand
    else:
        cand = {k: v for k, v in cand.items() if ":cc:" not in k}
    target = _norm(name)
    def score(k):
        v = cand[k]
        in_comp = comp in v["comps"]
        return (in_comp, v["comps"].get(comp, 0), v["last"])
    exact = [k for k, v in cand.items() if _norm(v["name"]) == target]
    if exact:
        return max(exact, key=score), "exact name"
    tt = _tokens(name)
    if not tt:
        return None, "no name"
    best, bscore = None, 0.0
    for k, v in cand.items():
        vt = _tokens(v["name"])
        if not vt:
            continue
        j = len(tt & vt) / len(tt | vt)
        bonus = 0.25 if comp in v["comps"] else 0.0
        if j > 0 and j + bonus > bscore or (j + bonus == bscore and best is not None and score(k) > score(best)):
            best, bscore = k, j + bonus
    # accept a fuzzy match only when the names overlap substantially on their own (Jaccard >= 0.4) and, with the
    # in-competition bonus, reach 0.5: a single shared word such as 'Lions' is not enough for a longer unknown name
    if best is not None and bscore >= 0.5:
        bj = len(tt & _tokens(cand[best]["name"])) / len(tt | _tokens(cand[best]["name"]))
        if bj >= 0.4:
            return best, f"matched '{cand[best]['name']}'"
    return None, "unknown team"


def _replay(as_of):
    """Refit everything (engine states, ridge stages, distribution) from committed results dated before as_of."""
    P, _ = _load()
    h = _history()
    h = h[h.date < as_of].copy()
    h["day"] = pd.to_datetime(h.date).map(date.toordinal)
    for c in ("tries_home", "tries_away", "pens_home", "pens_away", "home_score", "away_score", "neutral"):
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h["margin"], h["total"] = h.home_score - h.away_score, h.home_score + h.away_score
    h = h.reset_index(drop=True)
    P2, S2 = M.fit_final(h, P, as_of)
    S2 = json.loads(json.dumps(S2, default=_jsonable))      # same types as the committed file (string keys etc.)
    return P2, S2


def _jsonable(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def _team_index(h):
    teams = {}
    for side in ("home", "away"):
        for k, n, c, dd in zip(h[side + "_key"], h[side], h.competition, h.day):
            v = teams.setdefault(k, {"name": n, "comps": {}, "last": 0})
            if dd >= v["last"]:
                v["name"], v["last"] = n, int(dd)
            v["comps"][c] = max(v["comps"].get(c, 0), int(dd))
    return teams


@lru_cache(maxsize=8)
def _state(as_of):
    if as_of is None:
        return _load()
    return _replay(as_of)


def point_prediction(game, as_of=None):
    P, S = _state(None if as_of is None else str(as_of)[:10])
    lane, comp = resolve_competition(game.get("competition", ""))
    when = str(game.get("scheduled_start") or as_of or S["as_of"])[:10]
    day = date.fromisoformat(when).toordinal()
    if as_of is not None:
        day = max(day, date.fromisoformat(str(as_of)[:10]).toordinal())
    notes = []
    if comp is None:
        comp = "Tests"
        notes.append(f"competition '{game.get('competition')}' not recognised: treated as a test")
    keys, names = {}, {}
    for side in ("home", "away"):
        k, how = resolve_team(game.get(side, ""), lane, comp, S["teams"])
        keys[side] = k
        names[side] = S["teams"][k]["name"] if k else str(game.get(side, ""))
        if k is None:
            notes.append(f"{side} '{game.get(side)}' unknown: competition-level prior for a new team")
        elif how != "exact name":
            notes.append(f"{side} {how}")
    cname = lane + "/" + comp
    neutral = bool(game.get("neutral"))
    hk = keys["home"] or f"{lane}:new:{game.get('home')}"
    ak = keys["away"] or f"{lane}:new:{game.get('away')}"
    om = M.engine_row(S["engines"]["margin"], M.Params(**P["engines"]["margin"]), hk, ak, cname, day, neutral)[None, :]
    ot = M.engine_row(S["engines"]["total"], M.Params(**P["engines"]["total"]), hk, ak, cname, day, neutral)[None, :]
    if lane == "15s":
        from ml.sport_models import engine
        ds = S["design"]
        nb = 5 + 2 * 2
        pool = ds["teams"].get(cname, {})
        x = engine.row("rugby_union", ds["groups"].get(cname, engine.blank(2)), pool.get(names["home"], engine.blank(nb)),
                       pool.get(names["away"], engine.blank(nb)), day, cname, neutral)
        last = S["last_played"]
        rest = np.array([[min(day - last.get(hk, day - 60), 60), min(day - last.get(ak, day - 60), 60)]], float)
        g1 = pd.DataFrame(dict(date=[when], competition=[comp], neutral=[float(neutral)]))
        XM, XT, km, kt = M.feature_blocks(g1, om, ot, np.asarray([x], float), P["comps"], rest=rest)
        pm = float(M.ridge_apply(P["ridge_m"], XM)[0])
        pt = float(M.ridge_apply(P["ridge_t"], XT)[0])
    else:
        pm, pt = float(om[0, 0] - om[0, 1]), float(ot[0, 0] + ot[0, 1])
        notes.append("sevens lane: rating engines only")
    if cname not in P["dist"]["cm"]:
        notes.append(f"no fitted spread for {cname}: sport-level spread")
    n = (S["engines"]["margin"]["ngames"].get(hk, 0), S["engines"]["margin"]["ngames"].get(ak, 0))
    return dict(pm=pm, pt=pt, comp=cname, keys=keys, notes=notes, n=n, state_as_of=S["as_of"])


def predict(game: dict, contracts: list, as_of: str | None = None) -> list:
    x = point_prediction(game, as_of)
    P, _ = _state(None if as_of is None else str(as_of)[:10])
    fm, ft = M.pmfs(P["dist"], [x["pm"]], [x["pt"]], [x["comp"]])
    fm, ft = fm[0], ft[0]
    draw = float(fm[M.MGRID == 0][0])
    base = (f"RU boost {P['version']}: exp. margin (home-away) {x['pm']:+.1f}, exp. total {x['pt']:.1f}; "
            f"80-min; state {x['state_as_of']}; games played {x['n'][0]}/{x['n'][1]}")
    if x["notes"]:
        base += "; " + "; ".join(x["notes"])
    rows = []
    for c in contracts:
        r = dict(c)
        fam, side = str(c.get("family", "")).upper(), str(c.get("side", "")).upper()
        line = c.get("line", "")
        line = float(line) if str(line).strip() not in ("", "nan", "None") else None
        if fam == "WINNER":
            ph = float(fm[M.MGRID > 0].sum())
            pa = float(fm[M.MGRID < 0].sum())
            p = (ph if side == "HOME" else pa) / max(ph + pa, 1e-12)
            push = draw
            note = f"P(draw at 80) {draw:.3f} reported as p_push"
        elif fam == "HANDICAP":
            # side's own line: HOME covers when margin + line > 0; AWAY covers when -margin + line > 0
            sgn = 1 if side == "HOME" else -1
            v = sgn * M.MGRID + line
            p = float(fm[v > 1e-9].sum())
            push = float(fm[np.abs(v) < 1e-9].sum())
            note = f"P(cover) at {line:+g}"
        elif fam == "TOTAL":
            if side == "OVER":
                p = float(ft[M.TGRID > line + 1e-9].sum())
            else:
                p = float(ft[M.TGRID < line - 1e-9].sum())
            push = float(ft[np.abs(M.TGRID - line) < 1e-9].sum())
            note = f"P({side.lower()} {line:g})"
        else:
            r.update(p=float("nan"), p_push=0.0, basis="family not modelled for rugby union")
            rows.append(r)
            continue
        r.update(p=min(max(p, 1e-6), 1 - 1e-6), p_push=push, basis=base + "; " + note)
        rows.append(r)
    return rows


if __name__ == "__main__":
    g = {"sport": "Rugby Union", "competition": "URC", "home": "Leinster", "away": "Munster",
         "scheduled_start": "2026-12-27T06:00:00+11:00", "neutral": False}
    cs = [dict(label="L1", family="HANDICAP", side="HOME", line="-8.5"), dict(label="L1", family="HANDICAP", side="AWAY", line="8.5"),
          dict(label="L2", family="TOTAL", side="OVER", line="45.5"), dict(label="L2", family="TOTAL", side="UNDER", line="45.5"),
          dict(label="L3", family="WINNER", side="HOME", line=""), dict(label="L3", family="WINNER", side="AWAY", line="")]
    for r in predict(g, cs):
        print(r["family"], r["side"], r["line"], round(r["p"], 4), round(r["p_push"], 4), r["basis"])
