"""Best soccer model (18 December 2026): score model + validated market blend + request information lines.

    from research.model_boost_2026_12_17.soccer.best.predict_best import predict
    rows = predict(game, contracts)        # game, contracts = ml.one_chat_ops.parse_message / contracts_for

What it combines (each piece kept only where validate_best.py shows it helps out of time; numbers in REQUIREMENTS.md):
1. Base score model (../predict.py): first-half goals, 90-minute goals, corners. Walk-forward 2016-2026, beats the
   repository's old approach in 32 of 33 family-years. This is p_model, and p when no price is given.
2. Market blend for 90-minute goals (../market/params/market_params.json "blend_ou25" "all", fitted to 2022):
   logit p = c + a logit(q) + b logit(p_model), q = de-margined Price (or Opening) from the request.
   Test years 2023-2026: log loss 0.67537 vs 0.67558 for the price alone and 0.67949 for the model alone.
3. Close: if a closing price is given, p = the de-margined close (the blend adds nothing at the close).
Not used for p (measured, no out-of-time gain): Referee, Rest, Book, Venue (neutral flag). Not used (no historical
source here): Lineups, Out/Injuries, Weather. A "Home side: neutral" header line still reaches the base model as before.
First-half and corner prices are reported as market_p but never change p: no price history exists to validate it.

bet: always "NO BET" or "WATCH: <rule>". No soccer rule passed its frozen test at a price a bettor could take (the one
rule with a test interval above 0 used best-of-many-books prices that were not takeable), so "BET" is never returned.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOC = HERE.parent
if str(SOC) not in sys.path:
    sys.path.insert(0, str(SOC))
import predict as BASE  # noqa: E402

PASSED_RULES: tuple = ()          # rules whose frozen test-years return interval at a takeable price is above 0: none
WATCH_THRESHOLD = 0.04            # the frozen threshold of ou_resid_open / ou_resid_close / the SC3 forward test
SC3_COMP = "Soccer/Scottish League Two"
VALIDATED_BLEND_FAMILIES = ("TOTAL",)
REQUIRED = ("price",)
RECOMMENDED = ("book", "bet time", "close")
KEY_ALIASES = {"prices": "price", "open": "opening", "injuries": "out", "lineup": "lineups", "umpire": "referee"}
USED_FOR_P = ("price", "opening", "close")
RECORDED_ONLY = ("book", "bet time", "venue", "lineups", "out", "weather", "referee", "rest", "notes")
_BLEND = None


def _blend():
    global _BLEND
    if _BLEND is None:
        _BLEND = json.loads((SOC / "market" / "params" / "market_params.json").read_text())["blend_ou25"]["all"]
    return _BLEND


def _logit(p):
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _expit(z):
    return 1 / (1 + math.exp(-z))


# ------------------------------------------------------------------------------------------ information lines
def info_of(game: dict) -> dict:
    info = {}
    for k, v in (game.get("info") or {}).items():
        k = KEY_ALIASES.get(k.lower().strip(), k.lower().strip())
        info.setdefault(k, []).extend(v if isinstance(v, list) else [v])
    return info


def decimal_odds(text: str):
    t = text.strip().replace("−", "-")
    try:
        v = float(t)
    except ValueError:
        return None
    if (t.startswith("+") or t.startswith("-")) and abs(v) >= 100:
        return 1 + (v / 100 if v > 0 else 100 / abs(v))
    return v if v > 1 else None


ITEM = re.compile(r"^(?P<pre>.*?)\b(?P<side>over|under|o|u)\s*(?P<line>\d+(?:\.\d+)?)\s*(?P<post>[a-z ]*?)\s*@\s*"
                  r"(?P<odds>[+\-−]?\d+(?:\.\d+)?)", re.I)


def _family_words(text: str):
    t = text.lower()
    if "corner" in t:
        return "CORNERS"
    if re.search(r"first half|1st half|\b1h\b|\bfh\b|\bht\b|half", t):
        return "PERIOD"
    if re.search(r"goal|total|90", t):
        return "TOTAL"
    return None


def parse_prices(values: list[str]) -> list[dict]:
    """'First half over 0.5 @ 1.30; Over 2.5 goals @ 1.95; Corners under 10.5 @ -110' -> price items."""
    out = []
    for v in values or []:
        v = re.sub(r"\(.*?\)", " ", v)
        for part in v.split(";"):
            m = ITEM.search(part.strip())
            if not m:
                continue
            odds = decimal_odds(m["odds"])
            if odds is None:
                continue
            side = "OVER" if m["side"].lower().startswith("o") else "UNDER"
            out.append(dict(family=_family_words(m["pre"] + " " + m["post"]), side=side, line=float(m["line"]),
                            odds=odds, text=part.strip()))
    return out


def match_prices(items: list[dict], contracts: list[dict]) -> dict:
    """{(label, family, line): {"OVER": odds, "UNDER": odds}}; an item without a family word must fit one line only."""
    keys = {(c.get("label"), c.get("family"), str(c.get("line"))) for c in contracts}
    found, unmatched = {}, []
    for it in items:
        cands = [k for k in keys if abs(float(k[2]) - it["line"]) < 1e-9 and (it["family"] in (None, k[1]))]
        if len({k[1] for k in cands}) == 1 and cands:
            for k in cands:
                found.setdefault(k, {})[it["side"]] = it["odds"]
        else:
            unmatched.append(it["text"])
    return found, unmatched


def demargin(pr: dict | None):
    """De-margined P(over | no push) from decimal prices; one side only -> other side at a standard 1.91 margin."""
    if not pr:
        return None
    io = 1 / pr["OVER"] if pr.get("OVER") else None
    iu = 1 / pr["UNDER"] if pr.get("UNDER") else None
    if io and iu:
        return io / (io + iu)
    full = 2 / 1.91
    if io:
        return min(max(io / full, 1e-4), 1 - 1e-4)
    if iu:
        return 1 - min(max(iu / full, 1e-4), 1 - 1e-4)
    return None


# ------------------------------------------------------------------------------------------ the combination
def combine_over(d_model: float, family: str, q_price=None, q_open=None, q_close=None) -> dict:
    """P(over | no push) from the score model and whatever market inputs exist. Used by predict and validate_best."""
    q_ref = q_close if q_close is not None else (q_price if q_price is not None else q_open)
    src = "close" if q_close is not None else ("price" if q_price is not None else ("opening" if q_open is not None
                                                                                       else None))
    if q_ref is None:
        return dict(d=d_model, q=0.5, assumed=True, source=None, mode="score model only (no price)")
    if family not in VALIDATED_BLEND_FAMILIES:
        return dict(d=d_model, q=q_ref, assumed=False, source=src,
                    mode="score model only (price recorded; no price history to validate a blend for this family)")
    if src == "close":
        return dict(d=q_close, q=q_close, assumed=False, source=src, mode="de-margined close (blend adds nothing)")
    b = _blend()
    d = _expit(b["c"] + b["a"] * _logit(q_ref) + b["b"] * _logit(d_model))
    return dict(d=d, q=q_ref, assumed=False, source=src,
                mode=f"market blend a={b['a']:.2f} on the {src}, b={b['b']:.2f} on the model")


def watch_rule(family, line, comp, side_over, push, d_model, price, q_price=None, q_open=None, q_close=None):
    """Rules that came close in their frozen tests but never passed at a takeable price. Returns (name, EV) or None.
    ou_resid_close: the bettor's Price vs the de-margined Close; sc3_forward_test: Scottish League Two 2.5.
    ou_resid_open is not used: its trigger at one bookmaker's price (Price vs an Opening reference) lost 8.5% on the
    test years (2,527 bets, 95% -12.8 to -4.0; results/best_watch_replay.csv), so it is not even a WATCH."""
    if family != "TOTAL" or price is None:
        return None

    def ev(d):
        return (1 - push) * ((d if side_over else 1 - d) * price - 1)
    if q_close is not None and ev(q_close) >= WATCH_THRESHOLD:
        return ("ou_resid_close", ev(q_close))
    q = next((x for x in (q_price, q_open) if x is not None), None)
    if comp == SC3_COMP and abs(float(line) - 2.5) < 1e-9 and q is not None:
        gap = d_model - q
        if abs(gap) >= WATCH_THRESHOLD and ((gap > 0) == side_over):
            d = combine_over(d_model, family, q_price=q)["d"]
            return ("sc3_forward_test", ev(d))
    return None


WATCH_TEXT = {
    "ou_resid_close": "price is >= 4% above the close-anchored fair price; frozen test +7.3% (95% +2.3 to +12.2) only at "
                      "best-of-many-books closing prices that were not takeable; at single-book prices the interval "
                      "includes 0 (Betfair exchange +3.3%, -4.4 to +10.8)",
    "sc3_forward_test": "Scottish League Two over/under 2.5, model differs from the price by >= 0.04; post-hoc find, "
                        "pre-registered retest on 2010-2015 not confirmed (+1.9%, -9.0 to +12.5); forward test only",
}


# ------------------------------------------------------------------------------------------ predict
def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    info = info_of(game)
    base = BASE.predict(game, contracts, as_of=as_of)
    prices, unmatched = {}, []
    by_src = {}
    for key in ("price", "opening", "close"):
        by_src[key], um = match_prices(parse_prices(info.get(key, [])), contracts)
        unmatched += [f"{key}: {u}" for u in um]
    m = re.search(r"\[(Soccer/[^;\]]+)", next((r.get("basis", "") for r in base if r.get("basis")), ""))
    comp = m.group(1) if m else None
    groups = {}
    for i, r in enumerate(base):
        groups.setdefault((r.get("label"), r.get("family"), str(r.get("line"))), []).append(i)
    out = [dict(r) for r in base]
    present = sorted(k for k in info if info[k])
    for key, idx in groups.items():
        rows = [out[i] for i in idx]
        fam, line = key[1], key[2]
        if any(r.get("p") is None for r in rows):
            for r in rows:
                r.update(p_model=None, market_p=None, market_p_assumed=True, info_used=[], info_missing=list(REQUIRED),
                         quality="MINIMAL", bet="NO BET")
            continue
        over = next((r for r in rows if r["side"] == "OVER"), None)
        under = next((r for r in rows if r["side"] == "UNDER"), None)
        ref = over or under
        push = float(ref.get("p_push") or 0.0)
        p_over_model = over["p"] if over else 1 - push - under["p"]
        d_model = min(max(p_over_model / max(1e-9, 1 - push), 1e-6), 1 - 1e-6)
        pr_price, pr_open, pr_close = (by_src[s].get(key) for s in ("price", "opening", "close"))
        q_price, q_open, q_close = demargin(pr_price), demargin(pr_open), demargin(pr_close)
        c = combine_over(d_model, fam, q_price, q_open, q_close)
        d = min(max(c["d"], 1e-6), 1 - 1e-6)
        used = []
        for s, q in (("price", q_price), ("opening", q_open), ("close", q_close)):
            if q is not None:
                used.append(s)
        has_price = any(q is not None for q in (q_price, q_open, q_close))
        basis_txt = ref.get("basis", "")
        resolved = not re.search(r"unknown team|not in data", basis_txt)
        if has_price and fam in VALIDATED_BLEND_FAMILIES and resolved:
            quality = "FULL"
        elif has_price or resolved:
            quality = "PARTIAL"
        else:
            quality = "MINIMAL"
        missing = ([] if has_price else ["price"]) + [k for k in REQUIRED if k != "price" and not info.get(k)]
        missing += [k for k in RECOMMENDED if not info.get(k) and not (k == "close" and q_close is not None)]
        ignored = [k for k in present if k in RECORDED_ONLY]
        for r in rows:
            side_over = r["side"] == "OVER"
            p_side = d if side_over else 1 - d
            r["p_model"] = r["p"]
            r["p"] = round(p_side * (1 - push), 6)
            if push > 0:
                r["p_push"] = round(push, 6)
            r["market_p"] = round(c["q"] if side_over else 1 - c["q"], 6)
            r["market_p_assumed"] = bool(c["assumed"])
            r["market_source"] = c["source"]
            r["info_used"] = used
            r["info_missing"] = missing
            r["quality"] = quality
            sp = pr_price.get(r["side"]) if pr_price else None
            if sp:
                r["price"] = sp
                r["ev_at_price"] = round((1 - push) * (p_side * sp - 1), 4)
            rule = watch_rule(fam, line, comp, side_over, push, d_model, sp, q_price, q_open, q_close)
            if rule and rule[0] in PASSED_RULES:
                r["bet"] = f"BET: {rule[0]}"
            elif rule:
                r["bet"] = f"WATCH: {rule[0]}"
            else:
                r["bet"] = "NO BET"
            why = (f"WATCH {rule[0]} (EV {rule[1]:+.3f} at {sp}): {WATCH_TEXT[rule[0]]}; never BET" if rule else
                   "NO BET: no soccer rule passed its frozen test at a takeable price"
                   + ("" if has_price else "; no price given (Price is REQUIRED for any bet statement)"))
            r["basis"] = (f"best model: {c['mode']}; P(over|no push) model {d_model:.3f} -> {d:.3f}"
                          + (f", market {c['q']:.3f} ({c['source']})" if not c["assumed"] else
                             ", market_p 0.5 assumed (no price)")
                          + f" | {why}"
                          + (f" | recorded, not used for p: {', '.join(ignored)}" if ignored else "")
                          + (f" | prices not matched to a line: {'; '.join(unmatched)}" if unmatched else "")
                          + " | " + basis_txt)
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[3]))
    from ml.one_chat_ops import contracts_for, parse_message
    gm = parse_message(sys.stdin.read())
    for r in predict(gm, contracts_for(gm)):
        print(r["label"], r["family"], r["side"], r["line"], r["p"], r.get("p_push", ""), r["market_p"], r["quality"],
              r["bet"])
