"""params_improved.json for predict_improved.py from the frozen development choices (results/improve_choice.json).

    python validate_improved.py params        # writes params_improved.json
    python validate_improved.py consistency   # predict_improved reproduces the validation rows (as_of the day before)

Deployment fits use every season up to 2026 (the choices themselves were made on development years only):
spread model: window 2021-2026 (as the score model's own 2027 settings); per-year spread parameters 2016-2027 are kept
too so that a past as_of uses the parameters that were available then. Venue: coefficients on 1998-2026 and each
team's home-venue shares over the last 3 years. Player values: ridge plus-minus on NRL 2014-2026 final 17s (as of the
last result), each team's last 5 final 17s, and the residual coefficient fitted on 2014-2026.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import imp_lib as L  # noqa: E402
import validate_improved as VI  # noqa: E402

OUT = HERE / "params_improved.json"


def _vnorm(v):
    return re.sub(r"[^a-z0-9]+", " ", str(v).lower()).strip()


def main():
    g, F, V, model = L.load()
    ch = VI._choice()
    sc = ch.get("score", {})
    chosen = sc.get("chosen", [])
    Z = dict(np.load(L.IPRIV / "score_final.npz"))
    m_adj = Z["m"]
    yr = g.year.to_numpy()
    par = dict(version="improve 2026-12-18", chosen=chosen, keep_rule=sc.get("keep_rule"),
               n_candidates_tried=sc.get("n_candidates_tried"))
    # spread
    sdkey = next((c for c in chosen if c in ("slope", "slope+tier")), None)
    if sdkey:
        par["spread"] = dict(variant=sdkey, by_year={str(Y): L.fit_sd_model(m_adj, Y, sdkey, 300.0)
                                                     for Y in range(2016, 2028)},
                             top_intl_regex=L.TOP_INTL.pattern,
                             note="log sd = a + b*|expected margin|/10 + c*(both teams tier-one, internationals)")
    # lump power
    par["lump_pow"] = next((float(c) for c in chosen if isinstance(c, (int, float))), 1.0)
    Xf = VI.features()
    rm = g.margin.to_numpy(float) - F["m"]
    rt = g.total.to_numpy(float) - F["t"]
    ok = np.isfinite(F["m"]) & np.isfinite(F["t"])
    if "venue" in chosen:
        Xv, names = VI.venue_design(g, Xf)
        _, co = VI.walk_adjust(Xv, rm, ok, [2027], 1998, lam=30.0)
        # each team's home-venue shares over the last 3 years (deployment state)
        last = g.day.max()
        H = g[(g.home_flag == 1) & (g.day >= last - 3 * 365) & g.venue.notna()]
        shares = {}
        for (pool, team), G in H.groupby(["pool", "home"]):
            vc = G.venue.map(_vnorm).value_counts()
            shares[f"{pool}:{team}"] = dict(n=int(vc.sum()), share={k: round(float(v / vc.sum()), 3)
                                                                    for k, v in vc.items() if v / vc.sum() >= 0.02})
        par["venue"] = dict(names=names, coef=co.get(2027), home_venue_shares=shares)
    pk = next((c for c in chosen if isinstance(c, str) and c.startswith("players")), None)
    if pk:
        cols = ["dS"] if pk == "players_change" else ["dS", "sS"]
        has = ok & Xf.dS.notna().to_numpy() & (Xf.n_hist.fillna(0).to_numpy() >= 3)
        _, co = VI.walk_adjust(Xf[cols].to_numpy(float), rm, has, [2027], 2014, lam=10.0)
        Lu = L.lineups()
        G = g[(g.pool == "NRL") & g.match_id.astype(str).isin(set(Lu.match_id))].copy()
        G["match_id"] = G.match_id.astype(str)
        vals, rook, home = L.player_values(Lu, G, int(g.day.max()) + 1, **VI.PV_KW)
        Lu2 = Lu[Lu.match_id.isin(set(G.match_id))].copy()
        Lu2["nprev"] = Lu2.groupby("player_id").cumcount()
        ntot = Lu2.groupby("player_id").size().to_dict()
        names = Lu2.groupby("player_id").player.last().to_dict()
        recent = Lu2[Lu2.season >= 2024]
        keep_ids = set(recent.player_id)
        players = {str(p): dict(name=re.sub(r"\s+", " ", str(names[p])).strip(), v=round(vals.get(p, 0.0), 4),
                                n=int(ntot.get(p, 0))) for p in keep_ids}
        teams = {}
        for team, T in Lu2.groupby("team"):
            mids = T.drop_duplicates("match_id").sort_values(["day", "match_id"]).match_id.tolist()[-5:]
            teams[f"NRL:{team}"] = [[[str(p), pos, int(n)] for p, pos, n in
                                     T[T.match_id == mid][["player_id", "pos", "nprev"]].itertuples(index=False)]
                                    for mid in mids]
        par["players"] = dict(variant=pk, cols=cols, coef=co.get(2027), rookie=rook, rookie_games=VI.PV_KW["rookie_games"],
                              w_bench=VI.PV_KW["w_bench"], w_spine=VI.PV_KW["w_spine"], players=players, teams=teams,
                              values_as_of=str(g.date.max()), window=5,
                              jersey_pos={"1": "FB", "2": "W", "3": "C", "4": "C", "5": "W", "6": "FE", "7": "HB",
                                          "8": "FR", "9": "HK", "10": "FR", "11": "2R", "12": "2R", "13": "L"})
    wk = next((c for c in chosen if isinstance(c, str) and c.startswith("weather")), None)
    if wk:
        hw = ok & Xf.wet.notna().to_numpy()
        wet = np.nan_to_num(Xf.wet.to_numpy(float))
        if wk == "weather_wet":
            _, co = VI.walk_adjust(wet[:, None], rt, hw, [2027], 2010, lam=5.0)
            par["weather"] = dict(variant=wk, coef=co.get(2027), names=["wet"], source=ch.get("weather_source"))
        else:
            wind = Xf.wind.to_numpy(float)
            hw2 = hw & np.isfinite(wind)
            Xw = np.column_stack([wet, np.clip(np.nan_to_num(wind) - 15, 0, None) / 10.0])
            _, co = VI.walk_adjust(Xw, rt, hw2, [2027], 2010, lam=5.0)
            par["weather"] = dict(variant=wk, coef=co.get(2027), names=["wet", "wind_over_15kmh_per10"],
                                  source=ch.get("weather_source"))
    mk = ch.get("market", {})
    mode = "improved" if "improved" in mk else "best"
    par["market_shape"] = dict(mode=mode, k_m=mk.get(mode, {}).get("k_m", 1.0), k_t=mk.get(mode, {}).get("k_t", 1.0))
    acc = ch.get("acceptance")
    par["acceptance"] = acc
    OUT.write_text(json.dumps(par, indent=0, default=float))
    print("wrote", OUT, f"{OUT.stat().st_size / 1e3:.0f} kB", "chosen", chosen, "market", par["market_shape"])


def consistency(n=12):
    """predict_improved (owner request text, as_of the day before) against the validation rows for random test events:
    head to head read off the request's handicap line, and a handicap line 2 points away from a priced line."""
    from datetime import date, timedelta
    from ml.one_chat_ops import contracts_for, parse_message
    import predict_improved as PI
    T = VI.market_events()
    mk = VI._choice().get("market", {})
    mode = "improved" if "improved" in mk else "best"
    km = mk[mode]["k_m"]
    R = pd.read_pickle(L.IPRIV / f"market_rows_{mode}_{km}.pkl")
    W = R[(R.fam == "H2H_LINE") & (R.part == "test")].sample(n, random_state=3)
    rows = []
    for w in W.itertuples():
        e = T[T.event_id == w.event_id].iloc[0]
        d = date.fromisoformat(e.date)
        hl = float(e.hc_line_1)
        comp = "NRLW" if e.comp == "NRLW" else "NRL"
        txt = (f"Upcoming Rugby League Game: {e.bf_home} vs {e.bf_away}, {comp},\n"
               f"Estimated Game Time Start: {d.day} {d.strftime('%B %Y')}, 7:35 PM AEDT\n\n"
               f"{e.bf_home} {hl:+g}\n{e.bf_away} {-hl:+g}\n{e.bf_home} ML\n{e.bf_away} ML\n")
        gm = parse_message(txt)
        out = PI.predict(gm, contracts_for(gm), as_of=(d - timedelta(days=1)).isoformat())
        r = next(x for x in out if x["family"] == "WINNER" and x["side"] == "HOME")
        p = r["p"] / (1 - r["p_push"])
        rows.append(dict(event_id=w.event_id, date=e.date, predict_improved=p, validation=w.p, diff=p - w.p))
    C = pd.DataFrame(rows)
    C.to_csv(VI.RES / "improve_consistency.csv", index=False)
    print(C.to_string(), "\nmax abs diff", C["diff"].abs().max())
