"""Best Australian rules (AFL, AFLW) predictor for the owner's request format, with information lines (REQ-v7).
Research only, 18 December 2026. Committed files only.

    from predict_best import predict
    game = ml.one_chat_ops.parse_message(text); contracts = ml.one_chat_ops.contracts_for(game)
    rows = predict(game, contracts)          # reads game["info"] (Price, Opening, Close, Venue, Weather, Out, Lineups, ...)

What it combines (each piece kept only where out-of-time validation says it helps; see REQUIREMENTS.md and
results/best_*.csv):
  1. Score model (../predict.py "boost": attack/defence ratings + ridge + GBM, simulated integer scores). Its own
     probability is returned as p_model. A Venue line sets the ground (travel and ground-familiarity edge, validated in
     the base model's walk-forward); without one the home club's usual ground is assumed.
  2. Market anchor (../market/predict_market.py): the market's own probability at the request's line is the centre of a
     logistic ladder. Market centre, best first: Close > Price > Opening (each "side line @ odds"; two-sided quotes are
     de-margined, a one-sided quote loses an assumed 4.5% bookmaker margin, 0% on an exchange); without any of them the
     request's line is read as the market's 50% point (market_p_assumed=True).
  3. Residual: per competition and market, the development-years choice (results/best_choice.csv): AFL handicap = the R1p
     shift 0.29 x (model - market median); AFLW handicap and both totals = the market alone.
  4. Information that did NOT improve out-of-time accuracy (team selection strength, weather, rest, umpires) is read,
     reported in info_used and basis, and never changes p.
Bet field: "NO BET" always (no rule passed its frozen test). The AFLW home-side handicap hypothesis (post hoc) is shown
as "WATCH: ..." on that side only; it is never a bet.

Each returned contract row adds: p, p_push, p_model, market_p, market_p_assumed, info_used, info_missing, quality, bet,
basis. p + p_push + p(other side) = 1.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
for _p in (SPORT, os.path.join(SPORT, "market")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import predict as P  # noqa: E402
import predict_market as PM  # noqa: E402

BEST_PARAMS = os.path.join(HERE, "params", "best_params.json")
PLAYER_VALUES = os.path.join(HERE, "params", "player_values_2026_12_15.csv")
_C: dict = {}

# Same ground under its different names (table names first: afltables for AFL, the AFL API for AFLW).
VENUE_GROUPS = [
    ("VIC", ["M.C.G.", "MCG", "Melbourne Cricket Ground"]),
    ("VIC", ["Docklands", "Marvel Stadium", "Etihad Stadium", "Docklands Stadium", "Telstra Dome"]),
    ("NSW", ["S.C.G.", "SCG", "Sydney Cricket Ground"]),
    ("VIC", ["Kardinia Park", "GMHBA Stadium", "Simonds Stadium"]),
    ("QLD", ["Carrara", "People First Stadium", "Heritage Bank Stadium", "Metricon Stadium"]),
    ("WA", ["Perth Stadium", "Optus Stadium"]),
    ("WA", ["Subiaco", "Domain Stadium"]),
    ("NSW", ["Sydney Showground", "ENGIE Stadium", "GIANTS Stadium", "Giants Stadium"]),
    ("TAS", ["York Park", "UTAS Stadium", "University of Tasmania Stadium"]),
    ("TAS", ["Bellerive Oval", "Blundstone Arena", "Ninja Stadium"]),
    ("ACT", ["Manuka Oval", "Corroboree Group Oval Manuka"]),
    ("NT", ["Marrara Oval", "TIO Stadium"]),
    ("NT", ["Traeger Park", "TIO Traeger Park"]),
    ("VIC", ["Eureka Stadium", "Mars Stadium"]),
    ("NSW", ["Stadium Australia", "Accor Stadium"]),
    ("QLD", ["Cazaly's Stadium", "Cazalys Stadium"]),
    ("QLD", ["Gabba", "The Gabba", "Brisbane Cricket Ground"]),
    ("SA", ["Adelaide Oval"]),
    ("SA", ["Norwood Oval"]),
    ("SA", ["Barossa Park"]),
    ("CHN", ["Jiangwan Stadium", "Adelaide Arena at Jiangwan Stadium"]),
    ("VIC", ["IKON Park", "Princes Park"]),
    ("VIC", ["Mission Whitten Oval", "Whitten Oval"]),
    ("VIC", ["RSEA Park", "Moorabbin Oval"]),
    ("QLD", ["Brighton Homes Arena", "Springfield Central Stadium"]),
    ("WA", ["Mineral Resources Park", "Lathlain Park"]),
    ("WA", ["Fremantle Oval", "Fremantle Community Bank Oval"]),
    ("SA", ["Alberton Oval"]), ("NSW", ["Henson Park"]), ("VIC", ["Casey Fields"]), ("VIC", ["Swinburne Centre"]),
    ("VIC", ["Arden Street Oval"]), ("NSW", ["Blacktown ISP", "Blacktown International Sportspark"]),
]
ROOFED = {"Docklands"}
INFO_KEYS = ("price", "prices", "opening", "open", "close", "bet time", "book", "venue", "weather", "out", "injuries",
             "lineups", "lineup", "rest", "referee", "umpire", "notes")


def load() -> dict:
    if "b" not in _C:
        _C["b"] = json.load(open(BEST_PARAMS, encoding="utf8"))
    return _C["b"]


# ------------------------------------------------------------------------------------------------ parsing
def _odds(tok: str) -> float | None:
    tok = tok.strip().replace("−", "-")
    m = re.match(r"^([+-]?\d+(?:\.\d+)?)", tok)
    if not m:
        return None
    v = float(m.group(1))
    if (tok.startswith("+") or tok.startswith("-")) and abs(v) >= 100:      # American
        return 1 + (v / 100 if v > 0 else 100 / abs(v))
    return v if v > 1.0 else None


def _which_team(text: str, game: dict) -> str | None:
    t = P.team_name(text)
    h, a = P.team_name(game.get("home", "")), P.team_name(game.get("away", ""))
    if t is not None and t in (h, a):
        return "HOME" if t == h else "AWAY"
    low = text.lower().strip()
    for side, name in (("HOME", game.get("home", "")), ("AWAY", game.get("away", ""))):
        words = [w for w in re.split(r"\W+", str(name).lower()) if len(w) >= 3]
        if low and (low in str(name).lower() or any(w in low for w in words)):
            return side
    return None


def parse_quotes(values: list[str], game: dict) -> list[dict]:
    """'Collingwood -12.5 @ 1.91; Over 165.5 @ 1.90; Carlton ML @ 2.40' -> [{family, side, line, dec}]."""
    out = []
    for v in values or []:
        v = re.sub(r"\(.*?\)", "", v)
        for part in re.split(r"[;,]\s*(?=[A-Za-z])|;", v):
            if "@" not in part:
                continue
            lhs, rhs = part.rsplit("@", 1)
            dec = _odds(rhs)
            if dec is None:
                continue
            lhs = lhs.strip().replace("−", "-")
            m = re.match(r"^(over|under)\s+(\d+(?:\.\d+)?)", lhs, re.I)
            if m:
                out.append(dict(family="TOTAL", side=m.group(1).upper(), line=float(m.group(2)), dec=dec))
                continue
            m = re.match(r"^(.*?)\s*([+-]\d+(?:\.\d+)?)\s*$", lhs)
            name, line = (m.group(1), float(m.group(2))) if m else (re.sub(r"\b(ML|H2H|win|to win|head to head)\b", "", lhs, flags=re.I), None)
            side = _which_team(name, game)
            if side is None:
                continue
            out.append(dict(family="HANDICAP" if line is not None else "WINNER", side=side, line=line, dec=dec))
    return out


def parse_weather(values: list[str]) -> dict:
    s = " ".join(values or []).lower()
    w = {}
    m = re.search(r"(-?\d+(?:\.\d+)?)\s*°?\s*c\b", s)
    if m:
        w["temp_c"] = float(m.group(1))
    m = re.search(r"wind\D{0,12}(\d+(?:\.\d+)?)\s*(km/?h|kph|mph|m/s)?", s)
    if m:
        f = {"mph": 1.609, "m/s": 3.6}.get(m.group(2) or "", 1.0)
        w["wind_kmh"] = float(m.group(1)) * f
    m = re.search(r"rain\D{0,8}(\d+(?:\.\d+)?)\s*mm|(\d+(?:\.\d+)?)\s*mm", s)
    if m:
        w["rain_mm"] = float(m.group(1) or m.group(2))
    elif re.search(r"\b(no rain|dry|fine|sunny|clear)\b", s):
        w["rain_mm"] = 0.0
    elif re.search(r"\b(heavy rain|storm|downpour)\b", s):
        w["rain_mm"] = 5.0
    elif re.search(r"\b(rain|showers|wet|drizzle)\b", s):
        w["rain_mm"] = 1.5
    return w


def parse_people(values: list[str], game: dict) -> dict:
    """'Collingwood: A, B; Carlton: none' -> {'HOME': [...], 'AWAY': [...]}"""
    out: dict = {}
    for v in values or []:
        for part in v.split(";"):
            if ":" not in part:
                continue
            team, names = part.split(":", 1)
            side = _which_team(team, game)
            if side is None:
                continue
            lst = [n.strip() for n in names.split(",") if n.strip() and n.strip().lower() not in ("none", "nil", "-")]
            out.setdefault(side, []).extend(lst)
    return out


def resolve_venue(text: str, fit: dict, comp: str) -> tuple[str | None, str | None, bool]:
    neutral = "neutral" in text.lower()
    name = re.sub(r"\(.*?\)", "", text).strip().strip(",").strip()
    if not name:
        return None, None, neutral
    keys = set()
    for t in fit["comps"][comp]["familiarity"].values():
        keys |= set(t)
    for state, names in VENUE_GROUPS:
        if any(name.lower() == n.lower() for n in names):
            known = [n for n in names if n in keys]
            return (known[0] if known else names[0]), state, neutral
    return name, None, neutral


# ------------------------------------------------------------------------------------------------ selection (diagnostic)
def selection_note(people: dict, mode: str, game: dict) -> tuple[str, float | None]:
    """Unvalidated: the change in summed player value implied by Out/Lineups, as an estimated margin shift. Not applied."""
    if not os.path.exists(PLAYER_VALUES):
        return "", None
    import csv
    if "pv" not in _C:
        _C["pv"] = list(csv.DictReader(open(PLAYER_VALUES, encoding="utf8")))
    pv = _C["pv"]
    b = load()["selection"]
    shift = 0.0
    found = []
    for side, names in people.items():
        team = P.team_name(game.get("home" if side == "HOME" else "away", ""))
        for n in names:
            low = n.lower().strip()
            cand = [r for r in pv if r["team"] == team and (r["player"].lower() == low or r["player"].lower().endswith(" " + low))]
            if len(cand) == 1:
                v = float(cand[0]["value"]) - b["replacement"]
                sgn = (-1 if mode == "out" else 0) * (1 if side == "HOME" else -1)
                shift += sgn * v * b["coef_margin_per_value"]
                found.append(f"{cand[0]['player']} ({team}, value {float(cand[0]['value']):.0f})")
    if mode != "out" or not found:
        return (f"{mode} listed ({sum(len(v) for v in people.values())} names)", None)
    return f"out: {', '.join(found)}", shift


# ------------------------------------------------------------------------------------------------ predict
def _ladder_point(q: dict, quotes: list[dict], book: str) -> tuple[float, float]:
    """(x_up, p_up) for a quote: the up side is HOME margin > x (HANDICAP) / total > x (TOTAL)."""
    other = {"HOME": "AWAY", "AWAY": "HOME", "OVER": "UNDER", "UNDER": "OVER"}[q["side"]]
    if q["family"] == "TOTAL":
        x_up = q["line"]
    else:
        x_up = -q["line"] if q["side"] == "HOME" else q["line"]
    twin = [o for o in quotes if o["family"] == q["family"] and o["side"] == other and
            (q["family"] == "TOTAL" and o["line"] == q["line"] or q["family"] != "TOTAL" and o["line"] == -q["line"])]
    if twin:
        i, j = 1 / q["dec"], 1 / twin[0]["dec"]
        p_side = i / (i + j)
    else:
        margin = 0.0 if "betfair" in book.lower() or "exchange" in book.lower() else 0.045
        p_side = min(max((1 / q["dec"]) / (1 + margin), 0.01), 0.99)
    up = q["side"] in ("HOME", "OVER")
    return x_up, (p_side if up else 1 - p_side)


def predict(game: dict, contracts: list[dict], as_of: str | None = None, history=None, draws: int = 100_000) -> list[dict]:
    bp = load()
    mp = PM.load()
    info = {k.lower(): v for k, v in (game.get("info") or {}).items()}
    used: list[str] = []
    notes: list[str] = []
    fit, _ = P._fit_for(as_of, history)
    comp = P.competition(game.get("competition", ""))
    comp_fit = comp if comp in fit["comps"] else "AFL"
    ck = "AFLW" if comp_fit == "AFLW" else "AFL"
    g = dict(game)

    # ---- venue (validated: travel + ground familiarity in the base model)
    vtext = " ".join(info.get("venue", []))
    venue, vstate, roofed = None, None, False
    if vtext:
        venue, vstate, neutral = resolve_venue(vtext, fit, comp_fit)
        g["venue"], g["venue_state"] = venue, vstate
        g["neutral"] = bool(game.get("neutral")) or neutral
        roofed = venue in ROOFED
        used.append("venue")
    # ---- score model
    base = P.predict(g, contracts, as_of=as_of, history=history, draws=draws)
    home, away = P.team_name(g.get("home", "")), P.team_name(g.get("away", ""))
    start = g.get("scheduled_start") or as_of or fit["as_of"]
    day = date.fromisoformat(str(start)[:10]).toordinal()
    text = (str(g.get("competition", "")) + " " + str(g.get("stage", ""))).lower()
    final = bool(g.get("final")) or "final" in text
    fnotes: list[str] = []
    row = P._features(fit, comp_fit, home, away, day, final, bool(g.get("neutral")), g.get("venue"), g.get("venue_state"), fnotes)
    mu_m, mu_t = (float(v) for v in P.project(fit, comp_fit, row))
    if vtext:
        fnotes = [f"venue {venue} ({vstate or 'state from the home club'}) from the Venue line" if n.startswith("venue assumed") else n
                  for n in fnotes]

    # ---- market quotes
    book = " ".join(info.get("book", []))
    if book:
        used.append("book")
    src_quotes = {}
    for key, src in (("close", "close"), ("price", "price"), ("prices", "price"), ("opening", "opening"), ("open", "opening")):
        if info.get(key):
            q = parse_quotes(info[key], g)
            if q:
                src_quotes.setdefault(src, []).extend(q)
                used.append(key)
    # ---- information that is read but does not change p (not validated out of time)
    w = parse_weather(info.get("weather", []))
    if info.get("weather"):
        used.append("weather")
        wn = ", ".join(f"{k} {v:g}" for k, v in w.items()) or "unparsed"
        notes.append(f"weather read ({wn}{'; roofed ground' if roofed else ''}): not applied to p "
                     f"({bp['weather']['summary']})")
    sel_shift = None
    for key, mode in (("out", "out"), ("injuries", "out"), ("lineups", "lineups"), ("lineup", "lineups")):
        if info.get(key):
            used.append(key)
            note, s = selection_note(parse_people(info[key], g), mode, g)
            if s is not None:
                sel_shift = (sel_shift or 0.0) + s
                notes.append(f"{note}: unvalidated estimate {s:+.1f} pts home margin, NOT applied ({bp['selection']['summary']})")
            elif note:
                notes.append(f"{note}: recorded, not applied ({bp['selection']['summary']})")
    for key in ("rest", "referee", "umpire", "bet time", "notes"):
        if info.get(key):
            used.append(key)
    if info.get("rest"):
        notes.append("rest read: not applied (base-model rest effect ~0.2 pts/day; schedule rest is used)")
    if info.get("referee") or info.get("umpire"):
        notes.append("umpires read: not applied (no measured effect)")

    # ---- market centre per family
    def centre(fam: str):
        for src in ("close", "price", "opening"):
            qs = [q for q in src_quotes.get(src, []) if q["family"] == fam]
            if qs:
                bfam = mp["slope"][f"{ck}|{'TOTAL' if fam == 'TOTAL' else 'HANDICAP'}"]
                if fam == "WINNER":
                    pts = []
                    for q in qs:
                        twin = [o for o in qs if o["side"] != q["side"]]
                        p_side = (1 / q["dec"]) / ((1 / q["dec"]) + (1 / twin[0]["dec"])) if twin else (1 / q["dec"]) / 1.045
                        pts.append(PM._logit(p_side if q["side"] == "HOME" else 1 - p_side))
                    return sum(pts) / len(pts), bfam, src
                aa = []
                for q in qs:
                    x_up, p_up = _ladder_point(q, qs, book)
                    aa.append(PM._logit(p_up) - bfam * x_up)
                return sum(aa) / len(aa), bfam, src
        return None

    cen = {f: centre(f) for f in ("HANDICAP", "TOTAL", "WINNER")}

    # ---- score model + validated weather correction of the expected total (p_model_info; never p)
    info_rows = base
    wcorr = 0.0
    if info.get("weather") or roofed:
        wp = bp["weather"]
        rain = 0.0 if roofed else math.log1p(w["rain_mm"]) if "rain_mm" in w else wp["impute"]["rain_log1p_mean_outdoor"]
        wind = 0.0 if roofed else w.get("wind_kmh", wp["impute"]["wind_mean_outdoor"])
        cf = wp["coef"]
        wcorr = cf["intercept"] + cf["rain"] * rain * mu_t / 100 + cf["wind"] * wind * mu_t / 1000
        shifted = [dict(c, line=str(float(c["line"]) - wcorr)) if c.get("family") == "TOTAL" else c for c in contracts]
        info_rows = P.predict(g, shifted, as_of=as_of, history=history, draws=draws)
        notes.append(f"score model total corrected {wcorr:+.1f} pts for weather (validated for the score model only)")
    present = set(used)
    req_keys = [k for k, lv in bp["levels"].items() if lv == "REQUIRED"]
    rec_keys = [k for k, lv in bp["levels"].items() if lv == "RECOMMENDED"]

    def has(k):
        alts = {"price": ("price", "prices", "close"), "lineups/out": ("lineups", "lineup", "out", "injuries"),
                "weather": ("weather",), "venue": ("venue",), "bet time": ("bet time",)}.get(k, (k,))
        return any(a in present for a in alts) or (k == "weather" and roofed)

    missing = [k for k in req_keys + rec_keys if not has(k)]
    quality = "FULL" if not missing else ("PARTIAL" if all(has(k) for k in req_keys) or len(present - {"notes"}) >= 2 else "MINIMAL")

    out = []
    for c, r0 in zip(contracts, base):
        fam, side = c.get("family"), c.get("side")
        r = dict(c)
        pm_ = r0.get("p")
        if pm_ is not None and r0.get("p_push") is not None and r0["p_push"] < 1:
            pm_ = r0["p"] / (1 - r0["p_push"])
        r["p_model"] = pm_
        ri = info_rows[contracts.index(c)] if info_rows is not base else r0
        r["p_model_info"] = (ri["p"] / (1 - ri["p_push"]) if ri.get("p") is not None and ri.get("p_push") is not None and ri["p_push"] < 1
                             else ri.get("p"))
        r.update(info_used=sorted(set(used)), info_missing=missing, quality=quality)
        if fam not in ("HANDICAP", "TOTAL", "WINNER") or r0.get("p") is None:
            out.append(dict(r, p=None, p_push=None, market_p=None, market_p_assumed=True, bet="NO BET",
                            basis=f"family {fam} not priced"))
            continue
        line = float(c["line"]) if str(c.get("line", "")).strip() not in ("", "None") else 0.0
        mkey = "TOTAL" if fam == "TOTAL" else "HANDICAP"
        b = mp["slope"][f"{ck}|{mkey}"]
        if fam == "TOTAL":
            x_up, up_side, proj = line, "OVER", mu_t
        else:
            x_up, up_side, proj = (0.0 if fam == "WINNER" else (-line if side == "HOME" else line)), "HOME", mu_m
        assumed = False
        if fam == "WINNER" and cen["WINNER"]:
            a, src = cen["WINNER"][0], cen["WINNER"][2]
            a = a - b * 0.0
            # a WINNER price gives P(margin > 0): ladder through x = 0
            mnote = f"head-to-head {src} quote(s) de-margined"
        elif cen[mkey]:
            a, _, src = cen[mkey]
            mnote = f"market centre from {src} quote(s)" + (" (later than the request's price)" if src == "close" else "")
        elif fam != "WINNER":
            a, src, assumed = -b * x_up, "request line", True
            mnote = "no price given: the request's line read as the market's 50% point (market_p assumed)"
        elif cen["HANDICAP"]:
            a, src = cen["HANDICAP"][0], "handicap quotes"
            mnote = "WINNER: market median margin from the handicap quotes"
        else:
            hc = [cc for cc in contracts if cc.get("family") == "HANDICAP"]
            if hc:
                L = float(hc[0]["line"])
                xh = -L if hc[0].get("side") == "HOME" else L
                a, src, assumed = -b * xh, "request handicap line", True
                mnote = "WINNER: market median margin = the request's handicap line (assumed 50% point)"
            else:
                out.append(dict(r, p=r0["p"], p_push=r0["p_push"], market_p=None, market_p_assumed=True, bet="NO BET",
                                basis="no market line or price: score model only; " + r0["basis"]))
                continue
        med = -a / b
        dep = bp["deploy"][f"{ck}|{mkey}"]
        if dep == "R1p":
            s = PM._shift(mp["deploy"]["HANDICAP"]["params"], proj - med)
            rnote = f"residual R1p shift {s:+.2f} pts = f(model {proj:+.1f} - market median {med:+.1f})"
        else:
            s = 0.0
            rnote = "no residual (development years: the market alone was at least as good)"
        integer = abs(x_up - round(x_up)) < 1e-9
        up, push, dn = PM._side_probs(a - b * s, b, x_up, integer)
        mup, mpush, mdn = PM._side_probs(a, b, x_up, integer)
        if fam == "WINNER" and final:
            up, dn, push = up / (up + dn), dn / (up + dn), 0.0
            mup, mdn = mup / (mup + mdn), mdn / (mup + mdn)
        p = up if side == up_side else dn
        mkp = (mup if side == up_side else mdn) / max(mup + mdn, 1e-12)
        bet, bnote = "NO BET", "no rule passed its frozen test (REPORT_MARKET.md: all 6 frozen rules lost on 2024-09..2026-12)"
        wr = bp["watch"]
        if ck == "AFLW" and fam == "HANDICAP" and side == "HOME":
            bet = f"WATCH: {wr['name']}"
            bnote = wr["note"]
        r.update(p=float(min(max(p, 1e-6), 1 - 1e-6)), p_push=float(push), market_p=float(mkp), market_p_assumed=assumed, bet=bet,
                 basis=(f"best v1 ({ck} {fam}): {mnote}; ladder slope {b:.4f}/pt; {rnote}; score model alone p={pm_:.3f} "
                        f"(projected margin {mu_m:+.1f}, total {mu_t:.1f}); quality {quality}"
                        + (f", missing {', '.join(missing)}" if missing else "") + f"; {bet}: {bnote}"
                        + ("; " + "; ".join(dict.fromkeys(notes)) if notes else "")
                        + ("; " + "; ".join(dict.fromkeys(fnotes)) if fnotes else "")))
        out.append(r)
    return out


if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(SPORT, "../../..")))
    from ml.one_chat_ops import contracts_for, parse_message
    msg = "" if sys.stdin.isatty() else sys.stdin.read()
    if not msg.strip():
        msg = ("Upcoming Australian Rules Game: Collingwood vs Carlton, AFL,\n"
               "Estimated Game Time Start: 20 March 2027, 7:40 PM AEDT (can be delayed so continue the process as normal)\n\n"
               "Collingwood -12.5\nCarlton +12.5\nCombined Total: Over/Under 165.5 Points\n")
    gm = parse_message(msg)
    for rr in predict(gm, contracts_for(gm)):
        print(rr["label"], rr["family"], rr["side"], rr["line"], round(rr["p"], 4), round(rr["p_push"], 4), "market",
              round(rr["market_p"], 3) if rr["market_p"] is not None else None, "model", round(rr["p_model"], 3), rr["quality"],
              rr["bet"], "|", rr["basis"])
