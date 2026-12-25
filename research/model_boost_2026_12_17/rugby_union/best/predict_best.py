"""Rugby union best model (18 December 2026): score model + market + the request's information lines.

    from predict_best import predict
    rows = predict(game, contracts, as_of=None)

`game`/`contracts` are what ml.one_chat_ops.parse_message / contracts_for return; game["info"] holds the request's
optional information lines ({lower-case key: [values]}, REQUEST_INFO.md). All lines settle on the 80-minute score
(knockout games that went to extra time were kept out of every fit).

What it combines (each piece kept only because it was not worse out of time; see REQUIREMENTS.md and results/):
* base score model ../predict.py (Kalman engines + ridge stage, walk-forward 2016-2026) -> p_model, p_push.
  - `Rest:` replaces the rest days computed from the committed results (removing rest makes the walk-forward margin
    MAE 0.014 [0.003, 0.026] points worse).
  - `Lineups:` (both starting XVs) adds the team-selection term C4 to the margin projection: margin + c + g*dsel,
    dsel = home minus away share of starting places held by each team's regular starters (last 10 lineups).
    Test 2023-26: margin MAE -0.139 [-0.236, -0.043] points; score-model WINNER log loss -0.0064 [-0.0107, -0.0021].
* market ../market (dev <= 2022, test 2023-2026):
  - HANDICAP / TOTAL: p = the de-margined price at the request's line (fitted residual models, including a lineup
    term, were worse than the market on the test years). Several books' prices are averaged (de-margined book by
    book); the latest quote (Close > Price > Opening) sets p. HANDICAP only: when an Opening price at the same line is
    also given, the move term logit p = logit p_latest + beta*(logit p_latest - logit p_open) (dev-fitted beta,
    test log loss -0.0008 [-0.0030, +0.0014]: not worse) is applied. With no price, market_p = 0.5 at the request's
    line is ASSUMED and flagged (market_p_assumed=True).
  - WINNER with prices: logit p = a*logit(market 2-way) + b*logit(model P(home win)) + c (../market/params), plus,
    when both lineups are given, the lineup term C3 (test log loss -0.0014 [-0.0036, +0.0007]: not worse).
    Without prices: the score model (with C4 when lineups are given).
* bet: no rule passed its frozen test (no test-years return interval above zero), so every row is "NO BET" or
  "WATCH: <rule>" for pre-registered rules whose test return was positive but whose interval includes zero.
Venue, Out, Referee, Weather and Round lines are read and reported but do not change p: no out-of-time test showed
they improve accuracy (REQUIREMENTS.md gives the numbers).
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
UP = HERE.parent
ROOT = UP.parents[2]
for _p in (UP, ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import predict as BASE  # noqa: E402  (../predict.py, the score-only model)

VERSION = "RU-best 2026-12-18.1"
MARKET_PARAMS = UP / "market/params/market_params.json"
BEST_PARAMS = HERE / "params/best_params.json"
STARTERS = HERE / "params/recent_starters.csv.gz"
TYPICAL_OVERROUND = {"HANDICAP": 1.07, "TOTAL": 1.07, "WINNER": 1.07}   # used only when one side has no price
REQUIRED = ("price",)
RECOMMENDED = ("book", "bet time", "lineups")
# rules that passed their frozen test (return interval above 0 on untouched years): none for rugby union
PASSED_RULES: tuple = ()
# pre-registered rules whose test-years return was positive but whose 95% interval includes 0 (REPORT_MARKET.md)
WATCH_RULES = {
    "P1 NPC home underdog": "test 2023-26: 78 bets, 56.4% hit, +7.3% [-14.6, +27.6] at the best closing price",
    "P5 Japan League One model side (handicap)": "test: 243 bets, 54.3%, +2.1% [-9.4, +13.8] at the best price",
    "P5 Japan League One model side (total)": "test: 240 bets, 55.4%, +3.9% [-8.0, +15.5] at the best price",
    "P6 Tests model side (handicap)": "test: 139 bets, 53.2%, +2.0% [-13.5, +17.9] at the best price (-0.1% at average)",
    "P6 Tests model side (total)": "test: 142 bets, 57.7%, +9.4% [-5.6, +24.7] at the best price",
}
ALIASES = {"price": "price", "prices": "price", "opening": "opening", "open": "opening", "close": "close",
           "bet time": "bet time", "book": "book", "lineups": "lineups", "lineup": "lineups", "starters": "lineups",
           "out": "out", "injuries": "out", "weather": "weather", "venue": "venue", "rest": "rest", "round": "round",
           "referee": "referee", "umpire": "referee", "notes": "notes"}
IGNORED_WHY = {
    "lineups": "not applied: needs both starting XVs (13+ names each) and 5+ earlier lineups of each team in "
               "params/recent_starters.csv.gz",
    "out": "not used in p: no free timestamped history to validate it",
    "weather": "not used in p: no validated historical weather source (Open-Meteo is marked BLOCKED_FOR_AI in the "
               "source audit)",
    "referee": "not used in p: no free historical referee assignments were tested",
    "venue": "not used in p: neutral-venue effect not measurable out of time (no neutral-flagged games 2016-2026)",
    "round": "not used in p: lines settle on 80 minutes; a knockout draw at 80 minutes goes to extra time",
    "notes": "ignored by the models",
}


# ======================================================================================================== parsing
def _num(s):
    return float(str(s).replace("−", "-"))


def to_decimal(odds: str) -> float:
    """Decimal odds from '1.91', '+150', '-110' (American) or '2/1' (fractional)."""
    s = str(odds).strip().replace("−", "-")
    if "/" in s:
        a, b = s.split("/", 1)
        return 1 + float(a) / float(b)
    v = float(s)
    if s.startswith(("+", "-")) and abs(v) >= 100:
        return 1 + (v / 100 if v > 0 else 100 / -v)
    if v >= 30:                                  # unsigned American (e.g. 150)
        return 1 + v / 100
    if v <= 1:
        raise ValueError(f"odds {odds!r} are not decimal odds above 1")
    return v


ENTRY = re.compile(r"^\s*(?P<side>.+?)\s*(?P<line>[+\-−]?\d+(?:\.\d+)?)?\s*(?:/?\s*ML)?\s*@\s*(?P<odds>[+\-−]?\d+(?:\.\d+)?(?:/\d+)?)"
                   r"\s*(?:\((?P<paren>[^)]*)\))?\s*(?:,?\s*(?P<tail>.*))?$", re.I)


def _words(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", s)


def team_side(name, game):
    """HOME / AWAY / DRAW / OVER / UNDER for a name written in an information line, or None."""
    w = _words(name)
    if not w:
        return None
    if w[0] in ("over", "o") and len(w) <= 2:
        return "OVER"
    if w[0] in ("under", "u") and len(w) <= 2:
        return "UNDER"
    if w in (["draw"], ["tie"], ["x"]):
        return "DRAW"
    try:
        from ml.one_chat_ops import _side
        return _side(name, game.get("home", ""), game.get("away", ""))
    except Exception:
        hits = [s for s, n in (("HOME", game.get("home", "")), ("AWAY", game.get("away", ""))) if all(x in _words(n) for x in w)]
        return hits[0] if len(hits) == 1 else None


def parse_quotes(values, game, kind):
    """'Price'/'Opening'/'Close' values -> list of dict(kind, side, line, price, book, posted, raw)."""
    out, bad = [], []
    for v in values or []:
        for part in re.split(r";", v):
            part = part.strip()
            if not part:
                continue
            m = ENTRY.match(part)
            if not m:
                bad.append(part)
                continue
            side = team_side(m["side"], game)
            try:
                price = to_decimal(m["odds"])
            except ValueError:
                bad.append(part)
                continue
            if side is None:
                bad.append(part)
                continue
            paren = (m["paren"] or "").strip()
            posted = paren[6:].strip() if paren.lower().startswith("posted") else ""
            book = "" if posted else paren
            tail = (m["tail"] or "").strip()
            if tail.lower().startswith("posted"):
                posted = tail[6:].strip()
            out.append(dict(kind=kind, side=side, line=None if m["line"] is None else _num(m["line"]), price=price,
                            book=book, posted=posted, raw=part))
    return out, bad


def parse_rest(values, game):
    rest = {}
    for v in values or []:
        for part in v.split(";"):
            m = re.match(r"^\s*(?P<team>.+?)\s*[:=]?\s*(?P<d>\d+(?:\.\d+)?)\b", part.strip())
            if m:
                side = team_side(m["team"], game)
                if side in ("HOME", "AWAY"):
                    rest[side] = max(0.0, min(float(m["d"]), 60.0))
    return rest


def parse_when(text):
    """'4 April 2027 18:30 AEDT' -> aware datetime (None if not understood)."""
    try:
        from ml.one_chat_ops import TZ
    except Exception:
        TZ = {"AEDT": 11, "AEST": 10, "UTC": 0, "GMT": 0, "NZDT": 13, "NZST": 12}
    m = re.search(r"(?P<when>.+?)\s*\b(?P<tz>" + "|".join(TZ) + r")\b", str(text), re.I)
    if not m:
        return None
    w = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", m["when"].strip().rstrip(","))
    for fmt in ("%d %B %Y %H:%M", "%d %B %Y, %H:%M", "%d %B %Y %I:%M %p", "%d %B %Y, %I:%M %p", "%d %b %Y %H:%M",
                "%d %b %Y %I:%M %p", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(w, fmt).replace(tzinfo=timezone(timedelta(hours=TZ[m["tz"].upper()])))
        except ValueError:
            continue
    return None


def read_info(game):
    info = {}
    for k, v in (game.get("info") or {}).items():
        key = ALIASES.get(str(k).lower().strip())
        if key:
            info.setdefault(key, []).extend(v if isinstance(v, list) else [v])
    return info


# ======================================================================================================= combining
def _logit(p):
    p = min(max(float(p), 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _sig(z):
    return 1 / (1 + math.exp(-z))


@lru_cache(maxsize=1)
def market_params():
    return json.loads(MARKET_PARAMS.read_text(encoding="utf8"))


def devig_pairs(pairs, fam="HANDICAP"):
    """pairs: list of (price_a, price_b or None[, price_draw]). Mean de-margined probability of side a (2-way)."""
    ps = []
    for pr in pairs:
        a, b = pr[0], pr[1]
        if a and b:
            ia, ib = 1 / a, 1 / b
            ps.append(ia / (ia + ib))         # a 3-way set's draw share drops out of the 2-way ratio
        elif a:
            ps.append(min(max((1 / a) / TYPICAL_OVERROUND[fam], 0.01), 0.99))
        elif b:
            ps.append(1 - min(max((1 / b) / TYPICAL_OVERROUND[fam], 0.01), 0.99))
    return sum(ps) / len(ps) if ps else None


def combine(fam, p_mkt_a, p_model_a, p_model_win_uncond=None):
    """Probability of side a (HOME cover / OVER / HOME win), pushes and 80-minute draws excluded.
    The single function validate_best.py scores on the held-out years. Returns (p_a, how)."""
    if fam in ("HANDICAP", "TOTAL"):
        if p_mkt_a is None:
            return 0.5, "no price: standard two-way line assumed (market_p 0.5)"
        return float(p_mkt_a), "market de-margined price (V0: fitted residual models were worse on 2023-26)"
    if fam == "WINNER":
        if p_mkt_a is None:
            return float(p_model_a), "no winner price: score model only"
        w = market_params()["families"]["WINNER"]
        feats = dict(z_mkt=_logit(p_mkt_a), z_mod=_logit(p_model_win_uncond if p_model_win_uncond is not None else p_model_a))
        z = w["intercept"] + sum(c * feats[k] for c, k in zip(w["coef"], w["cols"]))
        return _sig(z), f"winner blend a={w['coef'][0]:.3f} market, b={w['coef'][1]:.3f} model (dev <= 2022)"
    raise ValueError(fam)


def watch_rules(fam, side, comp, neutral, line, p_model_side):
    """Names of pre-registered WATCH rules this side meets (never a bet)."""
    out = []
    if fam == "HANDICAP" and side == "HOME" and comp == "NPC" and not neutral and line is not None and line > 0:
        out.append("P1 NPC home underdog")
    if fam in ("HANDICAP", "TOTAL") and p_model_side is not None and p_model_side > 0.5:
        tag = "handicap" if fam == "HANDICAP" else "total"
        if comp == "Japan League One":
            out.append(f"P5 Japan League One model side ({tag})")
        if comp == "Tests":
            out.append(f"P6 Tests model side ({tag})")
    return out


@lru_cache(maxsize=1)
def best_params():
    return json.loads(BEST_PARAMS.read_text(encoding="utf8"))


@lru_cache(maxsize=1)
def _starters():
    import pandas as pd
    t = pd.read_csv(STARTERS, dtype=str, keep_default_na=False)
    t["w"] = t.player_name.map(lambda n: tuple(_words(n)))
    return t


def parse_lineups(values, game):
    """'Lineups: Leinster: Keenan, Lowe, ...; Munster: Crowley, ...' (one line per team also works) -> {side: [names]}."""
    out = {}
    for v in values or []:
        for part in v.split(";"):
            if ":" not in part:
                continue
            team, names = part.split(":", 1)
            side = team_side(team, game)
            if side in ("HOME", "AWAY"):
                out[side] = [n.strip() for n in names.split(",") if n.strip() and n.strip() not in ("...", "…")]
    return out


LINEUP_TEAM_ALIASES = {"toulouse": "Stade Toulousain", "toulon": "RC Toulonnais", "la rochelle": "Stade Rochelais",
                       "bayonne": "Aviron Bayonnais", "pau": "Section Paloise", "perpignan": "USA Perpignan",
                       "newcastle falcons": "Newcastle Red Bulls", "newcastle": "Newcastle Red Bulls",
                       "oyonnax": "US Oyonnax", "brive": "CA Brive", "treviso": "Benetton", "drua": "Fijian Drua",
                       "united states": "USA", "b&i lions": "British and Irish Lions", "nsw waratahs": "Waratahs",
                       "queensland reds": "Reds", "melbourne rebels": "Rebels", "act brumbies": "Brumbies"}


def _resolve_lineup_team(name, teams):
    key = " ".join(_words(name))
    if key in LINEUP_TEAM_ALIASES and LINEUP_TEAM_ALIASES[key] in set(teams):
        return LINEUP_TEAM_ALIASES[key], 1.0
    w = set(_words(name)) - {"rugby", "rc", "club", "the"}
    best, bj, tie = None, 0.0, False
    for t in teams:
        tw = set(_words(t)) - {"rugby", "rc", "club", "the"}
        if not tw or not w:
            continue
        j = len(w & tw) / len(w | tw)
        if j > bj:
            best, bj, tie = t, j, False
        elif j == bj and j > 0:
            tie = True
    return (best if bj >= 0.5 and not tie else None), bj


def selection_share(team_name, names, game_day, cutoff_day):
    """Share of the listed starting XV's places held by the team's regular starters: mean over the first 15 listed
    players of (starts in the team's last <=10 lineups before the cutoff, within 400 days) / (lineups counted).
    Returns (value or None, note). Same definition as validate_best.selection_index (training used player ids;
    here names are matched to ids: full name, else a unique surname with a matching first initial if given)."""
    from datetime import date
    L = best_params()["lineup"]
    if len(names) < 13:
        return None, f"{team_name}: {len(names)} names (13+ needed)"
    t = _starters()
    team, j = _resolve_lineup_team(team_name, t.team.unique())
    if team is None:
        return None, f"{team_name}: no lineup history in the committed table"
    x = t[t.team.eq(team)].copy()
    x["day"] = x.date.map(lambda d: date.fromisoformat(d).toordinal())
    x = x[(x.day < cutoff_day) & (game_day - x.day <= L["max_days"])]
    games = x.drop_duplicates("game_id").sort_values(["day", "game_id"]).game_id.tolist()[-L["window"]:]
    if len(games) < L["min_prev"]:
        return None, f"{team_name}: {len(games)} earlier lineups within {L['max_days']} days (5 needed)"
    w = x[x.game_id.isin(games)]
    starts = w.groupby("player_id").size()
    ids = w.drop_duplicates("player_id").set_index("player_id").w
    vals, unmatched = [], 0
    for n in names[:15]:
        nw = tuple(_words(n))
        pid = None
        full = [i for i, v in ids.items() if v == nw]
        if len(full) == 1:
            pid = full[0]
        elif nw:
            sur = [i for i, v in ids.items() if v and v[-1] == nw[-1] and (len(nw) == 1 or v[0][0] == nw[0][0])]
            if sur:
                pid = max(sur, key=lambda i: starts.get(i, 0))
        if pid is None:
            unmatched += 1
        vals.append(starts.get(pid, 0) / len(games) if pid is not None else 0.0)
    note = f"{team_name} -> '{team}': {len(games)} earlier lineups, {15 - unmatched if len(names) >= 15 else len(names) - unmatched} of {min(len(names), 15)} names are recent starters"
    return sum(vals) / len(vals), note


# ======================================================================================================= predict
def _base(game, contracts, as_of, rest, shift=0.0):
    """Base rows and point prediction. A Rest line replaces the rest days computed from the committed results;
    `shift` (points) is the lineup term C4 added to the margin projection."""
    if not rest and not shift:
        return BASE.predict(game, contracts, as_of), BASE.point_prediction(game, as_of)
    orig_state, orig_pp = BASE._state, BASE.point_prediction
    try:
        if rest:
            x0 = orig_pp(game, as_of)
            key = None if as_of is None else str(as_of)[:10]
            P, S = orig_state(key)
            lane = x0["comp"].split("/")[0]
            from datetime import date
            when = str(game.get("scheduled_start") or as_of or S["as_of"])[:10]
            day = date.fromisoformat(when).toordinal()
            if as_of is not None:
                day = max(day, date.fromisoformat(str(as_of)[:10]).toordinal())
            lp = dict(S["last_played"])
            for side in ("HOME", "AWAY"):
                if side in rest:
                    k = x0["keys"][side.lower()] or f"{lane}:new:{game.get(side.lower())}"
                    lp[k] = day - rest[side]
            S2 = dict(S, last_played=lp)
            BASE._state = lambda _k=None: (P, S2)
        if shift:
            inner = BASE.point_prediction
            BASE.point_prediction = lambda g, a=None: (lambda x: dict(x, pm=x["pm"] + shift))(inner(g, a))
        return BASE.predict(game, contracts, as_of), BASE.point_prediction(game, as_of)
    finally:
        BASE._state, BASE.point_prediction = orig_state, orig_pp


def predict(game: dict, contracts: list, as_of: str | None = None) -> list:
    info = read_info(game)
    quotes, bad = [], []
    for kind in ("price", "close", "opening"):
        q, b = parse_quotes(info.get(kind), game, kind)
        quotes += q
        bad += b
    books = {q["book"] for q in quotes if q["book"]} | set(info.get("book", []))
    rest = parse_rest(info.get("rest"), game)
    start = None
    try:
        start = datetime.fromisoformat(str(game.get("scheduled_start")))
    except (TypeError, ValueError):
        pass
    bet_time = parse_when(info["bet time"][0]) if info.get("bet time") else None
    hours_before = (start - bet_time).total_seconds() / 3600 if (start and bet_time and start.tzinfo) else None
    BP = best_params()
    lineups = parse_lineups(info.get("lineups"), game)
    dsel, lineup_notes = None, []
    if len(lineups) == 2:
        from datetime import date
        gday = date.fromisoformat(str(game.get("scheduled_start") or as_of or "2026-12-18")[:10]).toordinal()
        cut = gday if as_of is None else min(gday, date.fromisoformat(str(as_of)[:10]).toordinal())
        sh, nh = selection_share(game.get("home", ""), lineups["HOME"], gday, cut)
        sa, na = selection_share(game.get("away", ""), lineups["AWAY"], gday, cut)
        lineup_notes = [nh, na]
        if sh is not None and sa is not None:
            dsel = sh - sa
    elif lineups:
        lineup_notes = ["only one team's lineup given"]
    c4 = BP["lineup_cells"]["C4"]
    shift = (c4["c"] + c4["b"] * dsel) if (dsel is not None and c4["on"]) else 0.0
    base_rows, x = _base(game, contracts, as_of, rest, shift)
    raw_rows = _base(game, contracts, as_of, rest)[0] if shift else base_rows    # the WINNER blend was fitted on these
    comp = x["comp"].split("/", 1)[1]
    neutral = bool(game.get("neutral"))
    by_label = {}
    for r in base_rows:
        by_label.setdefault(r.get("label"), []).append(r)
    present = set(info)
    if books:
        present.add("book")
    out = []
    for r in base_rows:
        r = dict(r)
        fam, side = str(r.get("family", "")).upper(), str(r.get("side", "")).upper()
        line = r.get("line", "")
        line = float(line) if str(line).strip() not in ("", "nan", "None") else None
        if fam not in ("HANDICAP", "TOTAL", "WINNER") or not (0 < r.get("p", float("nan")) < 1):
            r.update(p_model=r.get("p"), market_p=float("nan"), market_p_assumed=True, info_used=[], info_missing=[],
                     quality="MINIMAL", bet="NO BET")
            out.append(r)
            continue
        push = float(r["p_push"])
        p_model_side = r["p"] / max(1 - push, 1e-12) if fam != "WINNER" else r["p"]      # decided / not-drawn
        a_side = side in ("HOME", "OVER")
        A, Bs = ("OVER", "UNDER") if fam == "TOTAL" else ("HOME", "AWAY")
        p_model_a = p_model_side if a_side else 1 - p_model_side
        # the quotes that price THIS contract pair at THIS line (side a's line; HANDICAP lines flip sign for side b)
        la = None
        if line is not None and fam == "HANDICAP":
            la = line if side == "HOME" else -line
        elif line is not None:
            la = line

        def fits(q):
            if q["side"] == "DRAW":
                return fam == "WINNER"
            if fam == "WINNER":
                return q["line"] is None and q["side"] in (A, Bs)
            if fam == "TOTAL":
                return q["side"] in (A, Bs) and q["line"] is not None and abs(q["line"] - la) < 1e-9
            if q["line"] is None or q["side"] not in (A, Bs):
                return False
            ql = q["line"] if q["side"] == "HOME" else -q["line"]
            return abs(ql - la) < 1e-9

        mine = [q for q in quotes if fits(q)]
        sets = {}
        for kind in ("price", "close", "opening"):
            byb = {}
            for q in mine:
                if q["kind"] == kind:
                    byb.setdefault(q["book"], {})[q["side"]] = q["price"]
            pairs = [(d.get(A), d.get(Bs)) for d in byb.values() if d.get(A) or d.get(Bs)]
            if pairs:
                sets[kind] = dict(p=devig_pairs(pairs, fam), n_books=len(byb),
                                  best={s: max([d[s] for d in byb.values() if s in d], default=None) for s in (A, Bs)},
                                  one_sided=any(not (a and b) for a, b in pairs))
        # probability: the latest quote; market_p: the price that can be taken (Price, else Close, else Opening)
        src_p = next((k for k in ("close", "price", "opening") if k in sets), None)
        src_m = next((k for k in ("price", "close", "opening") if k in sets), None)
        # the WINNER blend was fitted with the model's unconditional P(home win) = P(home | not drawn) * (1 - P(draw)),
        # from the score model WITHOUT the lineup term (C3 then adds its own lineup term)
        if fam == "WINNER" and src_p:
            raw = next(q for q in raw_rows if q.get("label") == r.get("label") and str(q.get("side")).upper() == side)
            raw_a = raw["p"] if a_side else 1 - raw["p"]
            p_a, how = combine(fam, sets[src_p]["p"], raw_a, p_model_win_uncond=raw_a * (1 - push))
            c3 = BP["lineup_cells"]["C3"]
            if dsel is not None and c3["on"]:
                p_a = _sig(_logit(p_a) + c3["c"] + c3["b"] * dsel)
                how += f"; lineup term C3 (dsel {dsel:+.3f})"
        else:
            p_a, how = combine(fam, sets[src_p]["p"] if src_p else None, p_model_a,
                               p_model_win_uncond=p_model_a * (1 - push) if fam == "WINNER" else None)
        mv = BP["opening_move"].get(fam)
        if src_p in ("close", "price") and "opening" in sets and mv and mv["on"]:
            p_open = sets["opening"]["p"]
            p_a = _sig(_logit(p_a) + mv["beta"] * (_logit(p_a) - _logit(p_open)))
            how += f"; opening-move term beta {mv['beta']:+.3f} (open {p_open:.3f})"
        p_dec = p_a if a_side else 1 - p_a
        p_final = p_dec if fam == "WINNER" else p_dec * (1 - push)
        if src_m:
            m_a = sets[src_m]["p"]
            market_p, assumed = (m_a if a_side else 1 - m_a), False
        else:
            market_p, assumed = (0.5 if fam != "WINNER" else float("nan")), True
        used = sorted({k for k in sets} | ({"book"} if books and sets else set()) | ({"rest"} if rest else set())
                      | ({"bet time"} if bet_time else set()) | ({"lineups"} if dsel is not None else set()))
        missing = [k for k in REQUIRED + RECOMMENDED if k not in present or (k == "price" and "price" not in sets)]
        ignored = {k: IGNORED_WHY[k] for k in info if k in IGNORED_WHY and k not in used}
        if "price" in sets and all(k in present for k in RECOMMENDED):
            quality = "FULL"
        elif "price" in sets:
            quality = "PARTIAL"
        else:
            quality = "MINIMAL"
        # bet: only a rule that passed its frozen test may say BET; none has for rugby union
        watch = watch_rules(fam, side, comp, neutral, line, p_model_side if fam != "WINNER" else None)
        fired = [w for w in watch if w in PASSED_RULES]
        best_price = sets[src_m]["best"].get(side) if src_m else None
        if fired and best_price:
            bet = "BET"
        elif watch:
            bet = "WATCH: " + "; ".join(watch)
        else:
            bet = "NO BET"
        notes = [how]
        if src_p:
            s = sets[src_p]
            notes.append(f"p from {src_p} ({s['n_books']} book(s){', one side priced: typical 7% margin assumed' if s['one_sided'] else ''})")
        if src_m and src_m != src_p:
            notes.append(f"market_p from {src_m} (the price you can take)")
        if best_price:
            ev = p_final * best_price - 1 + push if fam != "WINNER" else p_final * (1 - push) * best_price - 1
            notes.append(f"best price {best_price:.3f}: EV at p {ev:+.3f}" + (" (a draw counted as a loss)" if fam == "WINNER" else ""))
        if watch:
            notes.append("WATCH (not a bet; interval includes 0): " + "; ".join(f"{w}: {WATCH_RULES[w]}" for w in watch))
            if hours_before is not None and hours_before > 24:
                notes.append(f"bet time {hours_before:.0f} h before start: the WATCH rules were measured at closing "
                             "prices; model-side bets at opening prices lost (O1: -8% on 2023-26 handicaps)")
        elif not fired:
            notes.append("NO BET: no rugby union rule passed its frozen 2023-26 test")
        if rest:
            notes.append(f"rest days from the request: {rest}")
        if lineup_notes:
            notes.append("lineups: " + "; ".join(lineup_notes) + (f"; dsel {dsel:+.3f}, margin projection {shift:+.2f} pts"
                                                                   if dsel is not None else "; not applied"))
        if bad:
            notes.append(f"unread information entries: {bad}")
        if missing:
            notes.append("missing: " + ", ".join(missing))
        r.update(p=min(max(p_final, 1e-6), 1 - 1e-6), p_push=push, p_model=p_model_side, market_p=market_p,
                 market_p_assumed=assumed, market_source=src_m or "assumed", p_source=src_p or "assumed",
                 best_price=best_price, info_used=used, info_missing=missing, info_ignored=ignored, quality=quality,
                 bet=bet, basis=f"{VERSION}: " + "; ".join(notes) + f"; 80-minute settlement; score model: {r.get('basis', '')}")
        out.append(r)
    return out


if __name__ == "__main__":
    g = {"sport": "Rugby Union", "competition": "URC", "home": "Leinster", "away": "Munster",
         "scheduled_start": "2026-12-27T06:00:00+11:00", "neutral": False,
         "info": {"price": ["Leinster -8.5 @ 1.90 (bet365); Munster +8.5 @ 1.90 (bet365); Leinster -8.5 @ 1.95 (Pinnacle); "
                            "Munster +8.5 @ 1.93 (Pinnacle); Over 45.5 @ 1.87; Under 45.5 @ 1.95"],
                  "bet time": ["26 December 2026 20:00 AEDT"], "rest": ["Leinster 7; Munster 6"],
                  "lineups": ["Leinster: Andrew Porter, Dan Sheehan, Tadhg Furlong, Joe McCarthy, James Ryan, Ryan Baird, "
                              "Josh van der Flier, Jack Conan, Jamison Gibson-Park, Sam Prendergast, James Lowe, Robbie Henshaw, "
                              "Garry Ringrose, Tommy O'Brien, Hugo Keenan",
                              "Munster: Jeremy Loughman, Niall Scannell, Oli Jager, Jean Kleyn, Tadhg Beirne, Peter O'Mahony, "
                              "John Hodnett, Gavin Coombes, Craig Casey, Jack Crowley, Shane Daly, Alex Nankivell, Tom Farrell, "
                              "Calvin Nash, Mike Haley"]}}
    cs = [dict(label="L1", family="HANDICAP", side="HOME", line="-8.5"), dict(label="L1", family="HANDICAP", side="AWAY", line="8.5"),
          dict(label="L2", family="TOTAL", side="OVER", line="45.5"), dict(label="L2", family="TOTAL", side="UNDER", line="45.5"),
          dict(label="L3", family="WINNER", side="HOME", line=""), dict(label="L3", family="WINNER", side="AWAY", line="")]
    g["info"]["price"].append("Leinster @ 1.25; Munster @ 4.20")
    for r in predict(g, cs):
        print(r["family"], r["side"], r["line"], round(r["p"], 4), round(r["p_push"], 4), round(r["p_model"], 4),
              round(r["market_p"], 4), r["quality"], r["bet"], r["info_used"], r["info_missing"])
        print("   ", r["basis"][:300])
