"""Tennis improved model (18 December 2026): the best model's base with a walk-forward correction layer (v3).

    from predict_improved import predict
    rows = predict(game, contracts, as_of=None)

Same signature and outputs as ../best/predict_best.py (p, p_push, p_model, p_base, market_p, market_p_assumed,
ev_at_price, info_used, info_missing, quality, bet, basis). What changes (validate_improved.py, results/improve_*.csv):
  * the games HANDICAP and TOTAL rows get the v3 layer instead of the frozen 2016-2022 v2 layer: refitted on all
    held-out base predictions 2016-2026, slopes and curvature by tour x tier, rating-uncertainty interactions
    (matches overall / on the surface / with serve statistics, time since the last known result, surface unknown),
    the match-length shape of totals by tier (an intercept for every tier x best-of x threshold), and the same
    schedule/fatigue/form/surface features as v2 (params_improved.json; which pieces are on is decided by the frozen
    development-years rule in results/improve_frozen.json);
  * bet: the "side at the line" WATCH flag now needs a price for that side and ev_at_price > 0 (the old flag fired
    on one side of almost every line and rests on a 48-game exam at an assumed price); without a price it is NO BET;
  * the match-winner market blend stays off (its only prices are third-party copies of a site that blocks us).
Every other piece (format, level, surface, round, best of, rest, prices, quality) is predict_best's own code.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
for _p in (str(TENNIS), str(TENNIS / "edge"), str(TENNIS / "best")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import model as M  # noqa: E402
import predict_best as PB  # noqa: E402
import predict_v2_tested as P2  # noqa: E402  the schedule/form features this layer was fitted and tested with

CONFIG = {"use_market_winner_blend": False}  # stays off: see the module docstring
GROUPS = PB.GROUPS
SIDE_RULE = ("WATCH: side-at-line with positive EV (the model's side of a games line, only when a price is given and "
             "ev_at_price > 0; the owner book-line exam of the side rule was +23.1% at an ASSUMED 1.91, interval "
             "+4.0% to +41.2% on 48 games: not a pass, no priced untouched-year test exists)")


@lru_cache(maxsize=1)
def params():
    return json.loads((HERE / "params_improved.json").read_text(encoding="utf8"))


@lru_cache(maxsize=1)
def ranks():
    """{player key: [(tournament start ordinal, rank or -1), ...]} from the committed 2026 rank log."""
    import csv
    import gzip
    from datetime import date as _d
    out = {}
    f = HERE / "ranks_2026.csv.gz"
    if not f.exists():
        return out
    with gzip.open(f, "rt", encoding="utf8") as fh:
        for r in csv.DictReader(fh):
            out.setdefault(r["key"], []).append((_d.fromisoformat(r["tdate"][:10]).toordinal(), int(r["rank"])))
    return out


def rank_terms(ka, kb, day, market):
    """Rank terms as in improve.rank_cols; both neutral unless both players have a results row from a tournament
    that started within 60 days before the playing day (the rank then is the one at that tournament's start)."""
    rk = ranks()
    vals = []
    for k in (ka, kb):
        hist = [h for h in rk.get(k, []) if h[0] <= day]
        vals.append(hist[-1][1] if hist and day - hist[-1][0] <= 60 else None)
    zero = {"m": {"r_lgap": 0.0, "r_miss": 0.0}, "t": {"r_absgap": 0.0, "r_nmiss": 0.0, "r_sum": 0.0}}[market]
    if vals[0] is None or vals[1] is None:
        return zero, False
    ma, mb = vals[0] <= 0, vals[1] <= 0
    la = 0.0 if ma else math.log(vals[0]) - 5.0
    lb = 0.0 if mb else math.log(vals[1]) - 5.0
    if market == "m":
        return {"r_lgap": (lb - la) / 2 if not (ma or mb) else 0.0, "r_miss": float(ma) - float(mb)}, True
    return {"r_absgap": abs(la - lb) / 2 if not (ma or mb) else 0.0, "r_nmiss": float(ma) + float(mb),
            "r_sum": (la + lb) / 4}, True


@lru_cache(maxsize=1)
def datalog():
    """The committed match log (recent_log.csv.gz) as a table in the DATA agent's format, or None."""
    import pandas as pd
    f = HERE / "recent_log.csv.gz"
    if not f.exists():
        return None
    t = pd.read_csv(f, dtype={"exact_day": "string"})
    t["day_ord"] = pd.to_datetime(t["day"]).map(pd.Timestamp.toordinal).astype(int)
    t["exact_day"] = t["exact_day"].where(t["exact_day"].notna(), None)
    return t


def _indoor(game, info_lines):
    txt = " ".join(str(v) for k in ("surface", "venue") for v in (info_lines or {}).get(k, [])).lower()
    if "indoor" in txt:
        return 1.0
    if "outdoor" in txt:
        return 0.0
    return float("nan")


def data_terms(game, info, ka, kb, day, pr):
    """The DATA agent's per-match facts (../improve_data/features.py) for both players from the committed match log;
    neutral (2016-2022 means) when the log does not reach the playing day for this tour and level, or a player is
    unknown. Returns ({market: terms}, how)."""
    neutral = {m: dict(pr["data_neutral"][m]) for m in ("m", "t")} if "data_neutral" in pr else {"m": {}, "t": {}}
    t = datalog()
    lg = M.LEVEL_GROUP.get(info["level"], 1)
    cov = (pr.get("data_coverage_end") or {}).get(f"{info['tour']}|{lg}")
    if t is None or "__unknown__" in ka or "__unknown__" in kb:
        return neutral, "per-match facts neutral (no log or unknown player)"
    if cov is None or day - date.fromisoformat(cov).toordinal() > 3:
        return neutral, f"per-match facts neutral (match log for {info['tour']} {GROUPS[lg]} ends {cov})"
    if str(TENNIS / "improve_data") not in sys.path:
        sys.path.insert(0, str(TENNIS / "improve_data"))
    import features as FT
    ind = _indoor(game, game.get("info"))
    f = {}
    for side, k in (("a", ka), ("b", kb)):
        f[side] = FT.player_recent(t, k, day, info.get("surface") or "", ind)
        f[side]["ret_recent"] = math.exp(-f[side]["ret_days"] / 30.0)
    sc = {"ret365": 2.0, "weeks_streak": 4.0, "min7": 120.0}
    names = ["ret_prev", "wo_prev", "opp_ret_prev", "ret_recent", "ret365", "surf_switch", "indoor_switch",
             "weeks_streak", "min7"]
    out = {"m": {f"nd_{c}": (f["a"][c] - f["b"][c]) / sc.get(c, 1.0) for c in names},
           "t": {f"ns_{c}": (f["a"][c] + f["b"][c]) / sc.get(c, 1.0) for c in names}}
    i0 = 0.0 if math.isnan(ind) else ind
    out["t"].update(n_indoor=i0, n_outdoor_known=(0.0 if math.isnan(ind) else 1.0) - i0,
                    n_carpet=float(info.get("surface") == "Carpet"))
    return out, "per-match facts from the committed match log (results before the playing day)"


def _logit(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _sig(x):
    return 1.0 / (1.0 + math.exp(-x))


def uncertainty(s1, surface_known, fresh, pr):
    """Same covariates as improve.uncertainty for one match. When the committed results do not reach the playing
    day, 'days since the last known result' measures our data gap, not the player: it is set to its training mean."""
    na, nb = s1["ln_n_a"], s1["ln_n_b"]
    inexp = 1.0 / (1.0 + min(math.expm1(na), math.expm1(nb)))
    u = {"u_inexp": inexp * 10, "u_nmin": (min(na, nb) - 4.0) / 2.0,
         "u_nsmin": (min(s1["ln_ns_a"], s1["ln_ns_b"]) - 3.0) / 2.0 if surface_known else 0.0,
         "u_nstmin": (min(s1["ln_nst_a"], s1["ln_nst_b"]) - 2.0) / 2.0,
         "u_stale": (math.log1p(max(s1["rest_a"], s1["rest_b"])) - 3.0) / 1.5,
         "u_surf_unknown": 0.0 if surface_known else 1.0}
    if not fresh:
        u["u_stale"] = pr["neutral"]["u_stale"]
    return u


def sched(fa, fb, market, pr):
    out = {}
    for c, sc in pr["scale"].items():
        lim = pr["clip"].get(c, float("inf"))
        a = min(max(float(fa[c]), -lim), lim) / sc
        b = min(max(float(fb[c]), -lim), lim) / sc
        if market == "m":
            out[f"d_{c}"] = a - b
        elif c in ("unk_win", "unk_gs"):
            out[f"absd_{c}"] = abs(a - b)
        elif c == "sv_dev":
            out["s_sv_dev"] = a + b
        elif c == "rt_dev":
            out["s_rtneg_dev"] = -(a + b)
        else:
            out[f"s_{c}"] = a + b
    return out


def s1_terms(s1, market, fresh, pr):
    if market == "m":
        rest = math.log1p(s1["rest_a"]) - math.log1p(s1["rest_b"]) if fresh else 0.0
        return {"x_elo": s1["elo_diff"] / 200, "x_gelo": s1["gelo_diff"] / 200, "x_eloall": s1["elo_all_diff"] / 200,
                "x_sr": s1["sr_diff"] / 0.3, "x_n": s1["ln_n_a"] - s1["ln_n_b"], "x_ns": s1["ln_ns_a"] - s1["ln_ns_b"],
                "x_rest": rest}
    return {"x_srsum": s1["sr_sum"] / 0.3, "x_gps": s1["gps_sum"], "x_tbr": s1["tbr_sum"] / 0.1,
            "x_absgelo": abs(s1["gelo_diff"]) / 200, "x_abselo": abs(s1["elo_diff"]) / 200,
            "x_nsum": (s1["ln_n_a"] + s1["ln_n_b"] - 8) / 2}


def v3(pdec, market, k, ctx, prm=None):
    """Corrected P(margin > k) (A's view) or P(total > k) for one threshold k; ctx holds the match covariates."""
    pr = prm or params()
    fl = pr[f"flags_{market}"]
    names, beta = pr[f"names_{market}"], pr[f"beta_{market}"]
    off = _logit(pdec)
    lg, w, bo = ctx["lg"], ctx["w"], ctx["bo"]
    gname = f"{GROUPS[lg]}|{'MW'[w]}" if fl["tx"] else GROUPS[lg]
    x = {f"slope_{gname}": off}
    if fl["nl"]:
        x[f"curv_{gname}"] = off * abs(off) / 2
    z = off
    if market == "t":
        if fl["pos"]:
            grid = pr["tgrid"][str(bo)]
            u = min(max(k - grid[0], 0.0), len(grid) - 1.0)
            j0 = int(math.floor(u))
            j1 = min(j0 + 1, len(grid) - 1)
            f = u - j0
            base = (lg * 2 + (bo == 5)) * 14
            cat = pr["cat_t"]
            z += (1 - f) * cat[base + j0] + f * cat[base + j1]
            d = (k - ctx["mu_t"]) / 5.0
            x[f"tpos_bo{bo}"], x[f"tpos2_bo{bo}"] = d, d * d
        else:
            x[f"icpt_{gname}"] = 1.0
    elif fl["pos"]:
        d = (k - ctx["mu_m"]) / 5.0
        x.update(mpos=d, mpos3=d ** 3, mk=k / 5.0)
    if fl["unc"]:
        for nm, uu in ctx["unc"].items():
            x[f"off_x_{nm}"] = off * uu
            if market == "t":
                x[nm] = uu
    x.update(ctx[f"sched_{market}"])
    if fl["s1"]:
        x.update(ctx[f"s1_{market}"])
    if fl.get("rank"):
        x.update(ctx[f"rank_{market}"])
    if fl.get("data"):
        x.update(ctx[f"data_{market}"])
    z += sum(b * x.get(n, 0.0) for n, b in zip(names, beta))
    return _sig(z)


def predict(game: dict, contracts: list[dict], as_of: str | None = None) -> list[dict]:
    pr = params()
    snap, R, keys, info, notes, used = PB.setup(game, as_of)
    ka, kb = [], []
    for (k, how), nm, side in zip(keys, (game.get("home", ""), game.get("away", "")), ("home", "away")):
        if k is None:
            k = f"{info['tour']}|__unknown__{side}"
            notes.append(f"{nm}: not in the ratings, competition-level prior used")
        else:
            notes.append(f"{nm} -> {k.split('|')[1]} ({how}; {R.players[k].n} matches)")
        (ka if side == "home" else kb).append(k)
    ka, kb = ka[0], kb[0]
    day = PB._day(game, as_of, snap)
    s1 = dict(zip(M.FEATURES, R.features(ka, kb, info["tour"], info["surface"], info["level"], day)))
    joint, a_wins, (spa, spb) = PB.joint_from_features(s1, info)
    for k in (ka, kb):
        if "__unknown__" in k:
            R.players.pop(k, None)
    fa, fb, fresh, rest_given, how = PB.schedule_inputs(game, keys, info, day, snap, used, notes, P2)
    lg = M.LEVEL_GROUP.get(info["level"], 1)
    info_lines = game.get("info") or {}
    src, prices, pnotes = None, {}, []
    for key in ("price", "prices", "close", "opening", "open"):
        vals = PB._vals(info_lines, key)
        if vals:
            prc, nt = PB.parse_prices(vals, game, contracts)
            pnotes += nt
            if prc and src is None:
                src, prices = key, prc
                used.append(key)
    missing, req_missing, quality = PB.assess(info, keys, fresh, rest_given, used, bool(prices))
    g = np.arange(joint.shape[0])
    margin, total = g[:, None] - g[None, :], g[:, None] + g[None, :]
    jn = joint / joint.sum()
    ctx = {"lg": lg, "w": 1 if info["tour"] == "W" else 0, "bo": int(info["best_of"]),
           "mu_m": float((jn * margin).sum()), "mu_t": float((jn * total).sum()),
           "unc": uncertainty(s1, bool(info["surface"]), fresh, pr),
           "sched_m": sched(fa, fb, "m", pr), "sched_t": sched(fa, fb, "t", pr),
           "s1_m": s1_terms(s1, "m", fresh, pr), "s1_t": s1_terms(s1, "t", fresh, pr)}
    if any(pr[f"flags_{m}"].get("data") for m in ("m", "t")):
        dt, dhow = data_terms(game, info, ka, kb, day, pr)
        ctx["data_m"], ctx["data_t"] = dt["m"], dt["t"]
        notes.append(dhow)
    ctx["rank_m"], rank_ok = rank_terms(ka, kb, day, "m")
    ctx["rank_t"], _ = rank_terms(ka, kb, day, "t")
    if any(pr[f"flags_{m}"].get("rank") for m in ("m", "t")):
        notes.append("ranks " + ("from both players' latest 2026 results rows" if rank_ok
                                 else "neutral (no results row for a player in the 60 days before the playing day)"))
    head = (f"tennis improved (best base: full_ixcal refitted with the round-label fix + walk-forward v3 layer "
            f"[{pr['variant_m']}/{pr['variant_t']}]); snapshot {snap['date']}; {info['tour']} {info['level']} "
            f"({GROUPS[lg]}) best of {info['best_of']}{'' if info['bo_given'] else ' (default for tour/level)'}; "
            f"surface {info['surface'] or 'unknown'} [{info['surface_basis']}]; round {info['round'] or 'not given'}; "
            f"serve-point p {spa:.3f}/{spb:.3f}; mean margin {ctx['mu_m']:+.2f}, mean total {ctx['mu_t']:.2f}; "
            f"schedule/form: {how}; " + "; ".join(notes + pnotes))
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
        layer = "v3 layer not applied (match winner)"
        if fam in ("HANDICAP", "TOTAL") and 0.03 < pdec < 0.97:
            if fam == "HANDICAP":
                # A = home: P(home covers line L) = P(margin > -L); away = 1 - P(margin > L) (decided)
                if side == "HOME":
                    pdec = v3(pdec, "m", -line, ctx)
                else:
                    pdec = 1 - v3(1 - pdec, "m", line, ctx)
            else:
                qo = v3(pdec if side == "OVER" else 1 - pdec, "t", line, ctx)
                pdec = qo if side == "OVER" else 1 - qo
            p = pdec * (1 - push)
            layer = "v3 layer applied"
        elif fam in ("HANDICAP", "TOTAL"):
            layer = "v3 layer not applied (far from the line)"
        own = prices.get(i)
        other = None
        for j, d in enumerate(contracts):
            if j != i and d.get("label") == c.get("label") and d.get("family") == c.get("family") and j in prices:
                other = prices[j]
        if own and other:
            mp, mhow, assumed = PB.demargin_power(own, other), f"{src}: two prices, power de-margin", False
        elif own:
            mp, mhow, assumed = min(max(1 / own - 0.0236, 0.01), 0.99), f"{src}: one price, 4.7% margin assumed", False
        elif fam in ("HANDICAP", "TOTAL"):
            mp, mhow, assumed = 0.5, "no price: the request's line taken as the market's 50% point", True
        else:
            mp, mhow, assumed = None, "no match odds given", True
        ev = (pdec * own - 1) if own else None
        bet, why = "NO BET", "no tennis rule has passed a frozen test at prices on untouched years"
        if fam in ("HANDICAP", "TOTAL") and pdec > 0.5:
            if ev is None:
                why += "; side-at-line WATCH needs a price for this side (no ev_at_price)"
            elif ev > 0:
                bet, why = SIDE_RULE, f"this is the model's side of the line and ev_at_price {ev:+.3f} > 0"
            else:
                why += f"; model's side of the line but ev_at_price {ev:+.3f} <= 0"
        if bet != "NO BET" and quality == "MINIMAL":
            bet, why = "NO BET", f"quality MINIMAL ({', '.join(req_missing) or 'unknown player'}): {bet} suppressed"
        if fam == "WINNER" and mp is not None:
            why += ("; match winner: the closing price beat this model on 49,542 tour matches (Brier 0.2014 vs "
                    "0.2091), so p - market_p is not an edge; the market blend stays off")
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
