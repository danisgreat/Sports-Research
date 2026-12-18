"""Ice hockey best model (BEST_SPEC.md, 18 December 2026): the validated pieces, reading the request's information lines.

    from research.model_boost_2026_12_17.ice_hockey.best.predict_best import predict
    rows = predict(game, contracts)          # game, contracts = ml.one_chat_ops.parse_message / contracts_for

What it combines (each piece kept only where validate_best.py shows it is at least as good out of time; see
REQUIREMENTS.md and results/best_components.csv):

* base: the v4 boost model (../predict.py) for every competition and contract: Poisson attack/defence ratings,
  regulation score grid, OT/SO model, rest/schedule GLM, total shrink. This is p_model (score and schedule only).
* Rest line -> the rest days the v4 rest GLM uses. Without it, rest is taken from the committed results state only
  when that state is at most one day old for the game; otherwise rest is treated as unknown (no back-to-back or
  long-rest flag), because a stale state can miss a game played since.
* NHL, no price: totals use the development-fitted recalibration at the request's line (../market "MODEL"; it beat v4
  out of time); moneylines and puck lines use v4 unchanged (their recalibration did not).
* NHL, Price (or Close) for a moneyline or a +-1.5 puck line: p = the de-margined price (it beat v4 out of time,
  2016-2022 and 2025-26 pooled). For a game total the price sets market_p only: out of time it did not beat the
  recalibrated model (tie on SBR 2018-2022, better on the 2025-26 consensus; pooled interval includes 0).
  The fitted price+model blends never beat the price and are not used.
* NHL, Opening moneyline without a current price: p = OPENBL (opening price + v4 blend, fitted 2016-2022; beat v4
  out of time, the opening price alone did not). An Opening total does not change p (no out-of-time gain), but it
  feeds the only rule that came close: "WATCH: NHL totals at the opening line" (OPENBL expected value >= 0 at the
  opening price; development +5.9% (+2.3 to +9.5), test +3.0% (-2.8 to +8.8): the interval includes 0, so it is
  WATCH, never BET).
* Goalies (confirmed starters), Out/Injuries, Lineups, Venue, Book, Bet time, Weather, Referee, Notes: read and
  reported, but they never change p (starting goalies improved log loss by 0.0001, interval including 0).
* Other competitions: v4 only (with Rest). A price there sets market_p but not p: no price history to validate.

Every row returns: p (side wins; integer lines exclude the push), p_push, p_model, market_p, market_p_assumed,
info_used, info_ignored, info_missing, quality (FULL / PARTIAL / MINIMAL), bet ("NO BET" or "WATCH: <rule>"; never
"BET": no hockey rule has passed its frozen test), basis.

as_of: passed to the base model (an earlier date replays only results dated before it). The market layer and the
WATCH rule were fitted on 2016-2022 games, so for as_of on or before 2022-12-31 they are not used.
"""
from __future__ import annotations

import datetime as dt
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPORT = os.path.dirname(HERE)
MARKET = os.path.join(SPORT, "market")
ROOT = os.path.abspath(os.path.join(SPORT, "../../.."))
for _p in (SPORT, MARKET, ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import predict as PR  # noqa: E402  (v4 base model)
import predict_market as PMK  # noqa: E402  (market layer parameters and price helpers)

FIT_END = "2022-12-31"           # market layer and WATCH rule fitted on 2016-01-01..2022-12-31 only
WATCH_RULE = "NHL totals at the opening line (OPENBL EV >= 0)"
WATCH_RESULT = "development 2018-2022 +5.9% (+2.3 to +9.5) on 2,712 bets; test 2025-26/2026-27 +3.0% (-2.8 to +8.8) on 1,022 bets"
ALIASES = {"prices": "price", "open": "opening", "starters": "goalies", "injuries": "out", "lineup": "lineups",
           "umpire": "referee"}
IGNORED_NOTE = {
    "goalies": "confirmed starters measured +0.0001 log loss (interval includes 0): not used for p",
    "out": "no injury history to validate: not used",
    "lineups": "no line-up history to validate: not used",
    "venue": "read for a neutral flag only; no neutral games in the history to validate: not used for p",
    "book": "recorded only",
    "bet time": "recorded only",
    "weather": "indoor sport: not used",
    "referee": "no referee history: not used",
    "notes": "ignored by the model",
}
ITEM = re.compile(r"^\s*(?P<who>.+?)\s*(?P<line>[+\-\u2212]\d+(?:\.\d+)?|\d+(?:\.\d+)?)?\s*"
                  r"(?:/?\s*(?P<ml>ML|moneyline|h2h))?\s*@\s*(?P<price>[+\-]?\d+(?:\.\d+)?)\s*$", re.I)


# ------------------------------------------------------------------ information lines
def info_of(game: dict) -> dict:
    out = {}
    for k, v in (game.get("info") or {}).items():
        k = ALIASES.get(k.lower().strip(), k.lower().strip())
        out.setdefault(k, []).extend(v if isinstance(v, list) else [v])
    return out


def _who_side(who: str, game: dict):
    w = who.strip().lower()
    if w in ("over", "o"):
        return "OVER"
    if w in ("under", "u"):
        return "UNDER"
    from ml.one_chat_ops import PrepareError, _side
    try:
        return _side(who, game.get("home", ""), game.get("away", ""))
    except PrepareError:
        return None


def parse_prices(values: list, game: dict) -> tuple[dict, list]:
    """'Rangers +1.5 @ 1.65; Flyers -0.5 @ 1.80; Over 5.5 @ 1.95' -> {key: decimal}. Keys: ("ML", side),
    ("HCP", side, line), ("TOT", side, line or None). Returns (prices, items not understood)."""
    out, bad = {}, []
    for v in values:
        for item in str(v).split(";"):
            item = re.sub(r"\(.*?\)", "", item).strip().rstrip(",.")
            if not item:
                continue
            m = ITEM.match(item)
            side = _who_side(m["who"], game) if m else None
            if not m or side is None:
                bad.append(item)
                continue
            try:
                dec = PMK.to_decimal(m["price"])
            except ValueError:
                bad.append(item)
                continue
            line = float(m["line"].replace("\u2212", "-")) if m["line"] else None
            if side in ("OVER", "UNDER"):
                out[("TOT", side, None if line is None else abs(line))] = dec
            elif m["ml"] or line is None or abs(line) == 0.5:
                out[("ML", side)] = dec
            else:
                out[("HCP", side, line)] = dec
    return out, bad


def parse_rest(values: list, game: dict) -> dict:
    """'Rangers 0 (back-to-back); Flyers 2' -> {"AWAY": 1, "HOME": 3}: the gap in days between game dates
    (days of rest + 1), as the v4 rest GLM uses it (gap <= 1 back-to-back, gap >= 4 long rest)."""
    out = {}
    for v in values:
        for item in str(v).split(";"):
            t = item.strip()
            if not t:
                continue
            num = re.search(r"(?<![\w.])(\d+)(?![\w.])", t)
            b2b = re.search(r"back.?to.?back|\bb2b\b", t, re.I)
            cut = min([x.start() for x in (num, b2b, re.search(r"[(:=]", t)) if x] or [len(t)])
            side = _who_side(t[:cut].strip(), game)
            if side not in ("HOME", "AWAY"):
                continue
            if num:
                out[side] = int(num.group(1)) + 1
            elif b2b:
                out[side] = 1
    return out


def _key_for(r):
    fam, side = r.get("family"), r.get("side")
    try:
        line = float(r.get("line"))
    except (TypeError, ValueError):
        line = 0.0
    if fam == "WINNER" or (fam == "HANDICAP" and abs(line) == 0.5):
        other = "AWAY" if side == "HOME" else "HOME"
        return ("ML", side), ("ML", other)
    if fam == "HANDICAP":
        other = "AWAY" if side == "HOME" else "HOME"
        return ("HCP", side, line), ("HCP", other, -line)
    if fam == "TOTAL":
        other = "UNDER" if side == "OVER" else "OVER"
        return ("TOT", side, abs(line)), ("TOT", other, abs(line))
    return None, None


def _lookup(prices, key):
    if key is None:
        return None
    if key in prices:
        return prices[key]
    if key[0] == "TOT":
        return prices.get(("TOT", key[1], None))
    return None


def demargin(prices, key, okey, margin):
    """De-margined probability of `key`'s side (given no push), or None. Both sides: multiplicative; one side: the
    development median overround is removed."""
    da, db = _lookup(prices, key), _lookup(prices, okey)
    if da and db:
        ia, ib = 1 / da, 1 / db
        return ia / (ia + ib), "both sides de-margined"
    if da:
        return min(max((1 / da) / (1 + margin), 1e-4), 1 - 1e-4), f"one side, median margin {margin:.3f} removed"
    if db:
        return 1 - min(max((1 / db) / (1 + margin), 1e-4), 1 - 1e-4), f"one side, median margin {margin:.3f} removed"
    return None, None


def _logit(p):
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _sig(z):
    return 1 / (1 + math.exp(-z))


def _day(iso):
    return (dt.datetime.fromisoformat(iso).astimezone(dt.timezone.utc).date() - dt.date(1970, 1, 1)).days


# ------------------------------------------------------------------ base model with the rest override
def _base(game, contracts, as_of, rest_h, rest_a):
    """v4 rows, with the rest gaps the GLM sees replaced where rest_h / rest_a is not None."""
    orig = PR._features

    def patched(rh, ra, *a, **k):
        return orig(rh if rest_h is None else rest_h, ra if rest_a is None else rest_a, *a, **k)

    PR._features = patched
    try:
        return PR.predict(game, contracts, as_of=as_of)
    finally:
        PR._features = orig


def _rest_plan(game, info, as_of, force_stale=False):
    """Rest gaps for (home, away) and a note. None = use the base model's state-derived gap."""
    given = parse_rest(info.get("rest", []), game) if info.get("rest") else {}
    P = PR._load()["params"]
    state_day = P["state_day"]
    if as_of is not None and (dt.date.fromisoformat(as_of[:10]) - dt.date(1970, 1, 1)).days <= state_day:
        last_known = (dt.date.fromisoformat(as_of[:10]) - dt.date(1970, 1, 1)).days - 1
    else:
        last_known = state_day - 1
    gday = _day(game["scheduled_start"]) if game.get("scheduled_start") else state_day + 1
    stale = gday - last_known >= 2 or force_stale
    plan, notes = {}, []
    for side in ("HOME", "AWAY"):
        if side in given:
            plan[side] = min(given[side], 30)
            notes.append(f"{side.lower()} rest gap {given[side]} d (Rest line)")
        elif stale:
            plan[side] = 2
            notes.append(f"{side.lower()} rest unknown (the results state ends {gday - last_known} d before the game; "
                         "no Rest line): no back-to-back/long-rest flag")
        else:
            plan[side] = None
    return plan.get("HOME"), plan.get("AWAY"), notes, stale, bool(given)


# ------------------------------------------------------------------ main
def predict(game: dict, contracts: list, as_of: str | None = None, _force_stale: bool = False) -> list:
    """_force_stale (validation only): treat the results state as stale, as in live use more than a day after it."""
    info = info_of(game)
    comp = PR.resolve_comp(game.get("competition", ""))
    stage_pre = bool(re.search(r"pre-?season", " ".join(game.get("lines", [])) + game.get("competition", ""), re.I))
    nhl = comp == "NHL" and not stage_pre
    layer_ok = as_of is None or as_of[:10] > FIT_END
    MP = PMK._params()
    mg = MP["margins"]
    rest_h, rest_a, rest_notes, stale, rest_given = _rest_plan(game, info, as_of, _force_stale)

    prices, bad_p = parse_prices(info.get("price", []), game)
    closes, bad_c = parse_prices(info.get("close", []), game)
    opens, bad_o = parse_prices(info.get("opening", []), game)
    # an extra contract at the opening total line, for the WATCH rule
    req_tot = [c for c in contracts if c.get("family") == "TOTAL"]
    open_lines = sorted({k[2] if k[2] is not None else (abs(float(req_tot[0]["line"])) if req_tot else None)
                         for k in opens if k[0] == "TOT"} - {None})
    extra = [dict(label=f"_OPEN{i}", family="TOTAL", side="OVER", line=str(L), endpoint="FULL_GAME_INCL_OT_SO")
             for i, L in enumerate(open_lines)]
    base = _base(game, list(contracts) + extra, as_of, rest_h, rest_a)
    base_extra = {float(r["line"]): r for r in base if str(r.get("label", "")).startswith("_OPEN")}
    base = [r for r in base if not str(r.get("label", "")).startswith("_OPEN")]

    # WATCH rule: NHL total at the opening line, OPENBL expected value >= 0 at the opening price
    watch = {}
    if nhl and layer_ok and open_lines:
        c = MP["models"]["TOT_OPEN"]["OPENBL"]
        for L in open_lines:
            r = base_extra.get(L)
            if r is None or r.get("p") is None:
                continue
            push = float(r.get("p_push", 0) or 0)
            pm_over = r["p"] / max(1 - push, 1e-9)
            k_o, k_u = ("TOT", "OVER", L), ("TOT", "UNDER", L)
            d_o, d_u = _lookup(opens, k_o), _lookup(opens, k_u)
            q_o, _ = demargin(opens, k_o, k_u, mg["tot_o"])
            assumed = q_o is None
            if assumed:
                q_o = 0.5
            fair = 1 / (0.5 * (1 + mg["tot_o"]))
            p_ob = _sig(c["intercept"] + c["logit_p_mkt_open"] * _logit(q_o) + c["logit_p_model"] * _logit(pm_over))
            ev_o = p_ob * (d_o or (fair if assumed else 0)) - 1 if (d_o or assumed) else None
            ev_u = (1 - p_ob) * (d_u or (fair if assumed else 0)) - 1 if (d_u or assumed) else None
            for sd, ev, ev2 in (("OVER", ev_o, ev_u), ("UNDER", ev_u, ev_o)):
                if ev is not None and ev >= 0 and (ev2 is None or ev > ev2 or (sd == "OVER" and ev == ev2)):
                    watch[(sd, L)] = (ev, p_ob if sd == "OVER" else 1 - p_ob, assumed)

    present = set(info)
    out = []
    for r in base:
        r = dict(r)
        p_model = r.get("p")
        r["p_model"] = p_model
        used, notes = [], []
        if rest_given:
            used.append("rest")
        if p_model is None:
            r.update(market_p=None, market_p_assumed=True, info_used=used, info_ignored=sorted(present & set(IGNORED_NOTE)),
                     info_missing=[], quality="MINIMAL", bet="NO BET")
            out.append(r)
            continue
        push = float(r.get("p_push", 0) or 0)
        kind = PMK._kind(r)            # ML / PL (+-1.5) / TOT / None
        key, okey = _key_for(r)
        mkey = {"ML": "ml_c", "PL": "pl_c", "TOT": "tot_c"}.get(kind, "ml_c")
        q_now, how_now, src_now = None, None, None
        for nm, book in (("price", prices), ("close", closes)):
            q, how = demargin(book, key, okey, mg[mkey])
            if q is not None:
                q_now, how_now, src_now = q, how, nm
                break
        q_open, how_open = demargin(opens, key, okey, mg.get(mkey.replace("_c", "_o"), mg[mkey]))
        pc_model = p_model / max(1 - push, 1e-9)
        if q_now is not None:
            r["market_p"], r["market_p_assumed"] = q_now * (1 - push), False
            used.append(src_now)
        elif q_open is not None:
            r["market_p"], r["market_p_assumed"] = q_open * (1 - push), False
            used.append("opening")
        else:
            r["market_p"], r["market_p_assumed"] = 0.5 * (1 - push), True
        # ---- p
        pc = pc_model
        if nhl and kind is not None and layer_ok:
            is_a = r.get("side") in ("HOME", "OVER")
            if q_now is not None and kind in ("ML", "PL"):
                pc = q_now
                notes.append(f"p = de-margined {src_now} ({how_now}): out of time the NHL {kind} price beat v4 "
                             "(pooled 2016-2022 + 2025-26 log loss, interval below 0)")
            elif q_open is not None and kind == "ML":
                c = MP["models"]["ML_OPEN"]["OPENBL"]
                pa = _sig(c["intercept"] + c["logit_p_mkt_open"] * _logit(q_open if is_a else 1 - q_open)
                          + c["logit_p_model"] * _logit(pc_model if is_a else 1 - pc_model))
                pc = pa if is_a else 1 - pa
                notes.append(f"p = opening-price blend OPENBL (opening {how_open}, fitted 2016-2022): it beat v4 out of "
                             "time; the opening price alone did not")
            elif kind == "TOT":
                cc = MP["models"]["TOT"]["MODEL"]
                pa = _sig(cc["intercept"] + cc["logit_p_model"] * _logit(pc_model if is_a else 1 - pc_model))
                pc = pa if is_a else 1 - pa
                notes.append("p = NHL totals recalibration of v4 at the request's line (fitted 2016-2022; beat v4 out of time)")
                if q_now is not None:
                    notes.append(f"the {src_now} sets market_p only: on totals the closing price did not beat this "
                                 "recalibration out of time (SBR 2018-2022 tie, 2025-26 consensus better; pooled interval "
                                 "includes 0)")
            else:
                notes.append("no current price: v4 unchanged (the NHL moneyline/puck-line recalibration did not beat v4 "
                             "out of time)")
        elif q_now is not None or q_open is not None:
            why = ("not the NHL" if not nhl else "contract type not validated against prices" if kind is None
                   else "as_of inside the price layer's fit window")
            notes.append(f"price read into market_p only ({why}): p = v4")
        r["p"] = min(max(pc * (1 - push), 1e-6), 1 - 1e-6)
        if push > 0:
            r["p_push"] = push
        # ---- bet
        r["bet"] = "NO BET"
        if r.get("family") == "TOTAL" and watch:
            try:
                L = abs(float(r.get("line")))
            except (TypeError, ValueError):
                L = None
            hit = watch.get((r.get("side"), L))
            if hit:
                ev, p_ob, assumed = hit
                r["bet"] = f"WATCH: {WATCH_RULE}"
                notes.append(f"WATCH rule fired at the opening line {L:g}: OPENBL p {p_ob:.3f}, EV {ev:+.3f} at the "
                             f"{'assumed fair 50/50 + margin' if assumed else 'given'} opening price; {WATCH_RESULT}; "
                             "the test interval includes 0, so this is not a bet")
                if "opening" not in used:
                    used.append("opening")
            else:
                for (sd, L2), (ev, p_ob, _) in watch.items():
                    if sd == r.get("side") and L2 != L:
                        notes.append(f"WATCH rule fired for {sd.lower()} {L2:g} at the opener, not this line")
        if r["bet"] == "NO BET":
            notes.append("NO BET: no ice hockey rule has passed its frozen test (return interval above 0 on untouched years)")
        # ---- information bookkeeping
        missing = []
        if q_now is None:
            missing.append("price")
        if nhl and kind == "TOT" and not any(k[0] == "TOT" for k in opens):
            missing.append("opening")  # the WATCH rule needs the opening total
        if stale and not rest_given:
            missing.append("rest")
        rec_missing = [k for k in missing if k != "price"]
        if q_now is not None and not rec_missing:
            r["quality"] = "FULL"
        elif q_now is not None or rest_given or q_open is not None:
            r["quality"] = "PARTIAL"
        else:
            r["quality"] = "MINIMAL"
        if bad_p or bad_c or bad_o:
            notes.append("price items not understood: " + "; ".join(bad_p + bad_c + bad_o))
        ign = sorted(k for k in present if k in IGNORED_NOTE)
        if ign:
            notes.append("read but not used: " + "; ".join(f"{k} ({IGNORED_NOTE[k]})" for k in ign))
        if any(re.search(r"neutral", v, re.I) for v in info.get("venue", [])) and not game.get("neutral"):
            notes.append("Venue says neutral: the home edge is kept (no neutral games in the history to validate removing it)")
        r["info_used"] = sorted(set(used))
        r["info_ignored"] = ign
        r["info_missing"] = missing
        r["basis"] = (r.get("basis") or "") + "; " + "; ".join(rest_notes + notes)
        out.append(r)
    return out


if __name__ == "__main__":
    from ml.one_chat_ops import parse_message, contracts_for
    msg = sys.stdin.read() if sys.argv[1:] == ["-"] else (
        "Upcoming Ice Hockey Game: NY Rangers @ PHI Flyers, NHL,\nEstimated Game Time Start: 17 December 2026, 11:37 PM AEDT "
        "(can be delayed so continue the process as normal)\n(including OT)\nRangers +1.5\nFlyers -0.5/ML\n"
        "Combined Total: Over/Under 5.5 Goals\n")
    g = parse_message(msg)
    for row in predict(g, contracts_for(g)):
        print(row["label"], row["side"], row["family"], row["line"], round(row["p"], 4), "model", round(row["p_model"], 4),
              "mkt", round(row["market_p"], 4), row["quality"], row["bet"], row["info_used"], row["info_missing"])
