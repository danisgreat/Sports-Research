"""Best baseball model (18 December 2026): the 17 Dec ratings model + the edge round's pre-game factor (MLB) + the
market round's market-anchored layer (MLB), driven by the information lines of a request (REQ-v7, game["info"]).

    from predict_best import predict
    rows = predict(game, contracts, as_of=None)

`game` and `contracts` are what ml.one_chat_ops.parse_message / contracts_for return. Information lines used
(research/model_boost_2026_12_17/REQUEST_INFO.md formats; what each is worth is in REQUIREMENTS.md):
    Starting pitchers / Starters   "Yankees = Gerrit Cole; Red Sox = Garrett Crochet"  -> starter ratings (all leagues
                                   with starter lines: MLB, KBO, Triple-A, ...)
    Price / Opening / Close        "Over 8.5 @ 1.91; Under 8.5 @ 1.91", "Yankees @ 1.80; Red Sox @ 2.05",
                                   "Red Sox +1.5 @ -160"; Opening may end "(posted 4 April 2027 10:00 AEDT)"
                                   -> market_p and the MLB market layer; Opening also feeds rule F3 (WATCH only)
    Bet time                       "4 April 2027 18:30 AEDT" -> opening-time or closing-time market model; F3 validity
    Weather                        "12C, wind 15 km/h out to centre" / "roof closed" / "dome" -> MLB run factor
                                   (temperature and wind; a closed roof = the indoor reading, 72F and no wind)
    Umpire / Referee               "Pat Hoberg" -> resolved to the home-plate umpire's shrunk effect, but NOT used in
                                   p (no out-of-time gain); passed only to the frozen F3 watch rule as it was tested
    Venue                          "... (neutral)" -> no home edge, no park; "dome"/"roof closed" also read
    Book, Lineups, Out/Injuries, Rest, Notes -> recorded in info_used/basis only: they do not change p (no validated
                                   gain; see REQUIREMENTS.md)
Night/day is derived from the Estimated Game Time Start and the home park's time zone (no request line needed); it is
used only in the opening-time totals market model and in F3.
Validation: validate_best.py -> results/best_*.csv; requirements: REQUIREMENTS.md / requirements.json.

Each contract row is returned with:
    p, p_push        P(side wins), P(push); the two sides + p_push sum to 1
    p_model          the score-only probability (no price used)
    market_p         the price's no-vig probability of the side at the request's line (Close > Price > Opening);
                     0.5 at the request's line when no price is given (market_p_assumed=True)
    ev               expected return per unit at the Price (or the Opening price for an opening bet; -110 assumed)
    info_used, info_missing, quality ("FULL" | "PARTIAL" | "MINIMAL"), bet, basis
`bet` is "NO BET" unless a rule fires. The only rule with a positive test-years interval is F3 (MLB totals at the
OPENING price, test +7.7%, 95% +0.5 to +14.9, 682 bets) but it fails a Bonferroni correction for three frozen rules and
is -4.7% in 2026, so it is reported as "WATCH: F3 ..." and never "BET". No other rule passed its frozen test.
Runs from committed files only.
"""

from __future__ import annotations

import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BB = HERE.parent
for _p in (BB / "market", BB / "edge", BB):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import predict as P1  # noqa: E402
import predict_v2 as P2  # noqa: E402
import predict_market as PM  # noqa: E402

# ---------------------------------------------------------------------------------------------- validated switches
# Set from validate_best.py (results/best_ablation_*.csv). An input changes p only where removing it made the
# out-of-time score worse on both development (2016-2022) and test (2023-2026) seasons.
USE = {"starters": True, "temp": True, "wind": True, "roof": False, "umpire": False, "night": False, "price": True}
# roof False: the roof FLAG is not used, but "roof closed" still sets the indoor reading (72F, no wind) as in training.
# umpire / night: not validated for the score model; night (derived from the start time) is kept in the opening-time
# totals market model (validate_best.py); umpire, night and roof are passed to the frozen F3 rule exactly as tested.
NO_PRICE = {"WINNER": "model", "TOTAL": "recal"}  # what p is when no price is given (validated on dev, then test)
F3_STATUS = "WATCH"  # F3 passed its frozen test but not a Bonferroni correction and fades in 2026: never "BET"
F3_TEXT = ("F3 MLB totals at the opening price (test 2023-2026: 682 bets, +7.7%, 95% +0.5 to +14.9; Bonferroni "
           "-1.1 to +16.5; 2026 -4.7%)")
OPEN_WINDOW_H = 12.0  # an Opening price counts as still available for this long after it was posted
EARLY_BET_H = 12.0    # a Price taken this many hours or more before first pitch is treated as an opening-time price
REQUIRED = ("starting pitchers", "price")
RECOMMENDED_MLB = ("weather",)
KEY_ALIASES = {"starters": "starting pitchers", "prices": "price", "open": "opening", "injuries": "out",
               "lineup": "lineups", "referee": "umpire"}
TZ = {"AEDT": 11, "AEST": 10, "UTC": 0, "GMT": 0, "ET": -4, "EDT": -4, "EST": -5, "CT": -5, "CDT": -5, "CST": -6,
      "MT": -6, "MDT": -6, "PT": -7, "PDT": -7, "PST": -8, "JST": 9, "KST": 9, "NZDT": 13, "BST": 1}
# home park UTC offset during the MLB season (daylight time; Arizona has none)
PARK_UTC = {"Arizona Diamondbacks": -7, "Athletics": -7, "Los Angeles Angels": -7, "Los Angeles Dodgers": -7,
            "San Diego Padres": -7, "San Francisco Giants": -7, "Seattle Mariners": -7, "Colorado Rockies": -6,
            "Chicago Cubs": -5, "Chicago White Sox": -5, "Houston Astros": -5, "Kansas City Royals": -5,
            "Milwaukee Brewers": -5, "Minnesota Twins": -5, "St. Louis Cardinals": -5, "Texas Rangers": -5}


# ============================================================================================== small parsers
def _num(s):
    try:
        return float(str(s).replace("−", "-"))
    except (TypeError, ValueError):
        return None


def _dec(v):
    v = _num(v)
    if v is None:
        return None
    if abs(v) >= 100:
        return 1 + v / 100 if v > 0 else 1 + 100 / abs(v)
    return v if v > 1 else None


def parse_time(text):
    """'4 April 2027 10:00 AEDT' / '4 April 2027, 6:30 PM AEDT' -> aware datetime (None if not understood)."""
    if not text:
        return None
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+(\d{4}),?\s+(\d{1,2})[:.](\d{2})\s*([AaPp][Mm])?\s*"
                  r"([A-Za-z]{2,4})?", text)
    if not m:
        return None
    try:
        mon = datetime.strptime(m[2][:3].title(), "%b").month
    except ValueError:
        return None
    hh = int(m[4]) % 12 + (12 if (m[6] or "").lower() == "pm" else 0) if m[6] else int(m[4])
    off = TZ.get((m[7] or "AEDT").upper(), 11)
    try:
        return datetime(int(m[3]), mon, int(m[1]), hh, int(m[5]), tzinfo=timezone(timedelta(hours=off)))
    except ValueError:
        return None


def _start(game):
    try:
        return datetime.fromisoformat(str(game.get("scheduled_start")))
    except (TypeError, ValueError):
        return None


def norm_info(game):
    info = {}
    for k, v in (game.get("info") or {}).items():
        k2 = KEY_ALIASES.get(k.lower().strip(), k.lower().strip())
        vals = v if isinstance(v, list) else [v]
        info.setdefault(k2, []).extend(str(x) for x in vals if str(x).strip())
    return info


def which_side(text, game):
    """HOME / AWAY for a team as typed in an information line (None if it fits neither or both)."""
    t = P1.norm(text).strip()
    if not t:
        return None
    hits = []
    for side, nm in (("HOME", game.get("home", "")), ("AWAY", game.get("away", ""))):
        n = P1.norm(nm).strip()
        words = [w for w in n.split() if len(w) > 2]
        if t == n or (" " + t + " ") in (" " + n + " ") or (" " + n + " ") in (" " + t + " ") or \
                any(w in t.split() for w in words[-2:]):
            hits.append(side)
    return hits[0] if len(hits) == 1 else None


def parse_pairs(value, game):
    """'Yankees = Gerrit Cole; Red Sox = Garrett Crochet' (or 'Team: player') -> {HOME: ..., AWAY: ...}."""
    out = {}
    for part in re.split(r";", value):
        m = re.match(r"\s*(.+?)\s*[=:]\s*(.+?)\s*$", part)
        if m:
            side = which_side(m[1], game)
            if side:
                out[side] = m[2]
    return out


def parse_weather(text):
    """-> dict(temp_f, wind_out_mph, wind_in_mph, roof_closed); keys absent when not stated."""
    s = text.lower()
    out = {}
    if re.search(r"\bdome\b|roof\s*(?:is\s*)?closed|indoors?", s):
        out["roof_closed"] = True
    elif re.search(r"roof\s*(?:is\s*)?open", s):
        out["roof_closed"] = False
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*°?\s*([cf])\b", s)
    if m:
        t = float(m[1])
        out["temp_f"] = t * 9 / 5 + 32 if m[2] == "c" else t
    if re.search(r"\bcalm\b|no wind", s):
        out["wind_out_mph"], out["wind_in_mph"] = 0.0, 0.0
    m = re.search(r"wind\s*:?\s*(\d+(?:\.\d+)?)\s*(km/?h|kph|mph|m/s)?\s*(.*)", s)
    if m:
        sp = float(m[1])
        unit = m[2] or "mph"
        sp = sp / 1.609 if unit.startswith("k") else sp * 2.237 if unit == "m/s" else sp
        rest = m[3]
        w = 1.0 if re.search(r"cent|\bcf\b", rest) else 0.7 if re.search(r"left|right|\blf\b|\brf\b", rest) else None
        if re.search(r"cross|left to right|right to left|l to r|r to l", rest):
            out["wind_out_mph"], out["wind_in_mph"] = 0.0, 0.0
        elif re.search(r"\bout\b|blowing out|to (?:centre|center|left|right|cf|lf|rf)", rest) and w is not None:
            out["wind_out_mph"], out["wind_in_mph"] = sp * w, 0.0
        elif re.search(r"\bin\b|blowing in|from (?:centre|center|left|right|cf|lf|rf)", rest) and w is not None:
            out["wind_out_mph"], out["wind_in_mph"] = 0.0, sp * w
        elif sp == 0:
            out["wind_out_mph"], out["wind_in_mph"] = 0.0, 0.0
    return out


QUOTE = re.compile(r"^\s*(?P<side>.+?)\s*(?:@|\bat\b)\s*(?P<odds>[+\-−]?\d+(?:\.\d+)?)\s*$", re.I)


def parse_quotes(value, game, source):
    """'Over 8.5 @ 1.91; Under 8.5 @ 1.91 (posted 4 April 2027 10:00 AEDT)' -> list of quotes + posted time.
    A quote without '@ odds' (e.g. 'Close: Over 9.0') keeps its line with no price."""
    posted = None
    m = re.search(r"\((?:posted|at|time)?\s*([^()]*\d{4}[^()]*)\)", value, re.I)
    if m:
        posted = parse_time(m[1])
        value = value.replace(m[0], " ")
    quotes = []
    for part in value.split(";"):
        part = part.strip()
        if not part:
            continue
        q = QUOTE.match(part)
        side_txt, dec = (q["side"], _dec(q["odds"])) if q else (part, None)
        mt = re.match(r"(over|under|o|u)\s*([+\-]?\d+(?:\.\d+)?)", side_txt.strip(), re.I)
        if mt:
            quotes.append({"family": "TOTAL", "side": "OVER" if mt[1].lower().startswith("o") else "UNDER",
                           "line": float(mt[2]), "dec": dec, "source": source, "posted": posted, "text": part})
            continue
        mh = re.match(r"(.+?)\s+([+\-−]\d+(?:\.\d+)?)\s*$", side_txt.strip())
        team = mh[1] if mh else re.sub(r"\b(ml|moneyline|to win|win)\b", "", side_txt, flags=re.I).strip()
        side = which_side(team, game)
        if side is None:
            continue
        if mh and abs(_num(mh[2])) > 0:
            quotes.append({"family": "HANDICAP", "side": side, "line": _num(mh[2]), "dec": dec, "source": source,
                           "posted": posted, "text": part})
        else:
            quotes.append({"family": "WINNER", "side": side, "line": None, "dec": dec, "source": source,
                           "posted": posted, "text": part})
    return quotes, posted


@lru_cache(maxsize=4)
def _umpires():
    return json.loads((HERE / "params/umpires.json").read_text(encoding="utf8"))


def umpire_effect(name, as_of):
    U = _umpires()
    tags = sorted(U["effects"])
    ok = [t for t in tags if as_of is None or t < str(as_of)[:10]]
    if not ok:
        return None, None
    eff = U["effects"][ok[-1]]
    t = P1.norm(name).strip()
    ids = [u for u, nm in U["names"].items() if P1.norm(nm).strip() == t and u in eff]
    if not ids:
        last = t.split()[-1] if t else ""
        ids = [u for u, nm in U["names"].items() if last and P1.norm(nm).strip().split()[-1:] == [last] and u in eff]
    if len(ids) != 1:
        return None, None
    return eff[ids[0]], U["names"][ids[0]]


@lru_cache(maxsize=4)
def _recal():
    p = HERE / "params/recal.json"
    return json.loads(p.read_text()) if p.exists() else {}


# ============================================================================================== main
def _prepare(game, as_of):
    """game -> (game for the score model, info, used, missing, unresolved, notes)."""
    info = norm_info(game)
    g = dict(game)
    f3x = {}  # inputs the frozen F3 rule was tested with (umpire, night, roof) even where p does not use them
    used, unresolved, notes = [], [], []
    comp = P1.resolve_comp(game.get("competition", "")) or "POOLED"
    mlb = comp == "MLB"
    # starting pitchers
    for key in ("starting pitchers",):
        for val in info.get(key, []):
            pairs = parse_pairs(val, game)
            for side, nm in pairs.items():
                k2 = "home_starter" if side == "HOME" else "away_starter"
                if USE["starters"] and not g.get(k2):
                    g[k2] = nm
            if pairs:
                used.append("starting pitchers")
            else:
                unresolved.append("starting pitchers (teams not recognised)")
    # weather / venue (MLB run factor)
    for key in ("weather", "venue"):
        for val in info.get(key, []):
            w = parse_weather(val)
            if key == "venue" and re.search(r"\bneutral\b", val, re.I):
                g["neutral"] = True
                used.append("venue")
            if not mlb or not w:
                continue
            if "temp_f" in w and USE["temp"]:
                g["temp_f"] = w["temp_f"]
            if "wind_out_mph" in w and USE["wind"]:
                g["wind_out_mph"], g["wind_in_mph"] = w["wind_out_mph"], w["wind_in_mph"]
            if "roof_closed" in w:
                f3x["roof_closed"] = w["roof_closed"]
                if USE["roof"]:
                    g["roof_closed"] = w["roof_closed"]
                if w["roof_closed"]:
                    # indoors: Retrosheet records closed-roof games at 72F with no wind; the model was trained so
                    g["temp_f"], g["wind_out_mph"], g["wind_in_mph"] = 72.0, 0.0, 0.0
                    notes.append("roof closed: indoor 72F, no wind")
            used.append(key)
    # umpire
    for val in info.get("umpire", []):
        if not mlb:
            continue
        eff, nm = umpire_effect(val, as_of)
        if eff is None:
            unresolved.append(f"umpire ('{val}' not found among recent MLB home-plate umpires)")
        else:
            f3x["umpire_effect_runs"] = eff
            if USE["umpire"]:
                g["umpire_effect_runs"] = eff
            used.append("umpire" if USE["umpire"] else "umpire (F3 watch rule only, not used in p)")
            notes.append(f"umpire {nm} {eff:+.2f} runs/game")
    # night from the start time and the home park's time zone
    st = _start(game)
    if mlb and st is not None:
        cs = P1.load_state(P1.snapshot_for(as_of))["comps"]["MLB"]
        h = P1.resolve_team(cs, game.get("home", ""))
        if h:
            loc = st.astimezone(timezone(timedelta(hours=PARK_UTC.get(h, -4))))
            f3x["night"] = loc.hour >= 17
            if USE["night"]:
                g["night"] = f3x["night"]
    for k in ("book", "lineups", "out", "rest", "notes"):
        if info.get(k):
            used.append(k + " (recorded, not used in p)")
    return g, info, used, unresolved, notes, comp, f3x


def _quotes(info, game, ctr_fam):
    allq, posted = {}, {}
    for src in ("close", "price", "opening"):
        allq[src], posted[src] = [], None
        for val in info.get(src, []):
            qs, pt = parse_quotes(val, game, src)
            allq[src] += qs
            posted[src] = posted[src] or pt
    return allq, posted


def _market_at(quotes, fam, side, line, raw_over):
    """No-vig probability of `side` at the request's `line` from a list of quotes of one source, or None.
    Totals quoted at another line are moved by the model's probability mass between the two lines."""
    other = {"HOME": "AWAY", "AWAY": "HOME", "OVER": "UNDER", "UNDER": "OVER"}[side]
    qs = [q for q in quotes if q["family"] == fam]
    if fam == "HANDICAP":
        qs = [q for q in qs if q["line"] is not None and line is not None and
              abs((q["line"] if q["side"] == side else -q["line"]) - line) < 1e-9]
    if not qs:
        return None
    if fam == "TOTAL":
        lines = sorted({q["line"] for q in qs}, key=lambda L: (abs(L - line), L))
        qs = [q for q in qs if q["line"] == lines[0]]
        qline = lines[0]
    own = next((q["dec"] for q in qs if q["side"] == side and q["dec"]), None)
    opp = next((q["dec"] for q in qs if q["side"] == other and q["dec"]), None)
    if own is None and opp is None:
        return None
    mp, _ = PM._market_p(own, opp)
    res = {"p": mp, "own": own, "opp": opp, "line": qline if fam == "TOTAL" else line, "moved": False}
    if fam == "TOTAL" and abs(qline - line) > 1e-9:
        po_q = mp if side == "OVER" else 1 - mp
        po = min(max(po_q + raw_over(line) - raw_over(qline), 0.01), 0.99)
        res["p"] = po if side == "OVER" else 1 - po
        res["moved"] = True
    return res


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    g, info, used, unresolved, notes, comp, f3x = _prepare(game, as_of)
    mlb = comp == "MLB"
    fit = "dev_2014_2022" if as_of is not None and str(as_of)[:10] < "2026-12-15" else PM.FIT
    allq, posted = _quotes(info, game, None)
    st = _start(game)
    bet_t = parse_time(info["bet time"][0]) if info.get("bet time") else None
    # opening-time inputs drop wind (the opening-time models were fitted without it)
    g_open = dict(g)
    g_open.pop("wind_out_mph", None), g_open.pop("wind_in_mph", None)
    rows_c = P2.predict(g, contracts, as_of)
    rows_o = P2.predict(g_open, contracts, as_of)
    _, _, _, J, mnotes = P2.joint(g, as_of)
    _, _, _, Jo, _ = P2.joint(g_open, as_of)
    g_f3 = {**g_open, **f3x}
    rows_f3 = P2.predict(g_f3, contracts, as_of) if mlb and allq["opening"] else rows_o
    Jf3 = P2.joint(g_f3, as_of)[3] if mlb and allq["opening"] else Jo
    k = np.arange(J.shape[0])
    tot = k[:, None] + k[None, :]
    mean_c, mean_o = float((J * tot).sum()), float((Jo * tot).sum())

    def raw_over(Jm):
        return lambda L: float((Jm * (tot > L)).sum())

    starters_ok = any(n.startswith(("home_starter=", "away_starter=")) for n in mnotes)
    if info.get("starting pitchers") and not starters_ok:
        unresolved.append("starting pitchers (no pitcher found in the ratings: rotation average used)")
    have = set(u.split(" (")[0] for u in used)
    if starters_ok:
        have.add("starting pitchers")
    else:
        have.discard("starting pitchers")
    has_price = any(allq[s] for s in ("price", "close", "opening"))
    if has_price:
        have.add("price")
    S_ = P1.load_state(P1.snapshot_for(as_of))
    has_sp = bool(S_["comps"].get(comp, {}).get("sp"))  # competitions with starter ratings (MLB, KBO, Triple-A, ...)
    missing = [k_ for k_ in REQUIRED if k_ not in have and (k_ != "starting pitchers" or has_sp)]
    rec = RECOMMENDED_MLB if mlb else ()
    missing_rec = [k_ for k_ in rec if k_ not in have and not info.get(k_)]
    quality = "MINIMAL" if missing else ("PARTIAL" if missing_rec else "FULL")
    out = []
    for rc, ro, rf in zip(rows_c, rows_o, rows_f3):
        r = dict(rc)
        fam, side = r.get("family"), r.get("side")
        if r.get("p") is None:
            r.update(bet="NO BET", info_used=sorted(set(used)), info_missing=missing + missing_rec, quality=quality)
            out.append(r)
            continue
        line = float(r["line"]) if str(r.get("line", "")).strip() not in ("", "None") else None
        # which price anchors p: Close > Price > Opening
        anchor, when, src = None, "c", None
        for s_ in ("close", "price", "opening"):
            a = _market_at(allq[s_], fam, side, line, raw_over(J if s_ != "opening" else Jo)) if allq[s_] else None
            if a is not None:
                anchor, src = a, s_
                break
        if src == "opening":
            when = "o"
        elif src == "price" and bet_t is not None and st is not None and (st - bet_t).total_seconds() / 3600 >= EARLY_BET_H:
            when = "o"
        rr = ro if when == "o" else rc
        push = float(rr.get("p_push") or 0.0)
        pm_dec = rr["p"] / max(1 - push, 1e-9)
        p_model_side = float(rc["p"])
        mp, assumed = (anchor["p"], False) if anchor else (0.5, True)
        basis_bits = []
        if not mlb:
            p_dec = pm_dec
            basis_bits.append(f"{comp}: score model only (no market-anchored fit outside MLB)")
        elif assumed and (fam != "TOTAL" or NO_PRICE["TOTAL"] != "blend_at_0.5"):
            how = NO_PRICE.get(fam, "model")
            rcl = _recal().get(fam, {})
            if how == "recal" and rcl.get("confirmed_on_test"):
                a_side = "HOME" if fam != "TOTAL" else "OVER"
                pa = pm_dec if side == a_side else 1 - pm_dec
                pa = 1 / (1 + math.exp(-(rcl["a"] + rcl["b"] * PM._logit(pa))))
                p_dec = pa if side == a_side else 1 - pa
                basis_bits.append(f"no {fam} price: score model recalibrated at the request's line "
                                  f"(logit p = {rcl['a']:.3f} + {rcl['b']:.3f} logit p_model; dev-fitted, test-confirmed)")
            else:
                p_dec = pm_dec
                basis_bits.append(f"no {fam} price: score model only (a line alone does not fix the market probability)")
        else:
            spec = PM.PARAMS["frozen_model"].get(f"{fam}|{when}") or PM.PARAMS["frozen_model"].get(f"{fam}|c")
            key = f"{fam}|{when}|{fit}" if f"{fam}|{when}|{fit}" in PM.PARAMS["fits"] else f"{fam}|c|{fit}"
            fitd = PM.PARAMS["fits"][key]
            if fam == "TOTAL":
                # opening-time market model: night (derived from the start time) is kept as in the frozen spec
                gw = ({**g_open, **({"night": f3x["night"]} if "night" in f3x else {})} if when == "o" else g)
                if assumed and NO_PRICE["TOTAL"] == "model":
                    p_dec = pm_dec
                else:
                    mo = mp if side == "OVER" else 1 - mp
                    po_model = pm_dec if side == "OVER" else 1 - pm_dec
                    x = PM._features(gw, when, line, mean_o if when == "o" else mean_c)
                    po = mo if spec == "market" else PM._apply(fitd, PM._logit(mo), PM._logit(po_model) - PM._logit(mo), x)
                    p_dec = po if side == "OVER" else 1 - po
            else:
                mh = mp if side == "HOME" else 1 - mp
                ph_model = pm_dec if side == "HOME" else 1 - pm_dec
                ph = mh if spec == "market" else PM._apply(fitd, PM._logit(mh), PM._logit(ph_model) - PM._logit(mh), {})
                p_dec = ph if side == "HOME" else 1 - ph
            basis_bits.append(f"MLB {fam} {'opening' if when == 'o' else 'closing'}-time market model {spec} "
                              f"(market_p {mp:.3f} from {src or 'no price: 0.5 at the request line'}"
                              f"{', moved from line ' + str(anchor['line']) if anchor and anchor['moved'] else ''}; "
                              f"score model {pm_dec:.3f})")
        p = min(max(p_dec * (1 - push), 1e-6), 1 - 1e-6)
        # expected return at the price the bet would be taken at
        bet_q = _market_at(allq["price"], fam, side, line, raw_over(J)) if allq["price"] else None
        if bet_q is None and allq["opening"]:
            bet_q = _market_at(allq["opening"], fam, side, line, raw_over(Jo))
        dec = (bet_q["own"] if bet_q and bet_q["own"] and not bet_q["moved"] else None)
        ev = p * (dec or PM._dec(PM.STD_PRICE)) + push - 1
        # bet rule: F3 (WATCH only)
        bet, why = "NO BET", "no rule that passed its frozen test applies"
        if mlb and fam == "TOTAL" and allq["opening"]:
            oq = _market_at(allq["opening"], "TOTAL", side, line, raw_over(Jf3))
            pt = posted["opening"]
            if oq is None or oq["own"] is None or oq["moved"]:
                why = "F3 needs an opening price for this side at the request's line"
            elif "starting pitchers" in missing:
                why = "F3 was tested with the starting pitchers known: give 'Starting pitchers'"
            elif bet_t is not None and pt is not None and (bet_t - pt).total_seconds() / 3600 > OPEN_WINDOW_H:
                why = f"F3 needs the opening price; the bet time is more than {OPEN_WINDOW_H:.0f} h after it was posted"
            else:
                om = PM.PARAMS["fits"][f"TOTAL|o|opener_move|{fit}"]
                push_o = float(rf.get("p_push") or 0.0)
                po_model = (rf["p"] / max(1 - push_o, 1e-9))
                po_model = po_model if side == "OVER" else 1 - po_model
                mo = oq["p"] if side == "OVER" else 1 - oq["p"]
                lm = PM._logit(mo)
                x = PM._features(g_f3, "o", line, float((Jf3 * tot).sum()))
                xv = [1.0, PM._logit(po_model) - lm, lm, x["temp"], x["dome"], x["night"], x["umpire"],
                      x["bullpen_fatigue"], x["line_minus_8.5"], x["april"]]
                pc = PM._sig(lm + sum(b * v for b, v in zip(om["coef"], xv)))
                pcs = pc if side == "OVER" else 1 - pc
                ev3 = pcs * (1 - push_o) * oq["own"] + push_o - 1
                r["p_close_hat"], r["f3_ev"] = pcs, ev3
                if ev3 >= 0.02:
                    bet = f"{F3_STATUS}: {F3_TEXT}"
                    why = (f"F3 fires: predicted closing P {pcs:.3f}, EV {ev3:+.3f} at the opening price "
                           f"{oq['own']:.2f}; WATCH only, never a bet")
                else:
                    why = f"F3 does not fire (EV {ev3:+.3f} at the opening price < +0.02)"
        if missing:
            why += f"; REQUIRED information missing: {', '.join(missing)}"
        r.update(p=p, p_push=push, p_model=p_model_side, market_p=mp, market_p_assumed=assumed,
                 market_source=src or "assumed 0.5 at the request line", price_time="open" if when == "o" else "close",
                 ev=ev, ev_price=dec, info_used=sorted(set(used)), info_missing=missing + missing_rec,
                 info_unresolved=unresolved, quality=quality, bet=bet,
                 basis=f"best[{quality}] " + "; ".join(basis_bits) + f"; bet: {why}; "
                       + ("; ".join(notes) + "; " if notes else "") + rc["basis"])
        out.append(r)
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[3]))
    from ml.one_chat_ops import contracts_for, parse_message

    msg = Path(sys.argv[1]).read_text(encoding="utf8") if len(sys.argv) > 1 else sys.stdin.read()
    gm = parse_message(msg)
    for r in predict(gm, contracts_for(gm)):
        print(r["family"], r["side"], r.get("line"), round(r["p"], 4), round(r["p_push"], 4), round(r["market_p"], 3),
              r["quality"], r["bet"], "|", r["basis"][:200])
