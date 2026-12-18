"""Closing-line test for the baseball model (evaluation only; added 18 December 2026).

Owner decision 18 Dec 2026 ("Sure" to lifting the no-closing-lines rule for testing): historical closing lines and prices
may be downloaded and stored privately to EVALUATE the model. They are never a model input, prior or selection criterion.
The model (model.py, params, the walk-forward fold predictions made by validate.py on 17 Dec) is not changed here.

Usage (from this folder):
    python3 closing.py fetch        # SBR workbooks 2010-2021 + labelled GitHub mirror 2021-2025 (+ receipts)
    python3 closing.py fetch_espn   # ESPN closing odds for MLB games 1 Aug 2025 - 2026 (slow: about 1 request/second)
    python3 closing.py test         # parse, join to games and out-of-time fold predictions, test, write results

Private (never committed): ~/sports_private_data/model_boost_2026_12_17/baseball/closing/
    raw/            downloaded files and receipts.csv (url, status, bytes, sha256, utc)
    lines.parquet   one row per game and source: closing moneyline, run line, total with prices
    joined.parquet  lines joined to games and model probabilities (per-game prices: private)
Committed: results/closing_line_test.csv (grouped results), results/closing_line_summary.csv (headline rows).

Sources, one per competition-season:
    MLB 2010-2021  sportsbookreviewsonline.com MLB archive workbooks (closing moneyline; closing run line with price
                   from 2014 on; closing total with over price on the visitor row and under price on the home row).
    MLB 2022 - 15 Aug 2025  WORKAROUND mirror: github.com/ArnavSaraogi/mlb-odds-scraper release "dataset"
                   (mlb_odds_dataset.json, scraped from sportsbookreview.com; 'currentLine' after the game = the
                   last line shown = closing). One book per game in a fixed order (draftkings, fanduel, caesars,
                   bet365, betmgm, then any), the same book for all three markets where it quotes them.
    MLB 17 Aug 2025 - 2026  ESPN core odds API (sports.core.api.espn.com .../odds), the pre-game provider's
                   explicit 'close' fields (ESPN BET 2025, DraftKings 2026); live-odds providers skipped. ESPN robots
                   file unreadable (403): owner override for ESPN APIs. 1-16 Aug 2025 fetched only to cross-check.
    Not available: aussportsbetting.com (HTTP 403 Cloudflare, robots disallows AI agents; not got round);
                   NPB, KBO, CPBL, Triple-A, LMB and winter leagues (no public historical closing-line archive found).
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/baseball"
CLOSE = PRIV / "closing"
RAW = CLOSE / "raw"
RES = HERE / "results"
UA = "Mozilla/5.0 (research; sports-research closing-line evaluation)"
BREAK_EVEN = 0.5238
THRESH = (0.0, 0.03, 0.05, 0.08)
RNG = np.random.default_rng(20261218)

SBR_URL = "https://www.sportsbookreviewsonline.com/wp-content/uploads/sportsbookreviewsonline_com_737/mlb-odds-{y}.xlsx"
MIRROR_URL = "https://github.com/ArnavSaraogi/mlb-odds-scraper/releases/download/dataset/mlb_odds_dataset.json"
ESPN_SB = "https://site.api.espn.com/apis/site/v2/sports/baseball/mlb/scoreboard?dates={d}&limit=50"
ESPN_ODDS = "https://sports.core.api.espn.com/v2/sports/baseball/leagues/mlb/events/{e}/competitions/{e}/odds"

# ------------------------------------------------------------------------------------------------ team aliases
# Explicit alias table: every code/name seen in the three sources -> the games table's canonical MLB name.
CANON = {
    "Arizona Diamondbacks": ["ARI", "ARZ", "Arizona", "Diamondbacks"],
    "Athletics": ["OAK", "ATH", "Oakland Athletics", "Oakland", "Athletics", "Sacramento Athletics", "A's", "Athletics Athletics"],
    "Atlanta Braves": ["ATL", "Atlanta", "Braves"],
    "Baltimore Orioles": ["BAL", "Baltimore", "Orioles"],
    "Boston Red Sox": ["BOS", "BRS", "Boston", "Red Sox"],
    "Chicago Cubs": ["CUB", "CHC", "Chicago Cubs", "Cubs"],
    "Chicago White Sox": ["CWS", "CHW", "Chicago White Sox", "White Sox"],
    "Cincinnati Reds": ["CIN", "Cincinnati", "Reds"],
    "Cleveland Guardians": ["CLE", "Cleveland", "Cleveland Indians", "Guardians", "Indians"],
    "Colorado Rockies": ["COL", "Colorado", "Rockies"],
    "Detroit Tigers": ["DET", "Detroit", "Tigers"],
    "Houston Astros": ["HOU", "Houston", "Astros"],
    "Kansas City Royals": ["KAN", "KC", "KCR", "Kansas City", "Royals"],
    "Los Angeles Angels": ["LAA", "ANA", "Los Angeles Angels", "LA Angels", "Angels", "Los Angeles Angels of Anaheim"],
    "Los Angeles Dodgers": ["LAD", "LOS", "Los Angeles Dodgers", "LA Dodgers", "Dodgers"],
    "Miami Marlins": ["MIA", "FLA", "Miami", "Florida Marlins", "Marlins"],
    "Milwaukee Brewers": ["MIL", "Milwaukee", "Brewers"],
    "Minnesota Twins": ["MIN", "Minnesota", "Twins"],
    "New York Mets": ["NYM", "New York Mets", "Mets"],
    "New York Yankees": ["NYY", "New York Yankees", "Yankees"],
    "Philadelphia Phillies": ["PHI", "Philadelphia", "Phillies"],
    "Pittsburgh Pirates": ["PIT", "Pittsburgh", "Pirates"],
    "San Diego Padres": ["SDG", "SD", "SDP", "San Diego", "Padres"],
    "San Francisco Giants": ["SFO", "SF", "SFG", "San Francisco", "Giants"],
    "Seattle Mariners": ["SEA", "Seattle", "Mariners"],
    "St. Louis Cardinals": ["STL", "St. Louis", "St Louis Cardinals", "Cardinals"],
    "Tampa Bay Rays": ["TAM", "TB", "TBR", "TBD", "Tampa Bay", "Tampa Bay Devil Rays", "Rays"],
    "Texas Rangers": ["TEX", "Texas", "Rangers"],
    "Toronto Blue Jays": ["TOR", "Toronto", "Blue Jays"],
    "Washington Nationals": ["WAS", "WSH", "WSN", "Washington", "Nationals"],
}
ALIAS = {a.upper(): c for c, al in CANON.items() for a in al + [c]}


def canon(x):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return None
    return ALIAS.get(str(x).strip().upper())


# ------------------------------------------------------------------------------------------------ downloads
def _get(url, path, timeout=90):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body, status = r.read(), r.status
    except urllib.error.HTTPError as e:
        body, status = b"", e.code
    if status == 200:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    return status, body


def _receipt(name, url, status, body):
    RAW.mkdir(parents=True, exist_ok=True)
    rc = RAW / "receipts.csv"
    new = not rc.exists()
    with rc.open("a") as f:
        if new:
            f.write("file,url,http,bytes,sha256,utc\n")
        f.write(f"{name},{url},{status},{len(body)},{hashlib.sha256(body).hexdigest()},"
                f"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}\n")


def fetch():
    for y in range(2010, 2022):
        p = RAW / f"sbr_mlb_{y}.xlsx"
        if p.exists():
            continue
        st, body = _get(SBR_URL.format(y=y), p)
        _receipt(p.name, SBR_URL.format(y=y), st, body)
        time.sleep(1.2)
    p = RAW / "mirror_arnavsaraogi/mlb_odds_dataset.json"
    if not p.exists():
        st, body = _get(MIRROR_URL, p, timeout=600)
        _receipt("mirror_arnavsaraogi/mlb_odds_dataset.json", MIRROR_URL, st, body)


def fetch_espn(start="2025-08-01", end="2026-11-05"):
    """Scoreboard per date (event ids), then ESPN's core odds list per completed game. Stores only the pre-game
    providers' open/close fields and the scores. 1-16 Aug 2025 overlaps the mirror and is used only as a cross-check."""
    import socket
    socket.setdefaulttimeout(30)  # a stalled connection must not hang the run
    out = RAW / "espn_core_odds.jsonl"
    done = set()
    if out.exists():
        done = {json.loads(l)["event"] for l in out.open()}
    d0, d1 = date.fromisoformat(start), date.fromisoformat(end)
    f = out.open("a")
    while d0 <= d1:
        ds = d0.strftime("%Y%m%d")
        sbp = RAW / "espn_scoreboard" / f"{ds}.json"
        if sbp.exists():
            sb = json.loads(sbp.read_text())
        else:
            st, body = _get(ESPN_SB.format(d=ds), sbp)
            _receipt(f"espn_scoreboard/{ds}.json", ESPN_SB.format(d=ds), st, body)
            time.sleep(1.0)
            sb = json.loads(body) if st == 200 else {"events": []}
        for ev in sb.get("events", []):
            eid = ev["id"]
            comp = ev["competitions"][0]
            if eid in done or not comp.get("status", {}).get("type", {}).get("completed"):
                continue
            url = ESPN_ODDS.format(e=eid)
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            t0 = time.time()
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    j = json.loads(r.read())
                st = 200
            except Exception as e:  # noqa: BLE001
                j, st = {}, getattr(e, "code", -1)
            time.sleep(max(0.0, 1.0 - (time.time() - t0)))  # at most 1 request per second to the host
            teams = {c["homeAway"]: {"name": c["team"]["displayName"], "score": c.get("score")}
                     for c in comp["competitors"]}
            keep = []
            for it in j.get("items", []):
                if "live" in it.get("provider", {}).get("name", "").lower():
                    continue
                keep.append({"provider": it.get("provider", {}).get("name"), "open": it.get("open"),
                             "close": it.get("close"),
                             "home_open": (it.get("homeTeamOdds") or {}).get("open"),
                             "home_close": (it.get("homeTeamOdds") or {}).get("close"),
                             "away_open": (it.get("awayTeamOdds") or {}).get("open"),
                             "away_close": (it.get("awayTeamOdds") or {}).get("close")})
            rec = {"event": eid, "sb_date": ds, "start": ev.get("date"), "status": st,
                   "season_type": ev.get("season", {}).get("type"), "home": teams["home"], "away": teams["away"],
                   "odds": keep}
            f.write(json.dumps(rec) + "\n")
            f.flush()
            done.add(eid)
        d0 += timedelta(days=1)
    f.close()


# ------------------------------------------------------------------------------------------------ parsing
def _num(x):
    try:
        v = float(x)
        return v if np.isfinite(v) else np.nan
    except (TypeError, ValueError):
        return np.nan


def parse_sbr():
    rows = []
    for y in range(2010, 2022):
        p = RAW / f"sbr_mlb_{y}.xlsx"
        if not p.exists():
            continue
        x = pd.read_excel(p)
        cols = list(x.columns)
        ic = cols.index("Close")
        rl = next((c for c in cols if c.replace(" ", "").lower() == "runline"), None)
        cou = next(c for c in cols if c.replace(" ", "").lower() == "closeou")
        cou_px = cols[cols.index(cou) + 1]
        x = x.reset_index(drop=True)
        i = 0
        while i + 1 < len(x):
            v, h = x.iloc[i], x.iloc[i + 1]
            if str(v.VH).strip() != "V" or str(h.VH).strip() not in ("H", "N"):
                i += 1
                continue
            md = int(v.Date)
            try:
                dt = date(y, md // 100, md % 100)
            except ValueError:
                i += 2
                continue
            r = {"source": "sbr", "season": y, "date": dt.isoformat(), "home_raw": h.Team, "away_raw": v.Team,
                 "src_hs": _num(h.Final), "src_as": _num(v.Final), "neutral_flag": str(h.VH).strip() == "N",
                 "ml_home": _num(h.iloc[ic]), "ml_away": _num(v.iloc[ic]),
                 "rl_home": np.nan, "rl_home_px": np.nan, "rl_away_px": np.nan,
                 "total": _num(v[cou]), "over_px": _num(v[cou_px]), "under_px": _num(h[cou_px]), "book": "sbr"}
            if rl is not None:
                ipx = cols.index(rl) + 1
                r["rl_home"], r["rl_home_px"], r["rl_away_px"] = _num(h[rl]), _num(h.iloc[ipx]), _num(v.iloc[ipx])
                if np.isfinite(r["rl_home"]) and np.isfinite(_num(v[rl])) and r["rl_home"] != -_num(v[rl]):
                    r["rl_home"] = np.nan  # inconsistent row
            if not np.isfinite(_num(h[cou])) or _num(h[cou]) != r["total"]:
                r["total_mismatch"] = True
            rows.append(r)
            i += 2
    return pd.DataFrame(rows)


BOOK_ORDER = ["draftkings", "fanduel", "caesars", "bet365", "betmgm", "pointsbet", "bovada", "betrivers", "unibet"]


def _pick_book(lst):
    """The first book in BOOK_ORDER that has a currentLine, else the first with one."""
    have = {b["sportsbook"]: b for b in lst if b.get("currentLine")}
    for b in BOOK_ORDER:
        if b in have:
            return have[b]
    return next(iter(have.values()), None)


def parse_mirror():
    p = RAW / "mirror_arnavsaraogi/mlb_odds_dataset.json"
    if not p.exists():
        return pd.DataFrame()
    j = json.loads(p.read_text())
    rows = []
    for dkey, games in j.items():
        for g in games:
            gv, od = g["gameView"], g.get("odds", {})
            if not str(gv.get("gameStatusText", "")).startswith("Final"):
                continue
            r = {"source": "mirror_sbr_scrape", "season": int(dkey[:4]), "date": dkey,
                 "start_utc": gv.get("startDate"), "home_raw": gv["homeTeam"]["fullName"],
                 "away_raw": gv["awayTeam"]["fullName"], "src_hs": _num(gv.get("homeTeamScore")),
                 "src_as": _num(gv.get("awayTeamScore")), "game_type": gv.get("gameType"), "neutral_flag": False}
            ml = _pick_book(od.get("moneyline", []) or [])
            book = ml["sportsbook"] if ml else None
            r["ml_home"] = _num(ml["currentLine"].get("homeOdds")) if ml else np.nan
            r["ml_away"] = _num(ml["currentLine"].get("awayOdds")) if ml else np.nan
            ps = od.get("pointspread", []) or []
            pb = next((b for b in ps if b["sportsbook"] == book and b.get("currentLine")), None) or _pick_book(ps)
            if pb:
                c = pb["currentLine"]
                r["rl_home"], r["rl_home_px"], r["rl_away_px"] = (_num(c.get("homeSpread")), _num(c.get("homeOdds")),
                                                                 _num(c.get("awayOdds")))
            tt = od.get("totals", []) or []
            tb = next((b for b in tt if b["sportsbook"] == book and b.get("currentLine")), None) or _pick_book(tt)
            if tb:
                c = tb["currentLine"]
                r["total"], r["over_px"], r["under_px"] = _num(c.get("total")), _num(c.get("overOdds")), _num(c.get("underOdds"))
            # consensus (median over books) as a robustness line
            tots = [_num(b["currentLine"].get("total")) for b in tt if b.get("currentLine")]
            r["total_median_books"] = float(np.nanmedian(tots)) if tots and np.isfinite(tots).any() else np.nan
            r["book"] = book or (pb or tb or {}).get("sportsbook")
            # opening values of the same books: used only to flag lines scraped while the game was in play
            r["open_ml_home"] = _num(ml["openingLine"].get("homeOdds")) if ml and ml.get("openingLine") else np.nan
            r["open_ml_away"] = _num(ml["openingLine"].get("awayOdds")) if ml and ml.get("openingLine") else np.nan
            r["open_total"] = _num(tb["openingLine"].get("total")) if tb and tb.get("openingLine") else np.nan
            rows.append(r)
    return pd.DataFrame(rows)


def _am(x):
    """American odds/line from an ESPN odds leaf ({'american': '-125', ...}); 'EVEN' = +100."""
    if not isinstance(x, dict):
        return np.nan
    v = str(x.get("american", x.get("alternateDisplayValue", ""))).strip().upper()
    if v in ("EVEN", "EV"):
        return 100.0
    return _num(v.replace("+", ""))


def parse_espn():
    p = RAW / "espn_core_odds.jsonl"
    if not p.exists():
        return pd.DataFrame()
    rows = []
    for line in p.open():
        e = json.loads(line)
        it = next((x for x in e.get("odds", []) if x.get("close")), None)
        if it is None:
            continue
        st = datetime.fromisoformat(e["start"].replace("Z", "+00:00")) if e.get("start") else None
        local = (st - timedelta(hours=7)).date().isoformat() if st else None  # US evening starts stay on the US date
        c, hc, ac = it.get("close") or {}, it.get("home_close") or {}, it.get("away_close") or {}
        ho, ao, o = it.get("home_open") or {}, it.get("away_open") or {}, it.get("open") or {}
        rl = _am(hc.get("pointSpread"))
        rows.append({"source": "espn_core_close", "season": int(local[:4]) if local else None, "date": local,
                     "start_utc": e.get("start"), "home_raw": e["home"]["name"], "away_raw": e["away"]["name"],
                     "src_hs": _num(e["home"]["score"]), "src_as": _num(e["away"]["score"]), "neutral_flag": False,
                     "ml_home": _am(hc.get("moneyLine")), "ml_away": _am(ac.get("moneyLine")),
                     "rl_home": rl, "rl_home_px": _am(hc.get("spread")), "rl_away_px": _am(ac.get("spread")),
                     "total": _am(c.get("total")), "over_px": _am(c.get("over")), "under_px": _am(c.get("under")),
                     "open_ml_home": _am(ho.get("moneyLine")), "open_ml_away": _am(ao.get("moneyLine")),
                     "open_total": _am(o.get("total")), "book": it.get("provider")})
    return pd.DataFrame(rows)


def _novig(a, b):
    ia, ib = 1 / american_to_dec(a), 1 / american_to_dec(b)
    return ia / (ia + ib), ia + ib - 1


def sanitize(L):
    """Typo and in-play guards. Prices must be valid American odds with a 0-12% overround; MLB run line +-1.5;
    totals 4.5-16. Mirror rows whose closing line looks in-play (moneyline beyond +-1000, run line not +-1.5,
    total moved > 1.5 runs from the same book's opening, or no-vig moneyline moved > 0.15 from opening) are dropped."""
    L = L.copy()
    for a in ("ml_home", "ml_away", "rl_home_px", "rl_away_px", "over_px", "under_px"):
        v = L[a].to_numpy(float)
        L[a] = np.where((np.abs(v) >= 100) & (np.abs(v) <= 1000), v, np.nan)
    for x, y in (("ml_home", "ml_away"), ("rl_home_px", "rl_away_px"), ("over_px", "under_px")):
        with np.errstate(all="ignore"):
            _, ov = _novig(L[x].to_numpy(float), L[y].to_numpy(float))
        bad = ~((ov >= 0) & (ov <= 0.12))
        L.loc[bad, [x, y]] = np.nan
    L.loc[~L.rl_home.abs().eq(1.5), ["rl_home", "rl_home_px", "rl_away_px"]] = np.nan
    L.loc[~L.total.between(4.5, 16), ["total", "over_px", "under_px"]] = np.nan
    L["suspected_live"] = False
    if "open_total" in L:
        mir = L.source.eq("mirror_sbr_scrape")
        with np.errstate(all="ignore"):
            p_open, _ = _novig(L.open_ml_home.to_numpy(float), L.open_ml_away.to_numpy(float))
            p_cur, _ = _novig(L.ml_home.to_numpy(float), L.ml_away.to_numpy(float))
        raw_rl = L.rl_home_raw.abs() if "rl_home_raw" in L else L.rl_home.abs()
        sus = (L.ml_raw_max.gt(1000) | (raw_rl.notna() & ~raw_rl.eq(1.5)) | (L.total_raw - L.open_total).abs().gt(1.5)
               | (np.abs(p_cur - p_open) > 0.15))
        L["suspected_live"] = mir & sus.fillna(False)
    return L


def build_lines():
    s, m, e = parse_sbr(), parse_mirror(), parse_espn()
    for x in (s, m, e):
        if len(x):
            x["rl_home_raw"], x["total_raw"] = x.rl_home, x.total
            x["ml_raw_max"] = np.maximum(x.ml_home.abs(), x.ml_away.abs())
    # one source per competition-season: SBR through 2021, mirror 2022 - 15 Aug 2025, ESPN after
    if len(m):
        m = m.loc[m.season.ge(2022)]
    if len(e):
        e = e.loc[e.date.ge("2025-08-17")]  # 1-16 Aug 2025 overlap: cross-check only
    L = pd.concat([x for x in (s, m, e) if len(x)], ignore_index=True)
    L["home"], L["away"] = L.home_raw.map(canon), L.away_raw.map(canon)
    L = sanitize(L)
    CLOSE.mkdir(parents=True, exist_ok=True)
    L.to_parquet(CLOSE / "lines.parquet", index=False)
    return L


# ------------------------------------------------------------------------------------------------ joining
def join_games(L):
    import validate as V
    d, st = V.load()
    g = d.loc[d.comp.eq("MLB") & d.season.ge(2010)].copy()
    g["dt"] = pd.to_datetime(g.date)
    L = L.copy()
    L["dt"] = pd.to_datetime(L.date)
    L["lid"] = np.arange(len(L))
    cands = []
    for off in (0, -1, 1):
        x = L.assign(dt=L.dt + pd.Timedelta(days=off)).merge(g[["gid", "dt", "home", "away", "hs", "as_"]],
                                                               on=["dt", "home", "away"], how="inner")
        x["off"] = abs(off)
        x["swapped"] = False
        cands.append(x)
        # neutral-site / listing order swaps (e.g. London, Mexico City, Tokyo series)
        y = L.assign(dt=L.dt + pd.Timedelta(days=off)).merge(
            g[["gid", "dt", "home", "away", "hs", "as_"]].rename(columns={"home": "away", "away": "home",
                                                                          "hs": "as_", "as_": "hs"}),
            on=["dt", "home", "away"], how="inner")
        y["off"] = abs(off) + 0.5
        y["swapped"] = True
        cands.append(y)
    C = pd.concat(cands, ignore_index=True)
    C["score_ok"] = (C.src_hs.eq(C.hs) & C.src_as.eq(C.as_))
    C = C.sort_values(["lid", "score_ok", "off"], ascending=[True, False, True])
    # greedy one-to-one: each line row and each game used once, best (score agreement, closest date) first
    used_g, keep = set(), []
    for lid, grp in C.groupby("lid", sort=False):
        for _, r in grp.iterrows():
            if r.gid not in used_g:
                used_g.add(r.gid)
                keep.append(r)
                break
    J = pd.DataFrame(keep)
    return J, L


# ------------------------------------------------------------------------------------------------ model probabilities
def american_to_dec(a):
    a = np.asarray(a, float)
    return np.where(a > 0, 1 + a / 100, np.where(a < 0, 1 + 100 / np.abs(a), np.nan))


def model_probs(J):
    """P(side wins) / P(push) for the closing contracts from each game's out-of-time score distribution.

    The rating means are the 17 Dec walk-forward fold means (folds_final.parquet; ratings from games before the game day).
    Distribution parameters per season come from validate.dist_params on the three previous seasons, exactly as validate.run.
    A second variant replaces the actual starters with the team's rotation average (the owner names no starter)."""
    import model
    import validate as V
    d, st = V.load()
    prm = V.params()
    F, _ = model.run_ratings(d, st, prm)
    folds = pd.read_parquet(PRIV / "work/folds_final.parquet")
    folds = folds.loc[folds.comp.eq("MLB")]
    need = sorted(set(J.loc[~J.gid.isin(folds.gid), "gid"].map(d.set_index("gid").season)))
    if need:  # seasons without a stored fold: re-run the model's own walk-forward code for those years only
        extra = PRIV / "work/folds_closing_extra.parquet"
        E = pd.read_parquet(extra) if extra.exists() else None
        if E is None or not set(need) <= set(E.season):
            E = V.run(years=need, tag="closing_extra")
        folds = pd.concat([folds, E.loc[E.comp.eq("MLB") & E.season.isin(need)]], ignore_index=True)
    J = J.merge(folds[["gid", "season", "lam_h", "lam_a", "mean_margin", "mean_total", "p_home", "b_margin", "b_total"]]
                .rename(columns={"season": "fold_season"}), on="gid", how="left")
    miss = J.lam_h.isna().sum()
    if miss:
        raise RuntimeError(f"{miss} matched games have no fold prediction; re-run validate.run for those years")
    gix = pd.Series(d.index, index=d.gid)
    ix = gix.loc[J.gid].to_numpy()
    # sanity: fold means equal the rating engine's means for these games (same out-of-time code path)
    assert np.allclose(J.lam_h.to_numpy(), np.exp(F.eta_h.to_numpy()[ix]), rtol=1e-6)
    w = prm["w_sp"]
    lam_rot = np.exp(np.column_stack([F.eta_h.to_numpy()[ix] - w * (F.sp_a.to_numpy()[ix] - F.esp_a.to_numpy()[ix]),
                                      F.eta_a.to_numpy()[ix] - w * (F.sp_h.to_numpy()[ix] - F.esp_h.to_numpy()[ix])]))
    sched = d.sched_inn.to_numpy()[ix]
    k = np.arange(model.GRID)
    marg = (k[:, None] - k[None, :]).astype(float)
    tot = (k[:, None] + k[None, :]).astype(float)
    out = {}
    for variant, LAM in (("starters", J[["lam_h", "lam_a"]].to_numpy()), ("rotation", lam_rot)):
        cols = {c: np.full(len(J), np.nan) for c in
                ("p_home_win", "p_tie", "p_rl_home", "p_rl_push", "p_over", "p_under", "p_tot_push", "mean_total_m",
                 "median_total_m", "mean_margin_m", "p_total_mid")}
        for Y in sorted(J.fold_season.unique()):
            sel = np.where(J.fold_season.to_numpy() == Y)[0]
            dp = V.dist_params(d, F, int(Y), ["MLB"])["MLB"]
            for a in range(0, len(sel), 2000):
                s = sel[a:a + 2000]
                P = model.joint_final(LAM[s, 0], LAM[s, 1], dp, sched[s])  # (n, GRID, GRID)
                pw = (P * (marg > 0)).sum((1, 2))
                pt = (P * (marg == 0)).sum((1, 2))
                cols["p_home_win"][s], cols["p_tie"][s] = pw, pt
                rl = J.rl_home.to_numpy()[s]
                srl = marg[None] + np.nan_to_num(rl)[:, None, None]
                cols["p_rl_home"][s] = np.where(np.isfinite(rl), (P * (srl > 0)).sum((1, 2)), np.nan)
                cols["p_rl_push"][s] = np.where(np.isfinite(rl), (P * (srl == 0)).sum((1, 2)), np.nan)
                tl = J.total.to_numpy()[s]
                st_ = tot[None] - np.nan_to_num(tl)[:, None, None]
                cols["p_over"][s] = np.where(np.isfinite(tl), (P * (st_ > 0)).sum((1, 2)), np.nan)
                cols["p_under"][s] = np.where(np.isfinite(tl), (P * (st_ < 0)).sum((1, 2)), np.nan)
                cols["p_tot_push"][s] = np.where(np.isfinite(tl), (P * (st_ == 0)).sum((1, 2)), np.nan)
                pmf_t = np.zeros((len(s), 2 * model.GRID - 1))
                for t in range(2 * model.GRID - 1):
                    pmf_t[:, t] = (P * (tot == t)).sum((1, 2))
                cdf = pmf_t.cumsum(1)
                cols["median_total_m"][s] = (cdf < 0.5).sum(1)
                cols["mean_total_m"][s] = (pmf_t * np.arange(2 * model.GRID - 1)).sum(1)
                cols["mean_margin_m"][s] = (P * marg).sum((1, 2))
        out[variant] = pd.DataFrame(cols, index=J.index)
    return J, out


# ------------------------------------------------------------------------------------------------ test
def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h


def contracts(J, M):
    """Long table: one row per game x family with both sides; model side, outcome, prices, market no-vig prob."""
    rows = []
    hs, as_ = J.hs.to_numpy(float), J.as_.to_numpy(float)
    marg, tot = hs - as_, hs + as_
    # WINNER (moneyline), decided games only (MLB has no ties)
    pdec = M.p_home_win / (1 - M.p_tie).clip(1e-9)
    rows.append(pd.DataFrame({"family": "WINNER", "line": 0.0, "p_a": pdec, "p_push": 0.0, "px_a": J.ml_home,
                              "px_b": J.ml_away, "y_a": np.where(marg > 0, 1.0, np.where(marg < 0, 0.0, np.nan)),
                              "side_a": "HOME", "side_b": "AWAY"}))
    rl = J.rl_home.to_numpy(float)
    y = np.where(marg + rl > 0, 1.0, np.where(marg + rl < 0, 0.0, np.nan))
    rows.append(pd.DataFrame({"family": "HANDICAP", "line": rl, "p_a": M.p_rl_home, "p_push": M.p_rl_push,
                              "px_a": J.rl_home_px, "px_b": J.rl_away_px, "y_a": y, "side_a": "HOME", "side_b": "AWAY"}))
    tl = J.total.to_numpy(float)
    y = np.where(tot > tl, 1.0, np.where(tot < tl, 0.0, np.nan))
    rows.append(pd.DataFrame({"family": "TOTAL", "line": tl, "p_a": M.p_over, "p_push": M.p_tot_push,
                              "px_a": J.over_px, "px_b": J.under_px, "y_a": y, "side_a": "OVER", "side_b": "UNDER"}))
    out = []
    for r in rows:
        r = r.copy()
        r["gid"], r["season"], r["source"], r["date"] = J.gid.to_numpy(), J.fold_season.to_numpy(), J.source.to_numpy(), J.date.to_numpy()
        r["stage"] = J.stage.to_numpy()
        r = r.loc[np.isfinite(r.line.astype(float)) & np.isfinite(r.p_a.astype(float))]
        out.append(r)
    C = pd.concat(out, ignore_index=True)
    C["p_a_dec"] = C.p_a / (1 - C.p_push).clip(1e-9)  # P(side A wins | decided)
    C["dec_a"], C["dec_b"] = american_to_dec(C.px_a), american_to_dec(C.px_b)
    ia, ib = 1 / C.dec_a, 1 / C.dec_b
    C["mkt_a"] = ia / (ia + ib)  # multiplicative no-vig
    C["overround"] = ia + ib - 1
    C["model_side_a"] = C.p_a_dec >= 0.5
    C["edge"] = (C.p_a_dec - 0.5).abs()
    C["p_side"] = np.where(C.model_side_a, C.p_a_dec, 1 - C.p_a_dec)
    C["dec_side"] = np.where(C.model_side_a, C.dec_a, C.dec_b)
    C["dec_other"] = np.where(C.model_side_a, C.dec_b, C.dec_a)
    C["push"] = C.y_a.isna()
    C["win_side"] = np.where(C.push, np.nan, np.where(C.model_side_a, C.y_a, 1 - C.y_a))
    # value rule: the side with the larger expected return at the closing price, EV = p(win)*dec + p(push) - 1
    pa_w = C.p_a
    pb_w = 1 - C.p_a - C.p_push
    C["ev_a"] = pa_w * C.dec_a + C.p_push - 1
    C["ev_b"] = pb_w * C.dec_b + C.p_push - 1
    C["value_a"] = C.ev_a >= C.ev_b
    C["ev_best"] = np.maximum(C.ev_a, C.ev_b)
    C["dec_value"] = np.where(C.value_a, C.dec_a, C.dec_b)
    C["win_value"] = np.where(C.push, np.nan, np.where(C.value_a, C.y_a, 1 - C.y_a))
    return C


def _ret(win, dec):
    """Flat 1-unit stake return per bet; push refunds (0)."""
    return np.where(np.isnan(win), 0.0, np.where(win == 1, dec - 1, -1.0))


def boot_mean(x, gid, n_boot=2000):
    """Game-level bootstrap of the mean of x (rows of the same game resampled together)."""
    if len(x) == 0:
        return np.nan, np.nan, 0
    codes, uniq = pd.factorize(gid)
    sums = np.bincount(codes, weights=x)
    cnt = np.bincount(codes).astype(float)
    G = len(sums)
    idx = RNG.integers(0, G, size=(n_boot, G))
    m = sums[idx].sum(1) / cnt[idx].sum(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5)), n_boot * G


def group_table(C, variant, label_cols):
    out, draws = [], 0
    for key, g in C.groupby(label_cols, dropna=False):
        key = key if isinstance(key, tuple) else (key,)
        base = dict(zip(label_cols, key))
        dec = g.loc[~g.push]
        y = dec.y_a.to_numpy()
        bm = float(((dec.p_a_dec - y) ** 2).mean()) if len(dec) else np.nan
        mk = dec.mkt_a.notna()
        for t in THRESH:
            s = g.loc[g.edge >= t]
            sd = s.loc[~s.push]
            k, n = int(sd.win_side.sum()), len(sd)
            lo, hi = wilson(k, n)
            r = {**base, "variant": variant, "rule": "p_side>0.5", "min_edge": t, "games": g.gid.nunique(),
                 "bets": len(s), "decided": n, "pushes": int(s.push.sum()), "wins": k,
                 "hit_rate": k / n if n else np.nan, "wilson_lo": lo, "wilson_hi": hi, "break_even": BREAK_EVEN,
                 "mean_dec_price": float(s.dec_side.mean()) if len(s) else np.nan,
                 "brier_model": bm, "brier_coin": 0.25,
                 "brier_market": float(((dec.mkt_a[mk] - y[mk.to_numpy()]) ** 2).mean()) if mk.any() else np.nan,
                 "brier_model_same_rows": float(((dec.p_a_dec[mk] - y[mk.to_numpy()]) ** 2).mean()) if mk.any() else np.nan}
            sp = s.loc[s.dec_side.notna()]
            if len(sp):
                rr = _ret(sp.win_side.to_numpy(), sp.dec_side.to_numpy())
                lo_r, hi_r, nb = boot_mean(rr, sp.gid.to_numpy())
                draws += nb
                r.update(priced_bets=len(sp), roi=float(rr.mean()), roi_lo=lo_r, roi_hi=hi_r,
                         breakeven_hit_at_price=float((1 / sp.dec_side).mean()))
            out.append(r)
            # value rule: expected value at the closing price >= t
            s = g.loc[g.ev_best.notna() & (g.ev_best >= t)]
            if len(s):
                rr = _ret(s.win_value.to_numpy(), s.dec_value.to_numpy())
                lo_r, hi_r, nb = boot_mean(rr, s.gid.to_numpy())
                draws += nb
                sd = s.loc[~s.push]
                k, n = int(sd.win_value.sum()), len(sd)
                lo, hi = wilson(k, n)
                out.append({**base, "variant": variant, "rule": "EV_at_close>=t", "min_edge": t,
                            "games": g.gid.nunique(), "bets": len(s), "decided": n, "pushes": int(s.push.sum()),
                            "wins": k, "hit_rate": k / n if n else np.nan, "wilson_lo": lo, "wilson_hi": hi,
                            "break_even": float((1 / s.dec_value).mean()), "mean_dec_price": float(s.dec_value.mean()),
                            "priced_bets": len(s), "roi": float(rr.mean()), "roi_lo": lo_r, "roi_hi": hi_r,
                            "breakeven_hit_at_price": float((1 / s.dec_value).mean())})
    return pd.DataFrame(out), draws


def market_calibration(C):
    rows = []
    for fam, g in C.loc[~C.push & C.mkt_a.notna()].groupby("family"):
        bins = np.clip((g.mkt_a * 10).astype(int), 0, 9)
        for b, h in g.groupby(bins):
            rows.append({"family": fam, "decile": int(b), "n": len(h), "market_mean_p": h.mkt_a.mean(),
                         "model_mean_p": h.p_a_dec.mean(), "observed": h.y_a.mean()})
    return pd.DataFrame(rows)


def _logit_fit(X, y, iters=50):
    """Plain IRLS logistic regression; returns coefficients and standard errors (inverse Hessian)."""
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ b))
        H = X.T @ (X * (p * (1 - p))[:, None])
        step = np.linalg.solve(H, X.T @ (y - p))
        b += step
        if np.abs(step).max() < 1e-10:
            break
    p = 1 / (1 + np.exp(-X @ b))
    H = X.T @ (X * (p * (1 - p))[:, None])
    return b, np.sqrt(np.diag(np.linalg.inv(H)))


def encompassing(C):
    """Descriptive only (never used to change the model): y ~ logit(market no-vig p) + logit(model p).
    A model coefficient indistinguishable from 0 means the model adds nothing to the closing price."""
    lg = lambda p: np.log(p / (1 - p))  # noqa: E731
    rows = []
    for fam, g in C.loc[~C.push & C.mkt_a.notna() & (C.season >= 2016)].groupby("family"):
        X = np.column_stack([np.ones(len(g)), lg(g.mkt_a.clip(0.01, 0.99)), lg(g.p_a_dec.clip(0.01, 0.99))])
        b, se = _logit_fit(X, g.y_a.to_numpy(float))
        rows.append({"family": fam, "n": len(g), "coef_market": b[1], "se_market": se[1], "coef_model": b[2],
                     "se_model": se[2], "z_model": b[2] / se[2]})
    return pd.DataFrame(rows)


def espn_crosscheck():
    """ESPN close vs the mirror's close on the overlapping days 1-16 Aug 2025 (different books: ESPN BET vs DraftKings)."""
    e, m = parse_espn(), parse_mirror()
    if not len(e) or not len(m):
        return pd.DataFrame()
    e, m = e.loc[e.date.between("2025-08-01", "2025-08-16")].copy(), m.loc[m.date.between("2025-08-01", "2025-08-16")].copy()
    for x in (e, m):
        x["rl_home_raw"], x["total_raw"] = x.rl_home, x.total
        x["ml_raw_max"] = np.maximum(x.ml_home.abs(), x.ml_away.abs())
        x["home"], x["away"] = x.home_raw.map(canon), x.away_raw.map(canon)
    e, m = sanitize(e), sanitize(m)
    m = m.loc[~m.suspected_live]
    Je, _ = join_games(e)
    Jm, _ = join_games(m)
    X = Je.merge(Jm, on="gid", suffixes=("_e", "_m"))
    pe, _ = _novig(X.ml_home_e.to_numpy(float), X.ml_away_e.to_numpy(float))
    pm, _ = _novig(X.ml_home_m.to_numpy(float), X.ml_away_m.to_numpy(float))
    return pd.DataFrame([{"games_compared": len(X), "espn_score_agrees_with_games_table": float(Je.score_ok.mean()),
                          "total_line_equal": float((X.total_e == X.total_m).mean()),
                          "total_line_within_0.5": float(((X.total_e - X.total_m).abs() <= 0.5).mean()),
                          "ml_novig_abs_diff_median": float(np.nanmedian(np.abs(pe - pm))),
                          "ml_novig_abs_diff_p95": float(np.nanpercentile(np.abs(pe - pm), 95)),
                          "run_line_side_equal": float((np.sign(X.rl_home_e) == np.sign(X.rl_home_m)).mean())}])


def test():
    RES.mkdir(exist_ok=True)
    L = build_lines()
    J, L = join_games(L)
    import validate as V
    d, _ = V.load()
    J = J.merge(d[["gid", "stage", "sched_inn"]], on="gid", how="left")
    matched = L.lid.isin(J.lid)
    live = J.loc[J.suspected_live].groupby(["source", "season"]).size().rename("dropped_in_play").reset_index()
    J = J.loc[~J.suspected_live].reset_index(drop=True)
    # match report
    gt = L.game_type if "game_type" in L else pd.Series(None, index=L.index)
    elig = ~gt.isin(["S", "A", "E"]) & L.home.notna() & L.away.notna()  # spring training / All-Star / exhibition out
    mr = (L.assign(matched=matched, teams_ok=L.home.notna() & L.away.notna(), eligible=elig,
                   matched_eligible=matched & elig)
          .groupby(["source", "season"]).agg(line_rows=("lid", "size"), teams_known=("teams_ok", "sum"),
                                             eligible_rows=("eligible", "sum"), matched=("matched", "sum"),
                                             matched_eligible=("matched_eligible", "sum")).reset_index())
    g = d.loc[d.comp.eq("MLB") & d.season.ge(2010)]
    mr = mr.merge(g.groupby("season").size().rename("mlb_games").reset_index(), on="season", how="left")
    mr["match_rate"] = mr.matched / mr.line_rows
    mr["match_rate_eligible"] = mr.matched_eligible / mr.eligible_rows
    mr = mr.merge(live, on=["source", "season"], how="left").fillna({"dropped_in_play": 0})
    mr["games_tested"] = mr.matched - mr.dropped_in_play
    unk = sorted(set(L.loc[L.home.isna(), "home_raw"].astype(str)) | set(L.loc[L.away.isna(), "away_raw"].astype(str)))
    J, Ms = model_probs(J)
    J.to_parquet(CLOSE / "joined.parquet", index=False)
    tables, draws, summ = [], 0, []
    Cs = {}
    for variant, M in Ms.items():
        C = contracts(J, M)
        Cs[variant] = C
        C["period"] = np.where(C.season <= 2015, "2010-2015 (warm-up and tuning seasons)", "2016-2026 (test seasons)")
        C["competition"] = "MLB"
        C.to_parquet(CLOSE / f"contracts_{variant}.parquet", index=False)
        for cols in (["competition", "period", "family"], ["competition", "family", "source"],
                     ["competition", "family", "season"], ["competition", "period"]):
            T, nb = group_table(C, variant, cols)
            draws += nb
            tables.append(T)
    T = pd.concat(tables, ignore_index=True)
    T.to_csv(RES / "closing_line_test.csv", index=False, float_format="%.5f")
    # closing line as a forecast vs the model
    Jt = J.copy()
    M = Ms["starters"].loc[Jt.index]
    Jt["tot"], Jt["mar"] = Jt.hs + Jt.as_, Jt.hs - Jt.as_
    fc = []
    for per, h in Jt.groupby(np.where(Jt.fold_season <= 2015, "2010-2015 (warm-up and tuning seasons)", "2016-2026 (test seasons)")):
        mm = M.loc[h.index]
        ok = h.total.notna()
        fc.append({"period": per, "games_with_total": int(ok.sum()),
                   "mae_total_closing_line": float((h.total[ok] - h.tot[ok]).abs().mean()),
                   "mae_total_model_median": float((mm.median_total_m[ok] - h.tot[ok]).abs().mean()),
                   "mae_total_model_mean": float((h.mean_total[ok] - h.tot[ok]).abs().mean()),
                   "mae_total_current_approach": float((h.b_total[ok] - h.tot[ok]).abs().mean()),
                   "corr_model_mean_vs_line": float(np.corrcoef(h.mean_total[ok], h.total[ok])[0, 1]),
                   "mean_line_minus_model_mean": float((h.total[ok] - h.mean_total[ok]).mean())})
    FC = pd.DataFrame(fc)
    cal = pd.concat([market_calibration(C.loc[C.season >= 2016]).assign(variant=v) for v, C in Cs.items()])
    XC = espn_crosscheck()
    EN = pd.concat([encompassing(C).assign(variant=v) for v, C in Cs.items()])
    H = T.loc[T.period.notna() & T.family.notna()].dropna(axis=1, how="all") if "period" in T else T
    meta = {"bootstrap_draws": int(draws), "line_rows": int(len(L)), "matched_games": int(len(J)),
            "unknown_team_names": unk}
    S = pd.concat([H.assign(table="headline"), mr.assign(table="match_rate"), FC.assign(table="closing_line_as_forecast"),
                   cal.assign(table="market_calibration_2016_2026"), EN.assign(table="encompassing_2016_2026"),
                   XC.assign(table="espn_crosscheck_aug_2025"),
                   pd.DataFrame([{"table": "meta", "key": k_, "value": json.dumps(v_)} for k_, v_ in meta.items()])],
                  ignore_index=True)
    S = S[["table"] + [c for c in S.columns if c != "table"]]
    S.to_csv(RES / "closing_line_summary.csv", index=False, float_format="%.5f")
    print(json.dumps(meta))
    print(mr.to_string())
    print(FC.to_string())
    print(EN.to_string())
    return T, FC, mr


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "test"
    {"fetch": fetch, "fetch_espn": fetch_espn, "test": test}[cmd]()
