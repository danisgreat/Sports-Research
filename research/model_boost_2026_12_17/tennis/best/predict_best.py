"""Tennis best model (18 December 2026): every validated tennis piece in one call, reading the request's information lines.

    from predict_best import predict
    rows = predict(game, contracts, as_of=None)

`game` / `contracts` are what ml.one_chat_ops.parse_message / contracts_for return; game["info"] holds the optional
information lines ({lower-case key: [values]}, see ../../REQUEST_INFO.md and REQUIREMENTS.md here).

What it combines (validate_best.py, results/best_*.csv):
  1. the boosted base model (../predict.py, full_ixcal: online ratings -> serve-point probabilities -> exact
     point/game/set Markov chain -> stage-3 number-of-sets recalibration), REFITTED with the round-label fix
     (data.py had labelled every quarter-final 'QF' as a qualifying round; params_best.json);
  2. the frozen v2 schedule/fatigue/form/surface correction for games HANDICAP and TOTAL rows (../edge, fitted on
     2016-2022, -0.0077 handicap log loss on 175,509 untouched 2023-2026 matches);
  3. the request's information lines: Surface, Round and Best of set the format and level the model uses; Rest
     feeds the v2 rest/lay-off terms when the committed results do not reach the playing day; Price / Close /
     Opening give market_p (de-margined) and the expected value at the price, but NEVER change p (no validated
     gain for games lines; for the match winner the only price evidence comes from third-party copies of a site
     that blocks us, so the market blend is off unless CONFIG["use_market_winner_blend"] is set).
Each row gets p, p_push (p(side) + p(other side) + p_push = 1), p_model (score-only = p), p_base (before the v2
layer), market_p (P(side | no push) implied by the prices, else 0.5 at the request's line with market_p_assumed=True),
ev_at_price, info_used, info_missing, quality (FULL / PARTIAL / MINIMAL), bet and basis.

bet is always "NO BET" or "WATCH: <rule>": no tennis rule has passed a frozen test on priced untouched years.
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
for _p in (str(TENNIS), str(TENNIS / "edge"), str(TENNIS / "market")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import model as M  # noqa: E402
import predict as P0  # noqa: E402
import predict_v2 as P2  # noqa: E402
import resolve  # noqa: E402
import stage2  # noqa: E402
import stage3  # noqa: E402
from stage2 import Stage2  # noqa: E402

CONFIG = {
    # The match-winner market blend (../market, blend_v2) and its WATCH rule were fitted and tested on
    # tennis-data.co.uk closing odds read from third-party GitHub copies; tennis-data.co.uk blocks this machine and
    # the 18 Dec rules forbid copies of a blocked site. Off until the coordinator/owner rules on that source.
    "use_market_winner_blend": False,
}
SURFACES = {"hard": "Hard", "clay": "Clay", "grass": "Grass", "carpet": "Carpet"}
TEAM_OR_ODD_FORMATS = ("davis", "united cup", "laver", "hopman", "billie jean", "bjk", "exhibition", "six kings",
                       "next gen", "ultimate tennis", "uts", "world tennis league", "fast4", "fast 4")
QUAL_LEVEL = {"G": "GQ", "T": "TQ", "CH": "CHQ", "W125": "W125Q"}
MAIN_LEVEL = {v: k for k, v in QUAL_LEVEL.items()}
GROUPS = ["ITF/UTR", "Challenger/125", "Tour", "Slam main"]
V2_EXAM = ("WATCH: v2-side-at-line (owner book-line exam Jul-Dec 2026: +23.1% at an ASSUMED 1.91, game bootstrap "
           "+4.0% to +41.2%, 48 games; not a pass: prices assumed and no priced untouched-year test exists)")
WINNER_RULE = ("WATCH: value:blend_v2:0.02 (2023-2026 closes: +3.7%, interval -5.3% to +12.7%; came close, "
               "source copies of a blocked site)")


@lru_cache(maxsize=1)
def params_best():
    return json.loads((HERE / "params_best.json").read_text(encoding="utf8"))


@lru_cache(maxsize=1)
def requirements():
    return json.loads((HERE / "requirements.json").read_text(encoding="utf8"))


# ------------------------------------------------------------------------------------------------ parsing info
def _vals(info, *keys):
    out = []
    for k in keys:
        out += [str(v) for v in (info or {}).get(k, []) if str(v).strip()]
    return out


def parse_surface(values):
    for v in values:
        for w, s in SURFACES.items():
            if w in v.lower():
                return s
    return ""


def parse_round(values):
    """-> (code, is_qualifying) or (None, None). 'QF' / 'quarter-final' is a quarter-final, never qualifying."""
    for v in values:
        x = v.strip().lower().replace("-", " ").replace("_", " ")
        if re.search(r"qualif", x) or re.fullmatch(r"q\s*\d", x) or re.match(r"q\d\b", x):
            m = re.search(r"(\d)", x)
            return (f"Q{m.group(1)}" if m else "Q"), True
        if re.fullmatch(r"(qf|quarter ?finals?|quarters?)", x):
            return "QF", False
        if re.fullmatch(r"(sf|semi ?finals?|semis?)", x):
            return "SF", False
        if re.fullmatch(r"(f|final|finals)", x):
            return "F", False
        m = re.fullmatch(r"r\s*(\d+)|round of (\d+)|last (\d+)", x)
        if m:
            return f"R{next(g for g in m.groups() if g)}", False
        m = re.fullmatch(r"(?:r|round)\s*([1-7])|([1-7])(?:st|nd|rd|th) round|(first|second|third|fourth) round", x)
        if m:
            words = {"first": "1", "second": "2", "third": "3", "fourth": "4"}
            g = next(g for g in m.groups() if g)
            return f"Round {words.get(g, g)}", False
        if x in ("rr", "round robin", "group"):
            return "RR", False
        return v.strip(), False
    return None, None


def parse_best_of(values):
    for v in values:
        m = re.search(r"\b([35])\b", v)
        if m:
            return int(m.group(1))
    return None


def _side_of(name, game):
    from_ops = None
    try:
        if str(TENNIS.parents[2]) not in sys.path:
            sys.path.insert(0, str(TENNIS.parents[2]))
        from ml.one_chat_ops import _side as from_ops  # noqa: F401
    except Exception:  # noqa: BLE001
        pass
    if from_ops is not None:
        try:
            return from_ops(name, game.get("home", ""), game.get("away", ""))
        except Exception:  # noqa: BLE001
            pass
    nm = set(re.findall(r"[a-z]+", name.lower()))
    hits = [s for s, full in (("HOME", game.get("home", "")), ("AWAY", game.get("away", "")))
            if nm and nm <= set(re.findall(r"[a-z]+", full.lower()))]
    return hits[0] if len(hits) == 1 else None


def parse_rest(values, game):
    """'Tubello 1; Teichmann 3' -> {'HOME': 1, 'AWAY': 3} (days since the player's previous match)."""
    out = {}
    for v in values:
        for part in re.split(r"[;,]", v):
            m = re.match(r"\s*(?P<who>.+?)\s*[:=]?\s*(?P<d>\d+)\b", part)
            if not m:
                continue
            s = _side_of(m["who"], game)
            if s:
                out[s] = int(m["d"])
    return out


def _decimal(o):
    o = o.strip().replace("−", "-")
    x = float(o)
    if x <= -100:
        return 1 + 100 / -x
    if x >= 100:
        return 1 + x / 100
    return x if x > 1 else None


PRICE_PART = re.compile(r"^\s*(?P<who>.+?)\s*(?P<line>[+\-−]?\d+(?:\.\d+)?)?\s*(?:ML|moneyline|to win)?\s*@\s*"
                        r"(?P<odds>[+\-−]?\d+(?:\.\d+)?)\b", re.I)


def parse_prices(values, game, contracts):
    """'Spurs -2.5 @ 1.91; Over 20.5 @ 1.87; Tubello @ 2.10' -> {contract index: decimal odds}."""
    out, notes = {}, []
    for v in values:
        for part in v.split(";"):
            part = re.sub(r"\(.*?\)", "", part).strip()
            m = PRICE_PART.match(part)
            if not m:
                if part:
                    notes.append(f"price not understood: {part!r}")
                continue
            who, line, odds = m["who"].strip(), m["line"], _decimal(m["odds"])
            if odds is None:
                continue
            wl = who.lower()
            if wl in ("over", "under"):
                fam, side = "TOTAL", wl.upper()
            else:
                side = _side_of(who, game)
                fam = "HANDICAP" if line is not None else "WINNER"
                if side is None:
                    notes.append(f"price side not matched: {part!r}")
                    continue
            hit = None
            for i, c in enumerate(contracts):
                if str(c.get("family", "")).upper() != fam or str(c.get("side", "")).upper() != side:
                    continue
                if fam != "WINNER":
                    try:
                        if abs(float(c.get("line")) - float(line.replace("−", "-"))) > 1e-9:
                            continue
                    except (TypeError, ValueError):
                        continue
                hit = i
            if hit is None:
                notes.append(f"price for a line the request does not hold: {part!r}")
            else:
                out[hit] = odds
    return out, notes


def demargin_power(oa, ob):
    pa, pb = 1 / oa, 1 / ob
    lo, hi = 0.3, 3.0
    for _ in range(80):
        k = (lo + hi) / 2
        if pa ** k + pb ** k - 1 < 0:
            hi = k
        else:
            lo = k
    return pa ** ((lo + hi) / 2)


# ------------------------------------------------------------------------------------------------ the model
def joint_from_features(feats, info, theta=None, s3json=None):
    """Joint PMF of (games A, games B) and its A-wins part from stage-1 features (exact chain + stage 3)."""
    PB, P = params_best(), P0.params()
    model = Stage2(**P["variant"])
    model.theta = np.asarray(PB["theta"] if theta is None else theta, float)
    meta = {"tour": np.array([1 if info["tour"] == "W" else 0]), "surf": np.array([M.SURF.get(info["surface"], 4)]),
            "lg": np.array([M.LEVEL_GROUP.get(info["level"], 1)]),
            "nmin": np.array([min(math.expm1(feats["ln_n_a"]), math.expm1(feats["ln_n_b"]))])}
    Fd = {k: np.array([v]) for k, v in feats.items()}
    stage2.add_interactions(Fd, meta)
    Xd, Xs, inexp = model.design(Fd, meta)
    pa, pb, W = model.node_probs(Xd, Xs, inexp)
    s3 = stage3.Stage3.from_json(PB["stage3"] if s3json is None else s3json)
    joint, a_wins = stage3.calibrated_joint(pa[0], pb[0], W, info["best_of"], info["tb_at"], s3,
                                            stage3.group_of(meta)[0])
    return joint, a_wins, (float(pa[0] @ W), float(pb[0] @ W))


def distribution(info, R, ka, kb, day):
    """Joint PMF with the round-label-fixed live stage-2/3 parameters (params_best.json)."""
    feats = dict(zip(M.FEATURES, R.features(ka, kb, info["tour"], info["surface"], info["level"], day)))
    return joint_from_features(feats, info)


def setup(game, as_of=None):
    """Snapshot, players, and the match format/level/surface after the request's information lines."""
    snap = P0.pick_snapshot(as_of)
    R, index, by_token = P0.state(snap)
    info_lines = game.get("info") or {}
    comp = resolve.competition(game.get("competition", ""), P0.surfaces())
    notes, used = [], []
    names = (game.get("home", ""), game.get("away", ""))
    best = None
    for tr in ([comp["tour"]] if comp["tour"] else ["M", "W"]):
        keys = [resolve.resolve_player(n, index, by_token, tr) for n in names]
        found = sum(k is not None or how.startswith(resolve.UNCLEAR) for k, how in keys)
        if best is None or found > best[0]:
            best = (found, tr, keys)
    _, tour, keys = best
    for k, how in keys:
        if how.startswith(resolve.UNCLEAR):
            raise ValueError(how)
    if not comp["tour"]:
        notes.append(f"tour {tour} chosen from the player names")
    # surface
    s_given = parse_surface(_vals(info_lines, "surface"))
    if s_given:
        surface, s_how = s_given, "given (Surface line)"
        used.append("surface")
        if comp["surface"] and comp["surface"] != s_given:
            notes.append(f"Surface line {s_given} overrides {comp['surface']} from the competition")
    elif game.get("surface"):
        surface, s_how = game["surface"], "given (game dict)"
    else:
        surface, s_how = comp["surface"], (comp["surface_basis"] if comp["surface"] else "unknown")
    # round -> level
    level = comp["level"]
    rnd, is_q = parse_round(_vals(info_lines, "round"))
    if rnd is not None:
        used.append("round")
        if is_q and level in QUAL_LEVEL:
            level = QUAL_LEVEL[level]
        elif not is_q and level in MAIN_LEVEL:
            level = MAIN_LEVEL[level]
    # best of
    bo_given = parse_best_of(_vals(info_lines, "best of", "format"))
    if bo_given:
        used.append("best of")
    bo = int(bo_given or game.get("best_of") or resolve.best_of(tour, level))
    text = game.get("competition", "").lower()
    odd_format = any(w in text for w in TEAM_OR_ODD_FORMATS)
    info = {"tour": tour, "level": level, "surface": surface, "surface_basis": s_how, "best_of": bo, "tb_at": 6,
            "round": rnd, "qualifying": bool(is_q) if rnd is not None else comp["qual"], "slam": comp["slam"],
            "odd_format": odd_format, "bo_given": bo_given is not None, "round_given": rnd is not None}
    return snap, R, keys, info, notes, used


def _day(game, as_of, snap):
    if as_of is not None:
        d = date.fromisoformat(str(as_of)[:10]).toordinal()
    elif game.get("scheduled_start"):
        d = date.fromisoformat(str(game["scheduled_start"])[:10]).toordinal()
    else:
        d = date.fromisoformat(snap["date"]).toordinal()
    return max(d, date.fromisoformat(snap["date"]).toordinal())


def schedule_inputs(game, keys, info, day, snap, used, notes, P2=P2):
    """v2 features for both players: from the committed match log when it reaches the playing day; otherwise the
    2016-2022 means, with the request's Rest line (days since each player's previous match) in the rest/lay-off
    terms -- the only part of the fallback validated to help (results/best_ablation.csv)."""
    pv = P2.params_v2()
    lg = M.LEVEL_GROUP.get(info["level"], 1)
    ka, kb = keys[0][0], keys[1][0]
    cov = pv["coverage_end"].get(f"{info['tour']}|{lg}")
    cov_ord = date.fromisoformat(cov).toordinal() if cov else 0
    why = ""
    if ka is None or kb is None:
        why = "a player is unknown"
    elif day - cov_ord > 3:
        why = f"results data for {info['tour']} {GROUPS[lg]} end {cov}"
    elif day < P2.LOG_START:
        why = "committed match log starts 1 Aug 2026"
    fresh = not why
    rest = parse_rest(_vals(game.get("info") or {}, "rest"), game)
    if fresh:
        fa, fb = P2.schedule(ka, kb, day), P2.schedule(kb, ka, day)
        how = "schedule/form from matches before the playing day"
        if rest:
            notes.append("Rest line not needed: the results data reach the playing day")
    else:
        fa, fb = dict(pv["neutral_means_2016_2022"]), dict(pv["neutral_means_2016_2022"])
        how = f"schedule/form neutral ({why})"
        if rest:
            for f, side in ((fa, "HOME"), (fb, "AWAY")):
                if side in rest:
                    dd = rest[side]
                    f["lnrest"] = math.log1p(60 if dd > 30 else dd)
                    f["layoff"] = float(dd > 30)
            used.append("rest")
            how += f"; Rest line used for rest/lay-off ({', '.join(f'{k} {v} d' for k, v in rest.items())})"
    s = P2.SURF.get(info.get("surface") or "", -1)
    sd = P2.surface_dev(snap["date"])
    for f, k in ((fa, ka), (fb, kb)):
        v = sd.get(k) if (k and s >= 0) else None
        f["sv_dev"], f["rt_dev"] = (v[2 * s], v[2 * s + 1]) if v else (0.0, 0.0)
    return fa, fb, fresh, bool(rest), how


def assess(info, keys, fresh, rest_given, used, prices_given):
    """info_missing and quality, by the levels in requirements.json."""
    missing, required_missing = [], []
    if not info["surface"]:
        missing.append("surface")
        required_missing.append("surface")
    men_slam = info["tour"] == "M" and info["level"] in ("G", "GQ")
    if not info["round_given"]:
        missing.append("round")
        if men_slam and not info["bo_given"]:
            required_missing.append("round")
    if info["odd_format"] and not info["bo_given"]:
        missing.append("best of")
        required_missing.append("best of")
    if not fresh and not rest_given:
        missing.append("rest")
    if not prices_given:
        missing.append("price")
    unknown = any(k is None for k, _ in keys)
    if unknown or required_missing:
        q = "MINIMAL"
    elif info["surface"] and (info["round_given"] or info["qualifying"]) and fresh:
        q = "FULL"
    else:
        q = "PARTIAL"
    return missing, required_missing, q


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    snap, R, keys, info, notes, used = setup(game, as_of)
    ka, kb = [], []
    for (k, how), nm, side in zip(keys, (game.get("home", ""), game.get("away", "")), ("home", "away")):
        if k is None:
            k = f"{info['tour']}|__unknown__{side}"
            notes.append(f"{nm}: not in the ratings, competition-level prior used")
        else:
            notes.append(f"{nm} -> {k.split('|')[1]} ({how}; {R.players[k].n} matches)")
        (ka if side == "home" else kb).append(k)
    ka, kb = ka[0], kb[0]
    day = _day(game, as_of, snap)
    joint, a_wins, (spa, spb) = distribution(info, R, ka, kb, day)
    for k in (ka, kb):
        if "__unknown__" in k:
            R.players.pop(k, None)
    fa, fb, fresh, rest_given, how = schedule_inputs(game, keys, info, day, snap, used, notes)
    lg = M.LEVEL_GROUP.get(info["level"], 1)
    pv = P2.params_v2()
    # prices -> market_p
    info_lines = game.get("info") or {}
    src, prices, pnotes = None, {}, []
    for key in ("price", "prices", "close", "opening", "open"):
        vals = _vals(info_lines, key)
        if vals:
            pr, nt = parse_prices(vals, game, contracts)
            pnotes += nt
            if pr and src is None:
                src, prices = key, pr
                used.append(key)
    missing, req_missing, quality = assess(info, keys, fresh, rest_given, used, bool(prices))
    g = np.arange(joint.shape[0])
    margin, total = g[:, None] - g[None, :], g[:, None] + g[None, :]
    head = (f"tennis best (base full_ixcal refitted with the round-label fix + frozen v2 layer); snapshot {snap['date']}; "
            f"{info['tour']} {info['level']} ({GROUPS[lg]}) best of {info['best_of']}"
            f"{'' if info['bo_given'] else ' (default for tour/level)'}; surface {info['surface'] or 'unknown'} "
            f"[{info['surface_basis']}]; round {info['round'] or 'not given'}; serve-point p {spa:.3f}/{spb:.3f}; "
            f"v2: {how}; " + "; ".join(notes + pnotes))
    out = []
    for i, c in enumerate(contracts):
        row = dict(c)
        fam, side = str(c.get("family", "")).upper(), str(c.get("side", "")).upper()
        try:
            line = float(c.get("line")) if str(c.get("line", "")).strip() not in ("", "None") else None
        except ValueError:
            line = None
        p = push = None
        if fam == "HANDICAP" and line is not None and side in ("HOME", "AWAY"):
            m = margin if side == "HOME" else -margin
            p, push = float(joint[m + line > 0].sum()), float(joint[m + line == 0].sum())
        elif fam == "TOTAL" and line is not None and side in ("OVER", "UNDER"):
            p = float(joint[total > line].sum() if side == "OVER" else joint[total < line].sum())
            push = float(joint[total == line].sum())
        elif fam == "WINNER" and side in ("HOME", "AWAY"):
            pw = float(a_wins.sum() / joint.sum())
            p, push = (pw if side == "HOME" else 1 - pw), 0.0
        if p is None:
            row.update(p=None, p_push=None, p_model=None, p_base=None, market_p=None, market_p_assumed=None,
                       ev_at_price=None, info_used=sorted(set(used)), info_missing=missing, quality=quality,
                       bet="NO BET", basis="unsupported contract for the tennis model; " + head)
            out.append(row)
            continue
        p_base = p
        pdec = p / (1 - push) if push < 1 else 0.5
        layer = "v2 layer not applied (match winner)"
        if fam in ("HANDICAP", "TOTAL") and 0.03 < pdec < 0.97:
            if fam == "HANDICAP":
                a, b = (fa, fb) if side == "HOME" else (fb, fa)
                pdec = P2.corrected(pdec, "m", a, b, lg, pv)
            else:
                qo = P2.corrected(pdec if side == "OVER" else 1 - pdec, "t", fa, fb, lg, pv)
                pdec = qo if side == "OVER" else 1 - qo
            p = pdec * (1 - push)
            layer = "v2 layer applied"
        elif fam in ("HANDICAP", "TOTAL"):
            layer = "v2 layer not applied (far from the line)"
        # market
        own = prices.get(i)
        other = None
        for j, d in enumerate(contracts):
            if j != i and d.get("label") == c.get("label") and d.get("family") == c.get("family") and j in prices:
                other = prices[j]
        if own and other:
            mp, mhow, assumed = demargin_power(own, other), f"{src}: two prices, power de-margin", False
        elif own:
            mp, mhow, assumed = min(max(1 / own - 0.0236, 0.01), 0.99), f"{src}: one price, 4.7% margin assumed", False
        elif fam in ("HANDICAP", "TOTAL"):
            mp, mhow, assumed = 0.5, "no price: the request's line taken as the market's 50% point", True
        else:
            mp, mhow, assumed = None, "no match odds given", True
        bet, why = "NO BET", "no tennis rule has passed a frozen test at prices on untouched years"
        if fam == "WINNER" and CONFIG["use_market_winner_blend"] and own and other:
            import predict_market as PM
            score = sum(pv["beta_m"].get(f"d_{cc}", 0.0) * P2._feat(fa, fb, cc, "m", pv)[f"d_{cc}"]
                        for cc in pv["sched"])
            b_ = PM.params()["winner_fits"]["blend_v2"]["beta"]
            ph_model = pdec if side == "HOME" else 1 - pdec
            qh = mp if side == "HOME" else 1 - mp
            ph = 1 / (1 + math.exp(-(b_[0] * P2._logit(qh) + b_[1] * P2._logit(ph_model) + b_[2] * score)))
            pdec = ph if side == "HOME" else 1 - ph
            p = pdec
            layer = "market blend_v2 applied (CONFIG)"
            if p * own - 1 >= 0.02:
                bet, why = WINNER_RULE, "blend p x price - 1 >= 2%"
        elif fam in ("HANDICAP", "TOTAL") and pdec > 0.5:
            bet, why = V2_EXAM, "this is the v2 model's side of the request's line"
        if bet != "NO BET" and quality == "MINIMAL":
            bet, why = "NO BET", f"quality MINIMAL ({', '.join(req_missing) or 'unknown player'}): {bet} suppressed"
        ev = (pdec * own - 1) if own else None
        if fam == "WINNER" and mp is not None and not CONFIG["use_market_winner_blend"]:
            why += ("; match winner: the closing price beat this model on 49,542 tour matches (Brier 0.2014 vs "
                    "0.2091), so p - market_p is not an edge")
        row.update(p=round(min(max(p, 1e-6), 1 - 1e-6), 6), p_push=round(push, 6),
                   p_model=round(min(max(p, 1e-6), 1 - 1e-6), 6), p_base=round(p_base, 6),
                   market_p=None if mp is None else round(mp, 6), market_p_assumed=assumed,
                   ev_at_price=None if ev is None else round(ev, 4), info_used=sorted(set(used)),
                   info_missing=missing, quality=quality, bet=bet,
                   basis=(f"{head}; {layer}; market_p {mhow}; quality {quality}"
                          + (f" (required missing: {', '.join(req_missing)})" if req_missing else "")
                          + f"; bet: {why}"))
        out.append(row)
    return out


if __name__ == "__main__":
    ROOT = HERE.parents[3]
    sys.path.insert(0, str(ROOT))
    from ml.one_chat_ops import contracts_for, parse_message

    gm = parse_message(sys.stdin.read())
    res = predict(gm, contracts_for(gm))
    for r in res:
        print(r.get("request_excerpt"), "p=", r["p"], "push=", r["p_push"], "market_p=", r["market_p"],
              "quality=", r["quality"], "bet=", r["bet"][:40])
    print("info_used:", res[-1]["info_used"], "info_missing:", res[-1]["info_missing"])
    print(res[-1]["basis"])
