"""Closing-line test for the basketball boost model (evaluation only; added 18 December 2026).

The owner allowed (18 Dec 2026) historical closing lines and prices to be downloaded and stored for EVALUATION only.
Nothing here changes the model, its parameters or its earlier results: it reads the walk-forward (out-of-time) fold
predictions written by `validate.py fit ext` (private oot_ext.parquet) and compares them with closing lines.

    python closing.py download   # raw closing-line files -> ~/sports_private_data/.../basketball/closing/ (private)
    python closing.py test       # parse, alias, join, test -> results/closing_line_test.csv, closing_line_summary.csv
    python closing.py all        # both

Sources (raw files never committed):
  SBR    sportsbookreviewsonline.com archive: NBA season pages 2007-08..2022-23 (stops 16 Jan 2023) and NCAA basketball
         workbooks 2007-08..2020-21. Closing spread and total (no prices: -110 assumed), closing moneylines.
  KYLE   GitHub mirror (workaround): kyleskom/NBA-Machine-Learning-Sports-Betting Data/OddsData.sqlite, NBA 2022-23 ..
         7 Jan 2026, lines scraped from SBR's scoreboard (FanDuel). Spread, total (no prices), moneylines.
  ESPN   site.api.espn.com summaries (owner override of robots), pickcenter DraftKings open/close lines WITH prices;
         present from late 2025 on. NBA and WNBA all games; NCAA a seeded random sample (rate limit 1 request/second).
  aussportsbetting.com workbooks (NBA, NBL) answer with a Cloudflare challenge (403) and were not used.
Precedence when a game has several sources: SBR > ESPN > KYLE (original archive first, mirror last).

Leakage: each game's prediction is the walk-forward fold prediction for its calendar year (ratings updated only with
earlier games; GBM refit each 1 January on earlier years); the residual spread and shape come from out-of-time residuals
of the 6 earlier years (validate.sigma_tables), exactly as in validate.evaluate. Lines never enter the model.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
import validate as V  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/basketball"
CL = PRIV / "closing"
RES = HERE / "results"
SEED = 20261218
BREAK_EVEN = 0.5238
FIRST, LAST = "2016-01-01", "2026-12-15"
NCAA_ESPN_SAMPLE = 2500
UA = "Mozilla/5.0 (research; closing-line evaluation)"

NBA, NCAA, WNBA = "Basketball/NBA", "Basketball/NCAA Division I Men", "Basketball/WNBA"


# ============================================================================================ download
def _receipt(url, path):
    b = Path(path).read_bytes()
    with (CL / "receipts.csv").open("a") as fh:
        fh.write(f"{url},{path},{len(b)},{hashlib.sha256(b).hexdigest()},{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}\n")


def _get(url, path, min_bytes=1000):
    path = Path(path)
    if path.exists() and path.stat().st_size >= min_bytes:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["curl", "-sS", "-L", "--max-time", "60", "-A", UA, "-o", str(path), url], check=False)
    time.sleep(1.1)
    if path.exists():
        _receipt(url, path)
    return path


def nba_seasons():
    return [f"{y}-{str(y + 1)[2:]}" for y in range(2007, 2023)]


def ncaa_seasons():
    return [f"{y}-{str(y + 1)[2:]}" for y in range(2007, 2021)]


def download_sbr():
    for s in nba_seasons():
        _get(f"https://www.sportsbookreviewsonline.com/scoresoddsarchives/nba-odds-{s}/", CL / "sbr" / f"nba-odds-{s}.html", 100000)
    for s in ncaa_seasons():
        _get(f"https://www.sportsbookreviewsonline.com/wp-content/uploads/sportsbookreviewsonline_com_737/ncaa-basketball-{s}.xlsx",
             CL / "sbr" / f"ncaa-basketball-{s}.xlsx", 100000)


def download_kyle():
    d = CL / "gh_kyleskom" / "repo"
    if not (d / "Data" / "OddsData.sqlite").exists():
        d.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout",
                        "https://github.com/kyleskom/NBA-Machine-Learning-Sports-Betting", str(d)], check=True)
        subprocess.run(["git", "-C", str(d), "checkout", "-q", "HEAD", "--", "Data/OddsData.sqlite"], check=True)
        _receipt("https://github.com/kyleskom/NBA-Machine-Learning-Sports-Betting/blob/HEAD/Data/OddsData.sqlite",
                 d / "Data" / "OddsData.sqlite")


ESPN_LG = {NBA: "nba", NCAA: "mens-college-basketball", WNBA: "wnba"}


def download_espn(comp, start, end, sample=None):
    """Keep only the pickcenter (odds) block of each ESPN summary in a jsonl (one line per game, resumable)."""
    o = pd.read_parquet(PRIV / "tables/oot_ext.parquet", columns=["date", "competition", "game_id"])
    g = o.loc[o.competition.eq(comp) & (o.date >= start) & (o.date <= end) & o.game_id.str.startswith("espn:")]
    ids = list(g.game_id)
    if sample and len(ids) > sample:
        ids = list(np.random.default_rng(SEED).choice(np.array(ids), size=sample, replace=False))
    f = CL / "espn" / f"pickcenter_{ESPN_LG[comp]}.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if f.exists():
        for x in f.open():
            r = json.loads(x)
            if "error" not in r:          # failed fetches are retried on the next run
                done.add(r["game_id"])
    todo = [x for x in ids if x not in done]
    print(comp, "wanted", len(ids), "to fetch", len(todo), flush=True)
    import threading
    from concurrent.futures import ThreadPoolExecutor
    lock, slot = threading.Lock(), [0.0]

    def fetch(gid):
        url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/{ESPN_LG[comp]}/summary?event={gid[5:]}"
        with lock:                         # request STARTS are spaced >= 1.05 s apart: at most 1 request/second/host
            wait = slot[0] + 1.05 - time.time()
            if wait > 0:
                time.sleep(wait)
            slot[0] = time.time()
        r = subprocess.run(["curl", "-sS", "--max-time", "30", url], capture_output=True)
        rec = {"game_id": gid, "url": url, "fetched_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "bytes": len(r.stdout), "sha256": hashlib.sha256(r.stdout).hexdigest()}
        try:
            d = json.loads(r.stdout)
            rec["pickcenter"] = d.get("pickcenter") or []
            h = d.get("header", {}).get("competitions", [{}])[0]
            rec["competitors"] = [(c.get("homeAway"), c.get("team", {}).get("displayName"), c.get("score"))
                                  for c in h.get("competitors", [])]
            rec["espn_date"] = h.get("date")
            for p in rec["pickcenter"]:
                for k in ("links", "link", "header", "footer"):
                    p.pop(k, None)
                for side in ("awayTeamOdds", "homeTeamOdds"):
                    if isinstance(p.get(side), dict):
                        p[side].pop("team", None)
        except Exception as e:  # keep the failure on record; a re-run skips it (delete the line to retry)
            rec["error"] = str(e)[:200]
        return rec

    with f.open("a") as fh, ThreadPoolExecutor(max_workers=3) as ex:
        for i, rec in enumerate(ex.map(fetch, todo)):
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            if i % 250 == 0:
                print(" ", i, rec["game_id"], len(rec.get("pickcenter", [])), flush=True)


def download():
    CL.mkdir(parents=True, exist_ok=True)
    download_sbr()
    download_kyle()
    download_espn(NBA, "2025-10-01", LAST)
    download_espn(WNBA, "2026-01-01", LAST)
    download_espn(NCAA, "2025-11-01", LAST, sample=NCAA_ESPN_SAMPLE)


# ============================================================================================ aliases
# NBA: every source name -> franchise key. ESPN (model) names change with the franchise (Bobcats/Hornets, Nets...),
# so both sides map to the same key and the date decides the rest.
NBA_KEY = {
    "ATL": ["Atlanta", "Atlanta Hawks"],
    "BOS": ["Boston", "Boston Celtics"],
    "BKN": ["Brooklyn", "NewJersey", "New Jersey", "Brooklyn Nets", "New Jersey Nets"],
    "CHA": ["Charlotte", "Charlotte Bobcats", "Charlotte Hornets"],
    "CHI": ["Chicago", "Chicago Bulls"],
    "CLE": ["Cleveland", "Cleveland Cavaliers"],
    "DAL": ["Dallas", "Dallas Mavericks"],
    "DEN": ["Denver", "Denver Nuggets"],
    "DET": ["Detroit", "Detroit Pistons"],
    "GSW": ["GoldenState", "Golden State", "Golden State Warriors"],
    "HOU": ["Houston", "Houston Rockets"],
    "IND": ["Indiana", "Indiana Pacers"],
    "LAC": ["LAClippers", "LA Clippers", "Los Angeles Clippers"],
    "LAL": ["LALakers", "LA Lakers", "Los Angeles Lakers"],
    "MEM": ["Memphis", "Memphis Grizzlies"],
    "MIA": ["Miami", "Miami Heat"],
    "MIL": ["Milwaukee", "Milwaukee Bucks"],
    "MIN": ["Minnesota", "Minnesota Timberwolves"],
    "NOP": ["NewOrleans", "New Orleans", "New Orleans Hornets", "New Orleans Pelicans"],
    "NYK": ["NewYork", "New York", "New York Knicks"],
    "OKC": ["OklahomaCity", "Oklahoma City", "Oklahoma City Thunder", "Seattle", "Seattle SuperSonics"],
    "ORL": ["Orlando", "Orlando Magic"],
    "PHI": ["Philadelphia", "Philadelphia 76ers"],
    "PHX": ["Phoenix", "Phoenix Suns"],
    "POR": ["Portland", "Portland Trail Blazers"],
    "SAC": ["Sacramento", "Sacramento Kings"],
    "SAS": ["SanAntonio", "San Antonio", "San Antonio Spurs"],
    "TOR": ["Toronto", "Toronto Raptors"],
    "UTA": ["Utah", "Utah Jazz"],
    "WAS": ["Washington", "Washington Wizards"],
}
NBA_ALIAS = {n.lower().replace(" ", ""): k for k, v in NBA_KEY.items() for n in v}


def nba_key(name):
    return NBA_ALIAS.get(str(name).lower().replace(" ", ""))


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


# ============================================================================================ parse
def _num(v):
    s = str(v).strip().lower()
    if s in ("pk", "pick", "p"):
        return 0.0
    try:
        x = float(s.replace("½", ".5"))
        return x if math.isfinite(x) else None
    except ValueError:
        return None


def _ml(v):
    x = _num(v)
    if x is None or x == 0 or abs(x) < 100:
        return None
    return x


def american_to_dec(a):
    if a is None or a != a:
        return np.nan
    a = float(a)
    return 1 + (a / 100 if a > 0 else 100 / -a)


def parse_sbr_rows(t, start_year, comp, src_file):
    """SBR layout: rows in V/H (or N/N) pairs with consecutive rotation numbers. Close holds the spread on the
    favourite's row and the total on the other row."""
    t = t.reset_index(drop=True)
    rows, year, prev_m = [], start_year, None
    i = 0
    while i < len(t) - 1:
        a, b = t.iloc[i], t.iloc[i + 1]
        try:
            ra, rb = int(a.Rot), int(b.Rot)
            da, db = int(a.Date), int(b.Date)
        except (TypeError, ValueError):
            i += 1
            continue
        if not (rb == ra + 1 and da == db):
            i += 1
            continue
        m, dd = da // 100, da % 100
        if prev_m is not None and m < prev_m - 3:
            year += 1
        prev_m = m
        i += 2
        try:
            day = date(year, m, dd)
        except ValueError:
            continue
        ca, cb = _num(a.Close), _num(b.Close)
        spread_home = total = None
        if ca is not None and cb is not None:
            lo, hi = (ca, cb) if ca <= cb else (cb, ca)
            big = 100 if comp == NBA else 85
            if hi >= big and lo < 60:
                total = hi
                fav_is_away = (ca == lo) if ca != cb else None
                if fav_is_away is not None:
                    spread_home = lo if fav_is_away else -lo   # home handicap: negative = home favoured
        neutral = str(a.VH).strip().upper() == "N"
        rows.append({"source": "SBR", "src_file": src_file, "competition": comp, "date": day.isoformat(),
                     "home_src": str(b.Team).strip(), "away_src": str(a.Team).strip(), "neutral_src": int(neutral),
                     "home_pts_src": _num(b.Final), "away_pts_src": _num(a.Final),
                     "spread_home": spread_home, "total": total,
                     "ml_home": _ml(b.ML), "ml_away": _ml(a.ML),
                     "dec_home_spread": np.nan, "dec_away_spread": np.nan, "dec_over": np.nan, "dec_under": np.nan,
                     "spread_price_assumed": 1, "total_price_assumed": 1})
    return rows


def parse_sbr():
    out = []
    for s in nba_seasons():
        f = CL / "sbr" / f"nba-odds-{s}.html"
        if f.exists():
            t = pd.read_html(f, flavor="lxml")[0]
            t.columns = [str(c) for c in t.iloc[0]]
            out += parse_sbr_rows(t.iloc[1:], int(s[:4]), NBA, f.name)
    for s in ncaa_seasons():
        f = CL / "sbr" / f"ncaa-basketball-{s}.xlsx"
        if f.exists():
            t = pd.read_excel(f)
            t.columns = [str(c).strip() for c in t.columns]
            out += parse_sbr_rows(t, int(s[:4]), NCAA, f.name)
    return pd.DataFrame(out)


def parse_kyle():
    f = CL / "gh_kyleskom/repo/Data/OddsData.sqlite"
    if not f.exists():
        return pd.DataFrame()
    c = sqlite3.connect(f)
    out = []
    # seasons not covered by the SBR archive pages (which stop 16 Jan 2023); the "_new" copies duplicate these
    for t in ("odds_2022-23_new", "2023-24", "2024-25", "odds_2025-26"):
        d = pd.read_sql_query(f'select * from "{t}"', c)
        for r in d.itertuples(index=False):
            sp = _num(r.Spread)
            margin = _num(r.Win_Margin)
            pts = _num(r.Points)
            out.append({"source": "KYLE", "src_file": t, "competition": NBA, "date": str(r.Date)[:10],
                        "home_src": r.Home, "away_src": r.Away, "neutral_src": 0,
                        "home_pts_src": (pts + margin) / 2 if pts is not None and margin is not None else None,
                        "away_pts_src": (pts - margin) / 2 if pts is not None and margin is not None else None,
                        # the table's Spread is the AWAY team's handicap (checked: home favourites carry +x)
                        "spread_home": -sp if sp is not None else None, "total": _num(r.OU),
                        "ml_home": _ml(r.ML_Home), "ml_away": _ml(r.ML_Away),
                        "dec_home_spread": np.nan, "dec_away_spread": np.nan, "dec_over": np.nan, "dec_under": np.nan,
                        "spread_price_assumed": 1, "total_price_assumed": 1})
    return pd.DataFrame(out)


def _f(s, strip=""):
    if s is None:
        return None
    s = str(s).strip().lstrip(strip)
    if s.upper() in ("EVEN", "EV"):
        return 100.0
    return _num(s)


def parse_espn():
    out = []
    for comp, lg in ESPN_LG.items():
        f = CL / "espn" / f"pickcenter_{lg}.jsonl"
        if not f.exists():
            continue
        for line in f.open():
            r = json.loads(line)
            for p in r.get("pickcenter") or []:
                ps, tt, ml = p.get("pointSpread") or {}, p.get("total") or {}, p.get("moneyline") or {}
                hc = (ps.get("home") or {}).get("close") or {}
                ac = (ps.get("away") or {}).get("close") or {}
                oc = (tt.get("over") or {}).get("close") or {}
                uc = (tt.get("under") or {}).get("close") or {}
                if not hc and not oc:
                    continue
                comps = {x[0]: x for x in r.get("competitors", [])}
                tot = _f(oc.get("line"), "ou")
                out.append({"source": "ESPN", "src_file": f.name, "competition": comp, "game_id": r["game_id"],
                            "date": None, "home_src": comps.get("home", [None, None])[1],
                            "away_src": comps.get("away", [None, None])[1], "neutral_src": np.nan,
                            "home_pts_src": _num(comps.get("home", [0, 0, None])[2]),
                            "away_pts_src": _num(comps.get("away", [0, 0, None])[2]),
                            "spread_home": _f(hc.get("line")), "total": tot,
                            "ml_home": _ml(_f(((ml.get("home") or {}).get("close") or {}).get("odds"))),
                            "ml_away": _ml(_f(((ml.get("away") or {}).get("close") or {}).get("odds"))),
                            "dec_home_spread": american_to_dec(_ml(_f(hc.get("odds")))),
                            "dec_away_spread": american_to_dec(_ml(_f(ac.get("odds")))),
                            "dec_over": american_to_dec(_ml(_f(oc.get("odds")))),
                            "dec_under": american_to_dec(_ml(_f(uc.get("odds")))),
                            "spread_price_assumed": 0, "total_price_assumed": 0, "provider": p["provider"]["name"]})
                break
    d = pd.DataFrame(out)
    return d.drop_duplicates("game_id", keep="last") if len(d) else d


def clean(lines):
    """Source-internal check, independent of the model and the results: the spread favourite must agree with the
    moneyline favourite. A spread of 2+ points that contradicts its own moneylines is dropped, and every spread on a
    source-date where over a quarter of such games contradict is dropped (SBR NCAA 22 and 29 Feb 2020 carry
    sign-swapped spreads)."""
    L = lines.copy()
    ok_ml = L.ml_home.notna() & L.ml_away.notna() & (L.ml_home != L.ml_away) & L.spread_home.notna()
    bad = ok_ml & (L.spread_home.abs() >= 2) & (np.sign(L.spread_home) != np.sign(L.ml_home - L.ml_away))
    sd = L.assign(bad=bad, chk=ok_ml & (L.spread_home.abs() >= 2)).groupby(["source", "competition", "date"])
    rate = sd.bad.sum() / sd.chk.sum().replace(0, np.nan)
    bad_days = set(rate[rate > 0.25].index)
    day_bad = pd.Series([k in bad_days for k in zip(L.source, L.competition, L.date)], index=L.index)
    L["spread_dropped"] = (bad | day_bad) & L.spread_home.notna()
    L.loc[L.spread_dropped, "spread_home"] = np.nan
    return L


# ============================================================================================ join
def model_games():
    o = pd.read_parquet(PRIV / "tables/oot_ext.parquet")
    o = o.loc[o.competition.isin([NBA, NCAA, WNBA]) & (o.date >= FIRST) & (o.date <= LAST)].copy()
    return o


def ncaa_alias(lines, o):
    """Derive the NCAA name table: SBR team name -> ESPN team name, from games that agree on date (+-1 day) AND both
    final scores (unique candidates only). Most frequent pairing wins; ties and <2 agreeing games are dropped."""
    s = lines.loc[lines.competition.eq(NCAA) & lines.home_pts_src.notna()].copy()
    m = o.loc[o.competition.eq(NCAA), ["date", "home", "away", "hs", "as_"]]
    pairs = []
    for off in (-1, 0, 1):
        mm = m.copy()
        mm["date"] = (pd.to_datetime(mm.date) - timedelta(days=off)).dt.strftime("%Y-%m-%d")
        for flip in (False, True):
            a, b = ("away", "home") if flip else ("home", "away")
            sa, sb = ("as_", "hs") if flip else ("hs", "as_")
            j = s.merge(mm.rename(columns={a: "m_home", b: "m_away", sa: "home_pts_src", sb: "away_pts_src"}),
                        on=["date", "home_pts_src", "away_pts_src"])
            pairs.append(j[["date", "home_src", "away_src", "m_home", "m_away"]])
    p = pd.concat(pairs)
    cnt = p.groupby(["date", "home_src", "away_src"]).size()
    p = p.set_index(["date", "home_src", "away_src"]).loc[cnt[cnt == 1].index].reset_index()
    votes = pd.concat([p[["home_src", "m_home"]].set_axis(["src", "espn"], axis=1),
                       p[["away_src", "m_away"]].set_axis(["src", "espn"], axis=1)])
    v = votes.groupby(["src", "espn"]).size().rename("n").reset_index().sort_values("n", ascending=False)
    tot = v.groupby("src").n.transform("sum")
    v["share"] = v.n / tot
    best = v.drop_duplicates("src")
    best = best.loc[(best.n >= 2) & (best.share >= 0.6)]
    return dict(zip(best.src, best.espn)), best


def join(lines, o):
    """Return one row per matched (model game, source); match rule: same competition, date within +-1 day, and both
    teams equal after the alias table (orientation taken from the teams, not the source's home/away)."""
    o = o.copy()
    o["d"] = pd.to_datetime(o.date)
    nb = o.competition.eq(NBA)
    o["hk"] = np.where(nb, o.home.map(nba_key), o.home.map(norm))
    o["ak"] = np.where(nb, o.away.map(nba_key), o.away.map(norm))
    alias, alias_tab = ncaa_alias(lines, o)
    L = lines.copy()
    L["key"] = np.arange(len(L))
    esp = L.loc[L.source.eq("ESPN")]
    rest = L.loc[~L.source.eq("ESPN")].drop(columns=["game_id"], errors="ignore").copy()
    rest["hk"] = np.where(rest.competition.eq(NBA), rest.home_src.map(nba_key),
                          rest.home_src.map(lambda x: norm(alias.get(x, "§" + str(x)))))
    rest["ak"] = np.where(rest.competition.eq(NBA), rest.away_src.map(nba_key),
                          rest.away_src.map(lambda x: norm(alias.get(x, "§" + str(x)))))
    rest["d"] = pd.to_datetime(rest.date)
    got = []
    for off in (0, -1, 1):
        r2 = rest.assign(d=rest.d + timedelta(days=off))
        for flip in (False, True):
            on_l = ["competition", "d", "hk", "ak"]
            right = o[["competition", "d", "hk", "ak", "game_id"]].copy()
            if flip:
                right = right.rename(columns={"hk": "ak", "ak": "hk"})
            j = r2.merge(right, on=on_l)
            j["flip"] = flip
            j["day_off"] = off
            got.append(j)
    J = pd.concat(got)
    J["abs_off"] = J.day_off.abs()
    J = J.sort_values(["key", "abs_off"])
    J = J.drop_duplicates("key")
    J = J.drop_duplicates(["game_id", "source"])
    # orient to the model's home team
    fl = J.flip.to_numpy()
    for a, b in (("ml_home", "ml_away"), ("home_pts_src", "away_pts_src"), ("dec_home_spread", "dec_away_spread")):
        x, y = J[a].copy(), J[b].copy()
        J[a] = np.where(fl, y, x)
        J[b] = np.where(fl, x, y)
    J["spread_home"] = np.where(fl, -J.spread_home.astype(float), J.spread_home.astype(float))
    e = esp.merge(o[["game_id"]], on="game_id")
    e["flip"], e["day_off"] = False, 0
    J = pd.concat([J, e], ignore_index=True)
    return J, alias_tab


# ============================================================================================ probabilities
def model_probs(o, J):
    """For each matched game: model P(home covers closing spread), P(over closing total), P(home wins), with pushes
    separated, from the same out-of-time distribution validate.evaluate uses (bank of earlier-year standardised
    residuals per class, competition sigma). Also a Monte Carlo cross-check."""
    rng = np.random.default_rng(SEED)
    full = pd.read_parquet(PRIV / "tables/oot_ext.parquet")
    full = full.loc[full.ok & full.okb & full.base_m.notna() & full.gbm_m.notna()].reset_index(drop=True)
    g = J.merge(o, on="game_id", suffixes=("", "_m"))
    g["year"] = g.date_m.str[:4].astype(int)
    for c in ("p_cover_home", "push_spread", "p_over", "push_total", "p_home_win", "mc_cover_home", "mc_over", "sd_m", "sd_t"):
        g[c] = np.nan
    draws = 0
    D = 2000
    for y in sorted(g.year.unique()):
        t = (g.year == y).to_numpy()
        tab, bank = V.sigma_tables(full.assign(ok=True), "gbm_m", "gbm_t", y)
        h = g.loc[t]
        sm, st = V.game_sigma(tab, h)
        g.loc[t, "sd_m"], g.loc[t, "sd_t"] = sm, st
        for kl in h.kl.unique():
            q = np.flatnonzero(t)[(h.kl == kl).to_numpy()]
            qi = (h.kl == kl).to_numpy()
            zm, zt = bank.get(kl, bank["ncaa"])
            zm_s, zt_s = np.sort(zm), np.sort(zt)
            mu_m, mu_t = g.gbm_m.to_numpy()[q], g.gbm_t.to_numpy()[q]
            s_m, s_t = sm[qi], st[qi]

            def cdf(zs, x):
                return np.searchsorted(zs, x, side="right") / len(zs)

            def over_push(mu, sd, zs, k):
                k = np.asarray(k, float)
                integer = np.isfinite(k) & (np.floor(k) == k)
                hi_int = 1 - cdf(zs, (k + 0.5 - mu) / sd)
                push = cdf(zs, (k + 0.5 - mu) / sd) - cdf(zs, (k - 0.5 - mu) / sd)
                hi_half = 1 - cdf(zs, (k - mu) / sd)
                return np.where(integer, hi_int, hi_half), np.where(integer, push, 0.0)

            sp = g.spread_home.to_numpy(float)[q]          # home covers if margin + sp > 0  <=> margin > -sp
            ov, pu = over_push(mu_m, s_m, zm_s, -sp)
            g.loc[g.index[q], "p_cover_home"] = np.where(np.isfinite(sp), ov / np.maximum(1 - pu, 1e-9), np.nan)
            g.loc[g.index[q], "push_spread"] = np.where(np.isfinite(sp), pu, np.nan)
            tl = g.total.to_numpy(float)[q]
            ov, pu = over_push(mu_t, s_t, zt_s, tl)
            g.loc[g.index[q], "p_over"] = np.where(np.isfinite(tl), ov / np.maximum(1 - pu, 1e-9), np.nan)
            g.loc[g.index[q], "push_total"] = np.where(np.isfinite(tl), pu, 0)
            ov, pu = over_push(mu_m, s_m, zm_s, np.zeros(len(q)))
            g.loc[g.index[q], "p_home_win"] = ov / np.maximum(1 - pu, 1e-9)
            # Monte Carlo cross-check: joint (margin, total) draws from the same bank, rounded to whole points
            for s0 in range(0, len(q), 1000):
                qq = slice(s0, s0 + 1000)
                pick = rng.integers(0, len(zm), size=(len(q[qq]), D))
                sim_m = np.rint(mu_m[qq, None] + s_m[qq, None] * zm[pick])
                sim_t = np.rint(mu_t[qq, None] + s_t[qq, None] * zt[pick])
                draws += sim_m.size + sim_t.size
                k = -sp[qq, None]
                dec = (sim_m != k).sum(1)
                g.loc[g.index[q[qq]], "mc_cover_home"] = np.where(np.isfinite(sp[qq]), (sim_m > k).sum(1) / np.maximum(dec, 1), np.nan)
                kt = tl[qq, None]
                dec = (sim_t != kt).sum(1)
                g.loc[g.index[q[qq]], "mc_over"] = np.where(np.isfinite(tl[qq]), (sim_t > kt).sum(1) / np.maximum(dec, 1), np.nan)
    g["margin"] = g.hs - g.as_
    g["tot_pts"] = g.hs + g.as_
    return g, draws


# ============================================================================================ test
def wilson(k, n, z=1.96):
    return V.wilson(k, n, z)


def boot_mean(vals, groups, B, rng):
    """Game-cluster bootstrap of a per-bet mean (vals), resampling games (groups)."""
    if len(vals) < 5:
        return (np.nan, np.nan, np.nan)
    uk, inv = np.unique(groups, return_inverse=True)
    s = np.bincount(inv, weights=vals, minlength=len(uk))
    n = np.bincount(inv, minlength=len(uk))
    out = np.empty(B)
    for i0 in range(0, B, 2000):
        pick = rng.integers(0, len(uk), size=(min(2000, B - i0), len(uk)))
        out[i0:i0 + len(pick)] = s[pick].sum(1) / n[pick].sum(1)
    return float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975)), float(out.mean())


def bets(g):
    """Long table: one row per (game, family) with the model's side, its probability, outcome and closing price."""
    rows = []
    sp = g.loc[g.spread_home.notna() & g.p_cover_home.notna()]
    res = sp.margin + sp.spread_home
    home = sp.p_cover_home > 0.5
    rows.append(pd.DataFrame({
        "game_id": sp.game_id, "competition": sp.competition, "year": sp.year, "season": sp.season, "source": sp.source,
        "family": "HANDICAP", "p_side": np.where(home, sp.p_cover_home, 1 - sp.p_cover_home),
        "p_home": sp.p_cover_home, "y_home": np.where(res == 0, np.nan, (res > 0).astype(float)),
        "y_side": np.where(res == 0, np.nan, np.where(home, res > 0, res < 0).astype(float)),
        "dec": np.where(home, sp.dec_home_spread, sp.dec_away_spread), "price_assumed": sp.spread_price_assumed,
        "mc_p_home": sp.mc_cover_home}))
    tt = g.loc[g.total.notna() & g.p_over.notna()]
    res = tt.tot_pts - tt.total
    over = tt.p_over > 0.5
    rows.append(pd.DataFrame({
        "game_id": tt.game_id, "competition": tt.competition, "year": tt.year, "season": tt.season, "source": tt.source,
        "family": "TOTAL", "p_side": np.where(over, tt.p_over, 1 - tt.p_over),
        "p_home": tt.p_over, "y_home": np.where(res == 0, np.nan, (res > 0).astype(float)),
        "y_side": np.where(res == 0, np.nan, np.where(over, res > 0, res < 0).astype(float)),
        "dec": np.where(over, tt.dec_over, tt.dec_under), "price_assumed": tt.total_price_assumed,
        "mc_p_home": tt.mc_over}))
    b = pd.concat(rows, ignore_index=True)
    b["dec"] = b.dec.fillna(1 + 100 / 110)       # -110 where the source carries no spread/total price
    b["push"] = b.y_side.isna()
    b["ret"] = np.where(b.push, 0.0, np.where(b.y_side == 1, b.dec - 1, -1.0))
    return b


def ml_bets(g):
    m = g.loc[g.ml_home.notna() & g.ml_away.notna() & (g.margin != 0)].copy()
    dh, da = m.ml_home.map(american_to_dec), m.ml_away.map(american_to_dec)
    m["mkt_p_home"] = (1 / dh) / (1 / dh + 1 / da)
    m["overround"] = 1 / dh + 1 / da - 1
    m["y_home"] = (m.margin > 0).astype(float)
    edge_h = m.p_home_win - m.mkt_p_home
    home = edge_h > 0
    m["edge"] = edge_h.abs()
    m["dec"] = np.where(home, dh, da)
    m["y_side"] = np.where(home, m.y_home, 1 - m.y_home)
    m["ret"] = np.where(m.y_side == 1, m.dec - 1, -1.0)
    m["family"] = "WINNER"
    return m


def test(B=20000):
    RES.mkdir(exist_ok=True)
    sbr, kyle, espn = parse_sbr(), parse_kyle(), parse_espn()
    lines = pd.concat([x for x in (sbr, kyle, espn) if len(x)], ignore_index=True)
    lines = clean(lines)
    lines.to_parquet(CL / "lines_parsed.parquet", index=False)
    o = model_games()
    J, alias_tab = join(lines, o)
    alias_tab.to_csv(CL / "ncaa_alias_derived.csv", index=False)
    # source precedence per game
    pr = {"SBR": 0, "ESPN": 1, "KYLE": 2}
    J["prec"] = J.source.map(pr)
    Jall = J.copy()
    J = J.sort_values(["game_id", "prec"]).drop_duplicates("game_id")
    g, draws = model_probs(o, J)
    g.to_parquet(CL / "joined_games.parquet", index=False)     # private: has closing prices
    rng = np.random.default_rng(SEED)
    summ = []

    def add(section, **kw):
        summ.append({"section": section, **kw})

    # ---- match rates by competition-season (source games in the test window -> matched to a model fold prediction)
    lines["d"] = lines.date
    win = lines.loc[lines.source.ne("ESPN") & (lines.date >= FIRST) & (lines.date <= LAST)].copy()
    win = pd.concat([win, lines.loc[lines.source.eq("ESPN")]])
    matched_keys = set(zip(Jall.source, Jall.src_file, Jall.home_src, Jall.away_src, Jall.date.fillna("")))
    win["matched"] = [k in matched_keys for k in zip(win.source, win.src_file, win.home_src, win.away_src, win.date.fillna(""))]
    if "game_id" in win:
        esp_ids = set(Jall.loc[Jall.source.eq("ESPN"), "game_id"])
        e = win.source.eq("ESPN")
        win.loc[e, "matched"] = win.loc[e, "game_id"].isin(esp_ids)
    for (src, comp, f), h in win.groupby(["source", "competition", "src_file"]):
        add("match_rate", source=src, competition=comp, season_file=f, n_source_games=len(h),
            n_matched=int(h.matched.sum()), match_rate=h.matched.mean())
    # model games covered
    o["yr"] = o.date.str[:4]
    cov = o.assign(has_line=o.game_id.isin(J.game_id))
    for (comp, s), h in cov.groupby(["competition", "season"]):
        add("model_games_with_closing_line", competition=comp, season=int(s), n_model_games=len(h),
            n_with_line=int(h.has_line.sum()), share=h.has_line.mean())
    # cross-source agreement on overlapping games
    ov = Jall.pivot_table(index="game_id", columns="source", values=["spread_home", "total"], aggfunc="first")
    for a, b in (("SBR", "KYLE"), ("ESPN", "KYLE"), ("SBR", "ESPN")):
        if ("spread_home", a) in ov and ("spread_home", b) in ov:
            x = ov.dropna(subset=[("spread_home", a), ("spread_home", b)])
            if len(x):
                ds = (x[("spread_home", a)] - x[("spread_home", b)]).abs()
                dt = (x[("total", a)] - x[("total", b)]).abs()
                res_ = o.set_index("game_id").reindex(x.index)
                mg, tp = res_.hs - res_.as_, res_.hs + res_.as_
                add("source_agreement", source=f"{a} vs {b}", n=len(x), spread_exact=(ds == 0).mean(),
                    spread_within_1=(ds <= 1).mean(), total_exact=(dt == 0).mean(), total_within_1=(dt <= 1).mean(),
                    spread_sign_agree=(np.sign(x[("spread_home", a)]) == np.sign(x[("spread_home", b)])).mean(),
                    margin_mae_first=(mg + x[("spread_home", a)]).abs().mean(),
                    margin_mae_second=(mg + x[("spread_home", b)]).abs().mean(),
                    total_mae_first=(tp - x[("total", a)]).abs().mean(),
                    total_mae_second=(tp - x[("total", b)]).abs().mean())
    for (src, comp), h in lines.groupby(["source", "competition"]):
        add("spreads_dropped_by_moneyline_check", source=src, competition=comp, n=len(h),
            n_dropped=int(h.spread_dropped.sum()))
    # result check: source score vs model table score
    sc = g.loc[g.home_pts_src.notna()]
    add("score_check", n=len(sc), both_scores_equal=((sc.home_pts_src == sc.hs) & (sc.away_pts_src == sc.as_)).mean())

    # ---- closing line as a forecast vs the model (MAE), same games
    for comp_lab, h in [("all", g)] + list(g.groupby("competition")):
        s = h.loc[h.spread_home.notna()]
        t = h.loc[h.total.notna()]
        em_mkt, em_mod = (s.margin + s.spread_home).abs(), (s.margin - s.gbm_m).abs()
        et_mkt, et_mod = (t.tot_pts - t.total).abs(), (t.tot_pts - t.gbm_t).abs()
        # does the model add anything to the line? OLS of (result - line) on (model - line), game-level
        def slope(res, dif):
            X = np.column_stack([np.ones(len(dif)), dif])
            beta, *_ = np.linalg.lstsq(X, res, rcond=None)
            e = res - X @ beta
            cov_ = np.linalg.inv(X.T @ X) * (e @ e) / max(len(e) - 2, 1)
            return beta[1], math.sqrt(cov_[1, 1])
        bm, sem = slope((s.margin + s.spread_home).to_numpy(float), (s.gbm_m + s.spread_home).to_numpy(float)) if len(s) > 10 else (np.nan, np.nan)
        bt, set_ = slope((t.tot_pts - t.total).to_numpy(float), (t.gbm_t - t.total).to_numpy(float)) if len(t) > 10 else (np.nan, np.nan)
        add("mae_vs_closing", competition=comp_lab, n_spread=len(s), margin_mae_closing=em_mkt.mean(),
            margin_mae_model=em_mod.mean(), margin_rmse_closing=np.sqrt(((s.margin + s.spread_home) ** 2).mean()),
            margin_rmse_model=np.sqrt(((s.margin - s.gbm_m) ** 2).mean()),
            mean_abs_model_minus_line_margin=(s.gbm_m + s.spread_home).abs().mean(),
            n_total=len(t), total_mae_closing=et_mkt.mean(), total_mae_model=et_mod.mean(),
            total_rmse_closing=np.sqrt(((t.tot_pts - t.total) ** 2).mean()),
            total_rmse_model=np.sqrt(((t.tot_pts - t.gbm_t) ** 2).mean()),
            mean_abs_model_minus_line_total=(t.gbm_t - t.total).abs().mean(),
            slope_margin_resid_on_model_minus_line=bm, slope_margin_se=sem,
            slope_total_resid_on_model_minus_line=bt, slope_total_se=set_)

    # ---- market's own calibration (reference)
    for comp_lab, h in [("all", g)] + list(g.groupby("competition")):
        s = h.loc[h.spread_home.notna() & ((h.margin + h.spread_home) != 0)]
        t = h.loc[h.total.notna() & ((h.tot_pts - h.total) != 0)]
        add("market_reference", competition=comp_lab, n_spread=len(s), home_cover_rate=((s.margin + s.spread_home) > 0).mean(),
            fav_cover_rate=(np.where(s.spread_home < 0, (s.margin + s.spread_home) > 0, (s.margin + s.spread_home) < 0))[s.spread_home != 0].mean(),
            n_total=len(t), over_rate=((t.tot_pts - t.total) > 0).mean())
    mlb = ml_bets(g)
    for comp_lab, h in [("all", mlb)] + list(mlb.groupby("competition")):
        if not len(h):
            continue
        ll = lambda p, y: float(-(y * np.log(np.clip(p, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1 - 1e-6))).mean())
        add("winner_forecast", competition=comp_lab, n=len(h), brier_market_novig=((h.mkt_p_home - h.y_home) ** 2).mean(),
            brier_model=((h.p_home_win - h.y_home) ** 2).mean(), logloss_market_novig=ll(h.mkt_p_home, h.y_home),
            logloss_model=ll(h.p_home_win, h.y_home), mean_overround=h.overround.mean())
        dec = np.minimum((h.mkt_p_home * 10).astype(int), 9)
        for d_, v in h.groupby(dec):
            add("market_calibration_winner", competition=comp_lab, decile=int(d_), n=len(v),
                mean_p_market=v.mkt_p_home.mean(), observed=v.y_home.mean(), mean_p_model=v.p_home_win.mean())

    # ---- the test table: hit rate of the model's side, Brier, flat-stake return at closing price
    bt_ = bets(g)
    out = []
    groups = [("all", "all", bt_)] + [(c, "all", h) for c, h in bt_.groupby("competition")] + \
             [("all", f, h) for f, h in bt_.groupby("family")] + \
             [(c, f, h) for (c, f), h in bt_.groupby(["competition", "family"])] + \
             [(c + " | " + s, f, h) for (c, f, s), h in bt_.groupby(["competition", "family", "source"])]
    for comp_lab, fam, h in groups:
        d = h.loc[~h.push]
        brier = float(((d.p_home - d.y_home) ** 2).mean()) if len(d) else np.nan
        for thr in (0.0, 0.03, 0.05, 0.08):
            s = h.loc[(h.p_side - 0.5) >= thr] if thr > 0 else h.loc[h.p_side > 0.5]
            sd = s.loc[~s.push]
            k, n = int(sd.y_side.sum()), len(sd)
            lo, hi = wilson(k, n)
            blo, bhi, _ = boot_mean(sd.y_side.to_numpy(float), sd.game_id.to_numpy(), B, rng)
            rlo, rhi, _ = boot_mean(s.ret.to_numpy(float), s.game_id.to_numpy(), B, rng)
            out.append({"competition": comp_lab, "family": fam, "threshold": thr, "bets": len(s), "decided": n,
                        "pushes": int(s.push.sum()), "wins": k, "hit_rate": k / n if n else np.nan,
                        "wilson_lo": lo, "wilson_hi": hi, "boot_hit_lo": blo, "boot_hit_hi": bhi,
                        "break_even": BREAK_EVEN, "lower_bound_above_break_even": bool(lo > BREAK_EVEN) if n else False,
                        "return_per_bet": s.ret.mean() if len(s) else np.nan, "return_boot_lo": rlo, "return_boot_hi": rhi,
                        "share_price_assumed_-110": s.price_assumed.mean() if len(s) else np.nan,
                        "brier_model": brier if thr == 0 else np.nan, "brier_coin": 0.25 if thr == 0 else np.nan,
                        "n_games": h.game_id.nunique() if thr == 0 else np.nan,
                        "first_date_year": int(h.year.min()), "last_date_year": int(h.year.max())})
    # moneyline at closing prices (bet the side whose model probability beats the no-vig market probability)
    for comp_lab, h in [("all", mlb)] + list(mlb.groupby("competition")):
        for thr in (0.0, 0.03, 0.05, 0.08):
            s = h.loc[h.edge > thr] if thr == 0 else h.loc[h.edge >= thr]
            k, n = int(s.y_side.sum()), len(s)
            rlo, rhi, _ = boot_mean(s.ret.to_numpy(float), s.game_id.to_numpy(), B, rng)
            lo, hi = wilson(k, n)
            out.append({"competition": comp_lab, "family": "WINNER (edge vs no-vig close)", "threshold": thr, "bets": n,
                        "decided": n, "pushes": 0, "wins": k, "hit_rate": k / n if n else np.nan, "wilson_lo": lo,
                        "wilson_hi": hi, "break_even": float((1 / s.dec).mean()) if n else np.nan,
                        "lower_bound_above_break_even": False,
                        "return_per_bet": s.ret.mean() if n else np.nan, "return_boot_lo": rlo, "return_boot_hi": rhi,
                        "share_price_assumed_-110": 0.0, "n_games": n,
                        "first_date_year": int(h.year.min()), "last_date_year": int(h.year.max())})
    res = pd.DataFrame(out)
    res.to_csv(RES / "closing_line_test.csv", index=False, float_format="%.4f")
    # Monte Carlo agreement and draws
    d = bt_.dropna(subset=["mc_p_home"])
    add("monte_carlo", draws=int(draws), draws_per_game_family=2000, games=int(g.game_id.nunique()),
        mean_abs_diff_exact_vs_mc=float((d.p_home - d.mc_p_home).abs().mean()), bootstrap_resamples=B)
    add("sources", note="SBR=sportsbookreviewsonline archive (closing spread/total, -110 assumed; closing ML); "
        "KYLE=GitHub mirror kyleskom/NBA-Machine-Learning-Sports-Betting OddsData.sqlite (workaround; SBR scoreboard "
        "FanDuel lines, -110 assumed); ESPN=site.api.espn.com pickcenter DraftKings close with prices; "
        "aussportsbetting.com blocked by Cloudflare challenge (not used)")
    summ_df = pd.DataFrame(summ)
    summ_df.to_csv(RES / "closing_line_summary.csv", index=False, float_format="%.4f")
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    print(res.loc[res.threshold.eq(0) | res.competition.eq("all")].round(4).to_string())
    print(summ_df.loc[summ_df.section.isin(["mae_vs_closing", "winner_forecast", "monte_carlo", "source_agreement",
                                            "score_check"])].dropna(axis=1, how="all").round(4).to_string())
    return res, summ_df


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("download", "all"):
        download()
    if cmd in ("test", "all"):
        test()
