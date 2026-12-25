"""Beat-the-book round for American football (18 Dec 2026). Evaluation of information features, opening lines (CLV)
and softer college segments. Bookmaker lines and prices are used ONLY to evaluate frozen rules; they never enter a model
fit, feature, prior or target (owner rule).

    python edge.py market     private per-game opening/closing table  (edge/market.csv, private)
    python edge.py features   pre-game information features            (edge/features_edge.parquet, private)
    python edge.py fit        walk-forward v2 (stage-4 residual ridge on the new features + stage-3 refit) -> edge/folds
    python edge.py dev        development-years (<= 2022) rule search, writes results/edge_dev_rules.csv
    python edge.py test       frozen rules on 2023-01-01 .. 2026-12-15, writes results/edge_test.csv (run once; the
                              first run's file is kept as results/edge_test_run1.csv)
    python edge.py test2      disclosed second run: same frozen rules after FCS-only spreads were mapped, plus H12
    python edge.py reference  model vs market as forecasts, opener-move test, side Brier
    python edge.py export     params_v2/ for predict_v2.py
    python edge.py all        market features fit metrics dev reference export (never test/test2)

Protocol: every choice (features, model, thresholds, bet rules) is made on games dated up to 31 Dec 2022. The test
years 2023-01-01 .. 2026-12-15 are evaluated once with the frozen rule list in FROZEN (written by `dev`, read by `test`).

Sources (private copies under ~/sports_private_data/model_boost_2026_12_17/american_football/edge/raw and ../closing):
  NFL closing        nflverse games.csv (closing consensus spread/total and their prices), joined on game_id.
  NFL opening        sportsbookreviewsonline.com NFL archive pages, "Open" column, seasons 2015-16 .. 2021-22 (dev only).
  NCAA open + close  sportsdataverse cfbfastR-data betting/cfb_line_odds.parquet (labelled workaround mirror, commit
                     d037572, 17 Dec 2026; per-book closing line and, for some books, the opening line; ESPN game ids),
                     seasons 2016-2025; sportsbookreviewsonline NCAA pages (Open, Close) for seasons 2015-16..2022-23
                     where the mirror has no line. No NCAA line source covers the 2026 season.
  NFL preseason      sportsbookreviewsonline preseason pages 2016-2021 (Open, Close): dev years only; no test-year lines.
"""
from __future__ import annotations

import json
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
sys.path.insert(0, PARENT)
import model as M  # noqa: E402
import closing as C  # noqa: E402  (read-only reuse of the closing-line agent's parsers and alias tables)

PRIV = os.path.join(M.PRIV, "edge")
RAW = os.path.join(PRIV, "raw")
RES = os.path.join(HERE, "results")
DEV_END = "2022-12-31"
TEST_START, TEST_END = "2023-01-01", "2026-12-15"
os.makedirs(RES, exist_ok=True)
os.makedirs(os.path.join(PRIV, "folds"), exist_ok=True)


# ============================================================================================================ market
def parse_sbr_open(slug):
    """Like closing.parse_sbr but returns both Open and Close (spread_home: negative = home favoured)."""
    t = pd.read_html(os.path.join(C.CL, "sbr", slug + ".html"))[0]
    t.columns = [str(c).strip() for c in t.iloc[0]]
    t = t.iloc[1:].reset_index(drop=True)
    start = int(re.search(r"(\d{4})-\d{2}$", slug).group(1))
    rows = []
    i = 0

    def pair(ca, cb):
        if np.isfinite(ca) and np.isfinite(cb):
            if ca > cb:
                return ca, -cb
            if cb > ca:
                return cb, ca
        return np.nan, np.nan

    while i + 1 < len(t):
        a, b = t.iloc[i], t.iloc[i + 1]
        if str(a["VH"]).strip() not in ("V", "N") or str(b["VH"]).strip() not in ("H", "N"):
            i += 1
            continue
        md = str(a["Date"]).strip().split(".")[0]
        try:
            mm, dd = int(md[:-2]), int(md[-2:])
            year = start if mm >= 7 else start + 1
            date = pd.Timestamp(year=year, month=mm, day=dd).date().isoformat()
        except ValueError:
            i += 2
            continue
        tot_c, sp_c = pair(C._num(a["Close"]), C._num(b["Close"]))
        tot_o, sp_o = pair(C._num(a["Open"]), C._num(b["Open"]))
        rows.append(dict(src=slug, date=date, vis=str(a["Team"]).strip(), home=str(b["Team"]).strip(),
                         vs=C._num(a["Final"]), hs=C._num(b["Final"]), spread_home=sp_c, total=tot_c,
                         open_spread_home=sp_o, open_total=tot_o, ml_vis=C._num(a.get("ML")),
                         ml_home=C._num(b.get("ML"))))
        i += 2
    out = pd.DataFrame(rows)
    for s_, t_ in (("spread_home", "total"), ("open_spread_home", "open_total")):
        bad = (out[t_] < 20) | (out[t_] > 100) | (out[s_].abs() > 70)
        out.loc[bad, [s_, t_]] = np.nan
    return out


BOOK_PRI = ["DraftKings", "Bovada", "ESPN Bet", "5Dimes & sportbet", "BOVADA & bodog", "PINNACLE",
            "BetCRIS & BOOKMAKER", "BETOnline & SPORTS BETTING", "HERITAGE", "Caesars Sportsbook (Colorado)"]


def cfbr_lines():
    """Per game (ESPN id): median closing spread (home) and total over books; opening spread/total from the first
    book in BOOK_PRI that has an opener for that market, with that same book's closing line (for CLV)."""
    d = pd.read_parquet(os.path.join(RAW, "cfbr_betting/cfb_line_odds.parquet"))
    d = d[d.game_id.notna()].copy()
    d["game_id"] = d.game_id.astype(np.int64)
    d0 = d
    d = d[d.market_type.isin(["spread", "total"])].copy()
    d = d.drop_duplicates(["game_id", "book", "market_type", "abbr", "lines", "opening_lines"])
    # which team an 'abbr' token names: the team id present (home or away) in every game the token appears in
    sp = d[d.market_type.eq("spread")]
    tok = {}
    for a, g in sp.groupby("abbr"):
        ids = pd.concat([g.home_team_id, g.away_team_id]).value_counts()
        ng = g.game_id.nunique()
        if len(ids) and ids.iloc[0] >= 0.9 * ng:
            tok[a] = ids.index[0]
    sp = sp.assign(team=sp.abbr.map(tok))
    # rows without team ids (mostly FCS-only games): the token is the school name; game_desc is "Away@Home"
    parts = sp.game_desc.astype(str).str.split("@", n=1, expand=True)
    by_desc = sp.home_team_id.isna() & parts[1].notna()
    sp["home_row"] = np.where(by_desc, sp.abbr.astype(str) == parts[1].astype(str), sp.team == sp.home_team_id)
    away_row = np.where(by_desc, sp.abbr.astype(str) == parts[0].astype(str), sp.team == sp.away_team_id)
    sp = sp[(sp.team.notna() | by_desc) & (sp.home_row | away_row)]
    # home handicap: line of the home row, or minus the line of the away row
    sp["h_close"] = np.where(sp.home_row, sp.lines, -sp.lines)
    sp["h_open"] = np.where(sp.home_row, sp.opening_lines, -sp.opening_lines)
    spb = sp.groupby(["game_id", "book"]).agg(h_close=("h_close", "median"), h_open=("h_open", "median"),
                                              n=("h_close", "size")).reset_index()
    tt = d[d.market_type.eq("total")]
    ttb = tt.groupby(["game_id", "book"]).agg(t_close=("lines", "median"), t_open=("opening_lines", "median")).reset_index()
    out = {}
    close_sp = spb.groupby("game_id").h_close.median()
    close_t = ttb.groupby("game_id").t_close.median()
    out = pd.DataFrame(dict(close_spread_home=close_sp)).join(pd.DataFrame(dict(close_total=close_t)), how="outer")
    rank = {b: i for i, b in enumerate(BOOK_PRI)}
    for nm, tb, oc, cc in (("spread", spb, "h_open", "h_close"), ("total", ttb, "t_open", "t_close")):
        x = tb[tb[oc].notna() & tb[cc].notna()].copy()
        x["r"] = x.book.map(rank).fillna(99)
        x = x.sort_values(["game_id", "r"]).drop_duplicates("game_id")
        x = x.set_index("game_id")
        out[f"open_{nm}" if nm == "total" else "open_spread_home"] = x[oc]
        out[f"bookclose_{nm}"] = x[cc]
        out[f"open_book_{nm}"] = x.book
    ml = d0[d0.market_type.eq("money_line") & d0.odds.notna()].copy()
    ml["team"] = ml.abbr.map(tok)
    ml = ml[ml.team.notna()]
    ml["imp"] = np.where(ml.odds < 0, -ml.odds / (-ml.odds + 100.0), 100.0 / (ml.odds + 100.0))
    ml["is_home"] = ml.team == ml.home_team_id
    mh = ml[ml.is_home].groupby(["game_id", "book"]).imp.median()
    ma = ml[~ml.is_home].groupby(["game_id", "book"]).imp.median()
    mm = pd.concat([mh.rename("h"), ma.rename("a")], axis=1).dropna()
    mm = mm[(mm.h + mm.a >= 0.99) & (mm.h + mm.a <= 1.15)]
    out["ml_p_home"] = (mm.h / (mm.h + mm.a)).groupby("game_id").median()
    nb = spb.groupby("game_id").book.nunique()
    out["n_books"] = nb
    seas = d.groupby("game_id").season.first()
    out["mirror_season"] = seas
    out.index.name = "eid"
    return out.reset_index(), len(tok)


def market():
    d = M.load()
    yr = d.date.str[:4].astype(int).to_numpy()
    rows = []
    rep = []
    # --- NFL closing from nflverse (same as the closing-line agent's join)
    g = pd.read_csv(os.path.join(C.CL, "nflverse_games_full.csv"), low_memory=False)
    pos = {s: i for i, s in enumerate(d.source_ref.astype(str))}
    g["row"] = g.game_id.map(pos)
    g = g[g.row.notna() & g.spread_line.notna() & (g.season >= 2012)]
    nfl = pd.DataFrame(dict(row=g.row.astype(int), close_spread_home=-g.spread_line, close_total=g.total_line,
                            px_home=g.home_spread_odds, px_away=g.away_spread_odds, px_over=g.over_odds,
                            px_under=g.under_odds, ml_home=g.home_moneyline, ml_away=g.away_moneyline,
                            close_src="nflverse")).set_index("row")
    rep.append(dict(part="NFL close nflverse", games=len(nfl)))
    # --- SBR open (+close) for NFL, preseason and NCAA
    res_ncaa = C.ncaa_resolver(d)
    sb = []
    for slug in C.sbr_slugs():
        s = parse_sbr_open(slug)
        if slug.startswith("ncaa"):
            comps, resolve = ["NCAA FBS", "NCAA FCS"], res_ncaa
        else:
            comps = ["NFL Preseason"] if "preseason" in slug else ["NFL"]
            resolve = lambda n: set(C.SBR_NFL_ALIAS.get(n, []))  # noqa: E731
        j, _ = C._join_by_teams(s, d, comps, resolve, slug)
        f = j.flip.astype(bool)
        for c in ("spread_home", "open_spread_home"):
            j.loc[f, c] = -j.loc[f, c]
        j.loc[f, ["vs", "hs"]] = j.loc[f, ["hs", "vs"]].to_numpy()
        m = j.row.notna()
        jr = j.row.fillna(-1).astype(int)
        sc = m & (j.hs.to_numpy() == d.hs.reindex(jr).to_numpy()) & (j.vs.to_numpy() == d.as_.reindex(jr).to_numpy())
        j = j[sc]
        rep.append(dict(part="SBR " + slug, games=len(j), with_open=int(j.open_spread_home.notna().sum())))
        sb.append(j)
    sb = pd.concat(sb).drop_duplicates("row").set_index("row")
    sb.index = sb.index.astype(int)
    # --- cfbr mirror for NCAA
    cf, ntok = cfbr_lines()
    pos_e = {s[5:]: i for i, s in enumerate(d.source_ref.astype(str)) if s.startswith("espn:")}
    cf["row"] = cf.eid.astype(str).map(pos_e)
    rep.append(dict(part="cfbr mirror games", games=len(cf), matched=int(cf.row.notna().sum()), abbr_tokens=ntok))
    cf = cf[cf.row.notna()].copy()
    cf["row"] = cf.row.astype(int)
    cf = cf.drop_duplicates("row").set_index("row")
    # --- assemble one row per table game
    idx = sorted(set(nfl.index) | set(sb.index) | set(cf.index))
    out = pd.DataFrame(index=pd.Index(idx, name="row"))
    out["comp"] = d.comp.to_numpy()[out.index]
    out["season"] = d.season.to_numpy()[out.index]
    out["date"] = d.date.to_numpy()[out.index]
    for c in ("close_spread_home", "close_total", "px_home", "px_away", "px_over", "px_under", "ml_home", "ml_away"):
        out[c] = np.nan
    out["close_src"] = ""
    # close priority: nflverse (NFL) > cfbr (NCAA) > SBR
    for src, tab in (("sbr", sb.rename(columns=dict(spread_home="close_spread_home", total="close_total"))),
                     ("cfbr", cf), ("nflverse", nfl)):
        k = tab.index[tab.close_spread_home.notna() | tab.close_total.notna()]
        for c in ("close_spread_home", "close_total"):
            kc = tab.index[tab[c].notna()]
            out.loc[kc, c] = tab.loc[kc, c]
        out.loc[k, "close_src"] = src
        if src == "nflverse":
            for c in ("px_home", "px_away", "px_over", "px_under", "ml_home", "ml_away"):
                out.loc[k, c] = tab.loc[k, c]
    # opening: cfbr book opener (with the same book's close) > SBR opener (with SBR close)
    out["open_spread_home"] = np.nan
    out["open_total"] = np.nan
    out["oc_spread_home"] = np.nan  # the closing line of the same source as the opener (for CLV)
    out["oc_total"] = np.nan
    out["open_src"] = ""
    k = sb.index[sb.open_spread_home.notna() | sb.open_total.notna()]
    out.loc[k, ["open_spread_home", "open_total"]] = sb.loc[k, ["open_spread_home", "open_total"]].to_numpy()
    out.loc[k, ["oc_spread_home", "oc_total"]] = sb.loc[k, ["spread_home", "total"]].to_numpy()
    out.loc[k, "open_src"] = "sbr"
    for nm, oc, bc, tgt, tc in (("spread", "open_spread_home", "bookclose_spread", "open_spread_home", "oc_spread_home"),
                                ("total", "open_total", "bookclose_total", "open_total", "oc_total")):
        kk = cf.index[cf[oc].notna() & cf[bc].notna()]
        # only where SBR has no opener for this market
        kk = [i for i in kk if not np.isfinite(out.at[i, tgt])]
        out.loc[kk, tgt] = cf.loc[kk, oc].to_numpy()
        out.loc[kk, tc] = cf.loc[kk, bc].to_numpy()
        out.loc[kk, "open_src"] = out.loc[kk, "open_src"].where(out.loc[kk, "open_src"].ne(""), "cfbr:" + cf.loc[kk, f"open_book_{nm}"].astype(str))
    out["ml_p_home"] = np.nan  # no-vig closing moneyline P(home wins): nflverse (NFL) or median over mirror books (NCAA)
    kk = cf.index[cf.ml_p_home.notna()]
    out.loc[kk, "ml_p_home"] = cf.loc[kk, "ml_p_home"]
    ih = 1 / C.dec(out.ml_home.to_numpy(float))
    ia = 1 / C.dec(out.ml_away.to_numpy(float))
    okm = np.asarray(C._ml_ok(out.ml_home, out.ml_away))
    out.loc[okm, "ml_p_home"] = (ih / (ih + ia))[okm]
    out["hs"] = d.hs.to_numpy()[out.index]
    out["as_"] = d.as_.to_numpy()[out.index]
    out.reset_index().to_csv(os.path.join(PRIV, "market.csv"), index=False)  # private
    # cross-check: cfbr vs SBR on the same games (no prices)
    xc = []
    kk = cf.index.intersection(sb.index)
    for a_, b_, nm in (("close_spread_home", "spread_home", "close spread"), ("close_total", "total", "close total"),
                       ("open_spread_home", "open_spread_home", "open spread"), ("open_total", "open_total", "open total")):
        x, y = cf.loc[kk, a_], sb.loc[kk, b_]
        ok = x.notna() & y.notna()
        xc.append(dict(pair="cfbr mirror vs sportsbookreviewsonline", field=nm, games=int(ok.sum()),
                       within_0_5=float((np.abs(x[ok] - y[ok]) <= 0.5).mean()) if ok.any() else np.nan,
                       within_1_5=float((np.abs(x[ok] - y[ok]) <= 1.5).mean()) if ok.any() else np.nan,
                       same_sign=float((np.sign(x[ok]) == np.sign(y[ok])).mean()) if ok.any() else np.nan))
    pd.DataFrame(xc).to_csv(os.path.join(RES, "edge_market_crosscheck.csv"), index=False)
    cov = out.reset_index().assign(year=lambda x: x.date.str[:4].astype(int)).groupby(["comp", "year"]).agg(
        games_with_close=("close_spread_home", lambda s: int(s.notna().sum())),
        games_with_open_spread=("open_spread_home", lambda s: int(s.notna().sum())),
        games_with_open_total=("open_total", lambda s: int(s.notna().sum())),
        close_with_prices=("px_home", lambda s: int(s.notna().sum()))).reset_index()
    cov.to_csv(os.path.join(RES, "edge_market_coverage.csv"), index=False)
    pd.DataFrame(rep).to_csv(os.path.join(RES, "edge_market_sources.csv"), index=False)
    print(pd.DataFrame(xc).to_string())
    print(cov[cov.year >= 2015].to_string())
    return out



# ========================================================================================================== features
# Pre-game information features. Timing of each field:
#   qb_*      NFL starting quarterback of this game (nflverse games.csv home_qb_id / away_qb_id). Starters are named
#             and confirmed at the latest by the inactive lists 90 minutes before kick-off, so they are known when the
#             CLOSING line is set (at kick-off) but NOT when the opening line is posted. Used only in "close" models.
#             The QB's value is built only from games dated before this one.
#   wx_*      weather at the stadium in the 3 hours from kick-off (Open-Meteo ERA5 archive) as a stand-in for the
#             kick-off forecast; outdoor and open-roof NFL games only. Known (as a forecast) at the close, not at the
#             open. Used only in "close" models.
#   trv_*     travel distance and time-zone shift of each team to the venue, international game flag: known from the
#             schedule, i.e. before the opening line. Used in both "open" and "close" models.
def _hav(lat1, lon1, lat2, lon2):
    r = np.pi / 180
    a = np.sin((lat2 - lat1) * r / 2) ** 2 + np.cos(lat1 * r) * np.cos(lat2 * r) * np.sin((lon2 - lon1) * r / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def nfl_qb_features(d, F):
    import fetch_weather as W
    g = pd.read_csv(os.path.join(C.CL, "nflverse_games_full.csv"), low_memory=False)
    g = g[g.home_score.notna()].copy()
    pos = {s: i for i, s in enumerate(d.source_ref.astype(str))}
    g["row"] = g.game_id.map(pos)
    g = g[g.row.notna()].copy()
    g["row"] = g.row.astype(int)
    g = g.sort_values(["gameday", "gametime", "game_id"])
    rm = F.r_margin.to_numpy()
    rt = F.r_total.to_numpy()
    K = 8.0  # shrinkage (pseudo-starts at value 0)
    qsum, qn, qlast = {}, {}, {}  # QB id -> decayed residual sum, decayed starts, last day
    team_hist = {}  # team -> list of (qb id) of previous starters
    starts = {}
    out = {}
    day = pd.to_datetime(g.gameday).map(lambda x: x.toordinal()).to_numpy()
    rows = list(g.itertuples())
    pend = []
    cur = None
    for r, dy in zip(rows, day):
        if dy != cur:
            for (q, resid, dd) in pend:
                if not isinstance(q, str):
                    continue
                dec_ = 0.5 ** ((dd - qlast.get(q, dd)) / 730.0)  # 2-year half-life
                qsum[q] = qsum.get(q, 0.0) * dec_ + resid
                qn[q] = qn.get(q, 0.0) * dec_ + 1.0
                qlast[q] = dd
                starts[q] = starts.get(q, 0) + 1
            pend = []
            cur = dy
        i = r.row
        eo_h = rt[i] / 2 + rm[i] / 2
        eo_a = rt[i] / 2 - rm[i] / 2
        feats = {}
        for side, team, q in (("h", r.home_team, r.home_qb_id), ("a", r.away_team, r.away_qb_id)):
            def val(qq):
                if not isinstance(qq, str):
                    return 0.0
                return qsum.get(qq, 0.0) / (qn.get(qq, 0.0) + K)
            hist = team_hist.get(team, [])
            prev = hist[-1] if hist else None
            recent = hist[-6:]
            base = np.mean([val(x) for x in recent]) if recent else 0.0
            feats[f"qb_change_{side}"] = float(prev is not None and isinstance(q, str) and q != prev)
            feats[f"qb_new_{side}"] = float(isinstance(q, str) and starts.get(q, 0) < 3)
            feats[f"qb_delta_{side}"] = float(val(q) - base) if isinstance(q, str) else 0.0
            feats[f"qb_val_{side}"] = float(val(q))
        out[i] = feats
        pend.append((r.home_qb_id, float(r.home_score - eo_h), dy))
        pend.append((r.away_qb_id, float(r.away_score - eo_a), dy))
        team_hist.setdefault(r.home_team, []).append(r.home_qb_id)
        team_hist.setdefault(r.away_team, []).append(r.away_qb_id)
    q = pd.DataFrame.from_dict(out, orient="index")
    # travel / weather
    g["season_"] = g.season
    home_st = g[g.location.eq("Home")].groupby(["season", "home_team"]).stadium_id.agg(lambda s: s.mode().iloc[0])
    tr = {}
    for r in g.itertuples():
        lat, lon = W.STADIUM.get(r.stadium_id, (np.nan, np.nan))
        hs_ = home_st.get((r.season, r.home_team))
        as_ = home_st.get((r.season, r.away_team))
        hl = W.STADIUM.get(hs_, (np.nan, np.nan))
        al = W.STADIUM.get(as_, (np.nan, np.nan))
        hh = int(str(r.gametime).split(":")[0]) if ":" in str(r.gametime) else 13
        tr[r.row] = dict(trv_km_h=_hav(hl[0], hl[1], lat, lon) / 1000.0, trv_km_a=_hav(al[0], al[1], lat, lon) / 1000.0,
                         trv_tz_h=(lon - hl[1]) / 15.0, trv_tz_a=(lon - al[1]) / 15.0,
                         trv_intl=float(abs(lon + 95) > 40 or lat < 24),
                         trv_w2e_early=float((al[1] < -110) and (lon > -95) and hh <= 13),
                         wx_indoor=float(r.roof in ("dome", "closed")), _gid=r.game_id)
    t = pd.DataFrame.from_dict(tr, orient="index")
    wx = []
    for gid in t._gid:
        fn = os.path.join(RAW, "openmeteo", f"nfl_{gid}.json")
        if not os.path.exists(fn):
            wx.append((np.nan, np.nan, np.nan, np.nan))
            continue
        j = json.load(open(fn))
        h = pd.DataFrame(j["hourly"])
        h["time"] = pd.to_datetime(h.time, utc=True)
        k0 = pd.Timestamp(j["_kickoff_utc"]).floor("h")
        w = h[(h.time >= k0) & (h.time < k0 + pd.Timedelta(hours=3))]
        wx.append((w.wind_speed_10m.mean(), w.temperature_2m.mean(), w.precipitation.sum(), w.wind_gusts_10m.mean()))
    t[["om_wind", "om_temp", "om_precip", "om_gust"]] = np.array(wx, float)
    # Kick-off weather: nflverse games.csv temp / wind (the game-info observation at kick-off, as listed by
    # Pro-Football-Reference) first; Open-Meteo ERA5 fills games nflverse leaves blank. Open-Meteo answered 429 at
    # 04:03 UTC on 18 Dec 2026 after 1,559 of 2,913 outdoor games (2012 to October 2019) and was not resumed.
    nv = g.set_index("row")[["temp", "wind"]]
    t["nv_wind"] = nv.wind.reindex(t.index).to_numpy(float)
    t["nv_temp"] = nv.temp.reindex(t.index).to_numpy(float)
    t["wx_wind"] = t.nv_wind.fillna(t.om_wind)
    t["wx_temp"] = t.nv_temp.fillna(t.om_temp)
    t["wx_src"] = np.where(t.nv_wind.notna(), "nflverse", np.where(t.om_wind.notna(), "open-meteo", ""))
    t["wx_precip"] = t.om_precip
    return q.join(t.drop(columns="_gid"), how="outer")


def ncaa_travel_features(d):
    import glob
    ti = pd.concat([pd.read_parquet(f).assign(_y=int(f[-12:-8])) for f in
                    sorted(glob.glob(os.path.join(RAW, "cfbr_team_info", "cfb_team_info_*.parquet")))])
    ti = ti[ti.latitude.notna()].sort_values("_y")
    team = ti.drop_duplicates("team_id", keep="last").set_index("team_id")
    venue = ti[ti.venue_id.notna()].drop_duplicates("venue_id", keep="last").set_index("venue_id")
    sch = []
    for f in sorted(glob.glob(os.path.join(M.PRIV, "..", "..", "audit_20261217", "gap_fill", "gridiron_baseball", "raw",
                                           "espn_cfb_sched", "cfb", "cfb_schedules", "parquet", "*.parquet"))):
        sch.append(pd.read_parquet(f, columns=["game_id", "venue_id", "neutral_site"]))
    sch = pd.concat(sch).drop_duplicates("game_id").set_index("game_id")
    out = {}
    k = d.pool.eq("NCAA") & d.source_ref.astype(str).str.startswith("espn:")
    for i in np.where(k)[0]:
        eid = int(str(d.source_ref.iat[i])[5:])
        th, ta = str(d.home.iat[i]), str(d.away.iat[i])
        hid = int(th[1:]) if th.startswith("e") and th[1:].isdigit() else None
        aid = int(ta[1:]) if ta.startswith("e") and ta[1:].isdigit() else None
        vid = sch.venue_id.get(eid, np.nan) if eid in sch.index else np.nan
        if np.isfinite(vid) and vid in venue.index:
            vl = (venue.at[vid, "latitude"], venue.at[vid, "longitude"], venue.at[vid, "elevation"])
        elif not d.neutral.iat[i] and hid in team.index:
            vl = (team.at[hid, "latitude"], team.at[hid, "longitude"], team.at[hid, "elevation"])
        else:
            vl = (np.nan, np.nan, np.nan)
        hl = (team.at[hid, "latitude"], team.at[hid, "longitude"]) if hid in team.index else (np.nan, np.nan)
        al = (team.at[aid, "latitude"], team.at[aid, "longitude"], team.at[aid, "elevation"]) if aid in team.index \
            else (np.nan, np.nan, np.nan)
        out[i] = dict(trv_km_h=_hav(hl[0], hl[1], vl[0], vl[1]) / 1000.0, trv_km_a=_hav(al[0], al[1], vl[0], vl[1]) / 1000.0,
                      trv_tz_h=(vl[1] - hl[1]) / 15.0, trv_tz_a=(vl[1] - al[1]) / 15.0,
                      trv_alt=(pd.to_numeric(vl[2], errors='coerce') - pd.to_numeric(al[2], errors='coerce')) / 1000.0)
    return pd.DataFrame.from_dict(out, orient="index")


def features():
    d = M.load()
    F = pd.read_parquet(os.path.join(M.PRIV, "folds/features.parquet"))
    a = nfl_qb_features(d, F)
    b = ncaa_travel_features(d)
    X = pd.DataFrame(index=d.index)
    X = X.join(a).join(b, rsuffix="_n")
    for c in [c for c in X.columns if c.endswith("_n")]:
        X[c[:-2]] = X[c[:-2]].fillna(X[c])
        X = X.drop(columns=c)
    X.to_parquet(os.path.join(PRIV, "features_edge.parquet"))
    k = X.nv_wind.notna() & X.om_wind.notna()
    pd.DataFrame([dict(games=int(k.sum()), wind_corr=float(np.corrcoef(X.nv_wind[k], X.om_wind[k])[0, 1]),
                       wind_mean_nflverse=float(X.nv_wind[k].mean()), wind_mean_openmeteo=float(X.om_wind[k].mean()),
                       temp_corr=float(np.corrcoef(X.nv_temp[k], X.om_temp[k])[0, 1]),
                       temp_mean_abs_diff=float(np.abs(X.nv_temp[k] - X.om_temp[k]).mean()))]).to_csv(
        os.path.join(RES, "edge_weather_crosscheck.csv"), index=False)
    yr = d.date.str[:4].astype(int)
    out_ = d.comp.eq("NFL") & X.wx_indoor.eq(0) & (yr >= 2012)
    X[out_].assign(year=yr[out_]).groupby("year").agg(outdoor_games=("wx_src", "size"),
        nflverse=("wx_src", lambda s_: int((s_ == "nflverse").sum())),
        open_meteo=("wx_src", lambda s_: int((s_ == "open-meteo").sum()))).to_csv(os.path.join(RES, "edge_weather_coverage.csv"))
    cov = X.notna().groupby(d.comp).mean().round(3)
    print(cov.to_string())
    cov.to_csv(os.path.join(RES, "edge_feature_coverage.csv"))
    return X


# =============================================================================================================== fit
ALPHAS = (1.0, 10.0, 100.0, 1000.0, 3000.0, 10000.0)
YEARS = range(2016, 2027)


def design(X, d, group, kind, variant):
    """Stage-4 inputs. variant 'open' = schedule-only information (known before the opener); 'close' adds the
    starting quarterbacks and kick-off weather (known at kick-off, i.e. when the closing line is set)."""
    f = lambda c: X[c].to_numpy(float) if c in X else np.zeros(len(X))  # noqa: E731
    z = lambda a: np.nan_to_num(a, nan=0.0)  # noqa: E731
    cols = {}
    neutral = d.neutral.to_numpy(bool)
    if group == "NFL" and kind == "m":
        cols.update(trv_a=z(f("trv_km_a")), tz_a=z(np.abs(f("trv_tz_a"))), w2e=z(f("trv_w2e_early")), intl=z(f("trv_intl")))
        if variant == "close":
            cols.update(qd=z(f("qb_delta_h") - f("qb_delta_a")), qn=z(f("qb_new_h") - f("qb_new_a")),
                        qch=z(f("qb_change_h")), qca=z(f("qb_change_a")))
    elif group == "NFL" and kind == "t":
        if variant == "close":
            ind = z(f("wx_indoor"))
            w = f("wx_wind")
            have = np.isfinite(w) & (ind == 0)
            cols.update(qs=z(f("qb_delta_h") + f("qb_delta_a")), qns=z(f("qb_new_h") + f("qb_new_a")),
                        wind=np.where(have, np.clip(z(w) - 8.0, 0.0, 20.0), 0.0),  # nflverse has a few 40-60 mph typos
                        cold=np.where(have, np.maximum(45.0 - z(f("wx_temp")), 0.0) / 10.0, 0.0),
                        indoor=ind, outdoor=1.0 - ind)  # dev check: a weather-missing flag made dev MAE worse
    elif group == "NCAA" and kind == "m":
        cols.update(trv_a=z(f("trv_km_a")), tz_a=z(np.abs(f("trv_tz_a"))), alt=z(np.maximum(f("trv_alt"), 0.0)),
                    trv_h_neutral=np.where(neutral, z(f("trv_km_h")) - z(f("trv_km_a")), 0.0))
    if not cols:
        return None, []
    return np.column_stack(list(cols.values())), list(cols)


def _ridge(A, y, w, alpha):
    sd = A.std(0)
    sd[sd == 0] = 1.0
    As = A / sd
    G = As.T @ (As * w[:, None]) + alpha * np.eye(A.shape[1])
    b = np.linalg.solve(G, As.T @ (w * y))
    return b / sd


def stage4(d, X, s2, alpha_map, variant):
    """Walk-forward residual adjustments: for test year Y, fit on out-of-time residuals of years 2013..Y-1."""
    yr = d.date.str[:4].astype(int).to_numpy()
    grp = np.where(d.comp.eq("NFL"), "NFL", np.where(d.comp.isin(["NCAA FBS", "NCAA FCS"]), "NCAA", "")).astype(str)
    adj = {"m": np.zeros(len(d)), "t": np.zeros(len(d))}
    coefs = []
    for kind, ycol, mcol in (("m", None, "ens_m"), ("t", None, "ens_t")):
        y = ((d.hs - d.as_) if kind == "m" else (d.hs + d.as_)).to_numpy(float)
        r = y - s2[mcol].to_numpy(float)
        for g in ("NFL", "NCAA"):
            A, names = design(X, d, g, kind, variant)
            if A is None:
                continue
            alpha = alpha_map.get((g, kind, variant))
            if alpha is None:
                continue
            for Y in YEARS:
                tr = np.where((grp == g) & (yr >= 2013) & (yr < Y) & np.isfinite(r))[0]
                te = np.where((grp == g) & (yr == Y))[0]
                if len(tr) < 200 or not len(te):
                    continue
                w = 0.5 ** ((Y - 1 - yr[tr]) / 4.0)
                b = _ridge(A[tr], r[tr], w, alpha)
                adj[kind][te] = A[te] @ b
                coefs.append(dict(variant=variant, group=g, kind=kind, year=Y, alpha=alpha, **dict(zip(names, b))))
    return adj, pd.DataFrame(coefs)


def pmfs(d, mu_m, mu_t, rows):
    import experiments as Xp
    fits = json.load(open(os.path.join(M.PRIV, "folds/new_fits.json")))
    yr = d.date.str[:4].astype(int).to_numpy()
    grp = d.comp.map(Xp.SCALE_GROUP).to_numpy()
    pm = np.full((len(d), len(M.MR)), np.nan, np.float32)
    pt = np.full((len(d), len(M.TR)), np.nan, np.float32)
    for Y in YEARS:
        for g in ("NFL", "PRE", "NCAA", "CFL"):
            te = rows[(yr[rows] == Y) & (grp[rows] == g)]
            v = fits.get(f"{Y}|{g}")
            if v is None or not len(te):
                continue
            pm[te] = Xp.dist_for(mu_m[te], np.array(v["thm"]), np.array(v["wm"]), "margin", 8.0)
            pt[te] = Xp.dist_for(mu_t[te], np.array(v["tht"]), np.array(v["wt"]), "total", 12.0)
    return pm, pt


def fit():
    d = M.load()
    X = pd.read_parquet(os.path.join(PRIV, "features_edge.parquet")).reindex(d.index)
    s2 = pd.read_parquet(os.path.join(M.PRIV, "folds/stage2.parquet"))
    v1 = np.load(os.path.join(M.PRIV, "folds/new.npz"))
    yr = d.date.str[:4].astype(int).to_numpy()
    dev = (yr >= 2016) & (yr <= 2022)
    grp = np.where(d.comp.eq("NFL"), "NFL", np.where(d.comp.isin(["NCAA FBS", "NCAA FCS"]), "NCAA", "")).astype(str)
    y = {"m": (d.hs - d.as_).to_numpy(float), "t": (d.hs + d.as_).to_numpy(float)}
    base = {"m": s2.ens_m.to_numpy(float), "t": s2.ens_t.to_numpy(float)}
    # alpha (and whether to use the block at all) chosen on development years 2016-2022 only, by MAE
    sel, tried = {}, []
    for variant in ("open", "close"):
        for g in ("NFL", "NCAA"):
            for kind in ("m", "t"):
                A, _ = design(X, d, g, kind, variant)
                if A is None:
                    continue
                k = dev & (grp == g) & np.isfinite(base[kind])
                mae0 = np.abs(y[kind][k] - base[kind][k]).mean()
                best = (mae0, None)
                for a in ALPHAS:
                    adj, _ = stage4(d, X, s2, {(g, kind, variant): a}, variant)
                    mae = np.abs(y[kind][k] - base[kind][k] - adj[kind][k]).mean()
                    tried.append(dict(variant=variant, group=g, kind=kind, alpha=a, dev_games=int(k.sum()),
                                      dev_mae_v1=mae0, dev_mae=mae))
                    if mae < best[0] - 1e-4:
                        best = (mae, a)
                if best[1] is not None:
                    sel[(g, kind, variant)] = best[1]
    pd.DataFrame(tried).to_csv(os.path.join(RES, "edge_stage4_alpha_dev.csv"), index=False)
    json.dump({"|".join(k): v for k, v in sel.items()}, open(os.path.join(RES, "edge_stage4_selected.json"), "w"), indent=1)
    rows = np.where(np.isfinite(v1["pm"][:, 0]))[0]
    for variant in ("open", "close"):
        adj, coefs = stage4(d, X, s2, {k: v for k, v in sel.items() if k[2] == variant}, variant)
        coefs.to_csv(os.path.join(RES, f"edge_stage4_coefs_{variant}.csv"), index=False)
        mu_m = base["m"] + adj["m"]
        mu_t = base["t"] + adj["t"]
        pm, pt = pmfs(d, mu_m, mu_t, rows)
        np.savez_compressed(os.path.join(PRIV, "folds", f"v2{variant}.npz"), pm=pm, pt=pt, mu_m=mu_m, mu_t=mu_t)
    print(pd.DataFrame(tried).to_string())
    print(sel)


def metrics():
    """Walk-forward metrics v1 vs v2open vs v2close, development (2016-2022) and test (2023-2026) years."""
    import experiments as Xp
    d = M.load()
    yr = d.date.str[:4].astype(int).to_numpy()
    Z = {t: np.load(os.path.join(M.PRIV, "folds/new.npz")) if t == "v1" else np.load(os.path.join(PRIV, "folds", f"{t}.npz"))
         for t in ("v1", "v2open", "v2close")}
    Z = {t: {k: z[k] for k in ("pm", "pt", "mu_m", "mu_t")} for t, z in Z.items()}
    have = np.isfinite(Z["v1"]["pm"][:, 0]) & np.isfinite(Z["v2close"]["pm"][:, 0]) & d.comp.ne("NCAA D2/D3").to_numpy()
    cm, ct = Z["v1"]["mu_m"], Z["v1"]["mu_t"]
    m = (d.hs - d.as_).to_numpy(float)
    t = (d.hs + d.as_).to_numpy(float)
    rows = []
    for period, pk in (("dev 2016-2022", (yr <= 2022)), ("test 2023-2026", (yr >= 2023))):
        for comp in ["NFL", "NCAA FBS", "NCAA FCS", "ALL"]:
            k = have & pk & (d.comp.eq(comp).to_numpy() if comp != "ALL" else True)
            if not k.any():
                continue
            for name, z in Z.items():
                r = dict(period=period, comp=comp, model=name, games=int(k.sum()),
                         margin_mae=float(np.abs(m[k] - z["mu_m"][k]).mean()),
                         total_mae=float(np.abs(t[k] - z["mu_t"][k]).mean()))
                r.update(Xp.prob_metrics(d, z["pm"], z["pt"], cm, ct, k))
                rows.append(r)
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "edge_model_metrics.csv"), index=False)
    print(out.to_string())
    return out


# ============================================================================================================= rules
BOOTN = 2000
THRESH = (0.0, 0.03, 0.05, 0.08)
# Hypotheses declared before any development-year result was looked at (thresholds chosen on dev years only).
HYP = [
    dict(id="H1", group="NFL", line="close", model="v2close", fams=("HANDICAP", "TOTAL"), seg="all",
         why="starting QB + kick-off weather + travel vs the NFL closing line"),
    dict(id="H2", group="NFL", line="close", model="v2close", fams=("TOTAL",), seg="wind12",
         why="windy outdoor NFL games (wind >= 12 mph at kick-off), totals"),
    dict(id="H3", group="NFL", line="close", model="v2close", fams=("HANDICAP",), seg="qbchg",
         why="NFL games where either team changed its starting QB from the previous game"),
    dict(id="H4", group="NCAA", line="open", model="v2open", fams=("HANDICAP", "TOTAL"), seg="all",
         why="college opening lines (beat the opener, CLV)"),
    dict(id="H5", group="NCAA", line="open", model="v2open", fams=("HANDICAP",), seg="fcs_opp",
         why="college openers, FBS vs FCS games"),
    dict(id="H6", group="NCAA", line="close", model="v1", fams=("HANDICAP", "TOTAL"), seg="fcs_opp",
         why="college closing lines, FBS vs FCS games"),
    dict(id="H7", group="NCAA", line="close", model="v1", fams=("HANDICAP",), seg="gap20",
         why="college closing spreads, model margin >= 20 points (big rating gaps)"),
    dict(id="H8", group="NCAA", line="open", model="v2open", fams=("HANDICAP",), seg="gap20",
         why="college opening spreads, model margin >= 20 points"),
    dict(id="H9", group="NCAA", line="close", model="v1", fams=("HANDICAP", "TOTAL"), seg="all",
         why="college closing lines, all games (reference)"),
    dict(id="H10", group="NFL", line="open", model="v2open", fams=("HANDICAP", "TOTAL"), seg="all",
         why="NFL opening lines (development years only: no opener source for 2023-2026)"),
    dict(id="H11", group="PRE", line="open", model="v1", fams=("HANDICAP", "TOTAL"), seg="all",
         why="NFL preseason openers (development years only: no line source for 2023-2026)"),
]
# Added after the first test run (which missed FCS-only spreads because the mirror has no team ids there): the
# closing-line agent's lead "FCS-only games, edge >= 0.05" (its REPORT, 2019-2022), tested with ITS threshold.
HYP_LATE = [
    dict(id="H12", group="NCAA", line="close", model="v1", fams=("HANDICAP", "TOTAL"), seg="fcs_only",
         why="FCS-only games vs the close: the closing-line agent's lead, threshold 0.05 fixed by that report",
         threshold=0.05),
]


def bets_table():
    d = M.load()
    mk = pd.read_csv(os.path.join(PRIV, "market.csv"))
    X = pd.read_parquet(os.path.join(PRIV, "features_edge.parquet")).reindex(d.index)
    Z = {"v1": np.load(os.path.join(M.PRIV, "folds/new.npz"))}
    for t in ("v2open", "v2close"):
        Z[t] = np.load(os.path.join(PRIV, "folds", f"{t}.npz"))
    Z = {t: {k: z[k] for k in ("pm", "pt", "mu_m", "mu_t")} for t, z in Z.items()}
    rows = mk.row.to_numpy()
    mk = mk[np.isfinite(Z["v1"]["pm"][rows, 0])].reset_index(drop=True)
    rows = mk.row.to_numpy()
    grp = np.where(mk.comp.eq("NFL"), "NFL", np.where(mk.comp.eq("NFL Preseason"), "PRE", "NCAA"))
    dh, da = d.div_home.to_numpy()[rows], d.div_away.to_numpy()[rows]
    seg = pd.DataFrame(dict(
        fcs_opp=((dh == "fcs") ^ (da == "fcs")) & ((dh == "fbs") | (da == "fbs")),
        gap20=np.abs(Z["v1"]["mu_m"][rows]) >= 20,
        qbchg=(X.qb_change_h.to_numpy()[rows] == 1) | (X.qb_change_a.to_numpy()[rows] == 1),
        wind12=(X.wx_wind.to_numpy()[rows] >= 12) & (X.wx_indoor.to_numpy()[rows] == 0),
        fcs_only=mk.comp.eq("NCAA FCS").to_numpy()))
    m = (mk.hs - mk.as_).to_numpy(float)
    t = (mk.hs + mk.as_).to_numpy(float)
    out = []
    for line in ("open", "close"):
        Ls = mk[f"{line}_spread_home"].to_numpy(float)
        Lt = mk[f"{line}_total"].to_numpy(float)
        Cs = mk["oc_spread_home"].to_numpy(float) if line == "open" else Ls
        Ct = mk["oc_total"].to_numpy(float) if line == "open" else Lt
        for mod, z in Z.items():
            for fam, L, Cl, pmf, sup, y in (("HANDICAP", Ls, Cs, z["pm"], M.MR, m), ("TOTAL", Lt, Ct, z["pt"], M.TR, t)):
                ok = np.isfinite(L)
                if not ok.any():
                    continue
                ii = np.where(ok)[0]
                P = pmf[rows[ii]].astype(float)
                if fam == "HANDICAP":
                    pa = (P * (sup[None, :] + L[ii, None] > 0)).sum(1)
                    pb = (P * (sup[None, :] + L[ii, None] < 0)).sum(1)
                    res = np.sign(y[ii] + L[ii])
                    pxa, pxb = mk.px_home.to_numpy(float)[ii], mk.px_away.to_numpy(float)[ii]
                    mv_a = L[ii] - Cl[ii]  # points gained by the home side bet at the line vs the close
                else:
                    pa = (P * (sup[None, :] > L[ii, None])).sum(1)
                    pb = (P * (sup[None, :] < L[ii, None])).sum(1)
                    res = np.sign(y[ii] - L[ii])
                    pxa, pxb = mk.px_over.to_numpy(float)[ii], mk.px_under.to_numpy(float)[ii]
                    mv_a = Cl[ii] - L[ii]  # over bettor gains when the total rises after the bet
                p = pa / np.maximum(pa + pb, 1e-12)
                side_a = p > 0.5
                px = np.where(side_a, pxa, pxb) if line == "close" else np.full(len(ii), np.nan)
                out.append(pd.DataFrame(dict(
                    row=rows[ii], date=mk.date.to_numpy()[ii], comp=mk.comp.to_numpy()[ii], group=grp[ii], line=line,
                    model=mod, family=fam, L=L[ii], p=p, edge=np.abs(p - 0.5), res=res, side_a=side_a, px=px,
                    clv=np.where(side_a, mv_a, -mv_a) if line == "open" else np.nan,
                    **{k: seg[k].to_numpy()[ii] for k in seg})))
    b = pd.concat(out, ignore_index=True)
    b["win"] = np.where(b.res == 0, np.nan, np.where(b.side_a, b.res > 0, b.res < 0).astype(float))
    has_px = np.isfinite(b.px) & (np.abs(b.px) >= 100)
    b["dec"] = np.where(has_px, C.dec(np.where(has_px, b.px, -110.0)), C.dec(-110.0))
    b["price_basis"] = np.where(has_px, "closing price", "-110 assumed")
    b["ret"] = np.where(b.res == 0, 0.0, np.where(b.win == 1, b.dec - 1, -1.0))
    return b


def evaluate(b, rng):
    n = int(b.win.notna().sum())
    k = int((b.win == 1).sum())
    lo, hi = C.wilson(k, n) if n else (np.nan, np.nan)
    r, rlo, rhi, dr = C._boot_mean(b.ret.to_numpy(float), b.row.to_numpy(), rng, BOOTN)
    cl = b.clv.to_numpy(float)
    cl = cl[np.isfinite(cl)]
    ps = np.maximum(b.p, 1 - b.p)[b.win.notna()]
    return dict(bets=len(b), decided=n, p_side_mean=float(ps.mean()) if n else np.nan,
                hit=k / n if n else np.nan, hit_lo=lo, hit_hi=hi, ret=r, ret_lo=rlo, ret_hi=rhi,
                price_basis=";".join(sorted(b.price_basis.unique())) if len(b) else "",
                clv_n=len(cl), clv_pos=float((cl > 0).mean()) if len(cl) else np.nan,
                clv_zero=float((cl == 0).mean()) if len(cl) else np.nan,
                clv_neg=float((cl < 0).mean()) if len(cl) else np.nan,
                clv_mean_pts=float(cl.mean()) if len(cl) else np.nan), dr


def select(b, h):
    x = b[(b.group == h["group"]) & (b.line == h["line"]) & (b.model == h["model"]) & b.family.isin(h["fams"])]
    if h["seg"] != "all":
        x = x[x[h["seg"]]]
    return x


def dev():
    b = bets_table()
    rng = np.random.default_rng(20261218)
    dv = b[(b.date >= "2016-01-01") & (b.date <= DEV_END)]
    rows, frozen, draws = [], [], 0
    for h in HYP:
        x = select(dv, h)
        best = None
        for th in THRESH:
            e, dr = evaluate(x[x.edge >= th], rng)
            draws += dr
            rows.append(dict(id=h["id"], threshold=th, **{k: h[k] for k in ("group", "line", "model", "seg")},
                             families="+".join(h["fams"]), **e))
            if e["decided"] >= 30 and (best is None or e["ret"] > best[1] + 1e-9):
                best = (th, e["ret"])
        frozen.append(dict(h, fams=list(h["fams"]), threshold=best[0] if best else 0.0,
                           dev_ret=best[1] if best else np.nan))
    pd.DataFrame(rows).to_csv(os.path.join(RES, "edge_dev_rules.csv"), index=False)
    json.dump(dict(frozen_at=pd.Timestamp.utcnow().isoformat(), rule_variants_tried_in_dev=len(rows), rules=frozen),
              open(os.path.join(RES, "edge_frozen_rules.json"), "w"), indent=1, default=float)
    print(pd.DataFrame(rows)[["id", "threshold", "decided", "hit", "ret", "ret_lo", "ret_hi", "clv_pos", "clv_neg"]].to_string())
    return draws


def test(tag=""):
    fr = json.load(open(os.path.join(RES, "edge_frozen_rules.json")))
    if tag:
        fr["rules"] = fr["rules"] + [dict(h, fams=list(h["fams"]), dev_ret=np.nan) for h in HYP_LATE]
    b = bets_table()
    rng = np.random.default_rng(20261219)
    te = b[(b.date >= TEST_START) & (b.date <= TEST_END)]
    rows, draws = [], 0
    for h in fr["rules"]:
        x = select(te, dict(h, fams=tuple(h["fams"])))
        x = x[x.edge >= h["threshold"]]
        e, dr = evaluate(x, rng)
        draws += dr
        e["beats_book"] = bool(e["decided"] > 0 and e["ret_lo"] > 0)
        rows.append(dict(id=h["id"], threshold=h["threshold"], group=h["group"], line=h["line"], model=h["model"],
                         seg=h["seg"], families="+".join(h["fams"]), dev_ret=h["dev_ret"], **e, why=h["why"]))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, f"edge_test{tag}.csv"), index=False)
    print(out[["id", "threshold", "decided", "hit", "hit_lo", "hit_hi", "ret", "ret_lo", "ret_hi", "clv_pos",
               "beats_book"]].to_string())
    return draws


def reference():
    """Market vs model as forecasts (Brier of the winner, MAE vs the closing line), dev and test years."""
    d = M.load()
    mk = pd.read_csv(os.path.join(PRIV, "market.csv"))
    rows = []
    Z = {"v1": np.load(os.path.join(M.PRIV, "folds/new.npz")), "v2close": np.load(os.path.join(PRIV, "folds/v2close.npz"))}
    for period, lo, hi in (("dev 2016-2022", "2016-01-01", DEV_END), ("test 2023-2026", TEST_START, TEST_END)):
        x = mk[(mk.date >= lo) & (mk.date <= hi)]
        for comp in ("NFL", "NCAA FBS"):
            y = x[x.comp.eq(comp)]
            r = y.row.to_numpy()
            m = (y.hs - y.as_).to_numpy(float)
            t = (y.hs + y.as_).to_numpy(float)
            for name, z in Z.items():
                pm = z["pm"][r].astype(float)
                okp = np.isfinite(pm[:, 0])
                pw = pm[:, M.MR > 0].sum(1)
                pl = pm[:, M.MR < 0].sum(1)
                p = pw / np.maximum(pw + pl, 1e-12)
                k = okp & np.isfinite(y.ml_p_home.to_numpy(float)) & (m != 0)
                o = (m[k] > 0).astype(float)
                ks = okp & np.isfinite(y.close_spread_home.to_numpy(float))
                kt = okp & np.isfinite(y.close_total.to_numpy(float))
                rows.append(dict(period=period, comp=comp, model=name, ml_games=int(k.sum()),
                                 winner_brier_model=float(((p[k] - o) ** 2).mean()),
                                 winner_brier_market=float(((y.ml_p_home.to_numpy(float)[k] - o) ** 2).mean()),
                                 spread_games=int(ks.sum()),
                                 margin_mae_model=float(np.abs(m[ks] - z["mu_m"][r][ks]).mean()),
                                 margin_mae_close=float(np.abs(m[ks] + y.close_spread_home.to_numpy(float)[ks]).mean()),
                                 total_games=int(kt.sum()),
                                 total_mae_model=float(np.abs(t[kt] - z["mu_t"][r][kt]).mean()),
                                 total_mae_close=float(np.abs(t[kt] - y.close_total.to_numpy(float)[kt]).mean())))
    out = pd.DataFrame(rows)
    out.to_csv(os.path.join(RES, "edge_market_reference.csv"), index=False)
    print(out.to_string())
    # Does the model foresee the line move? slope of (move from open to the same source's close) on (model - open).
    z = np.load(os.path.join(PRIV, "folds/v2open.npz"))
    mv = []
    for period, lo, hi in (("dev 2016-2022", "2016-01-01", DEV_END), ("test 2023-2026", TEST_START, TEST_END)):
        x = mk[(mk.date >= lo) & (mk.date <= hi)]
        for comp in ("NFL", "NFL Preseason", "NCAA FBS", "NCAA FCS"):
            y = x[x.comp.eq(comp)]
            r = y.row.to_numpy()
            for fam, o, c, mu, sg in (("HANDICAP", "open_spread_home", "oc_spread_home", z["mu_m"][r], -1.0),
                                      ("TOTAL", "open_total", "oc_total", z["mu_t"][r], 1.0)):
                O, Cl = y[o].to_numpy(float), y[c].to_numpy(float)
                k = np.isfinite(O) & np.isfinite(Cl) & np.isfinite(mu)
                if k.sum() < 30:
                    continue
                dis = mu[k] - sg * O[k]          # model's margin/total minus the opener's
                move = sg * (Cl[k] - O[k])       # market's move in the same units (towards higher home margin/total)
                b, se = C._ols_slope(dis, move)
                mv.append(dict(period=period, comp=comp, family=fam, games=int(k.sum()), slope=b, slope_lo=b - 1.96 * se,
                               slope_hi=b + 1.96 * se, corr=float(np.corrcoef(dis, move)[0, 1]),
                               share_moved=float((move != 0).mean()),
                               toward_model=float((np.sign(move) == np.sign(dis))[move != 0].mean())))
    mv = pd.DataFrame(mv)
    mv.to_csv(os.path.join(RES, "edge_open_move_test.csv"), index=False)
    print(mv.to_string())
    # model Brier on the line sides (P(home covers / over | decided)) vs the line's own 50% (Brier 0.25)
    b = bets_table()
    br = []
    for period, lo, hi in (("dev 2016-2022", "2016-01-01", DEV_END), ("test 2023-2026", TEST_START, TEST_END)):
        x = b[(b.date >= lo) & (b.date <= hi) & b.win.notna()]
        for (g, l_, m_, f), y in x.groupby(["group", "line", "model", "family"]):
            o = (y.res > 0).astype(float)
            br.append(dict(period=period, group=g, line=l_, model=m_, family=f, n=len(y),
                           brier_model=float(((y.p - o) ** 2).mean()), brier_line_50=0.25,
                           home_or_over_rate=float(o.mean())))
    pd.DataFrame(br).to_csv(os.path.join(RES, "edge_side_brier.csv"), index=False)


# ============================================================================================================ export
def export():
    """Committed parameters for predict_v2.py (NFL stage-4 'close' adjustment): coefficients per refit year (key 2027 =
    all games through 15 Dec 2026), QB values as of 15 Dec 2026, each team's recent starters, home stadium and roof,
    and the stadium-month weather climate used when the request carries no weather."""
    import fetch_weather as W
    d = M.load()
    X = pd.read_parquet(os.path.join(PRIV, "features_edge.parquet")).reindex(d.index)
    s2 = pd.read_parquet(os.path.join(M.PRIV, "folds/stage2.parquet"))
    sel = {tuple(k.split("|")): v for k, v in json.load(open(os.path.join(RES, "edge_stage4_selected.json"))).items()}
    yr = d.date.str[:4].astype(int).to_numpy()
    grp = np.where(d.comp.eq("NFL"), "NFL", "")
    coefs = {}
    for kind in ("m", "t"):
        alpha = sel.get(("NFL", kind, "close"))
        A, names = design(X, d, "NFL", kind, "close")
        if alpha is None or A is None:
            continue
        y = ((d.hs - d.as_) if kind == "m" else (d.hs + d.as_)).to_numpy(float)
        r = y - s2[f"ens_{kind}"].to_numpy(float)
        for Y in list(YEARS) + [2027]:
            tr = np.where((grp == "NFL") & (yr >= 2013) & (yr < Y) & np.isfinite(r))[0]
            w = 0.5 ** ((Y - 1 - yr[tr]) / 4.0)
            coefs.setdefault(str(Y), {})[kind] = dict(zip(names, _ridge(A[tr], r[tr], w, alpha).tolist()))
    # QB state (same recursion as nfl_qb_features, run to the end)
    g = pd.read_csv(os.path.join(C.CL, "nflverse_games_full.csv"), low_memory=False)
    g = g[g.home_score.notna()].copy()
    pos = {s_: i for i, s_ in enumerate(d.source_ref.astype(str))}
    g["row"] = g.game_id.map(pos)
    g = g[g.row.notna()].sort_values(["gameday", "gametime", "game_id"])
    F = pd.read_parquet(os.path.join(M.PRIV, "folds/features.parquet"))
    rm, rt = F.r_margin.to_numpy(), F.r_total.to_numpy()
    qsum, qn, qlast, starts, names_ = {}, {}, {}, {}, {}
    team_hist = {}
    for r in g.itertuples():
        i = int(r.row)
        dd = pd.Timestamp(r.gameday).toordinal()
        for q, nm, team, resid in ((r.home_qb_id, r.home_qb_name, r.home_team, r.home_score - (rt[i] / 2 + rm[i] / 2)),
                                   (r.away_qb_id, r.away_qb_name, r.away_team, r.away_score - (rt[i] / 2 - rm[i] / 2))):
            team_hist.setdefault(team, []).append(q if isinstance(q, str) else None)
            if not isinstance(q, str):
                continue
            dec_ = 0.5 ** ((dd - qlast.get(q, dd)) / 730.0)
            qsum[q] = qsum.get(q, 0.0) * dec_ + float(resid)
            qn[q] = qn.get(q, 0.0) * dec_ + 1.0
            qlast[q] = dd
            starts[q] = starts.get(q, 0) + 1
            names_[q] = nm
    last_day = pd.Timestamp("2026-12-15").toordinal()
    qbs = {q: dict(name=names_[q], value=qsum[q] / (qn[q] + 8.0), n=qn[q], starts=starts[q], last=qlast[q])
           for q in qsum if last_day - qlast[q] < 4 * 365}
    teams = {}
    g26 = g[g.season == g.season.max()]
    for tm, hist in team_hist.items():
        hs_ = g[(g.home_team == tm) & g.location.eq("Home")]
        if not len(hs_):
            continue
        st = hs_[hs_.season == hs_.season.max()].stadium_id.mode().iloc[0]
        roof = hs_[hs_.stadium_id == st].roof.mode().iloc[0]
        teams[tm] = dict(recent=[x for x in hist[-6:]], last=hist[-1], stadium=st, lat=W.STADIUM[st][0],
                         lon=W.STADIUM[st][1], roof=roof)
    # climate: mean weather features by home stadium and month, 2012-2026 games with weather
    clim = {}
    have = X.wx_wind.notna() & d.comp.eq("NFL")
    nfl = g.set_index(g.row.astype(int))
    for i in np.where(have)[0]:
        if i not in nfl.index:
            continue
        st = nfl.at[i, "stadium_id"]
        mo = int(str(d.date.iat[i])[5:7])
        c = clim.setdefault(f"{st}|{mo}", [0, 0.0, 0.0, 0.0])
        c[0] += 1
        c[1] += min(max(X.wx_wind.iat[i] - 8.0, 0.0), 20.0)
        c[2] += max(45.0 - X.wx_temp.iat[i], 0.0) / 10.0
        c[3] += float(X.wx_precip.iat[i] >= 1.0)
    clim = {k: dict(n=v[0], wind=v[1] / v[0], cold=v[2] / v[0], rain=v[3] / v[0]) for k, v in clim.items()}
    pdir = os.path.join(HERE, "params_v2")
    os.makedirs(pdir, exist_ok=True)
    json.dump(dict(note="NFL stage-4 close adjustment (edge round 18 Dec 2026); key = refit year, 2027 = all games "
                        "through 15 Dec 2026", alpha={f"{k[0]}|{k[1]}|{k[2]}": v for k, v in sel.items()},
                   coefs=coefs, qb_shrink=8.0, qb_half_life_days=730), open(os.path.join(pdir, "stage4.json"), "w"))
    json.dump(dict(state_date="2026-12-15", qbs=qbs, teams=teams, stadium=W.STADIUM, climate=clim),
              open(os.path.join(pdir, "nfl_state.json"), "w"))
    print({k: os.path.getsize(os.path.join(pdir, k)) for k in os.listdir(pdir)})

if __name__ == "__main__":
    simf = os.path.join(RES, "edge_simulation.json")
    sim = json.load(open(simf)) if os.path.exists(simf) else {}
    for step in sys.argv[1:]:
        if step in ("market", "all"):
            market()
        if step in ("features", "all"):
            features()
        if step in ("fit", "all"):
            fit()
        if step in ("metrics", "all"):
            metrics()
        if step in ("dev", "all"):
            sim["dev_bootstrap_draws"] = int(dev())
        if step == "test":  # never part of "all": run once, after dev has frozen the rules
            sim["test_bootstrap_draws"] = int(test())
        if step == "test2":  # second run, disclosed: FCS-only spreads mapped (by game_desc) + H12; same frozen rules
            sim["test2_bootstrap_draws"] = int(test("_run2_fcsfix"))
        if step in ("reference", "all"):
            reference()
        if step in ("export", "all"):
            export()
    sim["draws"] = int(sum(v for k, v in sim.items() if k.endswith("_bootstrap_draws")))
    json.dump(sim, open(simf, "w"), indent=1)
