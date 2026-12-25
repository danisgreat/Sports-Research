"""Improved baseball model (improvement round, 18 December 2026): best/predict_best.py with a better MLB score model.

    from predict_improved import predict
    rows = predict(game, contracts, as_of=None)

Same signature and outputs as best/predict_best.py (p, p_push, p_model, market_p, market_p_assumed, ev, info_used,
info_missing, quality, bet, basis, ...). What changes (MLB only; every other competition is predict_best unchanged):

  Score model = the 17 Dec ratings (v1) x a refitted pre-game Poisson GLM (improve.py, params/imp_glm.json) with
    * weather as predict_best uses it (temperature, wind out/in; a closed roof = 72F and no wind),
    * starting pitcher WITH UNCERTAINTY: his shrunk K-BB, HR and walk rates from earlier starts, and the v1 rating
      pulled toward the rookie mean when he has few starts; long layoff (8-29 days since his last start);
    * bullpen QUALITY (relief K-BB, HR, runs per out; not fatigue), more weight when the starter goes short;
    * park factor with shrinkage by season (seasons weighted 0.85^age, 150 pseudo-games) next to v1's online park;
    * first three weeks of the season.
  It improves runs deviance out of time by 0.0081 (dev 2016-2022) and 0.0085 (test 2023-2026, 95% 0.0047-0.0122)
  per team-game (results/improve_runs_deviance.csv).

  Where p uses it (chosen on development years only, params/choices.json; test in results/improve_compare.csv):
    WINNER, no price        improved score model                 test log loss -0.00082 (-0.00168 to +0.00005)
    HANDICAP, no price      improved score model                 test log loss -0.00122 (-0.00205 to -0.00038)
    WINNER, opening price   blend refitted on the improved model test log loss -0.00014 (-0.00044 to +0.00015)
    TOTAL (any), WINNER / HANDICAP at the closing price: exactly predict_best (the development rule kept best's
    totals layers; closing moneyline and run line are the market price itself).
  The bet field is predict_best's (frozen F3 rule, WATCH only, never BET).

Runs from committed files only (params/, ../best, ../market, ../edge, ../state).
"""

from __future__ import annotations

import gzip
import json
import math
import sys
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BB = HERE.parent
for _p in (BB / "best", BB / "market", BB / "edge", BB):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import model  # noqa: E402
import predict_best as PB  # noqa: E402

P1, P2, PM = PB.P1, PB.P2, PB.PM
GLM = json.loads((HERE / "params/imp_glm.json").read_text(encoding="utf8"))
LAYERS = json.loads((HERE / "params/layers.json").read_text(encoding="utf8"))
CHOICES = json.loads((HERE / "params/choices.json").read_text(encoding="utf8"))
CELL_USE = {k: v["use"] for k, v in CHOICES["cells"].items()}
DAY0 = date(2000, 1, 1).toordinal()
OPEN_MEAN = ("wind_out", "wind_in")
SP_FEATS = ("sp_v1", "sp_kbb", "sp_hr", "sp_bb", "sp_few", "sp_v1_x_few", "sp_long")
VERSION = "improved 18 Dec 2026"


@lru_cache(maxsize=8)
def imp_state(tag: str):
    with gzip.open(HERE / f"params/imp_state_{tag}.json.gz", "rt", encoding="utf8") as fp:
        return json.load(fp)


def strict_pitcher(cs, name):
    """predict.py's resolver falls back to any rated pitcher with the same surname (e.g. 'Clay Holmes' -> Grant
    Holmes when Clay has no recent start). Here: exact name, else same surname AND first initial, and unique."""
    if not name:
        return None
    t = P1.norm(name).strip()
    names = cs.get("sp_names", {})
    hits = [k for k, v in names.items() if P1.norm(v).strip() == t and k in cs["sp"]]
    if not hits and t:
        w = t.split()
        hits = [k for k, v in names.items() if k in cs["sp"] and P1.norm(v).strip().split()[-1:] == w[-1:]
                and P1.norm(v).strip()[:1] == t[:1]]
    return hits[0] if len(hits) == 1 else None


def _season_rates(table, season):
    ok = sorted(int(y) for y in table if int(y) <= season - 1)
    if not ok:
        ok = sorted(int(y) for y in table)
    return table[str(ok[-1])]


def _game_date(game, as_of, S):
    return date.fromordinal(P1.game_day(game, as_of, S))


def _sp_x(S, cs, pid, rating, gd, season):
    """SP features of a fielding starter (pid resolved in the v1 state) -> dict, depth deviation."""
    rec = S["pitchers"].get(pid)
    L = _season_rates(S["league_sp"], season)
    day = gd.toordinal() - DAY0
    if rec is None:  # rated by v1 but no start in the improved table: a first start
        k = bb = hr = bf = outs = nw = 0.0
        n, ns, rest = 0, 0, 30.0
    else:
        k, bb, hr, bf, outs, nw, last, lbf, lout, n, ns, se = rec
        f = math.exp(-(day - last) / GLM["sp_tau"])
        k, bb, hr, bf, outs, nw = k * f, bb * f, hr * f, bf * f, outs * f, nw * f
        rest = min(30.0, float(day - last))
        ns = ns if se == season else 0
    pb = GLM["sp_prior_bf"]
    kbb = (k - bb + L["kbb"] * pb) / (bf + pb) - L["kbb"]
    hrr = (hr + L["hrr"] * pb) / (bf + pb) - L["hrr"]
    bbr = (bb + L["bbr"] * pb) / (bf + pb) - L["bbr"]
    depth = (outs + L["depth"] * 3) / (nw + 3) - L["depth"]
    few = 1 / math.sqrt(1 + n / 5)
    x = {"sp_v1": rating * 10, "sp_kbb": kbb * 10, "sp_hr": hrr * 100, "sp_bb": bbr * 10, "sp_few": few,
         "sp_v1_x_few": rating * 10 * few, "sp_long": float(8 <= rest < 30 and ns > 0)}
    return x, depth


def _pen_x(S, code, season):
    rec = S["bullpen"].get(code) if code else None
    if rec is None:
        return None
    w = rec[:6]
    L = _season_rates(S["league_pen"], season)
    kbb_l, hr_l, ra_l = (L["k"] - L["bb"]) / L["bf"], L["hr"] / L["bf"], L["r"] / L["outs"] * 27
    pb = GLM["pen_prior_bf"]
    pouts = pb * L["outs"] / L["bf"]
    return {"kbb": (w[3] - w[4] + kbb_l * pb) / (w[1] + pb) - kbb_l, "hr": (w[5] + hr_l * pb) / (w[1] + pb) - hr_l,
            "ra": (w[2] * 27 + ra_l * pouts) / (w[0] + pouts) - ra_l}


def _park_alt(S, site, season):
    rec = S["park"].get(site) if site else None
    if not rec:
        return 0.0
    k, sw = GLM["park"]["k"], GLM["park"]["season_w"]
    num = den = ng = 0.0
    for se, (y, m, n) in rec.items():
        se = int(se)
        if se > season:
            continue
        w = 1.0 if se == season else sw ** (season - se)
        num, den, ng = num + w * y, den + w * m, ng + w * n
    if ng <= 0:
        return 0.0
    mbar = den / ng
    return math.log((num + k * mbar) / (den + k * mbar))


def factors(g, as_of=None, open_time=False):
    """(multiplier on the home batting mean, on the away batting mean, notes, inputs known) for an MLB game dict
    prepared like predict_best (home_starter/away_starter, temp_f, wind_out_mph, wind_in_mph, neutral)."""
    tag = P1.snapshot_for(as_of)
    S = imp_state(tag)
    V1 = P1.load_state(tag)
    cs = V1["comps"]["MLB"]
    gd = _game_date(g, as_of, V1)
    season = gd.year
    fit = GLM["fits"][str(int(tag[:4]) + 1)]
    b, means = fit["b"], dict(zip(GLM["feats"], fit["means"]))
    h = P1.resolve_team(cs, g.get("home", ""))
    a = P1.resolve_team(cs, g.get("away", ""))
    neutral = bool(g.get("neutral"))
    notes, known = [], []
    # weather (as predict_best: a closed roof was mapped to 72F / no wind before this point)
    temp = (float(g["temp_f"]) - 72) / 10 if g.get("temp_f") is not None else means["temp"]
    wo = float(g["wind_out_mph"]) / 10 if g.get("wind_out_mph") is not None else means["wind_out"]
    wi = float(g["wind_in_mph"]) / 10 if g.get("wind_in_mph") is not None else means["wind_in"]
    if open_time:
        wo, wi = means["wind_out"], means["wind_in"]
    # park
    th = cs["teams"].get(h, {}) if h else {}
    v1park = 0.0 if neutral else th.get("park", 0.0)
    park_alt = 0.0 if neutral or not h else _park_alt(S, S["team_site"].get(h), season)
    od = S["opening_day"].get(str(season))
    od = date.fromisoformat(od) if od else date(season, 3, 26)
    early = float((gd - od).days < 21) if gd >= od else 0.0
    out = {}
    for s_, opp_team, opp_key in (("h", a, "away_starter"), ("a", h, "home_starter")):
        x = {"temp": temp, "wind_out": wo, "wind_in": wi, "v1park": v1park * 10, "park_alt": park_alt * 10,
             "early": early}
        pid = strict_pitcher(cs, g.get(opp_key))
        depth = 0.0
        v1fix = 1.0
        if pid is not None:
            raw = cs["sp"][pid]
            rec = S["pitchers"].get(pid)
            rating = raw
            if rec is not None and int(rec[-1]) < season:
                # the walk-forward ratings regress a starter's rating by rho_sp at his first start of a new season;
                # predict.py does not for a NAMED starter, so the validated model's value is restored here
                prm = P1.load_params()["rating"]
                rating = raw * prm["rho_sp"]
                v1fix = math.exp(prm["w_sp"] * (rating - raw))
                notes.append(f"{opp_key} v1 rating regressed for a new season ({raw:+.3f} -> {rating:+.3f})")
            sx, depth = _sp_x(S, cs, pid, rating, gd, season)
            x.update(sx)
            known.append(opp_key)
        else:
            x.update({f: means[f] for f in SP_FEATS})
        code = S["team_code"].get(opp_team) if opp_team else None
        pen = _pen_x(S, code, season)
        if pen is None:
            pen = {"kbb": 0.0, "hr": 0.0, "ra": 0.0}
            notes.append(f"bullpen of '{opp_team}' unknown: league average")
        x.update({"pen_kbb": pen["kbb"] * 10, "pen_hr": pen["hr"] * 100, "pen_ra": max(-2.0, min(2.0, pen["ra"])),
                  "pen_kbb_x_depth": pen["kbb"] * 10 * (-max(-6.0, min(6.0, depth)) / 3)})
        eta = b[0] + sum(bi * x[f] for bi, f in zip(b[1:], GLM["feats"]))
        out[s_] = math.exp(eta) * v1fix
        if s_ == "h":
            notes.append(f"park factor {park_alt:+.3f} (shrunk), v1 park {v1park:+.3f}")
        notes.append(f"{'away' if s_ == 'h' else 'home'} bullpen K-BB {pen['kbb']:+.3f}")
    return out["h"], out["a"], notes, known


def joint(g, as_of=None, open_time=False):
    comp, lh, la, dd, notes = P1.means(g, as_of)
    note = "improved factor: none (not MLB)"
    if comp == "MLB":
        fh, fa, n2, _ = factors(g, as_of, open_time)
        lh, la = lh * fh, la * fa
        note = (f"improved factor home x{fh:.3f} away x{fa:.3f} ({'open-time inputs' if open_time else 'all inputs'}; "
                + "; ".join(n2) + ")")
    dp = model.DistParams(size=float(dd["size"]) if dd["size"] is not None else np.inf, s2=dd["s2"],
                          tie_keep=dd["tie_keep"], x_home=dd["x_home"], x_beta=dd.get("x_beta", 0.9),
                          extras=np.asarray(dd["extras"]),
                          w_margin=None if dd.get("w_margin") is None else np.asarray(dd["w_margin"]),
                          w_total=None if dd.get("w_total") is None else np.asarray(dd["w_total"]))
    J = model.joint_final(np.array([lh]), np.array([la]), dp)[0]
    return comp, lh, la, J, notes + [note]


def strict_starters(g, as_of=None):
    """Drop a typed starter that only predict.py's surname fallback would match (rotation average instead)."""
    cs = P1.load_state(P1.snapshot_for(as_of))["comps"].get("MLB", {})
    g2, notes = dict(g), []
    for key in ("home_starter", "away_starter"):
        if g2.get(key) and cs and strict_pitcher(cs, g2[key]) is None:
            notes.append(f"{key} '{g2[key]}' not rated (no surname-only match): rotation average")
            g2.pop(key)
    return g2, notes


def score_rows(g, contracts, as_of=None, open_time=False):
    """P1.predict's contract pricing with the improved joint distribution."""
    orig = P1.joint
    try:
        P1.joint = lambda game, as_of_=None: joint(game, as_of_, open_time)
        return P1.predict(g, contracts, as_of)
    finally:
        P1.joint = orig


def _logit(p):
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _sig(z):
    return 1 / (1 + math.exp(-z))


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    rows_b = PB.predict(game, contracts, as_of)
    comp = P1.resolve_comp(game.get("competition", "")) or "POOLED"
    if comp != "MLB":
        for r in rows_b:
            if r.get("basis"):
                r["basis"] = f"{VERSION} (= best: not MLB); " + r["basis"]
        return rows_b
    g, *_ = PB._prepare(game, as_of)
    g, snotes = strict_starters(g, as_of)
    g_open = dict(g)
    g_open.pop("wind_out_mph", None), g_open.pop("wind_in_mph", None)
    rc = score_rows(g, contracts, as_of, open_time=False)
    ro = score_rows(g_open, contracts, as_of, open_time=True)
    fit = "dev_2014_2022" if as_of is not None and str(as_of)[:10] < "2026-12-15" else "deploy_2014_2026"
    out = []
    for rb, c_, o_ in zip(rows_b, rc, ro):
        r = dict(rb)
        fam, side = r.get("family"), r.get("side")
        if r.get("p") is None or c_.get("p") is None or fam not in ("WINNER", "HANDICAP", "TOTAL"):
            out.append(r)
            continue
        assumed = bool(r.get("market_p_assumed"))
        when = "o" if r.get("price_time") == "open" else "c"
        cell = (f"{fam}|no price" if assumed else f"{fam}|{when}|price")
        use = CELL_USE.get(cell, "best")
        how = None
        if use == "improved" and assumed and fam in ("WINNER", "HANDICAP"):
            push = float(c_.get("p_push") or 0.0)
            p = float(c_["p"])
            r.update(p=min(max(p, 1e-6), 1 - 1e-6), p_push=push, p_model=float(c_["p"]))
            how = f"{fam} without a price: improved score model (development-chosen; test-validated)"
        elif use == "improved" and not assumed and fam == "WINNER" and when == "o":
            L = LAYERS["WINNER|o|blend"][fit]["coef"]
            push = float(o_.get("p_push") or 0.0)
            pm = float(o_["p"]) / max(1 - push, 1e-9)
            ph_model = pm if side == "HOME" else 1 - pm
            mp = float(r["market_p"])
            mh = mp if side == "HOME" else 1 - mp
            lm = _logit(mh)
            ph = _sig(L[0] + L[1] * lm + L[2] * (_logit(ph_model) - lm))
            p_dec = ph if side == "HOME" else 1 - ph
            r.update(p=min(max(p_dec * (1 - push), 1e-6), 1 - 1e-6), p_push=push, p_model=float(c_["p"]))
            how = (f"WINNER at the opening price: blend refitted on the improved open-time model "
                   f"(logit p = {L[0]:.3f} + {L[1]:.3f} logit market + {L[2]:.3f} gap; fit {fit})")
        if how is not None:
            dec = r.get("ev_price") or PM._dec(PM.STD_PRICE)
            r["ev"] = r["p"] * dec + float(r.get("p_push") or 0.0) - 1
            r["basis"] = (f"{VERSION}: {how}; " + "".join(n + "; " for n in snotes) + f"score: {c_['basis']}; "
                          f"best's row: " + str(rb.get("basis", "")))
        else:
            r["basis"] = (f"{VERSION}: this cell is predict_best's (development rule kept it, or the market price "
                          f"itself); " + str(rb.get("basis", "")))
        r["model_version"] = VERSION
        out.append(r)
    return out


if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[3]))
    from ml.one_chat_ops import contracts_for, parse_message

    msg = Path(sys.argv[1]).read_text(encoding="utf8") if len(sys.argv) > 1 else sys.stdin.read()
    gm = parse_message(msg)
    for r in predict(gm, contracts_for(gm)):
        print(r["family"], r["side"], r.get("line"), round(r["p"], 4), round(r["p_push"], 4), round(r["market_p"], 3),
              r["quality"], r["bet"], "|", r["basis"][:220])
