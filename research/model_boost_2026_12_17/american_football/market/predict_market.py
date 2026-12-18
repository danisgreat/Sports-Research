"""Market-anchored American football probabilities (18 Dec 2026). Same game/contract dicts as ../predict.py.

    from research.model_boost_2026_12_17.american_football.market.predict_market import predict
    rows = predict(game, contracts, as_of=None, market=None)

The market's view enters through each contract's own "line" (from the owner's request). At a standard two-way price
(-110 / -110) the market's probability of either side is 0.5 ("market_p"); `market` may add real prices:
    market = {"spread_prices": (home, away), "total_prices": (over, under), "moneyline": (home, away)}   # American
plus optional pre-game information: "home_qb_change"/"away_qb_change" (1 if a different QB starts than last game),
"home_qb_new"/"away_qb_new" (1 if the starter has < 3 career starts), "home_qb_delta"/"away_qb_delta" (points, the
edge round's QB value scale), "wind_mph", "temp_f", "roof" ("dome", "closed", "open", "outdoors"), "div_game".
Opening line: market = {"is_opening_line": True, "prev_cover_home": x, "prev_cover_away": y} makes the opening-line
model (predict the move from the opener) price the contract instead.

Each row gets p (P(side wins), excluding the push), p_push (whole-number lines), market_p (the market's de-margined
probability of the side, push excluded the same way), p_model (the 17 Dec score model alone), rule_bet (True when the
frozen development-year rule would bet this side at this price) and basis.

The fits are those frozen on games dated up to 31 Dec 2022 and tested once on 2023-2026 (params/market_params.json).
On the test years none of the residual models beat the closing market (see REPORT_MARKET.md), so p stays within a
few points of market_p by design. NFL preseason and CFL have no market model: p = market_p there.
Only numpy and the committed files are needed.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("af_predict_v1_market", os.path.join(os.path.dirname(HERE), "predict.py"))
V1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V1)
P5 = {"SEC", "Big Ten", "ACC", "Big 12", "Pac-12"}
NFL_DIV = {}
for _d, _ts in {"AFCE": "BUF MIA NE NYJ", "AFCN": "BAL CIN CLE PIT", "AFCS": "HOU IND JAX TEN", "AFCW": "DEN KC LV LAC",
                "NFCE": "DAL NYG PHI WAS", "NFCN": "CHI DET GB MIN", "NFCS": "ATL CAR NO TB", "NFCW": "ARI LA SEA SF"}.items():
    for _t in _ts.split():
        NFL_DIV[_t] = _d
_P = {}


def _params():
    if not _P:
        _P.update(json.load(open(os.path.join(HERE, "params", "market_params.json"))))
    return _P


def _logit(p):
    p = min(max(float(p), 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _sig(x):
    return 1.0 / (1.0 + math.exp(-x))


def _dec(a):
    a = float(a)
    if abs(a) < 100 and a > 1.0:  # already decimal
        return a
    return 1 + a / 100.0 if a > 0 else 1 + 100.0 / abs(a)


def _devig(a, b):
    ia, ib = 1 / _dec(a), 1 / _dec(b)
    return ia / (ia + ib)


def features(row: dict, grp: str, fam: str) -> dict:
    """The same pre-game features as market.design() for one (game, line); row holds the raw fields."""
    L = float(row["L"])
    aL = abs(L)
    f = dict(zlog=_logit(row["p_mod"]), dmod=min(max(row["d_mod"], -21), 21) / 7.0, zmkt=_logit(row["p_mkt"]),
             early=float(row["early"]), post=float(row["post"]), neutral=float(row["neutral"]))
    if fam == "SP":
        sg = -1.0 if L > 0 else (1.0 if L < 0 else 0.0)
        f.update(homedog=float(L > 0 and not row["neutral"]), aL=min(aL, 35) / 10.0,
                 key=sg * float(aL in (3, 7, 10, 14)), halfkey=sg * float(aL in (2.5, 3.5, 6.5, 7.5)))
    else:
        f.update(Llev=(L - {"NFL": 44.0, "PRE": 37.0, "NCAA": 54.0}[grp]) / 10.0)
    if grp == "NFL":
        if fam == "SP":
            f.update(qbd=row["qb_delta_h"] - row["qb_delta_a"], qbn=row["qb_new_h"] - row["qb_new_a"],
                     rest=min(max(row["rest_h"] - row["rest_a"], -7), 7) / 7.0, divg=float(row["div_game"]))
        else:
            w = row["wind"] if row["wind"] is not None and row["wind"] == row["wind"] else 8.0
            t = row["temp"] if row["temp"] is not None and row["temp"] == row["temp"] else 60.0
            f.update(qbs=row["qb_delta_h"] + row["qb_delta_a"], qbns=row["qb_new_h"] + row["qb_new_a"],
                     wind=max(w - 8.0, 0.0) / 10.0, cold=float(t < 35), indoor=float(row["indoor"]))
    if grp == "NCAA":
        th, ta = row["tier_h"], row["tier_a"]
        sg = float(np.sign(th - ta))
        if fam == "SP":
            f.update(p5g5=sg * float(max(th, ta) == 2 and min(th, ta) == 1),
                     fbsfcs=sg * float(min(th, ta) == 0 and max(th, ta) >= 1), confg=float(row["conf_game"]))
        else:
            f.update(fcsg=float(min(th, ta) == 0), p5p5=float(th == 2 and ta == 2))
    return f


def _apply(fit, f):
    z = fit["b0"]
    for c, m, s, b in zip(fit["cols"], fit["mu"], fit["sd"], fit["coef"]):
        z += b * (f.get(c, 0.0) - m) / s
    return _sig(z)


def _context(game, as_of):
    """Model pmfs plus the live pre-game fields (mirrors ../predict.py's date and replay handling)."""
    C = V1._load()
    start = game.get("scheduled_start") or ""
    if start:
        t = dt.datetime.fromisoformat(start)
        local = (t.astimezone(dt.timezone.utc) - dt.timedelta(hours=5)).date()
    else:
        local = dt.date.today()
    day = (local - V1.EPOCH).days
    comp = V1.resolve_comp(game.get("competition", "")) or "NCAA"
    teams = pools = year_key = None
    notes = []
    if as_of is not None:
        aday = (dt.date.fromisoformat(as_of[:10]) - V1.EPOCH).days
        if aday <= C["stage1"]["state_day"]:
            hist = V1.PRIVATE_HISTORY
            if not os.path.exists(hist):
                raise ValueError("as_of before the committed state date needs the private results table")
            teams, pools, nrows = V1._replay(aday, hist)
            notes.append(f"replayed {nrows} results dated before {as_of[:10]}")
            yk = str(int(as_of[:4]))
            year_key = yk if yk in C["stage2"] else min(C["stage2"], key=int)
    neutral = bool(game.get("neutral"))
    pm, pt, info = V1.game_distribution(comp, game.get("home", ""), game.get("away", ""), day, neutral,
                                        teams=teams, pools=pools, year_key=year_key)
    notes += info["notes"]
    pool = {"NFL": "NFL", "NFL Preseason": "NFLPRE", "CFL": "CFL"}.get(comp, "NCAA")
    tm = teams if teams is not None else C["teams"]
    prm = C["stage1"][pool]
    season = V1._season_of(pool, day)
    side = []
    for nm, k in zip((game.get("home", ""), game.get("away", "")), info["keys"]):
        t = tm.get(pool, {}).get(k) if k else None
        if t is None:
            side.append(dict(n=0, last=None, div="fcs" if pool == "NCAA" else pool, conf="", names=nm))
        else:
            s = V1._roll(t, prm, season, day)
            s["names"] = t.get("names", nm)
            side.append(s)
    th, ta = side

    def tier(t):
        if t.get("div") != "fbs":
            return 0
        nd = "notre dame" in str(t.get("names", "")).lower()
        return 2 if (t.get("conf") in P5 or nd) else 1

    ch, ca = th.get("conf") or "", ta.get("conf") or ""
    ctx = dict(comp=info["comp"], pool=pool, grp={"NFL": "NFL", "NFLPRE": "PRE", "NCAA": "NCAA"}.get(pool),
               mu_m=info["mu_m"], mu_t=info["mu_t"], neutral=neutral, post=float(V1._stage_of(pool, day) == "POST"),
               early=float(min(th.get("n", 0) or 0, ta.get("n", 0) or 0) < 3),
               rest_h=min(day - th["last"], 30) if th.get("last") is not None else 30,
               rest_a=min(day - ta["last"], 30) if ta.get("last") is not None else 30,
               tier_h=tier(th), tier_a=tier(ta),
               conf_game=float(pool == "NCAA" and ch != "" and ch == ca and "independent" not in ch.lower()),
               keys=info["keys"], notes=notes)
    return pm, pt, ctx


def predict(game: dict, contracts: list, as_of=None, market: dict | None = None) -> list:
    P = _params()
    mk = dict(market or {})
    pm, pt, ctx = _context(game, as_of)
    grp = ctx["grp"]
    roof = str(mk.get("roof", game.get("roof", "")) or "").lower()
    indoor = roof in ("dome", "closed")
    hk, ak = ctx["keys"]
    div_game = mk.get("div_game")
    if div_game is None:
        div_game = float(grp == "NFL" and hk in NFL_DIV and NFL_DIV.get(hk) == NFL_DIV.get(ak))
    info = dict(neutral=float(ctx["neutral"]), post=ctx["post"], early=ctx["early"], rest_h=ctx["rest_h"],
                rest_a=ctx["rest_a"], tier_h=ctx["tier_h"], tier_a=ctx["tier_a"], conf_game=ctx["conf_game"],
                div_game=float(div_game), indoor=float(indoor),
                wind=0.0 if indoor else mk.get("wind_mph", game.get("wind_mph")),
                temp=70.0 if indoor else mk.get("temp_f", game.get("temp_f")))
    for s, k in (("h", "home"), ("a", "away")):
        info[f"qb_delta_{s}"] = float(mk.get(f"{k}_qb_delta", 0.0))
        info[f"qb_new_{s}"] = float(mk.get(f"{k}_qb_new", 0.0))
    v1rows = V1.predict(game, contracts, as_of=as_of)
    out = []
    for c, v in zip(contracts, v1rows):
        row = dict(c)
        fam = (c.get("family") or "").upper()
        sd = (c.get("side") or "").upper()
        line = c.get("line")
        L = float(line) if line not in (None, "") else 0.0
        p_model = v.get("p")
        push = v.get("p_push", 0.0) or 0.0
        row["p_model"] = p_model
        if p_model is None:
            row.update(p=None, market_p=None, basis="family not modelled for American football")
            out.append(row)
            continue
        if push > 1e-12:
            row["p_push"] = push
        notes = list(ctx["notes"])
        if fam in ("HANDICAP", "TOTAL"):
            mfam = "SP" if fam == "HANDICAP" else "TO"
            a_side = (sd == "HOME") if mfam == "SP" else (sd == "OVER")
            LA = (L if sd == "HOME" else -L) if mfam == "SP" else L  # home handicap or total
            if mfam == "SP":
                v_ = V1.MR + LA
                pA, pB = float(pm[v_ > 1e-9].sum()), float(pm[v_ < -1e-9].sum())
                d_mod = ctx["mu_m"] + LA
            else:
                pA, pB = float(pt[V1.TR > LA + 1e-9].sum()), float(pt[V1.TR < LA - 1e-9].sum())
                d_mod = ctx["mu_t"] - LA
            pmod_A = pA / max(pA + pB, 1e-12)
            prices = mk.get("spread_prices" if mfam == "SP" else "total_prices")
            mA = _devig(prices[0], prices[1]) if prices else 0.5
            seg = P["segments"].get(f"{grp} {mfam}")
            if mk.get("is_opening_line") and f"{grp} {mfam}" in P["opening"]:
                o = P["opening"][f"{grp} {mfam}"]
                fo = dict(dmod_o=min(max(d_mod, -21), 21), early=ctx["early"], post=ctx["post"])
                if mfam == "SP":
                    fo.update(aLo=abs(LA), homedog_o=float(LA > 0 and not ctx["neutral"]),
                              covd=min(max(float(mk.get("prev_cover_home", 0.0)) - float(mk.get("prev_cover_away", 0.0)), -28), 28),
                              tier=float(np.sign(ctx["tier_h"] - ctx["tier_a"])))
                else:
                    fo.update(Llev=LA, tsum=min(max(float(mk.get("prev_total_res_home", 0.0)) +
                                                    float(mk.get("prev_total_res_away", 0.0)), -40), 40))
                fit = o["fit"]
                z = np.array([fo[c_] for c_ in o["feats"]])
                mv = float(np.r_[1.0, (z - np.array(fit["mu"])) / np.array(fit["sd"])] @ np.array(fit["beta"]))
                sgn = -mv if mfam == "SP" else mv
                qA = _sig(fit["cal_k"] * sgn)
                q = qA if a_side else 1 - qA
                fav_A = sgn > 0
                row["rule_bet"] = bool(abs(mv) >= o["thr"] and (fav_A == a_side))
                basis = (f"{ctx['comp']}: opening-line model (frozen on <= 2022): predicted close-minus-open move "
                         f"{mv:+.2f} points; bet rule |move| >= {o['thr']}")
            elif seg is not None:
                raw = dict(info, L=LA, p_mod=pmod_A, d_mod=d_mod, p_mkt=mA)
                f = features(raw, grp, mfam)
                qA = _apply(seg["fit"], f)
                q = qA if a_side else 1 - qA
                dec = _dec(prices[0 if a_side else 1]) if prices else _dec(-110)
                row["rule_bet"] = bool(q * dec - 1 >= seg["ev_min"])
                basis = (f"{ctx['comp']}: market-residual {seg['model']} on the request's line (frozen on games "
                         f"<= 2022; its bet rule did not clear zero on 2023-2026); model alone "
                         f"{pmod_A if a_side else 1 - pmod_A:.3f}, market {mA if a_side else 1 - mA:.3f}")
            else:
                q = mA if a_side else 1 - mA
                row["rule_bet"] = False
                basis = f"{ctx['comp']}: no market-residual model for this competition; market probability returned"
            m_side = mA if a_side else 1 - mA
            row["p"] = q * (1 - push)
            row["market_p"] = m_side * (1 - push)
        else:  # WINNER
            ml = mk.get("moneyline")
            if ml and grp == "NFL" and P["moneyline"].get("NFL"):
                mh = _devig(ml[0], ml[1])
                w, l_ = float(pm[V1.MR > 0].sum()), float(pm[V1.MR < 0].sum())
                pmh = w / max(w + l_, 1e-12)
                q_h = _apply(P["moneyline"]["NFL"]["fit"], dict(zlog=_logit(pmh), zmkt=_logit(mh)))
                q = q_h if sd == "HOME" else 1 - q_h
                m_side = mh if sd == "HOME" else 1 - mh
                dec = _dec(ml[0] if sd == "HOME" else ml[1])
                row["rule_bet"] = bool(q * dec - 1 >= P["moneyline"]["NFL"]["ev_min"])
                basis = f"{ctx['comp']}: moneyline blend of the no-vig price and the score model (frozen on <= 2022)"
                row["p"], row["market_p"] = q * (1 - push), m_side * (1 - push)
            else:
                row["p"], row["market_p"], row["rule_bet"] = p_model, None, False
                basis = f"{ctx['comp']}: no moneyline price given; score-model probability returned"
        if notes:
            basis += "; " + "; ".join(notes)
        row["basis"] = basis
        out.append(row)
    return out
