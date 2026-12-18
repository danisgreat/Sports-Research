"""Best rugby league model (18 December 2026): score model + market anchor + request information.

    from research.model_boost_2026_12_17.rugby_league.best.predict_best import predict
    rows = predict(game, contracts)       # game, contracts = ml.one_chat_ops.parse_message / contracts_for

What it combines (each piece kept only where validate_best.py showed it helps out of time; see REQUIREMENTS.md):
  1. The score model (../predict.py): walk-forward rating blend, discrete margin distribution with score "lumps",
     total implied by the margin. Gives p_model and the SHAPE of the outcome distribution.
  2. The market (Price / Close / Opening lines in game["info"]): the de-margined price fixes where the distribution
     sits ("market-implied distribution": the score model's shape moved so that it reproduces the price at the
     quoted line). Then any line of the same game (alternate handicap or total, or head to head from a handicap
     price) is read off that distribution. Betfair NRL/NRLW 2021-2026: the market beat every model at its own line.
  3. With no price: the request's own line is taken as the market's 50:50 line (market_p_assumed=True). On the
     Betfair test years 0.5 at the market's line beat the score model and every blend of the two for handicap and
     total; head to head is read off the distribution centred on the request's handicap line.
  4. Information lines (game["info"], REQ-v7): Venue (neutral) and Round (finals) change the home edge in the score
     model; team lists (Lineups / Out) change p_model only if validate_best.py found an out-of-time gain (params);
     the rest are recorded and listed in info_used/info_missing but never change p.

Each contract row gets: p, p_push, p_model, market_p, market_p_assumed, info_used, info_missing, quality, bet, basis.
bet is "NO BET" unless a frozen rule passed its test (none has for rugby league) - rules that came close give
"WATCH: <rule>" and never "BET".
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import math
import re
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_cache: dict = {}

FIRST = {"HANDICAP": "HOME", "TOTAL": "OVER", "WINNER": "HOME"}
SECOND = {"HANDICAP": "AWAY", "TOTAL": "UNDER", "WINNER": "AWAY"}
REQUIRED = ["price"]
RECOMMENDED = ["lineups", "out", "opening", "book", "bet time"]
EXCHANGES = re.compile(r"betfair|exchange|smarkets|matchbook|betdaq", re.I)
ASSUMED_OVERROUND = 1.045          # two-way bookmaker market at 1.91 / 1.91 when only one side's price is given


# ------------------------------------------------------------------ loading
def _base():
    if "base" not in _cache:
        spec = importlib.util.spec_from_file_location("rl_predict_base_best", HERE.parent / "predict.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _cache["base"] = m
    return _cache["base"]


def params() -> dict:
    if "par" not in _cache:
        p = HERE / "params_best.json"
        _cache["par"] = json.loads(p.read_text()) if p.exists() else {}
    return _cache["par"]


# ------------------------------------------------------------------ distribution helpers (shared with validate_best)
def side_prob(P: np.ndarray, grid: np.ndarray, fam: str, side: str, line: float):
    """(P(side wins), P(push)) from a margin pmf (HANDICAP/WINNER, home margin) or a total pmf (TOTAL)."""
    if fam in ("HANDICAP", "WINNER"):
        L = 0.0 if fam == "WINNER" else line
        x = grid + L if side == "HOME" else -grid + L
        return float(P[x > 0].sum()), float(P[x == 0].sum())
    if side == "OVER":
        return float(P[grid > line].sum()), float(P[grid == line].sum())
    return float(P[grid < line].sum()), float(P[grid == line].sum())


def decided(P, grid, fam, side, line):
    w, push = side_prob(P, grid, fam, side, line)
    return w / max(1.0 - push, 1e-12)


def implied_mu(dist, grid, fam, line, q_first, lo, hi, iters=40):
    """mu such that dist(mu) gives the first side (home / over) probability q_first at `line` (pushes removed).
    dist(mu) -> pmf over grid; the probability rises with mu."""
    q_first = min(max(q_first, 1e-4), 1 - 1e-4)
    side = FIRST[fam]
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if decided(dist(mid), grid, fam, side, line) < q_first:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def devig(odds_a, odds_b=None, exchange=False):
    """De-margined probability of side a. With one price, a typical overround is assumed (none on an exchange)."""
    qa = 1.0 / odds_a
    if odds_b:
        qb = 1.0 / odds_b
        return qa / (qa + qb), False
    return min(qa / (1.0 if exchange else ASSUMED_OVERROUND), 0.999), True


def _logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _sig(x):
    return 1.0 / (1.0 + math.exp(-x))


# ------------------------------------------------------------------ request information
def _odds(text: str):
    t = text.strip().replace("−", "-")
    m = re.match(r"^([+\-]?\d+(?:\.\d+)?)", t)
    if not m:
        return None
    v = float(m.group(1))
    if t.startswith(("+", "-")) or abs(v) >= 100:          # American
        if abs(v) < 100:
            return None
        return 1 + (v / 100 if v > 0 else 100 / abs(v))
    return v if v > 1 else None


def _which(name: str, home: str, away: str):
    from ml.one_chat_ops import _side
    try:
        return _side(name, home, away)
    except Exception:
        return None


def parse_quotes(values: list[str], home: str, away: str, source: str) -> list[dict]:
    """'Spurs -2.5 @ 1.91; Raptors +2.5 @ 1.91', 'Over 41.5 @ 1.87', 'Australia ML @ 1.50', 'Australia @ -200'."""
    out = []
    for v in values:
        posted = None
        pm = re.search(r"\(posted\s+([^)]*)\)", v, re.I)
        if pm:
            posted = pm.group(1).strip()
        v = re.sub(r"\([^)]*\)", "", v)
        for item in re.split(r";", v):
            if "@" not in item:
                continue
            sel, od = item.rsplit("@", 1)
            odds = _odds(od)
            sel = sel.strip().rstrip(",")
            if odds is None or not sel:
                continue
            m = re.match(r"^(over|under)\s+(\d+(?:\.\d+)?)", sel, re.I)
            if m:
                out.append(dict(source=source, family="TOTAL", side=m.group(1).upper(), line=float(m.group(2)),
                                odds=odds, posted=posted))
                continue
            m = re.match(r"^(.*?)\s*([+\-−]\d+(?:\.\d+)?)\s*$", sel)
            if m and m.group(1):
                side = _which(m.group(1), home, away)
                if side:
                    out.append(dict(source=source, family="HANDICAP", side=side,
                                    line=float(m.group(2).replace("−", "-")), odds=odds, posted=posted))
                continue
            name = re.sub(r"\b(ml|h2h|head to head|to win|win|moneyline)\b", "", sel, flags=re.I).strip()
            side = _which(name, home, away)
            if side:
                out.append(dict(source=source, family="WINNER", side=side, line=0.0, odds=odds, posted=posted))
    return out


def market_points(quotes: list[dict], exchange: bool) -> dict:
    """Per family: the best quote as (line in first-side terms, P(first side | no push), one_sided flag, source).
    Two prices on the two sides of one line are de-margined; a single price uses the assumed overround."""
    out = {}
    for fam in ("HANDICAP", "TOTAL", "WINNER"):
        q = [x for x in quotes if x["family"] == fam]
        if not q:
            continue
        cands = []
        for a in q:
            # first-side line: HOME's handicap; an AWAY quote at +L is HOME at -L
            la = a["line"] if (fam != "HANDICAP" or a["side"] == "HOME") else -a["line"]
            other = [b for b in q if b is not a and b["side"] != a["side"] and
                     abs((b["line"] if (fam != "HANDICAP" or b["side"] == "HOME") else -b["line"]) - la) < 1e-9]
            p, one = devig(a["odds"], other[0]["odds"] if other else None, exchange)
            pf = p if a["side"] == FIRST[fam] else 1 - p
            cands.append((0 if other else 1, abs(pf - 0.5), la, pf, one))
        cands.sort()
        _, _, line, pf, one = cands[0]
        out[fam] = dict(line=line, p_first=pf, one_sided=one, source=q[0]["source"], posted=q[0].get("posted"))
    return out


def parse_info(game: dict) -> dict:
    info = {k.lower(): v for k, v in (game.get("info") or {}).items()}
    home, away = game.get("home", ""), game.get("away", "")
    book = " ".join(info.get("book", []))
    exchange = bool(EXCHANGES.search(book))
    res = dict(raw=info, exchange=exchange, quotes={})
    for key, src in (("close", "close"), ("price", "price"), ("prices", "price"), ("opening", "opening"),
                     ("open", "opening")):
        if key in info:
            res["quotes"].setdefault(src, []).extend(parse_quotes(info[key], home, away, src))
    venue = " ".join(info.get("venue", []))
    res["neutral"] = bool(game.get("neutral")) or bool(re.search(r"\bneutral\b", venue, re.I))
    rnd = " ".join(info.get("round", []))
    res["final_round"] = bool(re.search(r"final|semi|elimination|qualif|grand", rnd, re.I)) if rnd else None
    res["out"] = _team_lists(info.get("out", []) + info.get("injuries", []), home, away)
    res["lineups"] = _team_lists(info.get("lineups", []) + info.get("lineup", []), home, away)
    return res


def _team_lists(values, home, away) -> dict:
    """'Storm: Hughes, Munster; Broncos: none' -> {"HOME": [...], "AWAY": [...]} (names as written)."""
    out = {}
    for v in values:
        for part in v.split(";"):
            if ":" not in part:
                continue
            team, names = part.split(":", 1)
            side = _which(team.strip(), home, away)
            if not side:
                continue
            ns = [n.strip() for n in names.split(",") if n.strip() and n.strip().lower() not in ("none", "nil", "-")]
            out.setdefault(side, []).extend(ns)
    return out


# ------------------------------------------------------------------ team lists (used only if validated; params)
def _norm_name(n: str) -> str:
    import unicodedata
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\([^)]*\)", " ", n)
    return " ".join(re.findall(r"[a-z]+", n))


def lineup_features(side_key: str, out_names: list[str] | None, lineup: list[str] | None, par: dict):
    """Regulars missing (spine counted double) for one team, from its last team lists in params_best.json."""
    tl = (par.get("team_lists") or {}).get(side_key)
    if not tl:
        return None
    hist = tl["games"][-par["lineups"]["window"]:]
    cnt, lastpos, names = {}, {}, {}
    for gm in hist:
        for name, pos in gm:
            k = _norm_name(name)
            cnt[k] = cnt.get(k, 0) + 1
            lastpos[k] = pos
    reg = [k for k, c in cnt.items() if c >= par["lineups"]["min_share"]]
    spine = set(par["lineups"]["spine"])

    def match(nm):
        k = _norm_name(nm)
        if k in cnt:
            return k
        sur = k.split()[-1] if k else ""
        cand = [r for r in cnt if r.split()[-1:] == [sur]]
        return cand[0] if len(cand) == 1 else None
    if lineup:
        today = {match(n) for n in lineup} - {None}
        miss = [k for k in reg if k not in today]
    else:
        miss = [k for k in {match(n) for n in (out_names or [])} - {None} if k in reg]
    return dict(out_reg=sum(2 if lastpos[k] in spine else 1 for k in miss), out_spine=sum(lastpos[k] in spine for k in miss),
                missing=[k for k in miss])


# ------------------------------------------------------------------ main
def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    B = _base()
    par = params()
    mode = par.get("mode", {"no_price": {"HANDICAP": "half", "TOTAL": "half", "WINNER": "line_centred"}})
    comp = game.get("competition", "")
    pool, grp, guessed = B.resolve_pool(comp)
    if pool == "CROSS":
        raise ValueError("World Club Challenge (NRL v Super League) is not modelled")
    start = game.get("scheduled_start") or ""
    try:
        gday = dt.date.fromisoformat(start[:10])
    except ValueError:
        gday = dt.date(2026, 12, 15)
    st = B._load_committed()
    asof = dt.date.fromisoformat(as_of[:10]) if as_of else None
    if asof is not None and asof.toordinal() <= st["last_day"]:
        st = B._replay(asof, pool)
    day = max(gday.toordinal(), (asof.toordinal() if asof else 0))
    I = parse_info(game)
    info_used, notes = [], []
    # Venue and Round lines are recorded but do not change p: on the 2016-2026 walk-forward, ignoring neutrality
    # (254 neutral games) and finals (911) was not worse (validate_best.py part B). The base model's own handling of
    # the competition text and of a "Home side: neutral" line is kept as validated in REPORT.md.
    final = bool(re.search(r"final|semi|elimination|qualif|grand", comp, re.I))
    home_flag = 0.0 if game.get("neutral") else 1.0
    for k in ("venue", "round"):
        if k in I["raw"]:
            info_used.append(k)
    if guessed:
        notes.append("competition not recognised: NRL model")
    f = B.forecast(pool, grp, game.get("home", ""), game.get("away", ""), day, home_flag, final, st)
    mu_m, mu_t = f["mu_m"], f["mu_t"]

    # team lists: change the score model only if validated (params_best.json "lineups"["use"])
    lp = par.get("lineups") or {}
    have_tl = bool(I["out"] or I["lineups"])
    if have_tl:
        info_used += [k for k in ("lineups", "lineup", "out", "injuries") if k in I["raw"]]
        if lp.get("use") and not asof:
            feats = {}
            for side, key in (("HOME", f["keys"][0]), ("AWAY", f["keys"][1])):
                if key and (I["lineups"].get(side) or I["out"].get(side) is not None):
                    feats[side] = lineup_features(f"{pool}:{key}", I["out"].get(side), I["lineups"].get(side), par)
            if feats.get("HOME") and feats.get("AWAY"):
                d = feats["HOME"]["out_reg"] - feats["AWAY"]["out_reg"]
                adj = float(lp["coef_m"]) * d
                mu_m += adj
                notes.append(f"team lists: regulars missing home {feats['HOME']['out_reg']} away "
                             f"{feats['AWAY']['out_reg']} (spine x2) -> margin {adj:+.1f}")
            else:
                notes.append("team lists given but a team has no stored recent lists: not used")
        else:
            notes.append("team lists recorded; " + ("not validated as a gain, so they do not change p" if not lp.get("use")
                                                    else "not applied for a past as_of"))

    # weather: rain or a wet ground lowers the score model's expected total (validated: NRL 2022-2026 walk-forward,
    # total log loss -0.0019 development, -0.0015 test). It changes p_model only: the market's price is not beaten.
    wp = par.get("weather") or {}
    I["wet"] = bool(re.search(r"rain|shower|wet|storm|drizzle|thunder|heavy|soft", " ".join(I["raw"].get("weather", [])),
                              re.I)) if "weather" in I["raw"] else None
    if I["wet"] and wp.get("use"):
        mu_t += float(wp["points"])
        notes.append(f"weather: rain or wet ground -> expected total {float(wp['points']):+.1f}")
    elif I["wet"] is False:
        notes.append("weather: dry (no change)")

    def dist_m(m):
        return B.distribution(st, pool, m, mu_t)[0]

    def dist_t(t, m=None):
        return B.distribution(st, pool, mu_m if m is None else m, t)[1]

    Pm_model, Pt_model, sdm, sdt = B.distribution(st, pool, mu_m, mu_t)
    MG, TG = B.MGRID, B.TGRID

    # market quotes. "Current" = Close (preferred) or Price; "opening" = Opening (an earlier price).
    cur, early = {}, {}
    for src in ("close", "price"):
        for fam, v in market_points(I["quotes"].get(src, []), I["exchange"]).items():
            if fam not in cur:
                cur[fam] = dict(v, src=src)
    for fam, v in market_points(I["quotes"].get("opening", []), I["exchange"]).items():
        early[fam] = dict(v, src="opening")
    for src in ("close", "price", "opening"):
        if I["quotes"].get(src):
            info_used.append(src)
    for k in ("book", "bet time", "rest", "weather", "referee", "notes", "starters"):
        if k in I["raw"]:
            info_used.append(k)

    # the request's own handicap line (the bookmaker's line; taken as 50:50 when no price is given)
    req_hc = next((c for c in contracts if c.get("family") == "HANDICAP" and _num(c.get("line")) is not None), None)
    req_hc_home = None
    if req_hc is not None:
        L = _num(req_hc["line"])
        req_hc_home = L if req_hc["side"] == "HOME" else -L

    # head-to-head: validated order (validate_best.py part A, Betfair dev and test years): handicap price > the
    # request's handicap line at 50:50 > head-to-head price > score model. Reading the winner off the handicap
    # market beat the head-to-head price itself (test log loss 0.632-0.634 against 0.643).
    mu_w, w_why, w_assumed = None, "", False
    if "HANDICAP" in cur:
        mu_w = implied_mu(dist_m, MG, "HANDICAP", cur["HANDICAP"]["line"], cur["HANDICAP"]["p_first"], -90, 90)
        w_why = f"read off the handicap {cur['HANDICAP']['src']} (home {cur['HANDICAP']['line']:+g}) -> exp. margin {mu_w:+.1f}"
    elif req_hc_home is not None:
        mu_w = implied_mu(dist_m, MG, "HANDICAP", req_hc_home, 0.5, -90, 90)
        w_why = (f"read off the request's handicap line (home {req_hc_home:+g} taken as 50:50) -> exp. margin {mu_w:+.1f}")
        w_assumed = True
    elif "WINNER" in cur:
        mu_w = implied_mu(dist_m, MG, "WINNER", 0.0, cur["WINNER"]["p_first"], -90, 90)
        w_why = f"head-to-head {cur['WINNER']['src']} -> exp. margin {mu_w:+.1f}"

    summary = f"exp. margin {mu_m:+.1f} (sd {sdm:.1f}), exp. total {mu_t:.1f} (sd {sdt:.1f})"
    out = []
    for c in contracts:
        r = dict(c)
        fam, side, line = c.get("family"), c.get("side"), _num(c.get("line"))
        if fam not in FIRST or (fam != "WINNER" and line is None):
            r.update(p=None, p_push=None, p_model=None, market_p=None, market_p_assumed=None,
                     basis="unsupported contract for rugby league model")
            out.append(r)
            continue
        Lc = 0.0 if fam == "WINNER" else line
        P_model = Pt_model if fam == "TOTAL" else Pm_model
        G = TG if fam == "TOTAL" else MG
        pw_model, push_model = side_prob(P_model, G, fam, side, Lc)
        r["p_model"] = pw_model
        why, assumed, market_p = [], False, None
        first_line = Lc if (fam != "HANDICAP" or side == "HOME") else -Lc
        if fam in ("HANDICAP", "TOTAL"):
            q = cur.get(fam)
            o = early.get(fam)
            if q is not None:
                if fam == "TOTAL":
                    mu = implied_mu(dist_t, TG, "TOTAL", q["line"], q["p_first"], 5, 160)
                    P = dist_t(mu)
                    why.append(f"total {q['src']} {q['line']:g} -> market exp. total {mu:.1f}")
                else:
                    mu = implied_mu(dist_m, MG, "HANDICAP", q["line"], q["p_first"], -90, 90)
                    P = dist_m(mu)
                    why.append(f"handicap {q['src']} home {q['line']:+g} -> market exp. margin {mu:+.1f}")
                if abs(q["line"] - first_line) > 1e-9:
                    why.append("price is for another line: read off the market-implied distribution (validated on "
                               "alternate lines)")
                if q["one_sided"]:
                    why.append("one price only: margin assumed" + (" 0 (exchange)" if I["exchange"] else
                                                                     f" {ASSUMED_OVERROUND - 1:.1%}"))
                pw, push = side_prob(P, G, fam, side, Lc)
                market_p = pw / max(1 - push, 1e-12)
            elif o is not None and abs(o["line"] - first_line) < 1e-9:
                pf = o["p_first"]
                push = push_model
                pd_ = pf if side == FIRST[fam] else 1 - pf
                pw = pd_ * (1 - push)
                market_p = pd_
                why.append("opening price at this line (no current price)")
            else:
                push = push_model
                pw = 0.5 * (1 - push)
                market_p, assumed = 0.5, True
                why.append("no current price: the request's line taken as the market's 50:50 line (beat the score model "
                           "and every blend at a market line on the Betfair test years)")
                if o is not None:
                    why.append("the opening price is for another line and is not used (carrying it forward did worse "
                               "than 0.5 at the current line)")
        else:   # WINNER
            if mu_w is not None:
                P = dist_m(mu_w)
                pw, push = side_prob(P, G, fam, side, 0.0)
                why.append(w_why)
            else:
                pw, push = pw_model, push_model
                why.append("no price and no handicap line: score model only")
            if "WINNER" in cur:
                pf = cur["WINNER"]["p_first"]
                market_p = pf if side == "HOME" else 1 - pf
                why.append(f"head-to-head price says {market_p:.3f} (kept as market_p; the handicap market is the "
                           "better forecaster)")
            else:
                market_p = pw / max(1 - push, 1e-12)
                assumed = w_assumed or mu_w is None
        r["market_p"] = float(market_p)
        r["market_p_assumed"] = assumed
        r["p"] = float(pw)
        r["p_push"] = float(push)
        r["basis"] = "; ".join(why) + f" | score model ({pool}/{grp}) {summary}, p_model {pw_model:.3f}" + \
                     (("; " + "; ".join(notes + f["notes"])) if (notes or f["notes"]) else "")
        out.append(r)
    mk = dict(cur)

    # info flags, quality and bet field
    keys_present = set(I["raw"])
    missing = [k for k in REQUIRED if k not in keys_present and "close" not in keys_present]
    missing += [k for k in RECOMMENDED if k not in keys_present and not
                (k in ("lineups", "out") and ({"lineups", "lineup", "out", "injuries"} & keys_present))]
    fams = {c.get("family") for c in contracts if c.get("family") in FIRST}
    priced = {f for f in fams if f in mk or (f == "WINNER" and "HANDICAP" in mk)}
    if priced == fams and fams and have_tl:
        quality = "FULL"
    elif priced or have_tl or early:
        quality = "PARTIAL"
    else:
        quality = "MINIMAL"
    watch = _watch_rules(game, out, mk, I, gday, pool, par)
    seen = sorted(set(info_used))
    for r in out:
        r["info_used"] = seen
        r["info_missing"] = missing
        r["quality"] = quality
        w = watch.get((r.get("family"), r.get("side")))
        r["bet"] = f"WATCH: {w}" if w else "NO BET"
        why = ("no rugby league rule has passed its frozen test (return interval above 0 on untouched years)" +
               (f"; {w} came close and is only to be watched" if w else ""))
        r["basis"] = r.get("basis", "") + " | bet: " + why
    return out


def _watch_rules(game, rows, mk, I, gday, pool, par):
    """Rules that came close on the Betfair test years (market/REPORT_MARKET.md). Never 'BET'."""
    w = {}
    # R4: head-to-head underdog when the favourite's de-margined price is 0.75 or more (chosen on development, test
    # +40.4% with interval -0.9% to +85.6%)
    if "WINNER" in mk:
        pf = mk["WINNER"]["p_first"]
        if max(pf, 1 - pf) >= 0.75:
            dog = "AWAY" if pf >= 0.75 else "HOME"
            w[("WINNER", dog)] = "R4 head-to-head underdog against a 0.75+ favourite"
        # R11: head-to-head price against the probability read off the handicap market (dev-chosen threshold 0.08;
        # test +46.7%, interval -4.9% to +104%, 89 bets, nearly all underdogs)
        r11 = (par.get("rules") or {}).get("R11_threshold")
        comm = 0.05 if I["exchange"] else 0.0
        if r11 is not None:
            for q in I["quotes"].get("close", []) + I["quotes"].get("price", []):
                if q["family"] != "WINNER":
                    continue
                row = next((x for x in rows if x.get("family") == "WINNER" and x.get("side") == q["side"]), None)
                if row is None or row.get("p") is None:
                    continue
                pd_ = row["p"] / max(1 - row.get("p_push", 0.0), 1e-12)
                ev = pd_ * (q["odds"] - 1) * (1 - comm) - (1 - pd_)
                if ev > r11 and ("handicap" in row.get("basis", "")):
                    w[("WINNER", q["side"])] = (w.get(("WINNER", q["side"])) + "; " if w.get(("WINNER", q["side"])) else "") + \
                        f"R11 head-to-head price {q['odds']:.2f} against the handicap market's {pd_:.3f} (EV {ev:+.2f})"
    # R6: under in State of Origin weeks (test +40.2%, 8.3% to 68.4%, but lost on development and fails Bonferroni)
    od = par.get("origin_dates", {}).get("W" if pool in ("NRLW", "W_ORIGIN", "W_STATE", "W_SL", "W_INTL") else "M", [])
    if pool in ("NRL", "NRLW") and od:
        near = any(abs(dt.date.fromisoformat(d).toordinal() - gday.toordinal()) <= 3 for d in od)
        if near:
            w[("TOTAL", "UNDER")] = "R6 under in a State of Origin week"
    # R12: under when rain or a wet ground is reported (NRL test years: +26% at the 1-minute price, 4.0% to 48.6%, 62
    # bets; but development had only 18 wet games, the rule was written after a test-year look, and NRL.com may fill
    # in the weather after kick-off) - a hypothesis to record and watch
    if I.get("wet") and pool in ("NRL", "NRLW"):
        w[("TOTAL", "UNDER")] = (w.get(("TOTAL", "UNDER")) + "; " if w.get(("TOTAL", "UNDER")) else "") + \
            "R12 under in rain or on a wet ground"
    # R7: follow a late move of 1.5 points or more from the opening to the current line (60 -> 1 minute on Betfair;
    # test +24.4%, 4.0% to 44.2%, but lost on development and fails Bonferroni)
    op = {}
    for q in I["quotes"].get("opening", []):
        if q["family"] in ("HANDICAP", "TOTAL"):
            op.setdefault(q["family"], q)
    start = game.get("scheduled_start") or ""
    for fam, q in op.items():
        cur = mk.get(fam)
        if cur is None:
            cur_line = next((_num(r.get("line")) if fam == "TOTAL" or r.get("side") == "HOME" else -_num(r.get("line"))
                             for r in rows if r.get("family") == fam and _num(r.get("line")) is not None), None)
        else:
            cur_line = cur["line"]
        if cur_line is None:
            continue
        o_line = q["line"] if (fam == "TOTAL" or q["side"] == "HOME") else -q["line"]
        if not _recent(q.get("posted"), start):
            continue
        move = cur_line - o_line              # handicap: home line falling = home more fancied
        if abs(move) >= 1.5:
            if fam == "HANDICAP":
                w[(fam, "HOME" if move < 0 else "AWAY")] = f"R7 follow the late move ({o_line:+g} -> {cur_line:+g})"
            else:
                w[(fam, "OVER" if move > 0 else "UNDER")] = f"R7 follow the late move ({o_line:g} -> {cur_line:g})"
    return w


def _recent(posted, start, hours=3.0):
    """R7 was tested on moves in the last hour; an opening posted more than `hours` before the start does not count."""
    if not posted or not start:
        return False
    from ml.one_chat_ops import _start
    try:
        p = dt.datetime.fromisoformat(_start("Estimated Game Time Start: " + posted.replace("posted", "").strip()))
        s = dt.datetime.fromisoformat(start)
    except Exception:
        return False
    return 0 <= (s - p).total_seconds() / 3600 <= hours
