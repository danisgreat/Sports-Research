"""Best basketball model (18 December 2026): score model + player availability + market anchor, from committed files.

    from predict_best import predict
    rows = predict(game, contracts)            # game/contracts from ml.one_chat_ops.parse_message / contracts_for
    rows = predict(game, contracts, as_of="2026-11-20")

What it combines (every piece chosen on development years and checked on later years; see REQUIREMENTS.md and
results/best_*.csv):
  1. the boost score model (../predict.py): ratings + gradient boosting, margin and total distributions;
  2. NBA only, the edge round's player-availability correction (../edge): the minutes-weighted value of the players
     expected to play against the team's recent baseline.  With an "Out:" line it uses the request's list (the
     official-injury-report rule); without one, "played in the team's last game" (the lagged rule).  It needs the
     committed player state (params/players_nba.json.gz) to be current: it is switched off when a team may have
     played since the state date, or when as_of is not after it;
  3. the market anchor (../market): p starts from the market's own probability at the request's line (from Price,
     else 0.5 at a standard two-way line) and moves by the market agent's development-year residual weights only
     where those weights beat the market alone on development years (NBA opening totals, NCAA totals and spreads).
     Elsewhere p is the market's probability: the score model does not beat the NBA close (REPORT.md).
Returned per contract: p (side wins; push mass excluded), p_push, p_model (score model only, conditional on no push
times 1 - p_push), market_p, market_p_assumed, info_used, info_missing, quality, bet, basis.
bet is "NO BET" unless a rule that passed its frozen test fires; a rule that only came close gives "WATCH: <rule>".
"""
from __future__ import annotations

import gzip
import json
import math
import re
import sys
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import predict as P  # noqa: E402

NBA, NCAA = "Basketball/NBA", "Basketball/NCAA Division I Men"
LABS = {NBA: "NBA", NCAA: "NCAA"}
DEC110 = 1.0 + 100.0 / 110.0
FRESH_DAYS = 4            # a team that played within this many days of the state date has not played since
LISTED_DAYS = 10          # back from a listed injury (edge rule)
REQUIRED = ("price",)
RECOMMENDED = {NBA: ("out", "opening")}           # NCAA: Opening is used if given but its gain was not confirmed
KEY_ALIASES = {"prices": "price", "open": "opening", "injuries": "out"}


# ------------------------------------------------------------------------------------------------ small helpers
def logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sig(x):
    return 1.0 / (1.0 + math.exp(-x))


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace(".", "").replace("'", "").replace("-", " ")
    return " ".join(t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v"))


def _words(s):
    return re.findall(r"[a-z0-9]+", norm_name(s))


def side_of(text, game):
    """HOME / AWAY for a team name as written in an information line (full or shortened name), else None."""
    w = _words(text)
    if not w:
        return None
    hits = []
    for side in ("HOME", "AWAY"):
        full = _words(game.get(side.lower(), ""))
        if w == full or all(x in full for x in w):
            hits.append(side)
    if len(hits) == 1:
        return hits[0]
    for side in ("HOME", "AWAY"):           # nickname match on the resolved full team name ("Raptors" in "TOR Raptors")
        full = _words(game.get(side.lower(), ""))
        if full and w[-1] == full[-1]:
            return side
    return None


def parse_odds(tok):
    """decimal odds from '1.91', '+150', '-110' (American when signed or |x| >= 100)."""
    tok = tok.strip().replace("−", "-")
    m = re.match(r"^([+-]?\d+(?:\.\d+)?)$", tok)
    if not m:
        return None
    x = float(m.group(1))
    if tok[0] in "+-" or abs(x) >= 100:
        if abs(x) < 100:
            return None
        return 1 + (x / 100 if x > 0 else 100 / -x)
    return x if x > 1 else None


def info_of(game):
    raw = game.get("info") or {}
    out = {}
    for k, v in raw.items():
        k = KEY_ALIASES.get(k.lower(), k.lower())
        out.setdefault(k, []).extend(v if isinstance(v, list) else [v])
    return out


def priced_items(values, game):
    """'Spurs -2.5 @ 1.91; Raptors +2.5 @ 1.91; Over 217.5 @ -110; Spurs ML @ 1.55' -> list of
    {family, side, line, dec}.  Text in parentheses (posting times) is ignored."""
    items = []
    for v in values:
        for part in str(v).split(";"):
            part = re.sub(r"\([^)]*\)", "", part).strip().rstrip(",")
            if not part:
                continue
            left, _, right = part.partition("@")
            dec = parse_odds(right) if right.strip() else None
            left = left.strip()
            m = re.match(r"^(over|under|o|u)\s*([+-]?\d+(?:\.\d+)?)", left, re.I)
            if m:
                items.append({"family": "TOTAL", "side": "OVER" if m.group(1).lower().startswith("o") else "UNDER",
                              "line": float(m.group(2)), "dec": dec})
                continue
            m = re.match(r"^(.*?)\s+([+-−]\d+(?:\.\d+)?)\s*(?:/\s*ml)?$", left, re.I)
            if m:
                side = side_of(m.group(1), game)
                if side:
                    items.append({"family": "HANDICAP", "side": side, "line": float(m.group(2).replace("−", "-")),
                                  "dec": dec})
                continue
            m = re.match(r"^(.*?)(?:\s+(?:ml|moneyline|to win|h2h))?$", left, re.I)
            side = side_of(m.group(1), game) if m else None
            if side:
                items.append({"family": "WINNER", "side": side, "line": None, "dec": dec})
    return items


def _same(c, it):
    fam = str(c.get("family", "")).upper()
    fam = "WINNER" if fam in ("MONEYLINE", "ML") else fam
    if it["family"] != fam:
        return False
    if fam == "WINNER":
        return True
    try:
        return abs(float(c["line"]) - it["line"]) < 1e-9
    except (TypeError, ValueError):
        return False


def market_prob(c, items):
    """(market_p, why, assumed) for contract c from priced items at the same line."""
    fam = str(c.get("family", "")).upper()
    side = str(c.get("side", "")).upper()
    other = {"OVER": "UNDER", "UNDER": "OVER", "HOME": "AWAY", "AWAY": "HOME"}.get(side)
    mine = [it for it in items if _same(c, it) and it["side"] == side and it["dec"]]
    if fam == "HANDICAP":
        # the other side of a handicap is quoted at the opposite sign
        opp = [it for it in items if it["family"] == "HANDICAP" and it["side"] == other and it["dec"]
               and abs(it["line"] + float(c["line"])) < 1e-9]
    else:
        opp = [it for it in items if _same(c, it) and it["side"] == other and it["dec"]]
    if mine and opp:
        a, b = 1 / mine[0]["dec"], 1 / opp[0]["dec"]
        return a / (a + b), f"de-margined from prices {mine[0]['dec']:.3f}/{opp[0]['dec']:.3f}", False
    if mine:
        return min(max((1 / mine[0]["dec"]) / (2 / DEC110), 0.01), 0.99), \
            f"one price {mine[0]['dec']:.3f}, standard two-way margin assumed", False
    if opp:
        return min(max(1 - (1 / opp[0]["dec"]) / (2 / DEC110), 0.01), 0.99), \
            f"other side's price {opp[0]['dec']:.3f}, standard two-way margin assumed", False
    return 0.5, "no price given: 0.5 at the request's line (standard -110/-110 assumed)", True


def line_matches(c, items):
    """True when an item of the same family has the contract's line (either side; handicap sign-adjusted)."""
    fam = str(c.get("family", "")).upper()
    try:
        L = float(c["line"])
    except (TypeError, ValueError):
        return False
    for it in items:
        if it["family"] != fam or it["line"] is None:
            continue
        if fam == "TOTAL" and abs(it["line"] - L) < 1e-9:
            return True
        if fam == "HANDICAP" and ((it["side"] == c["side"] and abs(it["line"] - L) < 1e-9)
                                  or (it["side"] != c["side"] and abs(it["line"] + L) < 1e-9)):
            return True
    return False


# ------------------------------------------------------------------------------------------------ availability
@lru_cache(maxsize=1)
def params():
    return json.loads((HERE / "params/best_params.json").read_text())


@lru_cache(maxsize=1)
def players():
    with gzip.open(HERE / "params/players_nba.json.gz", "rt", encoding="utf8") as fh:
        return json.load(fh)


def team_delta(plist, base):
    """edge/players.py D_x for one team-game: sum of avail x expected minutes x per-minute rate over the roster,
    minus the team's baseline (0 when the team has no baseline yet).  plist: dicts with expmin, q_gs, q_pts, q_pm,
    avail."""
    out = {}
    for k in ("min", "gs", "pm", "pts"):
        s = 0.0
        for p in plist:
            s += p["avail"] * p["expmin"] * (1.0 if k == "min" else p["q_" + k])
        b = base.get(k)
        out[k] = (s - b) if b is not None else 0.0
    return out


def adjustment(Dh, Da, coef):
    """margin and total corrections (points) from home/away deltas with one information set's coefficients"""
    m = {"m_min": (Dh["min"] - Da["min"]) / 10, "m_gs": (Dh["gs"] - Da["gs"]) / 10}
    t = {"t_min": (Dh["min"] + Da["min"]) / 10, "t_pts": (Dh["pts"] + Da["pts"]) / 10, "t_gs": (Dh["gs"] + Da["gs"]) / 10}
    return (sum(coef["margin"][k] * v for k, v in m.items()), sum(coef["total"][k] * v for k, v in t.items()))


def parse_out(values, game):
    """'Spurs: Victor Wembanyama, Dylan Harper (questionable); Raptors: none' -> {side: [(name, w_avail)]}"""
    out, notes = {}, []
    for v in values:
        for part in str(v).split(";"):
            if ":" not in part:
                if part.strip():
                    notes.append(f"Out entry '{part.strip()}' has no 'Team:' prefix; ignored")
                continue
            team, plist = part.split(":", 1)
            side = side_of(team, game)
            if side is None:
                notes.append(f"Out team '{team.strip()}' is neither side; ignored")
                continue
            names = []
            for nm in plist.split(","):
                nm = nm.strip()
                if not nm or nm.lower() in ("none", "nil", "-", "no one", "nobody"):
                    continue
                w = 0.0
                m = re.search(r"\(([^)]*)\)", nm)
                if m:
                    tag = m.group(1).lower()
                    w = 0.5 if tag.startswith(("q", "gtd", "game-time", "game time")) else 0.0
                    nm = nm[:m.start()].strip()
                names.append((nm, w))
            out.setdefault(side, []).extend(names)
    return out, notes


def _find(roster, name):
    n = norm_name(name)
    hit = [p for p in roster if norm_name(p["name"]) == n]
    if not hit:
        last = n.split()[-1] if n else ""
        hit = [p for p in roster if norm_name(p["name"]).split()[-1:] == [last]]
    return hit[0] if len(hit) == 1 else None


def availability(game, dist, as_of, info):
    """(adj_margin, adj_total, variant, notes, used_out).  variant None when the correction is not applied."""
    notes = []
    if dist["competition"] != NBA:
        return 0.0, 0.0, None, notes, False
    if dist["home"] is None or dist["away"] is None:
        return 0.0, 0.0, None, ["availability: a team is unknown to the score model; not applied"], False
    try:
        st = players()
    except FileNotFoundError:
        return 0.0, 0.0, None, ["availability: params/players_nba.json.gz missing; not applied"], False
    sdate = st["state_date"]
    if as_of is not None and as_of <= sdate:
        return 0.0, 0.0, None, [f"availability: player state is as of {sdate}, after as_of {as_of}; not applied"], False
    gday = str(game.get("scheduled_start") or "")[:10] or sdate
    teams = st["teams"]
    rec = {}
    for side in ("HOME", "AWAY"):
        nm = dist[side.lower()]
        t = teams.get(nm)
        if t is None:
            return 0.0, 0.0, None, [f"availability: no player state for {nm}; not applied"], False
        gap = (date.fromisoformat(gday) - date.fromisoformat(t["last_game"])).days
        if gap > FRESH_DAYS:
            return 0.0, 0.0, None, [f"availability: {nm}'s last game in the player state is {t['last_game']} ({gap} days "
                                    f"before this game), so it may have played since; not applied (refresh with "
                                    f"build_best.py)"], False
        rec[side] = t
    outs, onotes = parse_out(info.get("out", []), game)
    notes += onotes
    variant = "rep_day" if outs else "lag"
    D = {}
    for side, t in rec.items():
        roster = [dict(p) for p in t["players"]]
        listed = outs.get(side)
        if listed is not None:
            ws = {}
            for nm, w in listed:
                p = _find(roster, nm)
                if p is None:
                    notes.append(f"Out: '{nm}' not in {t and dist[side.lower()]}'s recent roster; ignored")
                else:
                    ws[p["id"]] = w
            for p in roster:
                if p["id"] in ws:
                    p["avail"] = ws[p["id"]]
                elif p["played_last"]:
                    p["avail"] = 1.0
                else:
                    ll = p.get("last_listed")
                    back = ll is not None and 0 < (date.fromisoformat(gday) - date.fromisoformat(ll)).days <= LISTED_DAYS
                    p["avail"] = 1.0 if back else 0.0
        else:
            for p in roster:
                p["avail"] = 1.0 if p["played_last"] else 0.0
        D[side] = team_delta(roster, t["baseline"])
    coef = params()["availability_coef_2026"][variant]
    am, at = adjustment(D["HOME"], D["AWAY"], coef)
    lag_m, lag_t = adjustment(*[team_delta([{**p, "avail": 1.0 if p["played_last"] else 0.0} for p in rec[s]["players"]],
                                           rec[s]["baseline"]) for s in ("HOME", "AWAY")],
                              params()["availability_coef_2026"]["lag"])
    notes.append(f"availability ({'Out list' if outs else 'played-last-game rule'}): margin {am:+.2f}, total {at:+.2f} "
                 f"(player state {sdate})")
    return am, at, variant, notes, bool(outs), (lag_m, lag_t)


# ------------------------------------------------------------------------------------------------ probabilities
def score_prob(dist, fam, side, line, dm=0.0, dt=0.0):
    """(p_decided, p_push, p_home_or_over_decided) for the score model with the mean shifted by dm / dt."""
    if fam == "TOTAL":
        over, push = P.prob_over(dist["mu_total"] + dt, dist["sd_total"], dist["qz_total"], line)
        ph = over / max(1 - push, 1e-9)
        return (ph if side == "OVER" else 1 - ph), push, ph
    L = line if side == "HOME" else -line                   # home handicap
    if fam != "HANDICAP":
        L = 0.0
    over, push = P.prob_over(dist["mu_margin"] + dm, dist["sd_margin"], dist["qz_margin"], -L)
    ph = over / max(1 - push, 1e-9)
    if fam != "HANDICAP":
        push = 0.0
    return (ph if side == "HOME" else 1 - ph), push, ph


def blend_weights(lab, fam, when):
    """the market agent's deployable residual model, or None when it did not beat the market on development years"""
    if lab is None:
        return None
    m = params()["market"]["models"].get(f"{lab}|{'T' if fam == 'TOTAL' else 'S'}|{when}")
    return m if m and m["use"] else None


def blend(mp_home, ph, fam, L_home, comp, m):
    """logit p = logit(market_p) + a + b'x (market/predict_market.py features)."""
    d = m["deployable"]
    if fam == "TOTAL":
        mu = params()["market"]["comp_mu_latest"].get(comp, 0.0)
        x = {"lp": logit(ph), "absL": (L_home - mu) / 10, "homefav": 0.0, "big": 0.0}
    else:
        x = {"lp": logit(ph), "absL": abs(L_home) / 10, "homefav": float(L_home < 0), "big": float(abs(L_home) >= 10)}
    f = d["intercept"] + sum(b * x[c] for c, b in zip(d["cols"], d["coef"]))
    return sig(logit(mp_home) + f)


def norm_cdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def rule_p_over(mu, sd, s, k):
    """edge.py p_over (normal, z scaled by s), conditional on a decision"""
    if float(k).is_integer():
        up = 1 - norm_cdf(s * (k + 0.5 - mu) / sd)
        lo = 1 - norm_cdf(s * (k - 0.5 - mu) / sd)
        return up / max(1 - (lo - up), 1e-9)
    return 1 - norm_cdf(s * (k - mu) / sd)


def rule_status(name):
    """'BET' if the named rule passed its frozen test (test-years return interval above 0); 'WATCH' if its test
    return was above 0 but the interval includes 0; None otherwise (failed or not yet tested)."""
    if name in params().get("passed_rules", []):
        return "BET"
    if name in params().get("watch_rules", []):
        return "WATCH"
    return None


MARKET_RULE = "NBA|T|open market-residual rule"
EDGE_RULE = "NBA opening total, lag model p>=0.55"


# ------------------------------------------------------------------------------------------------ main
def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    info = info_of(game)
    g2 = dict(game)
    venue = " ".join(info.get("venue", []))
    if "neutral" in venue.lower():
        g2["neutral"] = True
    dist = P.distribution(g2, as_of)
    comp = dist["competition"]
    lab = LABS.get(comp)
    av = availability(g2, dist, as_of, info)
    dm, dt, variant, av_notes, used_out = av[:5]
    lag_adj = av[5] if len(av) > 5 else (0.0, 0.0)
    prices = priced_items(info.get("price", []), g2)
    opening = priced_items(info.get("opening", []), g2)
    close = priced_items(info.get("close", []), g2)
    used = set()
    if "neutral" in venue.lower():
        used.add("venue")
    if variant is not None and used_out:
        used.add("out")
    rec = RECOMMENDED.get(comp, ())
    present = set(info)
    missing = [k for k in REQUIRED + tuple(rec) if k not in present]
    unused = sorted(k for k in present if k not in ("price", "opening", "close", "out", "venue", "notes"))
    head = (f"{comp}: score model margin {dist['mu_margin'] + dm:+.1f}, total {dist['mu_total'] + dt:.1f}"
            f" (ratings through {dist['state_through']})")
    notes = list(dist["notes"]) + av_notes
    out = []
    for c in contracts:
        r = dict(c)
        fam, side = str(c.get("family", "")).upper(), str(c.get("side", "")).upper()
        fam = "WINNER" if fam in ("MONEYLINE", "ML") else fam
        raw = str(c.get("line", "")).strip()
        line = float(raw) if raw not in ("", "None") else 0.0
        if fam not in ("TOTAL", "HANDICAP", "WINNER"):
            r.update({"p": None, "p_push": None, "p_model": None, "market_p": None, "market_p_assumed": True,
                      "info_used": [], "info_missing": missing, "quality": "MINIMAL", "bet": "NO BET",
                      "basis": f"family {fam} not modelled for basketball"})
            out.append(r)
            continue
        pm_dec, push, ph = score_prob(dist, fam, side, line, dm, dt)
        src = prices or close
        mp, why, assumed = market_prob(c, src)
        if prices and not assumed:
            used.add("price")
        elif close and not assumed:
            used.add("close")
        when = "open" if (opening and line_matches(c, opening) and not (close and line_matches(c, close))) else "close"
        if when == "open":
            used.add("opening")
            if assumed:
                mp2, why2, a2 = market_prob(c, opening)
                if not a2:
                    mp, why, assumed = mp2, why2 + " (opening price)", a2
        basis = [head]
        if fam == "WINNER":
            if assumed:
                p_dec = pm_dec
                basis.append("winner: no price given, so p is the score model's (no market anchor)")
            else:
                p_dec = mp
                basis.append(f"winner: p = market probability ({why}); the score model's {pm_dec:.3f} is not used "
                             "because the de-margined closing moneyline beat it in every competition tested")
        else:
            home_side = side in ("HOME", "OVER")
            mp_home = mp if home_side else 1 - mp
            L_home = line if fam == "TOTAL" else (line if side == "HOME" else -line)
            m = blend_weights(lab, fam, when)
            if m is not None:
                p_home = blend(mp_home, ph, fam, L_home, comp, m)
                p_dec = p_home if home_side else 1 - p_home
                basis.append(f"p = market {mp:.3f} ({why}) moved by the {lab} {when}-line residual model to {p_dec:.3f}"
                             f" (score model {pm_dec:.3f})")
            else:
                p_dec = mp
                basis.append(f"p = market {mp:.3f} ({why}); score model {pm_dec:.3f} not blended: at {lab or comp} "
                             f"{'totals' if fam == 'TOTAL' else 'spreads'} ({when} line) it did not beat the market "
                             "alone on development years")
        bet = "NO BET"
        rp = params()["edge_frozen_rule"]
        if lab == "NBA" and fam == "TOTAL" and when == "open" and variant is not None:
            sc = params()["variant_scales_2026"]["lag"]
            mu_lag = dist["mu_total"] + lag_adj[1]
            po = rule_p_over(mu_lag, sc["sd_t"], sc["s_t"], line)
            p_rule = po if side == "OVER" else 1 - po
            st = rule_status(EDGE_RULE)
            if p_rule - 0.5 >= rp["tau"] and st:
                t = rp["test"]
                bet = f"{st}: {EDGE_RULE}"
                basis.append(f"{bet} (rule p {p_rule:.3f}; frozen test 2023-26: {int(t['bets'])} bets, hit "
                             f"{t['hit']:.3f}, return {t['roi']:+.3f}, interval {t['roi_lo']:+.3f} to {t['roi_hi']:+.3f}"
                             + ("" if st == "BET" else ": includes 0, so not a bet") + ")")
        elif lab == "NBA" and fam == "TOTAL" and when == "open":
            basis.append("opening-total watch rule not evaluated: player state not current")
        if lab == "NBA" and fam == "TOTAL" and when == "open" and bet == "NO BET":
            # the market agent's frozen rule on the same blend: bet the side whose expected return at its price is at
            # least tau x 1.909 - 1 (tau 0.53); only flagged once its own test-years result is known
            st = rule_status(MARKET_RULE)
            mr = params()["market"].get("rules", {}).get("NBA|T|open")
            if st and mr and mr.get("tau"):
                dec = next((it["dec"] for it in (prices or opening) if _same(c, it) and it["side"] == side
                            and it["dec"]), DEC110)
                if p_dec * dec - 1 >= mr["tau"] * DEC110 - 1:
                    bet = f"{st}: {MARKET_RULE}"
                    basis.append(f"{bet} (p {p_dec:.3f} at price {dec:.3f}; see market/REPORT_MARKET.md)")
        p_dec = min(max(p_dec, 1e-6), 1 - 1e-6)
        # FULL: a price for this contract and every required/recommended key; PARTIAL: a price, or any of
        # Out/Opening/Close; MINIMAL: the request's lines only
        q = "FULL" if not missing and not assumed else (
            "PARTIAL" if (not assumed or (set(info) & {"out", "opening", "close"})) else "MINIMAL")
        r.update({"p": float(p_dec * (1 - push)), "p_push": float(push), "p_model": float(pm_dec * (1 - push)),
                  "market_p": float(mp), "market_p_assumed": bool(assumed), "blend_line": when,
                  "info_used": sorted(used), "info_missing": missing, "info_ignored": unused, "quality": q,
                  "bet": bet, "basis": "; ".join(basis + notes)})
        out.append(r)
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[3]))
    from ml.one_chat_ops import contracts_for, parse_message, split_messages
    text = Path(sys.argv[1]).read_text(encoding="utf8") if len(sys.argv) > 1 else sys.stdin.read()
    msgs = [m for m in split_messages(text) if "basketball" in m.split("\n", 1)[0].lower()]
    g = parse_message(msgs[0] if msgs else text)
    for row in predict(g, contracts_for(g), sys.argv[2] if len(sys.argv) > 2 else None):
        print(row["family"], row["side"], row["line"], round(row["p"], 4), "model", round(row["p_model"], 4),
              "market", round(row["market_p"], 4), row["quality"], row["bet"])
    print(row["basis"])
