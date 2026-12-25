"""Improved rugby league model (18 December 2026, improvement round): same signature and outputs as best/predict_best.py.

    from research.model_boost_2026_12_17.rugby_league.improve_model.predict_improved import predict
    rows = predict(game, contracts)       # game, contracts = ml.one_chat_ops.parse_message / contracts_for

What changes against predict_best (each piece only if validate_improved.py kept it on development years; the list
actually in force is params_improved.json "chosen" and "market_shape"):
  1. Margin spread: per pool, log sd linear in |expected margin| (maximum likelihood on the six earlier years,
     small pools shrunk to their family), with a tier-one term for internationals (Australia, New Zealand, England,
     Tonga, Samoa, Fiji, PNG against each other) instead of one flat sd (31.5) for every test.
  2. Venue: neutral venues (a "(neutral)" Venue line or a neutral game) and a listed home side playing away from its
     usual grounds (Magic Round, Las Vegas, regional games) or at the opponent's ground.
  3. Player values from the final 17 (Lineups line): ridge plus-minus of every NRL player (2014-2026 final 17s,
     starters 1, bench 0.45, spine x1.5), today's 17 against the team's last five 17s.
  4. Weather (Weather line): rain or a wet ground lowers the expected total (station / NRL.com history).
  5. Market-implied distribution width: the shape used to read alternate lines and the head to head off a price is
     the score model's width times k (chosen on Betfair development years).
Everything else (market anchoring, no-price rule, watch rules, info flags, quality, bet field) is predict_best's.
bet is "NO BET" unless a frozen rule passed its test (none has for rugby league); close rules give "WATCH: <rule>".
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import math
import re
import unicodedata
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_cache: dict = {}


def _pb():
    if "pb" not in _cache:
        spec = importlib.util.spec_from_file_location("rl_predict_best_for_improved", HERE.parent / "best" / "predict_best.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _cache["pb"] = m
    return _cache["pb"]


def params() -> dict:
    if "par" not in _cache:
        p = HERE / "params_improved.json"
        _cache["par"] = json.loads(p.read_text()) if p.exists() else {}
    return _cache["par"]


FIRST = {"HANDICAP": "HOME", "TOTAL": "OVER", "WINNER": "HOME"}
CLUB_POOLS = {"NRL", "UK", "NSW_CUP", "QLD_CUP"}
REQUIRED = ["price"]
RECOMMENDED = ["lineups", "out", "opening", "book", "bet time"]


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _norm(n: str) -> str:
    n = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\([^)]*\)", " ", n)
    return " ".join(re.findall(r"[a-z]+", n))


def _vnorm(v):
    return re.sub(r"[^a-z0-9]+", " ", str(v).lower()).strip()


def _ground(v):
    """The part of a ground's name that both spellings share: the results say "commbank", a request says "CommBank Stadium, Sydney"."""
    words = _vnorm(str(v).split(",")[0]).split()
    while len(words) > 1 and words[-1] in ("stadium", "park", "oval", "ground", "arena", "field", "sportsground", "complex"):
        words.pop()
    return " ".join(words[1:] if words[:1] == ["the"] and len(words) > 1 else words)


def _share(side, v):
    """Share of a side's home games at ground `v`, over every spelling of it."""
    return sum(s for name, s in side["share"].items() if _ground(name) == v)


# ------------------------------------------------------------------ pieces
def spread_sd(par, year, pool, mu, top):
    sp = par.get("spread")
    if not sp:
        return None
    s = sp["by_year"].get(str(min(max(year, 2016), 2027)), {}).get(pool)
    if not s:
        return None
    return float(math.exp(s["a"] + s["b"] * abs(mu) / 10.0 + s.get("c", 0.0) * top))


def is_top_pair(par, pool, home, away):
    if pool not in ("INTL", "W_INTL") or "spread" not in par:
        return 0.0
    rx = re.compile(par["spread"]["top_intl_regex"], re.I)
    clean = lambda s: re.sub(r"\(w\)|women'?s?", "", str(s), flags=re.I).strip()  # noqa: E731
    return float(bool(rx.match(clean(home))) and bool(rx.match(clean(away))))


def venue_adjust(par, pool, keys, venue, neutral, club_neutral=False):
    """Margin adjustment from the venue piece: (adjustment, note)."""
    vp = par.get("venue")
    if not vp or not vp.get("coef"):
        return 0.0, None
    fam = {"NRL": "MEN_CLUB", "UK": "MEN_CLUB", "NSW_CUP": "MEN_CLUB", "QLD_CUP": "MEN_CLUB", "INTL": "MEN_REP",
           "ORIGIN": "MEN_CLUB"}.get(pool, "WOMEN")
    co = dict(zip(vp["names"], vp["coef"]))
    if neutral:
        c = co.get(f"{fam}:neutral", 0.0)
        return c, f"neutral venue: listed first team {c:+.1f} (walk-forward residual of neutral games)"
    if club_neutral:
        c = co.get(f"{fam}:away_ground", 0.0)
        return c, f"neutral venue in a club competition: home side away from its usual grounds -> margin {c:+.1f}"
    if not venue:
        return 0.0, None
    v = _ground(venue.replace("(neutral)", ""))
    if not any(_share(side, v) for side in vp["home_venue_shares"].values()):
        return 0.0, f"ground {venue.strip()[:40]!r} is not in the results: no change for the ground"
    hs = vp["home_venue_shares"].get(f"{pool}:{keys[0]}")
    as_ = vp["home_venue_shares"].get(f"{pool}:{keys[1]}")
    adj, notes = 0.0, []
    if hs and hs["n"] >= 6 and _share(hs, v) < 0.1:
        adj += co.get(f"{fam}:away_ground", 0.0)
        notes.append("home side away from its usual grounds")
    if as_ and _share(as_, v) >= 0.3:
        adj += co.get(f"{fam}:at_opponent_ground", 0.0)
        notes.append("at the opponent's usual ground")
    return adj, (f"venue: {', '.join(notes)} -> margin {adj:+.1f}" if notes else None)


def _players_side(pp, team_key, names, outs):
    """(strength today, typical strength of the last five 17s) for one team, or None."""
    lists = pp["teams"].get(f"NRL:{team_key}")
    if not lists:
        return None
    P = pp["players"]
    wb, ws, rg, rook = pp["w_bench"], pp["w_spine"], pp["rookie_games"], pp["rookie"]

    def w(pos):
        return (wb if pos == "B" else 1.0) * (ws if pos in ("FB", "FE", "HB", "HK") else 1.0)

    def val(pid, n):
        return P.get(pid, {}).get("v", 0.0) + (rook if n < rg else 0.0)
    typ = float(np.mean([sum(w(pos) * val(pid, n) for pid, pos, n in L) for L in lists]))
    known = {}
    for L in lists:
        for pid, pos, n in L:
            known[pid] = (pos, n)
    by_name = {}
    for pid in known:
        nm = _norm(P.get(pid, {}).get("name", ""))
        if nm:
            by_name.setdefault(nm, pid)
            by_name.setdefault(nm.split()[-1], pid)
    allp = {_norm(v["name"]): k for k, v in P.items()}

    def find(nm):
        k = _norm(nm)
        if k in by_name:
            return by_name[k]
        if k in allp:
            return allp[k]
        sur = k.split()[-1] if k else ""
        c = [pid for n2, pid in by_name.items() if n2.split()[-1:] == [sur]]
        return c[0] if len(set(c)) == 1 else None
    if names:
        s, unk = 0.0, 0
        for i, nm in enumerate(names[:17]):
            pos = pp["jersey_pos"].get(str(i + 1), "B")
            pid = find(nm)
            if pid is None:
                unk += 1
                s += w(pos) * rook                       # unknown player: valued as a newcomer
            else:
                s += w(pos) * val(pid, P.get(pid, {}).get("n", 0))
        return s, typ, unk
    # Out list only: the team's last 17 without the named players, each replaced by a newcomer
    last = lists[-1]
    out_ids = {find(nm) for nm in outs} - {None}
    s = sum(w(pos) * (rook if pid in out_ids else val(pid, n)) for pid, pos, n in last)
    return s, typ, 0


def players_adjust(par, keys, lineups, outs):
    pp = par.get("players")
    if not pp or not pp.get("coef"):
        return 0.0, None
    res = {}
    for side, key in (("HOME", keys[0]), ("AWAY", keys[1])):
        if not key or not (lineups.get(side) or outs.get(side) is not None):
            return 0.0, "team lists given for one team only or a team has no stored final 17s: not used"
        r = _players_side(pp, key, lineups.get(side), outs.get(side) or [])
        if r is None:
            return 0.0, "team has no stored final 17s: team lists not used"
        res[side] = r
    dS = (res["HOME"][0] - res["HOME"][1]) - (res["AWAY"][0] - res["AWAY"][1])
    sS = res["HOME"][0] - res["AWAY"][0]
    x = {"dS": dS, "sS": sS}
    adj = sum(c * x[n] for n, c in zip(pp["cols"], pp["coef"]))
    unk = res["HOME"][2] + res["AWAY"][2]
    return adj, (f"player values (final 17): lineup change home minus away {dS:+.1f} -> margin {adj:+.1f}" +
                 (f"; {unk} names not matched (valued as newcomers)" if unk else ""))


WEATHER_POOLS = {"NRL", "UK", "NRLW", "ORIGIN", "W_ORIGIN"}      # pools with station weather in the fit


def weather_adjust(par, raw, pool="NRL"):
    """Expected-total change from a Weather line. The improvement round's fit (station weather, development years)
    when it was kept and the pool was in the fit; otherwise predict_best's rain / wet-ground shift is inherited."""
    wp = par.get("weather")
    if "weather" not in raw:
        return 0.0, None
    if not wp or not wp.get("coef") or pool not in WEATHER_POOLS:
        bw = _pb().params().get("weather") or {}
        if not bw.get("use"):
            return 0.0, None
        wp = dict(names=["wet"], coef=[float(bw["points"])])
    t = " ".join(raw.get("weather", []))
    wet = 1.0 if re.search(r"rain|shower|wet|storm|drizzle|thunder|heavy|soft|downpour", t, re.I) else 0.0
    x = {"wet": wet}
    m = re.search(r"wind\D{0,12}(\d+(?:\.\d+)?)\s*(km/?h|kph|kmh|mph|knots?|kn|kt)?", t, re.I)
    if m:
        v, u = float(m.group(1)), (m.group(2) or "km/h").lower()
        v *= 1.609 if u == "mph" else 1.852 if (u.startswith("kn") or u == "kt") else 1.0
        x["wind_over_15kmh_per10"] = max(v - 15.0, 0.0) / 10.0
    adj = sum(c * x.get(n, 0.0) for n, c in zip(wp["names"], wp["coef"]))
    return adj, (f"weather: {'wet' if wet else 'dry'} -> expected total {adj:+.1f}" if adj else "weather: no change")


# ------------------------------------------------------------------ main
def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    PB = _pb()
    B = PB._base()
    par = params()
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
    year = int(st["year"])
    day = max(gday.toordinal(), (asof.toordinal() if asof else 0))
    I = PB.parse_info(game)
    info_used, notes = [], []
    chosen = par.get("chosen", [])
    final = bool(re.search(r"final|semi|elimination|qualif|grand", comp, re.I))
    # club competitions (NRL, Super League, NSW/QLD Cup) are always listed with a home side in the history table,
    # so a neutral Venue line there is handled as "home side away from its usual grounds" (validated); only
    # representative and women's games use the neutral listing (home edge removed + the neutral-games residual)
    club = pool in CLUB_POOLS
    neutral_req = bool(game.get("neutral")) or bool(I["neutral"])
    neutral = bool(game.get("neutral")) or (neutral_req and "venue" in chosen and not club)
    home_flag = 0.0 if neutral else 1.0
    for k in ("venue", "round"):
        if k in I["raw"]:
            info_used.append(k)
    if guessed:
        notes.append("competition not recognised: NRL model")
    f = B.forecast(pool, grp, game.get("home", ""), game.get("away", ""), day, home_flag, final, st)
    mu_m, mu_t = f["mu_m"], f["mu_t"]
    # venue
    if "venue" in chosen:
        a, why = venue_adjust(par, pool, f["keys"], " ".join(I["raw"].get("venue", [])), neutral,
                              club_neutral=neutral_req and club)
        mu_m += a
        if why:
            notes.append(why)
    # team lists -> player values (only for the live state: a past as_of has no stored lists of that time)
    have_tl = bool(I["out"] or I["lineups"])
    if have_tl:
        info_used += [k for k in ("lineups", "lineup", "out", "injuries") if k in I["raw"]]
        if par.get("players") and pool == "NRL" and not asof:
            a, why = players_adjust(par, f["keys"], I["lineups"], I["out"])
            mu_m += a
            if why:
                notes.append(why)
        else:
            notes.append("team lists recorded; " + ("player values are fitted for the NRL only" if par.get("players") and
                                                    pool != "NRL" else "not applied for a past as_of" if asof else
                                                    "not validated as a gain, so they do not change p"))
    # weather
    a, why = weather_adjust(par, I["raw"], pool)
    mu_t += a
    if why:
        notes.append(why)
    I["wet"] = bool(re.search(r"rain|shower|wet|storm|drizzle|thunder|heavy|soft", " ".join(I["raw"].get("weather", [])),
                              re.I)) if "weather" in I["raw"] else None

    # distributions: improved spread for the score model; k x width for the market-implied shape
    pst = st["par"]
    ys = pst["years"][str(st["year"])]
    d = ys[pool]["dist"]
    sex = "W" if pool in B.WOMEN else "M"
    lm = np.asarray(pst["lumps"][str(st["year"])][sex][0], float) ** float(par.get("lump_pow", 1.0))
    top = is_top_pair(par, pool, game.get("home", ""), game.get("away", ""))
    ms = par.get("market_shape", {})
    k_m, k_t = float(ms.get("k_m", 1.0)), float(ms.get("k_t", 1.0))
    MG, TG = B.MGRID, B.TGRID

    def sdm_of(mu):
        s = spread_sd(par, year, pool, mu, top)
        if s is None:
            s = d["sdm"] * (1 + d["bm"] * (abs(mu) - d["mean_abs_m"]))
            s = min(max(s, 0.5 * d["sdm"]), 2 * d["sdm"])
        return s
    sdt = d["sdt"] * (1 + d["bt"] * (mu_t - d["mean_t"]))
    sdt = min(max(sdt, 0.5 * d["sdt"]), 2 * d["sdt"])

    def pm(mu, k=1.0):
        return B._pmf(mu, k * sdm_of(mu), MG, lm)

    def pt(t_mu, k=1.0, m_mu=None):
        mm_ = mu_m if m_mu is None else m_mu
        P = pm(mm_)
        if "beta_abs" in d:
            return B._total_given_margin(P, t_mu, d["beta_abs"], d["sdt_cond"] * (k * sdt / d["sdt"]))
        return B._pmf(t_mu, k * sdt, TG, np.asarray(pst["lumps"][str(st["year"])][sex][1], float))

    def dist_m(m):
        return pm(m, k_m)

    def dist_t(t):
        return pt(t, k_t)

    Pm_model, Pt_model = pm(mu_m), pt(mu_t)
    sdm = sdm_of(mu_m)

    cur, early = {}, {}
    for src in ("close", "price"):
        for fam, v in PB.market_points(I["quotes"].get(src, []), I["exchange"]).items():
            if fam not in cur:
                cur[fam] = dict(v, src=src)
    for fam, v in PB.market_points(I["quotes"].get("opening", []), I["exchange"]).items():
        early[fam] = dict(v, src="opening")
    for src in ("close", "price", "opening"):
        if I["quotes"].get(src):
            info_used.append(src)
    for k in ("book", "bet time", "rest", "weather", "referee", "notes", "starters"):
        if k in I["raw"]:
            info_used.append(k)
    req_hc = next((c for c in contracts if c.get("family") == "HANDICAP" and _num(c.get("line")) is not None), None)
    req_hc_home = None
    if req_hc is not None:
        Lr = _num(req_hc["line"])
        req_hc_home = Lr if req_hc["side"] == "HOME" else -Lr
    mu_w, w_why, w_assumed = None, "", False
    if "HANDICAP" in cur:
        mu_w = PB.implied_mu(dist_m, MG, "HANDICAP", cur["HANDICAP"]["line"], cur["HANDICAP"]["p_first"], -90, 90)
        w_why = f"read off the handicap {cur['HANDICAP']['src']} (home {cur['HANDICAP']['line']:+g}) -> exp. margin {mu_w:+.1f}"
    elif req_hc_home is not None:
        mu_w = PB.implied_mu(dist_m, MG, "HANDICAP", req_hc_home, 0.5, -90, 90)
        w_why = f"read off the request's handicap line (home {req_hc_home:+g} taken as 50:50) -> exp. margin {mu_w:+.1f}"
        w_assumed = True
    elif "WINNER" in cur:
        mu_w = PB.implied_mu(dist_m, MG, "WINNER", 0.0, cur["WINNER"]["p_first"], -90, 90)
        w_why = f"head-to-head {cur['WINNER']['src']} -> exp. margin {mu_w:+.1f}"

    summary = (f"exp. margin {mu_m:+.1f} (sd {sdm:.1f}{', tier-one test' if top else ''}), exp. total {mu_t:.1f} "
               f"(sd {sdt:.1f}); market shape width x{k_m:g} (margin), x{k_t:g} (total)")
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
        pw_model, push_model = PB.side_prob(P_model, G, fam, side, Lc)
        r["p_model"] = pw_model
        why, assumed, market_p = [], False, None
        first_line = Lc if (fam != "HANDICAP" or side == "HOME") else -Lc
        if fam in ("HANDICAP", "TOTAL"):
            q, o = cur.get(fam), early.get(fam)
            if q is not None:
                if fam == "TOTAL":
                    mu = PB.implied_mu(dist_t, TG, "TOTAL", q["line"], q["p_first"], 5, 160)
                    P = dist_t(mu)
                    why.append(f"total {q['src']} {q['line']:g} -> market exp. total {mu:.1f}")
                else:
                    mu = PB.implied_mu(dist_m, MG, "HANDICAP", q["line"], q["p_first"], -90, 90)
                    P = dist_m(mu)
                    why.append(f"handicap {q['src']} home {q['line']:+g} -> market exp. margin {mu:+.1f}")
                if abs(q["line"] - first_line) > 1e-9:
                    why.append("price is for another line: read off the market-implied distribution")
                if q["one_sided"]:
                    why.append("one price only: margin assumed" + (" 0 (exchange)" if I["exchange"] else
                                                                     f" {PB.ASSUMED_OVERROUND - 1:.1%}"))
                pw, push = PB.side_prob(P, G, fam, side, Lc)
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
                why.append("no current price: the request's line taken as the market's 50:50 line")
                if o is not None:
                    why.append("the opening price is for another line and is not used")
        else:
            if mu_w is not None:
                P = dist_m(mu_w)
                pw, push = PB.side_prob(P, G, fam, side, 0.0)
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
        r["basis"] = "; ".join(why) + f" | improved score model ({pool}/{grp}) {summary}, p_model {pw_model:.3f}" + \
                     (("; " + "; ".join(notes + f["notes"])) if (notes or f["notes"]) else "")
        out.append(r)
    mk = dict(cur)
    keys_present = set(I["raw"])
    missing = [k for k in REQUIRED if k not in keys_present and "close" not in keys_present]
    missing += [k for k in RECOMMENDED if k not in keys_present and not
                (k in ("lineups", "out") and ({"lineups", "lineup", "out", "injuries"} & keys_present))]
    fams = {c.get("family") for c in contracts if c.get("family") in FIRST}
    priced = {fm for fm in fams if fm in mk or (fm == "WINNER" and "HANDICAP" in mk)}
    if priced == fams and fams and have_tl:
        quality = "FULL"
    elif priced or have_tl or early:
        quality = "PARTIAL"
    else:
        quality = "MINIMAL"
    watch = PB._watch_rules(game, out, mk, I, gday, pool, PB.params())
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
