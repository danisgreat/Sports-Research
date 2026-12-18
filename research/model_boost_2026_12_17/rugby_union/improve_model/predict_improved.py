"""Rugby union improved model (improvement round, 18 December 2026): best/predict_best.py + cross-line market transfer
+ explicit line shopping.

    from predict_improved import predict
    rows = predict(game, contracts, as_of=None)        # same signature and output fields as best/predict_best.py

What changes against best/predict_best.py (everything else is predict_best's own output, unchanged):

* MARKET-CONDITIONED SCORE DISTRIBUTION (params/improve_params.json "market_dist"). The score model's discrete
  margin/total distribution (model.fit_dist: spread by projection and total, competition scale, key-number weights)
  refitted on 2016-2022 games with the MARKET's implied projections: the margin and total at which the de-margined
  consensus closing prices are fair. One quoted price then prices every other line of the game:
  - HANDICAP / TOTAL contract at a line with NO price, while the request prices another line of the same family:
    predict_best says 0.5. Here: p = sigmoid(a + b*logit T(line)), T from the quoted line nearest even money.
    Test 2023-26 (54,092 handicap / 43,499 total quoted lines away from the consensus line, in 2,550 / 2,465 games):
    log loss -0.106 [-0.114, -0.097] and -0.085 [-0.093, -0.077].
  - HANDICAP / TOTAL contract priced at its own line, when that line is NOT the request's line nearest even money:
    p = sigmoid(c0 + c1*logit(own de-margined price) + c2*logit T(line)). Test: handicap -0.0023 [-0.0034, -0.0011],
    total -0.0010 [-0.0031, +0.0011].
  - WINNER contract with no winner price, while a handicap price is given: predict_best uses the score model.
    Here p = sigmoid(a + b*logit T_W), T_W = P(home wins | not drawn) under the handicap price.
    Test (2,940 games): log loss -0.037 [-0.046, -0.028].
  - Contracts priced at the request's main line, and every request with no price at all: exactly predict_best.
    No other candidate (calibration near the line, competition home edges, totals by competition era, refreshed
    lineups + XV experience in the handicap residual, a handicap-implied term in the winner blend, a calibrated score
    model without prices) gained on the development years with an interval below 0 (results/improve_dev.csv).
* LINE SHOPPING as an explicit output: row["shopping"] lists every quoted price for the row's side (book, line,
  price, p at that line, EV), the best book at the row's line, its gain over the average book, and the best-EV entry.
  It is information only: no rugby union rule passed its frozen test, so `bet` stays "NO BET" / "WATCH: ..." exactly as
  in predict_best (a transfer never creates a WATCH or a bet).
* Live lineups: the selection share is read from the improve_data agent's refreshed starters table (to 13 Dec 2026)
  when it has 5+ earlier lineups for the team, else from predict_best's table (to 18 Oct 2026). The improve_data agent
  measured the refresh as not worse (margin MAE +0.013 [-0.124, +0.150] after 18 Oct); it only keeps the regulars current.
"""
from __future__ import annotations

import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
UP = HERE.parent
ROOT = UP.parents[2]
for _p in (HERE, UP / "best", UP / "improve_data", UP, ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import predict_best as PB  # noqa: E402
import predict as BASE  # noqa: E402
import model as M  # noqa: E402

VERSION = "RU-improved 2026-12-18.1"
PARAMS = HERE / "params/improve_params.json"


@lru_cache(maxsize=1)
def params():
    return json.loads(PARAMS.read_text(encoding="utf8"))


def _logit(p):
    return PB._logit(p)


def _sig(z):
    return PB._sig(z)


# ================================================================== market-conditioned distribution (scalar form)
def _mpmf(D, mu, tau, comp):
    sm, _ = M.sds(D, [mu], [tau], [comp])
    return M.pmf(np.array([mu], float), sm, M.MGRID, np.asarray(D["wm"]), D.get("zqm"))


def _tpmf(D, mu, tau, comp):
    _, st = M.sds(D, [mu], [tau], [comp])
    return M.pmf(np.array([min(max(tau, 1), 170)], float), st, M.TGRID, np.asarray(D["wt"]), D.get("zqt"))


def p_cover(D, mu, tau, comp, home_line):
    """P(home margin + home_line > 0 | not a push), P(push)."""
    a, b = M.prob_over(_mpmf(D, mu, tau, comp), M.MGRID, -float(home_line))
    return float(a[0] / max(1 - b[0], 1e-12)), float(b[0])


def p_over(D, mu, tau, comp, line):
    a, b = M.prob_over(_tpmf(D, mu, tau, comp), M.TGRID, float(line))
    return float(a[0] / max(1 - b[0], 1e-12)), float(b[0])


def _bisect(f, target, lo, hi, it=28):
    for _ in range(it):
        mid = (lo + hi) / 2
        if f(mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def solve_tau(D, p_o, T, comp, mu):
    return _bisect(lambda t: p_over(D, mu, t, comp, T)[0], p_o, T - 25, T + 25)


def solve_mu(D, p_h, Lh, comp, tau):
    return _bisect(lambda m: p_cover(D, m, tau, comp, Lh)[0], p_h, -Lh - 30, -Lh + 30)


# ========================================================================================= quotes by family / line
def _line_sets(quotes, fam, game):
    """{kind: {line_a: {"p": de-margined p of side a, "books": {book: {side: price}}}}} for HANDICAP (line_a = home line)
    or TOTAL (line_a = total line); WINNER under line None."""
    A, B = ("OVER", "UNDER") if fam == "TOTAL" else ("HOME", "AWAY")
    out = {}
    for q in quotes:
        if fam == "WINNER":
            if q["line"] is not None or q["side"] not in ("HOME", "AWAY", "DRAW"):
                continue
            la = None
        elif fam == "TOTAL":
            if q["side"] not in (A, B) or q["line"] is None:
                continue
            la = float(q["line"])
        else:
            if q["side"] not in (A, B) or q["line"] is None:
                continue
            la = float(q["line"]) if q["side"] == "HOME" else -float(q["line"])
        d = out.setdefault(q["kind"], {}).setdefault(la, {"books": {}})
        d["books"].setdefault(q["book"], {})[q["side"]] = q["price"]
    for kind, lines in out.items():
        for la, d in list(lines.items()):
            pairs = [(v.get(A), v.get(B)) for v in d["books"].values() if v.get(A) or v.get(B)]
            if not pairs:
                del lines[la]
                continue
            d["p"] = PB.devig_pairs(pairs, fam)
            d["n_books"] = len(pairs)
    return out


def _anchor(sets):
    """The latest kind's (Close > Price > Opening, as predict_best's p) line nearest even money."""
    for kind in ("close", "price", "opening"):
        lines = sets.get(kind)
        if lines:
            la, d = min(lines.items(), key=lambda kv: (abs(kv[1]["p"] - 0.5), -kv[1]["n_books"]))
            return kind, la, d["p"], d["n_books"]
    return None


# ======================================================================================================= predict
def _patch_lineups():
    """Selection share from the refreshed starters table (improve_data) when it has the history, else best's table."""
    if getattr(PB, "_improved_patch", False):
        return
    orig = PB.selection_share

    def share(team_name, names, game_day, cutoff_day):
        try:
            import features as F
            st = _state()
            if st is not None and len(names) >= 13:
                v, n_l, n_m = F.selection_share(team_name, names, st, cutoff_day)
                if v == v and v is not None:
                    return float(v), (f"{team_name}: refreshed starters table (improve_data, to 13 Dec 2026): {n_l} "
                                      f"earlier lineups, {n_m} of {min(len(names), 15)} names are recent starters")
        except Exception:
            pass
        return orig(team_name, names, game_day, cutoff_day)
    PB.selection_share = share
    PB._improved_patch = True


@lru_cache(maxsize=1)
def _state():
    try:
        import features as F
        st = F.load_state()["starters"]
        return st if len(st) else None
    except Exception:
        return None


def _p_at(fam, la, P, D, comp, mu, tau, own):
    """Improved p (side a: home cover / over / home win) at line la from the transfer, with or without an own price.
    Returns (p_a or None, T, push_market, how)."""
    cells = P["cells"]
    if fam == "HANDICAP":
        T, push = p_cover(D, mu, tau, comp, la)
    elif fam == "TOTAL":
        T, push = p_over(D, mu, tau, comp, la)
    else:
        T, push = p_cover(D, mu, tau, comp, 0.0)
    if own is None:
        c = cells[f"{fam}_otherline_mainprice"] if fam != "WINNER" else cells["WINNER_hcp_only"]
        if not c["on"]:
            return None, T, push, ""
        a, b = c["params"]
        return _sig(a + b * _logit(T)), T, push, f"transfer T={T:.3f}, Platt a={a:+.3f} b={b:.3f}"
    c = cells[f"{fam}_otherline_ownprice"]
    if not c["on"]:
        return None, T, push, ""
    c0, c1, c2 = c["params"]
    return (_sig(c0 + c1 * _logit(own) + c2 * _logit(T)), T, push,
            f"own price {own:.3f} + transfer T={T:.3f} (c={c0:+.3f}, {c1:.3f}, {c2:.3f})")


def predict(game: dict, contracts: list, as_of: str | None = None) -> list:
    _patch_lineups()
    rows = PB.predict(game, contracts, as_of)
    P = params()
    D = P["market_dist"]
    info = PB.read_info(game)
    quotes = []
    for kind in ("price", "close", "opening"):
        quotes += PB.parse_quotes(info.get(kind), game, kind)[0]
    if not quotes:
        for r in rows:
            r["shopping"] = None
            r["basis"] = f"{VERSION} (= predict_best: no prices) | " + r.get("basis", "")
        return rows
    x = BASE.point_prediction(game, as_of)
    comp = x["comp"]
    sets = {f: _line_sets(quotes, f, game) for f in ("HANDICAP", "TOTAL", "WINNER")}
    anc = {f: _anchor(sets[f]) for f in ("HANDICAP", "TOTAL")}
    # market projections: total from the total anchor (else the score model's), margin from the handicap anchor
    mu0 = float(x["pm"])
    tau = float(x["pt"])
    if anc["TOTAL"]:
        tau = solve_tau(D, anc["TOTAL"][2], anc["TOTAL"][1], comp, mu0 if not anc["HANDICAP"] else -anc["HANDICAP"][1])
    mu = solve_mu(D, anc["HANDICAP"][2], anc["HANDICAP"][1], comp, tau) if anc["HANDICAP"] else None
    out = []
    for r in rows:
        r = dict(r)
        fam, side = str(r.get("family", "")).upper(), str(r.get("side", "")).upper()
        if fam not in ("HANDICAP", "TOTAL", "WINNER") or not (0 < r.get("p", float("nan")) < 1):
            r["shopping"] = None
            out.append(r)
            continue
        line = r.get("line", "")
        line = float(line) if str(line).strip() not in ("", "nan", "None") else None
        a_side = side in ("HOME", "OVER")
        push = float(r["p_push"])
        la = None if line is None else ((line if side == "HOME" else -line) if fam == "HANDICAP" else line)
        mu_f = mu if fam != "TOTAL" else (mu if mu is not None else mu0)
        notes = []
        new_pa = None
        if fam in ("HANDICAP", "TOTAL") and la is not None and anc[fam] is not None and mu_f is not None \
                and abs(anc[fam][1] - la) > 1e-9:
            kind, l0, p0, nb = anc[fam]
            own = None
            if r.get("p_source") not in (None, "assumed"):
                own_d = sets[fam].get(r["p_source"], {}).get(la)
                own = own_d["p"] if own_d else None
            new_pa, T, _, how = _p_at(fam, la, P, D, comp, mu_f, tau, own)
            if new_pa is not None:
                mv = PB.best_params()["opening_move"].get(fam)
                if own is not None and mv and mv["on"] and r.get("p_source") in ("close", "price") \
                        and sets[fam].get("opening", {}).get(la):
                    po = sets[fam]["opening"][la]["p"]
                    new_pa = _sig(_logit(new_pa) + mv["beta"] * (_logit(own) - _logit(po)))
                    how += f"; opening-move term beta {mv['beta']:+.3f}"
                notes.append(f"cross-line market transfer from {fam.lower()} line {l0:g} ({kind}, {nb} book(s), p {p0:.3f}): "
                             + how)
        elif fam == "WINNER" and r.get("p_source") in (None, "assumed") and mu is not None:
            new_pa, T, _, how = _p_at("WINNER", None, P, D, comp, mu, tau, None)
            if new_pa is not None:
                kind, l0, p0, nb = anc["HANDICAP"]
                notes.append(f"no winner price: P(home wins | not drawn) from the handicap price at {l0:+g} ({kind}, "
                             f"{nb} book(s)): " + how + "; lineup term not applied")
        if new_pa is not None:
            p_dec = new_pa if a_side else 1 - new_pa
            r["p"] = min(max(p_dec if fam == "WINNER" else p_dec * (1 - push), 1e-6), 1 - 1e-6)
            r["p_source"] = "transfer:" + (anc["HANDICAP"][0] if fam == "WINNER" else anc[fam][0])
            used = set(r.get("info_used") or []) | {anc["HANDICAP"][0] if fam == "WINNER" else anc[fam][0]}
            r["info_used"] = sorted(used)
            if r.get("quality") == "MINIMAL":
                r["quality"] = "PARTIAL"
        r["shopping"] = shopping(fam, side, la, r, sets, P, D, comp, mu_f if fam != "WINNER" else mu, tau, push)
        if r["shopping"] and r["shopping"].get("summary"):
            notes.append("line shopping: " + r["shopping"]["summary"])
        r["basis"] = f"{VERSION}: " + ("; ".join(notes) + " | " if notes else "") + r.get("basis", "")
        out.append(r)
    return out


def shopping(fam, side, la, r, sets, P, D, comp, mu, tau, push_row):
    """Every quoted price for this side (latest kind first), with p at each line and EV; best book at the row's line."""
    lines = None
    for kind in ("price", "close", "opening"):          # the price that can be taken first, as predict_best's market_p
        if sets[fam].get(kind):
            lines = sets[fam][kind]
            break
    if not lines:
        return None
    a_side = side in ("HOME", "OVER")
    sname = side
    entries = []
    for l_a, d in lines.items():
        anc_line = _anchor(sets[fam])[1] if fam != "WINNER" and _anchor(sets[fam]) else None
        if fam == "WINNER":
            p_dec, push = r["p"], push_row
        elif anc_line is not None and abs(l_a - anc_line) < 1e-9 and not (la is not None and abs(l_a - la) < 1e-9):
            if mu is None:
                continue
            push = p_cover(D, mu, tau, comp, l_a)[1] if fam == "HANDICAP" else p_over(D, mu, tau, comp, l_a)[1]
            p_dec = d["p"] if a_side else 1 - d["p"]          # the anchor line itself: its own de-margined price
        elif la is not None and abs(l_a - la) < 1e-9:
            p_dec, push = r["p"] / max(1 - push_row, 1e-12), push_row
        else:
            if mu is None:
                continue
            own = d["p"]
            pa, _, push, _ = _p_at(fam, l_a, P, D, comp, mu, tau, own)
            if pa is None:
                continue
            p_dec = pa if a_side else 1 - pa
        side_line = None if fam == "WINNER" else (l_a if (fam == "TOTAL" or side == "HOME") else -l_a)
        for book, pr in d["books"].items():
            if sname not in pr:
                continue
            price = float(pr[sname])
            if fam == "WINNER":
                ev = p_dec * (1 - push) * price - 1
            else:
                ev = p_dec * (1 - push) * price + push - 1
            entries.append(dict(line=side_line, book=book or "(no book named)", price=price, p=round(p_dec, 4),
                                ev=round(ev, 4), at_row_line=(fam == "WINNER") or (la is not None and abs(l_a - la) < 1e-9)))
    if not entries:
        return None
    entries.sort(key=lambda e: -e["ev"])
    here = [e for e in entries if e["at_row_line"]]
    res = dict(entries=entries, best_value=entries[0])
    summ = []
    if here:
        b = max(here, key=lambda e: e["price"])
        avg = sum(e["price"] for e in here) / len(here)
        res.update(best_book=b["book"], best_price=b["price"], avg_price=round(avg, 4), n_books=len(here),
                   gain_vs_avg=round(b["price"] / avg - 1, 4))
        summ.append(f"best at this line {b['book']} {b['price']:.3f} vs average {avg:.3f} over {len(here)} book(s)")
    bv = entries[0]
    summ.append(f"highest EV among {len(entries)} quoted price(s): {bv['book']} {bv['price']:.3f}"
                + ("" if bv["line"] is None else f" at {bv['line']:+g}") + f" (EV {bv['ev']:+.3f}; not a bet signal)")
    res["summary"] = "; ".join(summ)
    return res


if __name__ == "__main__":
    g = {"sport": "Rugby Union", "competition": "URC", "home": "Leinster", "away": "Munster",
         "scheduled_start": "2026-12-27T06:00:00+11:00", "neutral": False,
         "info": {"price": ["Leinster -10.5 @ 1.95 (bet365); Munster +10.5 @ 1.87 (bet365); Leinster -10.5 @ 1.98 (Pinnacle); "
                            "Munster +10.5 @ 1.90 (Pinnacle); Leinster -6.5 @ 1.62 (bet365); Munster +6.5 @ 2.30 (bet365); "
                            "Over 47.5 @ 1.90; Under 47.5 @ 1.90"]}}
    cs = [dict(label="L1", family="HANDICAP", side="HOME", line="-8.5"), dict(label="L1", family="HANDICAP", side="AWAY", line="8.5"),
          dict(label="L2", family="TOTAL", side="OVER", line="45.5"), dict(label="L2", family="TOTAL", side="UNDER", line="45.5"),
          dict(label="L3", family="WINNER", side="HOME", line=""), dict(label="L3", family="WINNER", side="AWAY", line="")]
    for r in predict(g, cs):
        print(r["family"], r["side"], r["line"], round(r["p"], 4), round(r["p_push"], 4), r["p_source"], r["quality"], r["bet"])
        print("   ", r["basis"][:400])
