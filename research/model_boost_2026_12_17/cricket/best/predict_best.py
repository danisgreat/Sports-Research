"""Best cricket model for the owner's request format, reading the request's information lines (research only, 18 Dec 2026).

    from predict_best import predict
    rows = predict(game, contracts, as_of=None)      # game/contracts from ml.one_chat_ops.parse_message / contracts_for

    python research/model_boost_2026_12_17/cricket/best/predict_best.py request.txt [--as-of 2026-12-13]

What it combines (each piece validated out of time; see REQUIREMENTS.md and results/best_*.csv):
  1. the base model (../predict.py): walk-forward T20/Hundred/ODI first-innings totals and early-overs runs, with the
     chase simulation when the named side bats second;
  2. the request's information lines (game["info"], REQ-v7), each allowed to move p only where validate_best.py showed
     it improves out-of-time log loss (params/best_params.json):
        Batting first / Toss -> the named side's batting order (all targets; the biggest single input)
        Venue                -> the ground's scoring residual and each side's familiarity with the city (all targets)
        Lineups              -> the announced XI replaces the last team sheet (T20 over 6 / Hundred 25 balls, ODI
                                overs 5 and 10 only; it did not help full-innings totals)
        Out                  -> absent players dropped from the last team sheet (T20 over 6 / Hundred 25 balls only)
  3. the market blend (../market/predict_market.py): logit p = (1-w) logit(market) + w logit(model) + c with w = 1,
     c = 0 chosen on the owner's logged lines, i.e. the model's own probability. Market v1's [0.02, 0.98] clip is NOT
     applied: it cost log loss out of time (results/best_clip.csv) and on the logged lines. Prices (Price / Close /
     Opening lines) give market_p and the expected return at that price; they do not move p (w = 1).
There is no historical innings-runs or powerplay price anywhere public, so no betting rule has passed a frozen test:
"bet" is always "NO BET" or "WATCH: <rule>" (a rule whose return interval includes zero), never "BET".

Each returned contract row adds:
  p, p_push           side wins / pushes (integer lines); p + p(other side) + p_push = 1
  p_model             the score-only model's p for the side (with the information it used, before the market blend)
  market_p            the market's probability for the side, no push (Price, else Close, else Opening; de-margined)
  market_p_assumed    True when no price was given and market_p = 0.5 at the request's line
  ev_at_price         p * price + p_push - 1 at the side's own price, when given
  p_if_batting_first, p_if_chasing, p_pre_toss, batting_order ("named side bats first" | "named side chases" | "unknown")
  info_used, info_missing, info_ignored, quality ("FULL" | "PARTIAL" | "MINIMAL"), bet, basis
"""
from __future__ import annotations

import json
import math
import re
import sys
import unicodedata
from contextlib import contextmanager
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPORT = HERE.parent
ROOT = SPORT.parents[2]
for _p in (str(SPORT), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import model as M  # noqa: E402
import predict as base  # noqa: E402  (research/model_boost_2026_12_17/cricket/predict.py)

STD_OVERROUND = 2 / 1.91 - 1          # a standard 1.91 / 1.91 two-way line
MIN_XI_MATCHED = 8                     # names of an announced XI that must be found before the XI is used
BLEND_CLIP = 1e-6                      # numerical guard only (market v1's 0.02 clip hurt out of time: best_clip.csv)


@lru_cache(maxsize=1)
def tables():
    best = json.loads((HERE / "params" / "best_params.json").read_text())
    players = json.loads((HERE / "params" / "players.json").read_text())
    venues = json.loads((HERE / "params" / "venues.json").read_text())["venues"]
    market = json.loads((SPORT / "market" / "params" / "market_params.json").read_text())
    return best, players, venues, market


def _words(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii").lower()
    return re.findall(r"[a-z0-9]+", s)


def _which_side(text: str, game: dict) -> str | None:
    """The team (game home/away name) that `text` names: all of a side's distinctive words, or a shortened name."""
    tw = set(_words(text))
    hits = []
    for side in ("home", "away"):
        nw = _words(game[side])
        if nw and all(w in tw for w in nw):
            hits.append(game[side])
    if len(hits) == 1:
        return hits[0]
    other = {s: set(_words(game[s])) for s in ("home", "away")}
    hits = [game[s] for s in ("home", "away")
            if (other[s] - other["away" if s == "home" else "home"]) & tw]
    return hits[0] if len(hits) == 1 else None


# ---------------------------------------------------------------------------------------------- information lines
def batting_order(info: dict, game: dict) -> tuple[str | None, str, str | None]:
    """(team batting first, how it was read, warning)."""
    for v in info.get("batting first", []):
        t = _which_side(v, game)
        if t:
            return t, f"Batting first: {v}", None
        return None, "", f"'Batting first: {v}' names neither side; batting order treated as unknown"
    for v in info.get("toss", []):
        low = v.lower()
        t = _which_side(re.split(r"\b(?:won|chose|elected|opted|will|to|bat|bowl|field)\b", v, maxsplit=1)[0], game) or \
            _which_side(v, game)
        if not t:
            return None, "", f"'Toss: {v}' names neither side; batting order treated as unknown"
        other = game["away"] if t == game["home"] else game["home"]
        if re.search(r"\b(bowl|field|bowling|fielding)\b", low):
            return other, f"Toss: {v} (winner bowls)", None
        if re.search(r"\bbat(ting)?\b", low):
            return t, f"Toss: {v} (winner bats)", None
        return None, "", f"'Toss: {v}' gives no decision (bat / bowl); batting order treated as unknown"
    return None, "", None


def read_venue(info: dict, state: dict):
    """(ground name for the model, city, note) or (None, None, note)."""
    vals = info.get("venue", [])
    if not vals:
        return None, None, ""
    raw = re.sub(r"\(\s*neutral\s*\)|\bneutral\b", "", vals[0], flags=re.I).strip(" ,")
    _, _, venues, _ = tables()
    known = set(state["venue"]) | set(venues)
    key = M.venue_key(raw)
    if key not in known:
        w = set(key.split())
        cand = [k for k in known if w and (w <= set(k.split()) or (set(k.split()) <= w and len(k.split()) >= 1))
                and k != "?"]
        cand = [k for k in cand if "nursery" not in k] or cand
        key = cand[0] if len(cand) == 1 else None
    if key is None or key not in state["venue"]:
        return None, None, f"venue {raw!r} not found in the history; venue effect 0"
    name, city = venues.get(key, [raw, ""])
    if "," in raw and not city:
        city = raw.split(",")[-1].strip()
    return name, city, f"venue {raw!r} read as {name!r} ({city or 'city unknown'})"


def _team_lists(info: dict, key: str, game: dict) -> tuple[dict, list]:
    """{team: [names]} from 'Team: a, b; Team2: c' values; unreadable parts returned as warnings."""
    out, warn = {}, []
    for v in info.get(key, []):
        for part in re.split(r";", v):
            if ":" not in part:
                if part.strip():
                    warn.append(f"{key} part {part.strip()!r} has no 'Team:'")
                continue
            team, names = part.split(":", 1)
            t = _which_side(team, game)
            if not t:
                warn.append(f"{key} team {team.strip()!r} is neither side")
                continue
            lst = [n.strip() for n in re.split(r",|\n", names) if n.strip() and n.strip().lower() not in ("none", "-")]
            out.setdefault(t, []).extend(lst)
    return out, warn


def match_player(name: str, team: str, sheet: list | None, table: dict) -> str | None:
    """Cricsheet id for a written player name ('Kieron Pollard', 'KA Pollard', 'Pollard'), preferring the team's sheet,
    then players who played for the team, then the most recent."""
    w = _words(name)
    if not w:
        return None
    cands = []
    for pid, (cs_name, teams, last) in table.items():
        cw = _words(cs_name)
        if not cw:
            continue
        if cw == w:
            score = 3
        elif cw[-1] == w[-1] and (len(w) == 1 or cw[0][0] == w[0][0]):
            score = 2 if len(w) > 1 else 1
        elif len(w) > 1 and len(cw) > 1 and " ".join(cw[-2:]) == " ".join(w[-2:]):
            score = 2
        else:
            continue
        on_sheet = bool(sheet) and pid in sheet
        for_team = any(M.canon(team) == t or set(_words(team)) <= set(_words(t)) for t in teams)
        cands.append((score, on_sheet, for_team, last, pid))
    if not cands:
        return None
    cands.sort(reverse=True)
    top = cands[0]
    rivals = [c for c in cands[1:] if c[:3] == top[:3]]
    if rivals and not (top[1] or top[2]):
        return None
    if rivals and top[0] < 3 and not top[1]:
        # two players of the same initial and surname for the same team: only the one on the sheet is safe
        return None
    return top[4]


# ---------------------------------------------------------------------------------------------- prices
def _decimal(x: str) -> float:
    v = float(x.replace("−", "-"))
    if abs(v) >= 100:
        return 1 + (100 / abs(v) if v < 0 else v / 100)
    return v


PRICE_PART = re.compile(r"(?P<pre>.*?)\b(?P<side>over|under|o|u)\b\s*(?P<line>\d+(?:\.\d+)?)?[^@]*@\s*(?P<odds>[+\-−]?\d+(?:\.\d+)?)",
                        re.I)


def read_prices(info: dict, rows: list[dict], game: dict) -> tuple[dict, list]:
    """{(label, side): {key: decimal price}} for Price / Close / Opening lines that match a contract's side and line."""
    out, warn = {}, []
    for key in ("price", "prices", "close", "opening", "open"):
        for v in info.get(key, []):
            v = re.sub(r"\(posted.*?\)", "", v, flags=re.I)
            for part in v.split(";"):
                m = PRICE_PART.search(part)
                if not m:
                    if part.strip():
                        warn.append(f"{key} part {part.strip()!r} not read (want 'Over 176.5 @ 1.91')")
                    continue
                side = "OVER" if m["side"].lower().startswith("o") else "UNDER"
                line = float(m["line"]) if m["line"] else None
                cand = [r for r in rows if r["side"] == side and (line is None or float(r["line"]) == line)]
                team = _which_side(m["pre"], game) if m["pre"].strip() else None
                if len(cand) > 1 and team:
                    cand = [r for r in cand if r.get("_named") == team]
                if len(cand) != 1:
                    warn.append(f"{key} part {part.strip()!r} matches {len(cand)} contracts; not used")
                    continue
                k = "price" if key == "prices" else "opening" if key == "open" else key
                out.setdefault((cand[0]["label"], side), {})[k] = _decimal(m["odds"])
    return out, warn


def market_prob(prices: dict, label: str, side: str) -> tuple[float, bool, str, str | None]:
    """(market_p for the side, assumed?, note, info key used)."""
    other = "UNDER" if side == "OVER" else "OVER"
    mine, theirs = prices.get((label, side), {}), prices.get((label, other), {})
    for k in ("price", "close", "opening"):
        a, b = mine.get(k), theirs.get(k)
        if a and b:
            ia, ib = 1 / a, 1 / b
            return ia / (ia + ib), False, f"{k} {a:.3f}/{b:.3f} de-margined (overround {ia + ib - 1:.1%})", k
        if a or b:
            p = (1 / a) / (1 + STD_OVERROUND) if a else 1 - (1 / b) / (1 + STD_OVERROUND)
            return p, False, f"{k} one side only ({a or b:.3f}); a standard {STD_OVERROUND:.1%} overround assumed", k
    return 0.5, True, "no price given: the request's line read as the market's 50% point", None


# ---------------------------------------------------------------------------------------------- team sheets
@contextmanager
def _sheets(overrides: dict, extra: dict | None):
    """Run base.predict with team sheets replaced ({team_key: [ids]}) and, on the committed state, the extra player
    records of params/players.json (ratings as of the same cutoff). Leak-free replays rebuild every record."""
    orig_c, orig_l = base.committed, base._leakfree

    def inject(state, add):
        s = dict(state)
        s["sheet"] = {**state["sheet"], **overrides}
        if add:
            s["bat"] = {**add["bat"], **state["bat"]}
            s["bowl"] = {**add["bowl"], **state["bowl"]}
        return s

    def committed():
        params, state = orig_c()
        return params, inject(state, extra)

    def leakfree(as_of):
        params, state, through = orig_l(as_of)
        return params, inject(state, None), through

    base.committed, base._leakfree = committed, leakfree
    try:
        yield
    finally:
        base.committed, base._leakfree = orig_c, orig_l


def _target_of(row: dict, game: dict, state: dict) -> tuple[str, str, str]:
    n_total = 50 if "50_OVERS" in row.get("endpoint", "") else 20
    comp, fmt, gender, _, _ = base.resolve_comp(game, n_total, state)
    if row["family"] == "TEAM_TOTAL":
        return ("ODI_total" if fmt == "ODI" else "T20_total"), fmt, gender
    n = int(re.search(r"OVER_(\d+)", row["period"]).group(1))
    key, _, _ = base.period_key(fmt, n, state.get("_targets") or base.committed()[0]["targets"])
    return key, fmt, gender


def _logit(p, clip):
    p = min(max(p, clip), 1 - clip)
    return math.log(p / (1 - p))


# ---------------------------------------------------------------------------------------------- predict
@lru_cache(maxsize=4)
def _leakfree_cached(as_of_iso: str):
    return _ORIG_LEAKFREE(date.fromisoformat(as_of_iso))


_ORIG_LEAKFREE = base._leakfree


@contextmanager
def _cached_replay():
    """base.predict rebuilds the leak-free state on every call; reuse one rebuild per as_of within this module."""
    orig = base._leakfree
    base._leakfree = lambda d: _leakfree_cached(d.isoformat())
    try:
        yield
    finally:
        base._leakfree = orig


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    with _cached_replay():
        return _predict(game, contracts, as_of)


def _predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    best, players, _, mkt = tables()
    contracts = [dict(c) for c in contracts]
    info = {k.lower(): v for k, v in (game.get("info") or {}).items()}
    k_lineups = "lineups" if "lineups" in info else "lineup"
    k_out = "out" if "out" in info else "injuries"
    if as_of and date.fromisoformat(as_of) <= base.CUTOFF + timedelta(days=1):
        _, state, _ = base._leakfree(date.fromisoformat(as_of))   # sheets, venues and teams known before as_of only
    else:
        _, state = base.committed()
    notes, warn = [], []

    bats_first, order_note, w = batting_order(info, game)
    if w:
        warn.append(w)
    vname, vcity, vnote = read_venue(info, state)
    if vnote:
        notes.append(vnote)
    reduced = None
    for v in info.get("format", []):
        m = re.search(r"(\d+)\s*(over|ball)", v, re.I)
        if m and not ((m[2].lower() == "over" and int(m[1]) in (20, 50)) or (m[2].lower() == "ball" and int(m[1]) == 100)):
            reduced = v
    if reduced:
        warn.append(f"Format {reduced!r}: reduced-overs games are not modelled; p is for the full allocation")

    # named side of each contract
    for r in contracts:
        if r.get("family") in ("TEAM_TOTAL", "PERIOD"):
            try:
                r["_named"] = base.named_side(r, game)
            except ValueError:
                r["_named"] = None

    # team sheets from Lineups / Out
    lineups, w1 = _team_lists(info, k_lineups, game)
    outs, w2 = _team_lists(info, k_out, game)
    warn += w1 + w2
    sheet_xi, sheet_out, xi_note = {}, {}, []
    fams = {}
    for r in contracts:
        if r.get("family") in ("TEAM_TOTAL", "PERIOD") and r.get("_named"):
            key, fmt, gender = _target_of(r, game, state)
            fams[(fmt, gender)] = True
    for (fmt, gender) in fams:
        for team in (game["home"], game["away"]):
            tname, _ = base.resolve_team(team, fmt, gender, state)
            tkey = M.team_key(tname, fmt, gender)
            last = state["sheet"].get(tkey)
            if team in lineups:
                ids, miss = [], []
                for nm in lineups[team]:
                    pid = match_player(nm, tname, last, players["names"])
                    if pid:
                        ids.append(pid)
                    else:
                        miss.append(nm)
                        ids.append(f"unknown:{nm}")
                found = len(ids) - len(miss)
                if found >= MIN_XI_MATCHED:
                    sheet_xi[tkey] = ids
                    xi_note.append(f"{team} XI: {found}/{len(ids)} names found" + (f" (not found: {', '.join(miss)})"
                                                                                  if miss else ""))
                else:
                    warn.append(f"{team} lineup: only {found} of {len(ids)} names found; last team sheet kept")
            if team in outs and last:
                drop = set()
                for nm in outs[team]:
                    pid = match_player(nm, tname, last, players["names"])
                    if pid and pid in last:
                        drop.add(pid)
                    else:
                        xi_note.append(f"Out {nm!r}: not on {team}'s last team sheet")
                if drop:
                    sheet_out[tkey] = [p for p in last if p not in drop]

    extra = {"bat": players["bat"], "bowl": players["bowl"]}
    venue_kw = dict(venue=vname or "", city=vcity or "")
    rows = base.predict(game, contracts, as_of=as_of, **venue_kw)
    rows_nov = base.predict(game, contracts, as_of=as_of) if vname else rows
    rows_xi = rows_out = None
    if sheet_xi:
        with _sheets(sheet_xi, extra):
            rows_xi = base.predict(game, contracts, as_of=as_of, **venue_kw)
    if sheet_out:
        with _sheets(sheet_out, extra):
            rows_out = base.predict(game, contracts, as_of=as_of, **venue_kw)

    # choose, per contract, the version its validated keys allow
    chosen, used_rows = [], []
    for i, r in enumerate(rows):
        used = set()
        if r.get("p") is None:
            chosen.append(r)
            used_rows.append(used)
            continue
        key, fmt, gender = _target_of(r, game, state)
        named = r.get("_named") or contracts[i].get("_named")
        team_keys = {M.team_key(base.resolve_team(t, fmt, gender, state)[0], fmt, gender)
                     for t in (game["home"], game["away"])}
        venue_ok = bool(vname) and bool(best["venue"].get(key))
        pick = r if venue_ok else rows_nov[i]
        if venue_ok:
            used.add("venue")
            if rows_xi is not None and best["lineups"].get(key) and team_keys & set(sheet_xi):
                pick = rows_xi[i]
                used.add(k_lineups)
            elif rows_out is not None and best["out"].get(key) and team_keys & set(sheet_out):
                pick = rows_out[i]
                used.add(k_out)
        elif vname:
            notes.append(f"venue not used for {key}: not validated for that target")
        r2 = dict(pick)
        r2["_key"], r2["_named"] = key, named
        chosen.append(r2)
        used_rows.append(used)

    priced, pwarn = read_prices(info, [r for r in chosen if r.get("p") is not None], game)
    warn += pwarn
    by_label = {}
    for r in chosen:
        if r.get("p") is not None:
            by_label.setdefault(r["label"], {})[r["side"]] = r
    w_m, c_m, clip = float(mkt["w"]), float(mkt["c"]), BLEND_CLIP
    watch = best["watch_rules"][0]
    given = {k for k in info if info[k]}
    out = []
    for r, used in zip(chosen, used_rows):
        r = {k: v for k, v in r.items() if not k.startswith("_") or k in ("_key", "_named")}
        pair = by_label.get(r.get("label"), {})
        if r.get("p") is None or set(pair) != {"OVER", "UNDER"}:
            r.update(p_model=None, market_p=None, market_p_assumed=True, info_used=[], info_ignored=sorted(given),
                     info_missing=[], quality="MINIMAL", bet="NO BET",
                     basis=f"NO BET: not modelled. {r.get('basis', '')}")
            r.pop("_key", None)
            r.pop("_named", None)
            out.append(r)
            continue
        key, named = r.pop("_key"), r.pop("_named")
        o, u = pair["OVER"], pair["UNDER"]
        if bats_first and named:
            first = bats_first == named
            po, pu, push = (o["p"], u["p"], o["p_push"]) if first else \
                (o["p_if_chasing"], u["p_if_chasing"], o["p_push_if_chasing"])
            order = "named side bats first" if first else "named side chases"
            used.add("batting first" if "batting first" in info else "toss")
        else:
            po, pu = o["p_pre_toss"], u["p_pre_toss"]
            push = 0.5 * (o["p_push"] + o["p_push_if_chasing"])
            order = "unknown"
        side_over = r["side"] == "OVER"
        q_over = po / (po + pu) if po + pu > 0 else 0.5
        m_side, assumed, mnote, mkey = market_prob(priced, r["label"], r["side"])
        m_over = m_side if side_over else 1 - m_side
        d_over = 1 / (1 + math.exp(-((1 - w_m) * _logit(m_over, 1e-9) + w_m * _logit(q_over, clip) + c_m)))
        dec = d_over if side_over else 1 - d_over
        p = dec * (1 - push)
        p_model = (po if side_over else pu)
        if mkey:
            used.add({"price": "price" if "price" in info else "prices",
                      "opening": "opening" if "opening" in info else "open"}.get(mkey, mkey))
        my_price = (priced.get((r["label"], r["side"])) or {})
        price_now = my_price.get("price") or my_price.get("close") or my_price.get("opening")
        ev = round(p * price_now + push - 1, 4) if price_now else None
        # requirements and quality
        required = ["batting first"] if r["family"] == "TEAM_TOTAL" else []
        recommended = (["batting first"] if r["family"] == "PERIOD" else []) + ["venue", "price"] + \
            (["lineups"] if best["lineups"].get(key) else [])
        present = {"batting first": order != "unknown", "venue": bool(vname), "price": not assumed,
                   "lineups": k_lineups in used}
        missing = [k for k in required + recommended if not present[k]]
        if reduced:
            quality = "MINIMAL"
        elif not missing:
            quality = "FULL"
        elif any(present[k] for k in required + recommended):
            quality = "PARTIAL"
        else:
            quality = "MINIMAL"
        ignored = sorted(k for k in given if k not in used)
        # bet field: no rule has passed a frozen test for cricket innings markets
        bet, why = "NO BET", "no cricket rule has passed a frozen test (no historical innings-runs prices exist)"
        if best["passed_rules"]:
            raise RuntimeError("passed_rules present: implement the frozen rule before using it")
        if dec - 0.5 >= watch["threshold"]:
            if reduced:
                why += f"; WATCH rule suppressed: reduced-overs format"
            elif [k for k in required if not present[k]]:
                why += f"; WATCH rule '{watch['name']}' would fire but a REQUIRED key is missing (batting order)"
            elif ev is not None and ev <= 0:
                why += f"; WATCH rule suppressed: expected return {ev:+.1%} at the given price"
            else:
                bet = f"WATCH: {watch['name']}"
                why = (f"WATCH, not a bet: {watch['name']} fires (side p {dec:.3f}); its evidence: {watch['evidence']}; "
                       f"no frozen test exists")
        r.update(p=round(p, 4), p_push=round(push, 4), p_model=round(p_model, 4), market_p=round(m_side, 4),
                 market_p_assumed=assumed, ev_at_price=ev, p_if_batting_first=o["p"] if side_over else u["p"],
                 p_if_chasing=o["p_if_chasing"] if side_over else u["p_if_chasing"],
                 p_pre_toss=o["p_pre_toss"] if side_over else u["p_pre_toss"], batting_order=order,
                 info_used=sorted(used), info_missing=missing, info_ignored=ignored, quality=quality, bet=bet)
        parts = [why, f"best v1 ({key}); batting order: {order}" + (f" from {order_note}" if order != "unknown" else
                                                                   " (pre-toss: average of batting first and chasing)"),
                 f"market blend w={w_m:g} c={c_m:g} (no clip): {mnote}", *notes, *xi_note, *warn,
                 f"base: {o['basis'] if side_over else u['basis']}"]
        r["basis"] = "; ".join(x for x in parts if x)
        out.append(r)
    return out


def main(argv=None):
    import argparse

    from ml.one_chat_ops import contracts_for, parse_message, split_messages
    ap = argparse.ArgumentParser()
    ap.add_argument("request")
    ap.add_argument("--as-of")
    a = ap.parse_args(argv)
    for msg in split_messages(Path(a.request).read_text(encoding="utf-8")):
        game = parse_message(msg)
        if game["sport"] != "Cricket":
            continue
        for r in predict(game, contracts_for(game), as_of=a.as_of):
            print(f"{r['label']} {r['side']:5} {r['line']:>6}  p={r['p']}  push={r['p_push']}  market_p={r['market_p']}"
                  f"  quality={r['quality']}  {r['bet']}\n    used={r['info_used']} missing={r['info_missing']}\n"
                  f"    {r['basis'][:400]}")


if __name__ == "__main__":
    main()
