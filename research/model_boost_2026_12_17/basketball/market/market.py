"""Market-anchored basketball models (18 December 2026).  Re-runnable:

    python market.py build     # lines (open + close) joined to the walk-forward model table      -> private
    python market.py dev       # every choice on games <= 2022-12-31                               -> results/market_dev_*.csv
    python market.py test      # frozen models + frozen bet rules, test games 2023-01-01..2026-12-15, ONCE
    python market.py export    # fitted parameters for predict_market.py                           -> params_market.json

Owner decisions (typed, 18 Dec 2026): closing lines may be stored and tested ("Sure") and bookmaker lines/prices may be
model INPUTS and priors ("Sure").  So here the line is an input: every model predicts the outcome RELATIVE to the line.

Data (all raw files private, ~/sports_private_data/model_boost_2026_12_17/basketball/):
  SBR   sportsbookreviewsonline.com archive (closing/sbr): NBA 2007-08..16 Jan 2023, NCAA D-I men 2007-08..2020-21;
        'Open' and 'Close' columns (spread on the favourite's row, total on the other), no spread/total prices (-110).
  ESPN  site.api.espn.com pickcenter (closing/espn + market/raw): DraftKings open and close lines WITH prices, from late
        Nov 2025 (NBA, WNBA all games; NCAA: the closing round's 2,500-game sample plus the rest fetched by fetch_ncaa.py).
  CORE  sports.core.api.espn.com odds (fetched by the edge round, edge/odds, read only): open/close per sportsbook, NBA
        2022-23 on; median line across books (edge/lines.py consensus).
  KYLE  GitHub mirror kyleskom/NBA-Machine-Learning-Sports-Betting OddsData.sqlite (workaround, labelled): NBA closing
        lines 2023-24..Jan 2026, no opener, no prices.
Model forecasts: the walk-forward fold predictions (tables/oot_ext.parquet, validate.py fit ext): each game's forecast uses
only earlier games; residual spread/shape from the 6 earlier years (validate.sigma_tables).

Protocol: development = games dated <= 2022-12-31 (forecasts with an error bank start in 2013); test = 2023-01-01 ..
2026-12-15, touched once by `test` with the models and bet rules frozen in results/market_frozen.json.
"""
from __future__ import annotations

import gzip
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BB = HERE.parent
sys.path.insert(0, str(BB))
import closing as C  # noqa: E402
import validate as V  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
MP = PRIV / "market"
RES = HERE / "results"
SEED = 20261218
NBA, NCAA, WNBA = C.NBA, C.NCAA, C.WNBA
DEV_END, TEST_START, TEST_END = "2022-12-31", "2023-01-01", "2026-12-15"
FIRST = "2013-01-01"
DEC110 = 1 + 100 / 110
BREAK_EVEN = 110 / 210                       # 0.5238 at -110


# ============================================================================================ lines
def parse_sbr_open_close():
    """SBR rows with BOTH opener and close.  The closing parser (closing.parse_sbr_rows) is run twice on the same table,
    once on 'Close' and once with 'Open' in its place; its row skipping depends only on Rot/Date so rows align."""
    out = []
    files = [(C.NBA, f"nba-odds-{s}.html", int(s[:4])) for s in C.nba_seasons()] + \
            [(C.NCAA, f"ncaa-basketball-{s}.xlsx", int(s[:4])) for s in C.ncaa_seasons()]
    for comp, fn, y0 in files:
        f = C.CL / "sbr" / fn
        if not f.exists():
            continue
        if fn.endswith(".html"):
            t = pd.read_html(f, flavor="lxml")[0]
            t.columns = [str(c) for c in t.iloc[0]]
            t = t.iloc[1:]
        else:
            t = pd.read_excel(f)
            t.columns = [str(c).strip() for c in t.columns]
        rc = pd.DataFrame(C.parse_sbr_rows(t, y0, comp, fn))
        to = t.copy()
        to["Close"] = to["Open"]
        ro = pd.DataFrame(C.parse_sbr_rows(to, y0, comp, fn))
        assert len(rc) == len(ro) and (rc.home_src.values == ro.home_src.values).all()
        rc["spread_open"] = ro.spread_home.values
        rc["total_open"] = ro.total.values
        out.append(rc)
    d = pd.concat(out, ignore_index=True)
    d["dec_home_spread_open"] = d["dec_away_spread_open"] = d["dec_over_open"] = d["dec_under_open"] = np.nan
    return d


def _pc(p, fam, side, w):
    x = ((p.get(fam) or {}).get(side) or {}).get(w) or {}
    return x


def parse_pickcenter(files, comp):
    rows = []
    for f in files:
        if not Path(f).exists():
            continue
        for line in open(f):
            r = json.loads(line)
            if "error" in r:
                continue
            for p in r.get("pickcenter") or []:
                if not (p.get("pointSpread") or p.get("total")):
                    continue
                comps = {x[0]: x for x in r.get("competitors", [])}
                rec = {"source": "ESPN", "src_file": Path(f).name, "competition": comp, "game_id": r["game_id"],
                       "date": None, "home_src": comps.get("home", [None, None])[1],
                       "away_src": comps.get("away", [None, None])[1], "neutral_src": np.nan,
                       "home_pts_src": C._num(comps.get("home", [0, 0, None])[2]),
                       "away_pts_src": C._num(comps.get("away", [0, 0, None])[2]),
                       "provider": (p.get("provider") or {}).get("name"),
                       "spread_price_assumed": 0, "total_price_assumed": 0}
                for w, suf in (("close", ""), ("open", "_open")):
                    hc, ac = _pc(p, "pointSpread", "home", w), _pc(p, "pointSpread", "away", w)
                    oc, uc = _pc(p, "total", "over", w), _pc(p, "total", "under", w)
                    rec["spread_home" if w == "close" else "spread_open"] = C._f(hc.get("line"))
                    rec["total" if w == "close" else "total_open"] = C._f(oc.get("line"), "ou")
                    rec["dec_home_spread" + suf] = C.american_to_dec(C._ml(C._f(hc.get("odds"))))
                    rec["dec_away_spread" + suf] = C.american_to_dec(C._ml(C._f(ac.get("odds"))))
                    rec["dec_over" + suf] = C.american_to_dec(C._ml(C._f(oc.get("odds"))))
                    rec["dec_under" + suf] = C.american_to_dec(C._ml(C._f(uc.get("odds"))))
                    mh = C._ml(C._f(_pc(p, "moneyline", "home", w).get("odds")))
                    ma = C._ml(C._f(_pc(p, "moneyline", "away", w).get("odds")))
                    rec["ml_home" if w == "close" else "ml_home_open"] = mh
                    rec["ml_away" if w == "close" else "ml_away_open"] = ma
                rows.append(rec)
                break
    d = pd.DataFrame(rows)
    return d.drop_duplicates("game_id", keep="last") if len(d) else d


def parse_core():
    """edge round's ESPN core odds (NBA), consensus per game (edge/lines.py; read-only import)."""
    f = PRIV / "edge/odds/espn_core_odds.jsonl.gz"
    if not f.exists():
        return pd.DataFrame()
    sys.path.insert(0, str(BB / "edge"))
    import lines as EL  # noqa: E402
    d = EL.parse_espn()
    if not len(d):
        return pd.DataFrame()
    d = d.loc[d.league.eq("nba")]
    c = EL.consensus(d)

    def am(x):
        return x
    out = pd.DataFrame({
        "source": "CORE", "src_file": "espn_core_odds", "competition": NBA, "game_id": c.game_id, "date": None,
        "spread_home": c.sp_close, "total": c.to_close, "spread_open": c.sp_open, "total_open": c.to_open,
        "dec_home_spread": c.dec_h_close, "dec_away_spread": c.dec_a_close, "dec_over": c.dec_o_close,
        "dec_under": c.dec_u_close, "dec_home_spread_open": c.dec_h_open, "dec_away_spread_open": c.dec_a_open,
        "dec_over_open": c.dec_o_open, "dec_under_open": c.dec_u_open,
        "ml_dec_home": c.ml_h_close, "ml_dec_away": c.ml_a_close,
        "spread_price_assumed": c.dec_h_close_assumed, "total_price_assumed": c.dec_o_close_assumed,
        "n_books": c.n_books})
    return out


def model_table():
    o = pd.read_parquet(PRIV / "tables/oot_ext.parquet")
    o = o.loc[o.competition.isin([NBA, NCAA, WNBA]) & (o.date >= FIRST) & (o.date <= TEST_END) & o.ok
              & o.gbm_m.notna()].copy()
    return o


def model_sd(o):
    """per-game residual sd and the earlier-years standardised error bank (as validate.evaluate)."""
    full = pd.read_parquet(PRIV / "tables/oot_ext.parquet")
    full = full.loc[full.ok & full.okb & full.base_m.notna() & full.gbm_m.notna()].reset_index(drop=True)
    o = o.copy()
    o["year"] = o.date.str[:4].astype(int)
    o["sd_m"] = np.nan
    o["sd_t"] = np.nan
    banks = {}
    for y in sorted(o.year.unique()):
        t = (o.year == y).to_numpy()
        tab, bank = V.sigma_tables(full.assign(ok=True), "gbm_m", "gbm_t", y)
        sm, st = V.game_sigma(tab, o.loc[t])
        o.loc[t, "sd_m"], o.loc[t, "sd_t"] = sm, st
        for kl, (zm, zt) in bank.items():
            banks[(y, kl)] = (np.sort(zm), np.sort(zt))
    return o, banks


def p_bank(mu, sd, k, zs):
    """P(X > k), P(X == k) for X = round(mu + sd z), z from the sorted bank; k may be integer (push) or half."""
    k = np.asarray(k, float)
    cdf = lambda x: np.searchsorted(zs, x, side="right") / len(zs)  # noqa: E731
    integer = np.isfinite(k) & (np.floor(k) == k)
    hi_int = 1 - cdf((k + 0.5 - mu) / sd)
    push = cdf((k + 0.5 - mu) / sd) - cdf((k - 0.5 - mu) / sd)
    hi_half = 1 - cdf((k - mu) / sd)
    return np.where(integer, hi_int, hi_half), np.where(integer, push, 0.0)


def cmd_build():
    MP.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    sbr = parse_sbr_open_close()
    kyle = C.parse_kyle()
    esp = pd.concat([parse_pickcenter([C.CL / "espn/pickcenter_nba.jsonl"], NBA),
                     parse_pickcenter([C.CL / "espn/pickcenter_wnba.jsonl"], WNBA),
                     parse_pickcenter([C.CL / "espn/pickcenter_mens-college-basketball.jsonl",
                                       MP / "raw/pickcenter_ncaa_extra.jsonl"], NCAA)], ignore_index=True)
    core = parse_core()
    print("parsed", len(sbr), len(kyle), len(esp), len(core), round(time.time() - t0), flush=True)
    lines = pd.concat([sbr, kyle, esp.drop(columns=[c for c in esp.columns if c.endswith("_open") and c.startswith("ml_")])],
                      ignore_index=True)
    lines = C.clean(lines)
    # opener sanity (source-internal, no results used): an opener on a dropped-spread day is dropped too; openers that
    # differ from the close by more than 12 (spread) / 20 (total) points are treated as typing errors
    lines.loc[lines.spread_dropped, "spread_open"] = np.nan
    bad_o = (lines.spread_open - lines.spread_home).abs() > 12
    lines.loc[bad_o, "spread_open"] = np.nan
    bad_t = (lines.total_open - lines.total).abs() > 20
    lines.loc[bad_t, "total_open"] = np.nan
    o = model_table()
    J, _ = C.join(lines, o)
    fl = J.flip.fillna(False).to_numpy(bool)
    J["spread_open"] = np.where(fl, -J.spread_open.astype(float), J.spread_open.astype(float))
    for a, b in (("dec_home_spread_open", "dec_away_spread_open"),):
        x, y = J[a].copy(), J[b].copy()
        J[a] = np.where(fl, y, x)
        J[b] = np.where(fl, x, y)
    if len(core):
        cc = core.merge(o[["game_id"]], on="game_id")
        J = pd.concat([J, cc], ignore_index=True)
    keep = ["game_id", "source", "provider", "spread_home", "total", "spread_open", "total_open", "ml_home", "ml_away",
            "ml_dec_home", "ml_dec_away",
            "dec_home_spread", "dec_away_spread", "dec_over", "dec_under", "dec_home_spread_open",
            "dec_away_spread_open", "dec_over_open", "dec_under_open", "spread_price_assumed", "total_price_assumed"]
    J = J[[c for c in keep if c in J.columns]]
    o, banks = model_sd(o)
    g = J.merge(o, on="game_id", how="inner")
    g["margin"] = g.hs - g.as_
    g["tot_pts"] = g.hs + g.as_
    # model probabilities at the close and at the open
    for col in ("pm_close", "pm_push_close", "pt_close", "pt_push_close", "pm_open", "pm_push_open", "pt_open", "pt_push_open"):
        g[col] = np.nan
    for (y, kl), ix in g.groupby(["year", "kl"]).groups.items():
        zm, zt = banks.get((y, kl), banks.get((y, "ncaa")))
        h = g.loc[ix]
        for w, sc, tc in (("close", "spread_home", "total"), ("open", "spread_open", "total_open")):
            sp = h[sc].to_numpy(float)
            p, pu = p_bank(h.gbm_m.to_numpy(), h.sd_m.to_numpy(), -sp, zm)
            g.loc[ix, f"pm_{w}"] = np.where(np.isfinite(sp), p / np.maximum(1 - pu, 1e-9), np.nan)
            g.loc[ix, f"pm_push_{w}"] = np.where(np.isfinite(sp), pu, np.nan)
            tl = h[tc].to_numpy(float)
            p, pu = p_bank(h.gbm_t.to_numpy(), h.sd_t.to_numpy(), tl, zt)
            g.loc[ix, f"pt_{w}"] = np.where(np.isfinite(tl), p / np.maximum(1 - pu, 1e-9), np.nan)
            g.loc[ix, f"pt_push_{w}"] = np.where(np.isfinite(tl), pu, np.nan)
    g["period"] = np.where(g.date <= DEV_END, "dev", np.where(g.date >= TEST_START, "test", "x"))
    g.to_parquet(MP / "mk_games.parquet", index=False)
    # also the bank (for predict_market's model-probability component and the Monte Carlo)
    np.savez_compressed(MP / "banks.npz", **{f"{y}|{kl}|{i}": b[i] for (y, kl), b in banks.items() for i in (0, 1)})
    s = g.groupby(["competition", "source", "period"]).agg(
        games=("game_id", "nunique"), spread=("spread_home", "count"), total=("total", "count"),
        spread_open=("spread_open", "count"), total_open=("total_open", "count"),
        first=("date", "min"), last=("date", "max")).reset_index()
    RES.mkdir(exist_ok=True)
    s.to_csv(RES / "market_data_coverage.csv", index=False)
    print(s.to_string(), flush=True)
    print("build done", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "build"
    if cmd == "build":
        cmd_build()
    else:
        import market_models as MM  # noqa: E402
        getattr(MM, "cmd_" + cmd)()
