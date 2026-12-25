"""Best American football model (18 December 2026): score model + NFL information + market anchor + WATCH rules.

    from research.model_boost_2026_12_17.american_football.best.predict_best import predict
    rows = predict(game, contracts, as_of=None)

game and contracts are what ml.one_chat_ops.parse_message / contracts_for return; the optional information lines of
REQ-v7 (research/model_boost_2026_12_17/REQUEST_INFO.md) arrive in game["info"] as {lower-case key: [values]}.
What is combined (each piece only where validate_best.py shows it helps out of time, see REQUIREMENTS.md):

  p_model  score-only probability: the 17 Dec model (../predict.py) and, for the NFL, the edge round's v2 stage-4
           adjustment (../edge/predict_v2.py) fed with the request's QB and Weather lines (both lower test-year error).
  p        the probability to use. HANDICAP/TOTAL: the market's de-margined probability at the request's line
           (Price, else Close, else Opening at the same line, else 0.5 at a standard price, flagged), except
           college totals, where the frozen market-residual model (../market/params) is used: it was the only piece
           that beat the market's log loss on the 2023-2026 test years. NFL preseason: the score model (it beat the
           0.5 line in the 2016-2022 closing-line test). WINNER: the de-margined moneyline if a Price is given, else
           p_model.
  bet      "NO BET" unless a rule that passed its frozen test fires. None has (no test-years return interval above 0),
           so the strongest answer is "WATCH: <rule>" for the frozen rules that came close (see results/best_watch_rules.csv).

Each row gets p, p_push (whole-number lines), p_model, market_p, market_p_assumed, info_used, info_missing, quality
("FULL" | "PARTIAL" | "MINIMAL"), bet, basis. Only numpy and committed files are needed.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
ROOT = os.path.abspath(os.path.join(PARENT, "../../.."))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V2 = _load("af_best_v2", os.path.join(PARENT, "edge", "predict_v2.py"))
PM = _load("af_best_market", os.path.join(PARENT, "market", "predict_market.py"))
V1 = V2.V1

# Rules that passed their frozen test (return interval above 0 on untouched years): none.
PASSED_RULES: tuple = ()
# Frozen rules that came close (test return > 0, interval includes 0, Monte Carlo null p < 0.05), plus one disclosed
# reference threshold; numbers from results/best_watch_rules.csv.
WATCH_TEXT = {
    "W1": "college opening spread, predicted move >= 1.5 (test 2023-25: 378 bets, +7.4%, -2.1 to +16.8)",
    "W2": "college opening total, predicted move >= 1.5 (test: 44 bets, +25.8%, -0.2 to +51.9)",
    "W3": "college opener, model side >= 0.58 at the opener (edge H4; test: 2,091 bets, +3.9%, -0.3 to +8.2)",
    "W4": "college totals residual, EV >= 0 (test: 704 bets, +7.7%, +0.7 to +14.6, but not the frozen threshold; "
          "frozen EV >= 0.05: 27 bets, +20%, -15 to +56)",
    "W5": "NFL totals residual, EV >= 0.02 at the real price (test: 254 bets, +6.3%, -5.4 to +17.9)",
}
STD_DEC = 1.0 + 100.0 / 110.0
# REQUIRED / RECOMMENDED keys by competition group (REQUIREMENTS.md). Keys are the REQ-v7 lower-case info keys;
# "qb" also accepts "qbs" and "starters".
LEVELS = {
    "NFL": {"REQUIRED": ["price", "qb"], "RECOMMENDED": ["weather", "venue"]},
    "NCAA": {"REQUIRED": ["price"], "RECOMMENDED": ["opening", "bet time", "venue"]},
    "PRE": {"REQUIRED": ["price"], "RECOMMENDED": ["opening"]},
    "CFL": {"REQUIRED": ["price"], "RECOMMENDED": []},
}
ALIASES = {"qbs": "qb", "starters": "qb", "prices": "price", "open": "opening", "injuries": "out"}


# ================================================================================================ parsing info lines
def _odds(s):
    v = float(s.replace("−", "-"))
    if abs(v) >= 100:
        return 1 + v / 100.0 if v > 0 else 1 + 100.0 / abs(v)
    return v if v > 1.0 else None


def _when(text):
    from ml import one_chat_ops as O
    try:
        return dt.datetime.fromisoformat(O._start("Estimated Game Time Start: " + text.strip()))
    except Exception:
        return None


def _who(name, game):
    """'Over'/'Under' or HOME/AWAY for a team name as written; None if not recognised."""
    n = re.sub(r"\b(ML|moneyline)\b", "", name, flags=re.I).strip(" ,:")
    if re.fullmatch(r"(?i)over|o", n):
        return "OVER"
    if re.fullmatch(r"(?i)under|u", n):
        return "UNDER"
    from ml import one_chat_ops as O
    try:
        return O._side(n, game.get("home", ""), game.get("away", ""))
    except Exception:
        return None


PIECE = re.compile(r"^(?P<name>.*?)\s*(?P<line>[+\-−]?\d+(?:\.\d+)?)?\s*(?:@\s*(?P<odds>[+\-−]?\d+(?:\.\d+)?))?\s*$")


def _quotes(values, game):
    """'Alabama -14.5 @ 1.91; Over 48.5 @ -110 (posted ...)' -> list of dict(fam, side, line, dec, posted)."""
    out = []
    for v in values:
        for part in v.split(";"):
            part = part.strip()
            if not part:
                continue
            posted = None
            m = re.search(r"\((?:posted|opened|at)\s+(?P<t>[^)]*)\)", part, re.I)
            if m:
                posted = _when(m["t"])
                part = (part[:m.start()] + part[m.end():]).strip()
            m = PIECE.match(part)
            if not m or not m["name"]:
                continue
            side = _who(m["name"], game)
            if side is None:
                continue
            line = float(m["line"].replace("−", "-")) if m["line"] else None
            fam = "TOTAL" if side in ("OVER", "UNDER") else ("HANDICAP" if line is not None else "WINNER")
            if fam == "HANDICAP" and abs(line) < 1e-9:
                fam = "HANDICAP"
            out.append(dict(fam=fam, side=side, line=line, dec=_odds(m["odds"]) if m["odds"] else None, posted=posted))
    return out


def _team_map(values, game, sep):
    """'Chiefs = Patrick Mahomes; Raiders = Aidan O'Connell' -> {HOME: name, AWAY: name}."""
    out = {}
    for v in values:
        for part in v.split(";"):
            if sep not in part:
                continue
            t, p = part.split(sep, 1)
            s = _who(t, game)
            if s in ("HOME", "AWAY") and p.strip():
                out[s] = p.strip()
    return out


def parse_info(game):
    raw = {}
    for k, vals in (game.get("info") or {}).items():
        k = ALIASES.get(k.lower(), k.lower())
        raw.setdefault(k, []).extend(vals if isinstance(vals, list) else [vals])
    info = {"present": sorted(raw)}
    if "price" in raw:
        info["price"] = _quotes(raw["price"], game)
    if "close" in raw:
        info["close"] = _quotes(raw["close"], game)
    if "opening" in raw:
        info["opening"] = _quotes(raw["opening"], game)
    if "bet time" in raw:
        info["bet_time"] = _when(raw["bet time"][0])
    if "qb" in raw:
        info["qb"] = _team_map(raw["qb"], game, "=") or _team_map(raw["qb"], game, ":")
    if "out" in raw:
        outs = {}
        for s, txt in _team_map(raw["out"], game, ":").items():
            outs[s] = [p.strip() for p in txt.split(",") if p.strip() and p.strip().lower() != "none"]
        info["out"] = outs
    if "weather" in raw:
        w = " ".join(raw["weather"]).lower()
        wx = {}
        m = re.search(r"(-?\d+(?:\.\d+)?)\s*°?\s*([cf])\b", w)
        if m:
            t = float(m[1])
            wx["temp_f"] = t if m[2] == "f" else t * 9 / 5 + 32
        m = re.search(r"wind\D{0,12}?(\d+(?:\.\d+)?)\s*(km/?h|kph|kmh|mph|m/s)?", w)
        if m:
            sp = float(m[1])
            unit = m[2] or "km/h"
            wx["wind_mph"] = sp if unit == "mph" else (sp * 2.23694 if unit == "m/s" else sp / 1.60934)
        if re.search(r"\b(dome|indoor|indoors|roof closed|closed roof)\b", w):
            wx["roof"] = "dome"
        elif re.search(r"\broof open\b", w):
            wx["roof"] = "open"
        info["weather"] = wx
    if "venue" in raw:
        info["neutral"] = bool(re.search(r"\bneutral\b", " ".join(raw["venue"]), re.I))
        if re.search(r"\b(dome|indoor)\b", " ".join(raw["venue"]), re.I):
            info.setdefault("weather", {}).setdefault("roof", "dome")
    for k in ("rest", "book", "referee", "umpire", "notes", "lineups", "lineup"):
        if k in raw:
            info[k] = raw[k]
    return info


# ======================================================================================================= helpers
def _grp(comp):
    return {"NFL": "NFL", "NFL Preseason": "PRE", "CFL": "CFL"}.get(comp, "NCAA")


def _quote_for(quotes, fam, side, line):
    """The quote for this contract side at this line, and its opposite side (for de-margining)."""
    opp = {"HOME": "AWAY", "AWAY": "HOME", "OVER": "UNDER", "UNDER": "OVER"}[side]
    mine = other = None
    for q in quotes or []:
        if q["fam"] != fam:
            continue
        if fam == "HANDICAP":
            same = q["line"] is not None and abs(q["line"] - line) < 1e-9
            oppl = q["line"] is not None and abs(q["line"] + line) < 1e-9
        elif fam == "TOTAL":
            same = oppl = q["line"] is not None and abs(q["line"] - line) < 1e-9
        else:
            same = oppl = True
        if q["side"] == side and same:
            mine = q
        elif q["side"] == opp and oppl:
            other = q
    return mine, other


def _market_side(quotes, fam, side, line):
    """De-margined probability of this side from a two-sided quote; one side only: the other side assumed at the same
    margin as a standard -110/-110 market. None when no price is quoted at this line."""
    mine, other = _quote_for(quotes, fam, side, line)
    dm = mine["dec"] if mine else None
    do = other["dec"] if other else None
    if dm and do:
        a, b = 1 / dm, 1 / do
        return a / (a + b), "two-sided price"
    if dm:
        return min(max((1 / dm) / (2 / STD_DEC), 0.01), 0.99), "one-sided price, standard margin assumed"
    if do:
        return min(max(1 - (1 / do) / (2 / STD_DEC), 0.01), 0.99), "opposite side's price, standard margin assumed"
    return None, None


def _qb_inputs(game2, keys, use_qb):
    """(change, new, value gap) per side, as in the edge round's features (predict_v2's QB table)."""
    P = V2._load()
    st = P["st"]
    qbs, teams = st["qbs"], st["teams"]
    out = {}
    for side, k, gk in (("h", keys[0], "home_qb"), ("a", keys[1], "away_qb")):
        t = teams.get(k)
        if t is None or not use_qb:
            out[side] = (0.0, 0.0, 0.0)
            continue
        val = lambda q: qbs[q]["value"] if q in qbs else 0.0  # noqa: E731
        base = float(np.mean([val(q) for q in t["recent"] if q])) if any(t["recent"]) else 0.0
        q = t["last"]
        if game2.get(gk):
            qq = V2._qb_lookup(game2[gk], qbs)
            if qq is None:
                out[side] = (1.0, 1.0, -base)
                continue
            q = qq
        out[side] = (float(q != t["last"]), float(qbs.get(q, {}).get("starts", 0) < 3), val(q) - base)
    return out


# ========================================================================================================= predict
def predict(game: dict, contracts: list, as_of: str | None = None) -> list:
    info = parse_info(game)
    present = set(info["present"])
    g2 = dict(game)
    notes, used = [], set()
    if info.get("neutral"):
        g2["neutral"] = True
        used.add("venue")
    elif "venue" in present:
        used.add("venue")
    comp = V1.resolve_comp(game.get("competition", "")) or "NCAA"
    grp = _grp(comp)
    # ---- NFL QB / weather (enter p_model through v2; validate_best: both lower test-year error)
    if grp == "NFL":
        qb = info.get("qb", {})
        for s, gk in (("HOME", "home_qb"), ("AWAY", "away_qb")):
            if qb.get(s):
                g2[gk] = qb[s]
        if qb:
            used.add("qb")
        # Out line naming a team's usual starter, and no QB line for that team: treat as an unknown (new) starter
        st = V2._load()["st"]
        keys0 = PM._context(g2, as_of)[2]["keys"]
        for s, gk, key in (("HOME", "home_qb", keys0[0]), ("AWAY", "away_qb", keys0[1])):
            outs = info.get("out", {}).get(s, [])
            if not outs or g2.get(gk) or key not in st["teams"]:
                continue
            last = st["qbs"].get(st["teams"][key]["last"], {}).get("name")
            if last and any(V2._norm(o) == V2._norm(last) or (len(o.split()) == 1 and V2._norm(o) == V2._norm(last.split()[-1]))
                            for o in outs):
                g2[gk] = "unknown replacement QB"
                notes.append(f"Out names the {s.lower()} team's usual starter {last}: an unknown replacement starter "
                             "assumed")
                used.add("out")
        wx = info.get("weather", {})
        for k in ("wind_mph", "temp_f", "roof"):
            if k in wx:
                g2[k] = wx[k]
        if wx:
            used.add("weather")
    v2rows = V2.predict(g2, contracts, as_of=as_of)
    pm, pt, ctx = PM._context(g2, as_of)
    use_qb = as_of is None or (dt.date.fromisoformat(as_of[:10]) - V1.EPOCH).days > V1._load()["stage1"]["state_day"]
    hk, ak = ctx["keys"]
    qbi = _qb_inputs(g2, (hk, ak), use_qb) if grp == "NFL" else {"h": (0, 0, 0), "a": (0, 0, 0)}
    P = PM._params()
    wx = info.get("weather", {})
    roof = str(g2.get("roof", "") or "").lower()
    indoor = roof in ("dome", "closed")
    resid_info = dict(neutral=float(ctx["neutral"]), post=ctx["post"], early=ctx["early"], rest_h=ctx["rest_h"],
                      rest_a=ctx["rest_a"], tier_h=ctx["tier_h"], tier_a=ctx["tier_a"], conf_game=ctx["conf_game"],
                      div_game=float(grp == "NFL" and PM.NFL_DIV.get(hk) is not None
                                     and PM.NFL_DIV.get(hk) == PM.NFL_DIV.get(ak)),
                      indoor=float(indoor), wind=0.0 if indoor else wx.get("wind_mph"),
                      temp=70.0 if indoor else wx.get("temp_f"),
                      qb_delta_h=qbi["h"][2], qb_delta_a=qbi["a"][2], qb_new_h=qbi["h"][1], qb_new_a=qbi["a"][1])
    if "price" in present:
        used.add("price")
    lv = LEVELS[grp]
    have = lambda k: k in present  # noqa: E731
    missing = [k for k in lv["REQUIRED"] + lv["RECOMMENDED"] if not have(k)]
    if all(have(k) for k in lv["REQUIRED"] + lv["RECOMMENDED"]):
        quality = "FULL"
    elif all(have(k) for k in lv["REQUIRED"]):
        quality = "PARTIAL"
    else:
        quality = "MINIMAL"
    if info.get("bet_time") is not None:
        used.add("bet time")
        start = game.get("scheduled_start")
        if start and info["bet_time"] >= dt.datetime.fromisoformat(start):
            notes.append("Bet time is at or after the scheduled start: pre-game probabilities do not apply")
    for k in ("rest", "book", "referee", "umpire", "lineups", "lineup", "notes"):
        if k in present:
            notes.append(f"{k.capitalize()} line read but not used (no measured effect for this model)")
    if "qb" in present and grp != "NFL":
        notes.append("QB line not used outside the NFL (no college/CFL starter history)")
    if "weather" in present and grp != "NFL":
        notes.append("Weather line not used outside the NFL (no measured effect)")
    if "book" in present:
        notes.append(f"book {info['book'][0]}")

    out = []
    for c, v in zip(contracts, v2rows):
        row = dict(c)
        fam = (c.get("family") or "").upper()
        side = (c.get("side") or "").upper()
        L = float(c["line"]) if c.get("line") not in (None, "") else 0.0
        p_model = v.get("p")
        push = float(v.get("p_push", 0.0) or 0.0)
        row["p_model"] = p_model
        row["quality"], row["info_missing"] = quality, list(missing)
        if p_model is None:
            row.update(p=None, market_p=None, market_p_assumed=True, info_used=sorted(used), bet="NO BET",
                       basis="family not modelled for American football")
            out.append(row)
            continue
        if push > 1e-12:
            row["p_push"] = push
        rnotes, rused, watch = list(notes), set(used), []
        # ---- market probability at this line
        m_side, how = None, None
        for src in ("price", "close", "opening"):
            if info.get(src):
                m_side, how = _market_side(info[src], fam, side, L)
                if m_side is not None:
                    rused.add(src)
                    how = f"{src}: {how}"
                    break
        assumed = m_side is None
        if assumed:
            m_side = 0.5 if fam != "WINNER" else 0.5
            how = "no price at this line: 0.5 at a standard price assumed"
        row["market_p"] = m_side * (1 - push)
        row["market_p_assumed"] = assumed
        # ---- p
        q_mod = p_model / max(1 - push, 1e-12)
        dec_side = None
        mq, _ = _quote_for(info.get("price"), fam, side, L)
        if mq and mq.get("dec"):
            dec_side = mq["dec"]
        if fam in ("HANDICAP", "TOTAL"):
            mfam = "SP" if fam == "HANDICAP" else "TO"
            a_side = side == "HOME" if mfam == "SP" else side == "OVER"
            LA = (L if side == "HOME" else -L) if mfam == "SP" else L
            if mfam == "SP":
                vv = V1.MR + LA
                pA, pB = float(pm[vv > 1e-9].sum()), float(pm[vv < -1e-9].sum())
                d_mod = ctx["mu_m"] + LA
            else:
                pA, pB = float(pt[V1.TR > LA + 1e-9].sum()), float(pt[V1.TR < LA - 1e-9].sum())
                d_mod = ctx["mu_t"] - LA
            pmod_A = pA / max(pA + pB, 1e-12)  # v1 at the line: the input the residual models were fitted on
            if grp == "NCAA" and mfam == "TO":
                seg = P["segments"]["NCAA TO"]
                f = PM.features(dict(resid_info, L=LA, p_mod=pmod_A, d_mod=d_mod, p_mkt=0.5), "NCAA", "TO")
                qA = PM._apply(seg["fit"], f)
                q = qA if a_side else 1 - qA
                src = "college totals market-residual model (frozen <= 2022; beat the market's log loss 2023-2026)"
                d_ = dec_side or STD_DEC
                if q * d_ - 1 >= 0.0:
                    watch.append("W4")
            elif grp == "PRE":
                q = q_mod
                src = "score model (NFL preseason: beat the 0.5 line in the 2016-2022 closing-line test)"
            else:
                q = m_side
                src = "market probability (no piece beat it out of time here)"
            # ---- WATCH rules
            if grp == "NCAA":
                o_mine, o_opp = _quote_for(info.get("opening"), fam, side, L)
                o_any = [qq for qq in (info.get("opening") or []) if qq["fam"] == fam]
                if o_mine is not None or o_opp is not None:  # the request's line is the opening number
                    rused.add("opening")
                    ofit = P["opening"][f"NCAA {mfam}"]
                    fo = dict(dmod_o=min(max(d_mod, -21), 21), early=ctx["early"], post=ctx["post"])
                    if mfam == "SP":
                        fo.update(aLo=abs(LA), homedog_o=float(LA > 0 and not ctx["neutral"]), covd=0.0,
                                  tier=float(np.sign(ctx["tier_h"] - ctx["tier_a"])))
                    else:
                        fo.update(Llev=LA, tsum=0.0)
                    z = np.array([fo[k] for k in ofit["feats"]])
                    fit = ofit["fit"]
                    mv = float(np.r_[1.0, (z - np.array(fit["mu"])) / np.array(fit["sd"])] @ np.array(fit["beta"]))
                    fav_A = (mv < 0) if mfam == "SP" else (mv > 0)
                    rnotes.append(f"opening-line model: predicted close-minus-open move {mv:+.2f} points "
                                  f"(previous-game cover inputs not known live, set to 0)")
                    if abs(mv) >= ofit["thr"] and fav_A == a_side:
                        watch.append("W1" if mfam == "SP" else "W2")
                    p_side_mod = pmod_A if a_side else 1 - pmod_A
                    if p_side_mod >= 0.58:
                        watch.append("W3")
                elif o_any:
                    rused.add("opening")
                    rnotes.append("the request's line differs from the Opening line: opener rules do not apply")
            if grp == "NFL" and mfam == "TO" and dec_side:
                seg = P["segments"]["NFL TO"]
                pk = _market_side(info.get("price"), fam, "OVER", L)[0]
                f = PM.features(dict(resid_info, L=LA, p_mod=pmod_A, d_mod=d_mod, p_mkt=pk if pk else 0.5), "NFL", "TO")
                qA = PM._apply(seg["fit"], f)
                qw = qA if a_side else 1 - qA
                if qw * dec_side - 1 >= seg["ev_min"]:
                    watch.append("W5")
            elif grp == "NFL" and mfam == "TO":
                rnotes.append("NFL totals WATCH rule needs a Price line (it was tested at real prices)")
        else:  # WINNER
            if not assumed:
                q = m_side
                src = "de-margined moneyline (beat the score model out of time)"
            else:
                q = q_mod
                src = "score model (no moneyline price given)"
        row["p"] = float(q * (1 - push))
        row["info_used"] = sorted(rused)
        if PASSED_RULES:
            raise AssertionError("update the bet logic when a rule passes")
        row["bet"] = ("WATCH: " + "; ".join(WATCH_TEXT[w] for w in dict.fromkeys(watch))) if watch else "NO BET"
        basis = (f"{ctx['comp']}: p = {src}; market {how}; score model alone {q_mod:.3f}"
                 + (" (v2: QB/weather/travel)" if grp == "NFL" else "") + f"; quality {quality}")
        if missing:
            basis += "; missing: " + ", ".join(missing)
        basis += "; no rule has passed a frozen test, so never BET"
        if watch:
            basis += " (WATCH = came close on the test years; research only)"
        vb = v.get("basis", "")
        extra = [n for n in vb.split("; ")[1:] if n and "mean home margin" not in n]
        basis += "; " + "; ".join(rnotes + extra) if (rnotes or extra) else ""
        row["basis"] = basis
        out.append(row)
    return out
