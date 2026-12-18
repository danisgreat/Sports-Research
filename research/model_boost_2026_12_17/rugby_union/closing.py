"""Closing-line test for the rugby union model (evaluation only; nothing here changes the model or its results).

    python3 closing.py download   # fetch the public closing-odds files (cached, >= 1.5 s apart, receipts kept)
    python3 closing.py test       # join to the walk-forward fold predictions and write the results tables
    python3 closing.py            # both

Owner decision (18 Dec 2026): historical closing lines and prices may be downloaded and stored for EVALUATION only.
They never enter the model, its priors or its selection; the model, its parameters and validate.py's results were
fixed before this file was written. Raw price files and the per-game joined table stay private in
~/sports_private_data/model_boost_2026_12_17/rugby_union/closing/. The repository gets only aggregate tables:
results/closing_line_test.csv (hit rates, Brier, returns by family/competition/period) and
results/closing_line_summary.csv (headline numbers, line-vs-model MAE, market calibration, match report).

Sources (what was tried is listed in REPORT.md):
* MAIN: Kaggle dataset archangel0x01/rugby-results-closing-odds-and-match-stats (MIT licence, updated 2026-10-22;
  public download, no login): per game, per bookmaker, the closing price of every handicap ("spread", home line) and
  total line offered, plus 1x2. Labelled source_type=workaround (a public aggregation of bookmaker closing prices;
  the original bookmakers publish no archive).
* CROSS-CHECK: GitHub kieranbd/superrugby-predictor @ 0a24c8f, data/original_dataset.csv, a labelled public mirror of
  aussportsbetting.com's Super Rugby workbook (Pinnacle closing lines/prices to 1 Apr 2018, bet365 after) for
  2009 - Feb 2019. aussportsbetting.com itself answers with a Cloudflare bot challenge (HTTP 403) and was not used.

"Closing line" from the main source, per game and market:
* only lines still active at the start (line_active != False) with both prices > 1;
* each bookmaker's main line = its line whose no-vig probability is closest to 0.5;
* the consensus closing line = the most common main line across bookmakers (ties: the one nearer the median);
* closing price = the mean decimal price over bookmakers quoting that exact line (also the best price, as an optimistic
  sensitivity); market probability = mean no-vig probability at that line.
Model probability: the walk-forward fold point predictions (fold_predictions.npz written by validate.py: team state
from earlier games, ridge refitted each 1 January on earlier games) pushed through the outcome distribution fitted on
EARLIER years' out-of-time predictions only (validate.dist_by_year). If a fold prediction is missing for a matched
game, the model's own walk-forward code (model.predict_points) is re-run and its out-of-time output used.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]))
import model as M  # noqa: E402

PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/rugby_union"
CL = PRIV / "closing"
RAW = CL / "raw"
KAG = RAW / "kaggle_archangel0x01_rugby"
ASB = RAW / "gh_kieranbd_superrugby"
SAMPLE = RAW / "kaggle_world_rugby_sample"
RES = HERE / "results"
TEST_YEARS = range(2016, 2027)
BREAK_EVEN = 0.5238
THRESHOLDS = (0.0, 0.03, 0.05, 0.08)
B_BOOT = 20000

KAGGLE = "https://www.kaggle.com/api/v1/datasets/download/archangel0x01/rugby-results-closing-odds-and-match-stats/"
ASB_URL = ("https://raw.githubusercontent.com/kieranbd/superrugby-predictor/0a24c8f689159d7ee7ba55a39e820948b3e21fee/"
           "data/original_dataset.csv")
SAMPLE_URL = ("https://www.kaggle.com/api/v1/datasets/download/oliviersportsdata/sample-world-rugby-master/"
              "Sample_World_Rugby.csv")
DOWNLOADS = [(KAGGLE + f, KAG / f) for f in ("games.parquet", "closing_odds.parquet", "data_dictionary.csv")]
DOWNLOADS += [(ASB_URL, ASB / "data/original_dataset.csv"), (SAMPLE_URL, SAMPLE / "Sample_World_Rugby.csv")]

# ------------------------------------------------------------------------------------------- explicit alias tables
# Kaggle (and aussportsbetting) team name -> the display name used in games.csv. Names not listed must match a
# games.csv display name exactly after lower-casing and removing non-alphanumerics; anything else stays unmatched.
TEAM_ALIAS = {
    # Top 14 / Pro D2
    "Stade Rochelais": "La Rochelle", "RC Toulonnais": "Toulon", "Montpellier": "Montpellier Herault",
    "Clermont": "Clermont Auvergne", "Grenoble FC": "Grenoble", "CA Brive": "Brive", "Section Paloise": "Pau",
    "US Oyonnax": "Oyonnax", "Aviron Bayonnais": "Bayonne", "USA Perpignan": "Perpignan", "Beziers": "Béziers",
    "Provence Rugby": "Provence", "US Dax": "Dax", "Rouen Normandie": "Rouen",
    "CS Bourgoin-Jallieu": "Bourgoin", "Chambery": "Chambéry",
    # clubs whose games.csv display name differs between Top 14 and Pro D2 rows (all names listed are unioned)
    "Montauban": ("Montauban", "US Montauban", "Monbautan"), "Biarritz Olympique": ("Biarritz Olympique", "Biarritz"),
    "Aurillac": ("Aurillac", "Stade Aurillacois"), "Angouleme": ("Soyaux Angoulême", "Soyaux-Angoulême"),
    # Premiership / URC / European cups
    "Bath": "Bath Rugby", "Gloucester": "Gloucester Rugby", "Bristol": "Bristol Rugby",
    "Newcastle Red Bulls": "Newcastle Falcons", "Cardiff Rugby": "Cardiff Blues", "Benetton": "Benetton Treviso",
    "Enisey": "RC Enisei", "Krasny Yar Krasnoyarsk": "Krasny Yar", "Cammi Calvisano": "Calvisano",
    "SCM Timisoara": "Timisoara Saracens",
    # Super Rugby (Kaggle and aussportsbetting short names)
    "Reds": "Queensland Reds", "Waratahs": "New South Wales Waratahs", "Rebels": "Melbourne Rebels",
    "Force": "Western Force", "Kings": "Southern Kings",
    # Japan Top League / League One
    "Spears Kubota": "Kubota Spears", "Wild Knights": "Saitama Wild Knights", "Kobe Steel": "Kobe Steelers",
    "Canon Eagles": "Yokohama Eagles", "Black Rams": "Black Rams Tokyo", "Mitsubishi Dynaboars": "Sagamihara DynaBoars",
    "Honda HEAT": "Mie Heat", "Green Rockets": "Green Rockets Tokatsu", "Kintetsu Liners": "Hanazono Liners",
    "Shining A.": "Urayasu D-Rocks", "Munakata Sanix": "Munakata Sanix Blues", "Red Hurricanes": "Red Hurricanes Osaka",
    "Toyota Industries": "Toyota Industries Shuttles Aichi", "Red Sparks": "Coca-Cola Red Sparks",
    "Shimizu": "Shimizu Koto Blue Sharks",
    # internationals
    "USA": "United States of America", "Maori All Blacks": "New Zealand Maori",
}
# Not mapped on purpose (no counterpart in games.csv): women's sides (" W"), A/B sides, Barbarians, Tarbes, Randwick,
# North/South Island. Their games are reported as unmatched.

# Kaggle competition label -> games.csv competition (used only for reporting and as a tie-break)
COMP_ALIAS = {
    "Aviva Premiership Rugby": "Premiership", "Premiership Rugby": "Premiership", "Prem Rugby": "Premiership",
    "United Rugby Championship": "United Rugby Championship", "Pro 12": "United Rugby Championship",
    "Guinness Pro12": "United Rugby Championship", "Guinness Pro14": "United Rugby Championship",
    "Magners League": "United Rugby Championship", "European Rugby Champions Cup": "Champions Cup",
    "Heineken Cup": "Champions Cup", "Challenge Cup": "Challenge Cup", "European Rugby Challenge Cup": "Challenge Cup",
    "Top 14": "Top 14", "French Top 14": "Top 14", "Pro D2": "Pro D2", "Super Rugby": "Super Rugby",
    "Super Rugby Pacific": "Super Rugby", "League One": "Japan League One", "Top League": "Japan League One",
    "Mitre 10 Cup": "NPC", "ITM Cup": "NPC", "Bunnings NPC": "NPC", "NPC": "NPC", "Six Nations": "Six Nations",
    "World Cup": "Rugby World Cup", "Rugby Championship": "The Rugby Championship",
    "Tri Nations": "The Rugby Championship", "Friendly International": "Tests",
}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


# ---------------------------------------------------------------------------------------------------- download
def download():
    rec = []
    for url, dest in DOWNLOADS:
        dest.parent.mkdir(parents=True, exist_ok=True)
        status = "cached"
        if not dest.exists() or dest.stat().st_size == 0:
            req = urllib.request.Request(url, headers={"User-Agent": "research-client/1.0"})
            with urllib.request.urlopen(req, timeout=300) as r:
                dest.write_bytes(r.read())
            status = "fetched"
            time.sleep(1.5)
        b = dest.read_bytes()
        rec.append(dict(url=url, file=str(dest.relative_to(CL)), bytes=len(b), sha256=hashlib.sha256(b).hexdigest(),
                        status=status, at_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        source_type="workaround (public aggregation/mirror of bookmaker closing prices)"))
    pd.DataFrame(rec).to_csv(CL / "receipts.csv", index=False)
    print(pd.DataFrame(rec)[["file", "bytes", "status"]].to_string(index=False))


# ------------------------------------------------------------------------------------------- consensus closing lines
def _consensus(df, side_a, side_b, key):
    """df rows: game_id, bookmaker, line, price a, price b. Returns one row per game with the consensus line."""
    df = df[(df[side_a] > 1) & (df[side_b] > 1) & df.line.notna()].copy()
    ia, ib = 1 / df[side_a], 1 / df[side_b]
    df["pnv"] = ia / (ia + ib)
    df["dist"] = (df.pnv - 0.5).abs()
    main = df.sort_values(["game_id", "bookmaker", "dist", "line"]).groupby(["game_id", "bookmaker"]).head(1)
    cnt = main.groupby(["game_id", "line"]).size().rename("nb").reset_index()
    med = main.groupby("game_id").line.median().rename("med")
    cnt = cnt.join(med, on="game_id")
    cnt["mx"] = cnt.groupby("game_id").nb.transform("max")
    cnt = cnt[cnt.nb.eq(cnt.mx)].assign(dm=lambda t: (t.line - t.med).abs()).sort_values(["game_id", "dm", "line"])
    L = cnt.groupby("game_id").head(1)[["game_id", "line"]]
    at = df.merge(L, on=["game_id", "line"])
    agg = at.groupby("game_id").agg(**{f"{key}_line": ("line", "first"), f"{key}_books_at_line": ("bookmaker", "nunique"),
                                       f"{key}_avg_a": (side_a, "mean"), f"{key}_avg_b": (side_b, "mean"),
                                       f"{key}_best_a": (side_a, "max"), f"{key}_best_b": (side_b, "max"),
                                       f"{key}_pmkt_a": ("pnv", "mean")})
    agg[f"{key}_books"] = main.groupby("game_id").bookmaker.nunique()
    return agg.reset_index()


def market_table():
    g = pd.read_parquet(KAG / "games.parquet")
    c = pd.read_parquet(KAG / "closing_odds.parquet")
    g = g[g.sport.eq("union")].copy()
    c = c[c.game_id.isin(g.game_id) & c.line_active.ne(False).fillna(True)]
    sp = _consensus(c[c.market.eq("spread")], "home_odds", "away_odds", "spread")
    to = _consensus(c[c.market.eq("total")], "over_odds", "under_odds", "total")
    x = c[c.market.eq("1x2") & (c.home_odds > 1) & (c.away_odds > 1) & (c.draw_odds > 1)].copy()
    s = 1 / x.home_odds + 1 / x.draw_odds + 1 / x.away_odds
    x["ph"], x["pd"] = (1 / x.home_odds) / s, (1 / x.draw_odds) / s
    h2h = x.groupby("game_id").agg(h2h_p_home=("ph", "mean"), h2h_p_draw=("pd", "mean"),
                                   h2h_books=("bookmaker", "nunique")).reset_index()
    g = g.merge(sp, on="game_id", how="left").merge(to, on="game_id", how="left").merge(h2h, on="game_id", how="left")
    return g[g.spread_line.notna() | g.total_line.notna() | g.h2h_p_home.notna()].reset_index(drop=True)


def asb_table():
    a = pd.read_csv(ASB / "data/original_dataset.csv", header=1)
    a = a[a.Date.notna() & a["Home Team"].notna()].copy()
    a["date"] = pd.to_datetime(a.Date, format="%d-%b-%y").dt.strftime("%Y-%m-%d")
    out = pd.DataFrame(dict(game_id="asb" + a.index.astype(str), competition="Super Rugby", date=a.date,
                            home_team=a["Home Team"], away_team=a["Away Team"], home_score=a["Home Score"],
                            away_score=a["Away Score"],
                            spread_line=pd.to_numeric(a["Home Line Close"], errors="coerce"),
                            spread_avg_a=pd.to_numeric(a["Home Line Odds Close"], errors="coerce"),
                            spread_avg_b=pd.to_numeric(a["Away Line Odds Close"], errors="coerce"),
                            total_line=pd.to_numeric(a["Total Score Close"], errors="coerce"),
                            total_avg_a=pd.to_numeric(a["Total Score Over Close"], errors="coerce"),
                            total_avg_b=pd.to_numeric(a["Total Score Under Close"], errors="coerce")))
    for k in ("spread", "total"):
        out[f"{k}_best_a"], out[f"{k}_best_b"] = out[f"{k}_avg_a"], out[f"{k}_avg_b"]
        ia, ib = 1 / out[f"{k}_avg_a"], 1 / out[f"{k}_avg_b"]
        out[f"{k}_pmkt_a"] = ia / (ia + ib)
        out[f"{k}_books"] = out[f"{k}_books_at_line"] = 1
    return out[out.spread_line.notna() | out.total_line.notna()].reset_index(drop=True)


# ------------------------------------------------------------------------------------------------------ matching
def our_games():
    """All rows of games.csv (for diagnostics) plus the fit table with fold predictions attached."""
    allg = pd.read_csv(PRIV / "games.csv", low_memory=False, dtype={"home_id": str, "away_id": str, "league_id": str})
    d = M.load_games()
    f = np.load(PRIV / "fold_predictions.npz")
    if len(f["pm"]) != len(d):
        raise SystemExit("fold_predictions.npz does not line up with games.csv; re-run validate.py first")
    d["pm"], d["pt"], d["test"] = f["pm"], f["pt"], f["test"]
    return allg, d


def name_keys(d):
    """games.csv display name -> set of team keys (15s lane)."""
    out = {}
    for s in ("home", "away"):
        for n, k in zip(d[s], d[s + "_key"]):
            if k.startswith("15s:"):
                out.setdefault(norm(n), set()).add(k)
    return out


def join(mk, d, allg):
    nk = name_keys(d)
    allnames = {norm(n) for n in pd.concat([allg.home, allg.away]).dropna()}
    d15 = d[d.lane.eq("15s")]
    by_day = {}
    for i, (day, hk, ak) in enumerate(zip(d15.day, d15.home_key, d15.away_key)):
        by_day.setdefault(day, []).append((d15.index[i], hk, ak))

    def keys_of(n):
        al = TEAM_ALIAS.get(n, n)
        al = al if isinstance(al, tuple) else (al,)
        return set().union(*[nk.get(norm(a), set()) for a in al]), [norm(a) for a in al]
    rows = []
    for r in mk.itertuples(index=False):
        hk, hn = keys_of(r.home_team)
        ak, an = keys_of(r.away_team)
        day = pd.Timestamp(r.date).toordinal()
        best = None
        if hk and ak:
            for dd in (0, -1, 1):
                for ix, h, a in by_day.get(day + dd, []):
                    if h in hk and a in ak:
                        best = (ix, False, dd)
                    elif h in ak and a in hk:
                        best = (ix, True, dd)
                    if best:
                        break
                if best:
                    break
        if best:
            why = "matched"
        elif not (hk and ak):
            why = ("team not in fit table" if (set(hn) & allnames and set(an) & allnames) else "team name unknown")
        else:
            why = "no fit-table game within 1 day"
        rows.append(dict(game_id=r.game_id, ix=best[0] if best else -1, flipped=best[1] if best else False,
                         day_diff=best[2] if best else np.nan, why=why))
    j = pd.DataFrame(rows)
    # a fit-table game may be claimed twice (duplicate listings): keep the first
    dup = j.ix.ge(0) & j.duplicated("ix")
    j.loc[dup, ["ix", "why"]] = [-1, "duplicate listing"]
    return mk.merge(j, on="game_id")


# -------------------------------------------------------------------------------------------------- statistics
def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (c - h, c + h)


def oriented(x):
    """Express every market from games.csv's home perspective (flip when the source lists the teams the other way)."""
    f = x.flipped.to_numpy()
    x = x.copy()
    x["L"] = np.where(f, -x.spread_line, x.spread_line)            # games.csv home's handicap
    for k in ("avg", "best"):
        a, b = x[f"spread_{k}_a"].copy(), x[f"spread_{k}_b"].copy()
        x[f"sp_{k}_home"], x[f"sp_{k}_away"] = np.where(f, b, a), np.where(f, a, b)
    x["sp_pmkt_home"] = np.where(f, 1 - x.spread_pmkt_a, x.spread_pmkt_a)
    if "h2h_p_home" in x:
        x["h2h_ph"] = np.where(f, 1 - x.h2h_p_home - x.h2h_p_draw, x.h2h_p_home)
    return x


def model_probs(x, d):
    """P(home covers), P(push) on the handicap; P(over), P(push) on the total, from the out-of-time distributions."""
    import validate as V
    pm, pt = d.pm.to_numpy(float), d.pt.to_numpy(float)
    miss = x.ix.map(lambda i: not np.isfinite(pm[i]) or not np.isfinite(pt[i]))
    if miss.any():   # re-run the model's own walk-forward code (out of time by construction) for missing folds
        P = json.loads((HERE / "params/config.json").read_text())
        pm2, pt2, _ = M.predict_points(d, P)
        pm = np.where(np.isfinite(pm), pm, pm2)
        pt = np.where(np.isfinite(pt), pt, pt2)
    x["refit_needed"] = miss.to_numpy()
    comp = (d.lane + "/" + d.competition).to_numpy()
    years = sorted(set(x.year))
    dists = V.dist_by_year(d, pm, pt, years)
    for c in ("p_home_cover", "p_sp_push", "p_over", "p_to_push", "pm", "pt", "p_home_win"):
        x[c] = np.nan
    for yr in years:
        k = (x.year == yr).to_numpy()
        ix = x.ix.to_numpy()[k]
        fm, ft = M.pmfs(dists[yr], pm[ix], pt[ix], comp[ix])
        L = x.L.to_numpy()[k]
        T = x.total_line.to_numpy()[k]
        a, b = M.prob_over(fm, M.MGRID, np.nan_to_num(-L))
        x.loc[k, "p_home_cover"], x.loc[k, "p_sp_push"] = np.where(np.isfinite(L), a, np.nan), np.where(np.isfinite(L), b, np.nan)
        a, b = M.prob_over(ft, M.TGRID, np.nan_to_num(T))
        x.loc[k, "p_over"], x.loc[k, "p_to_push"] = np.where(np.isfinite(T), a, np.nan), np.where(np.isfinite(T), b, np.nan)
        pw, pz = M.prob_over(fm, M.MGRID, 0.0)
        x.loc[k, "p_home_win"] = pw
        x.loc[k, "pm"], x.loc[k, "pt"] = pm[ix], pt[ix]
    return x


def bets(x):
    """One row per (game, family) with the model's side, its decided probability, result and prices."""
    m, t = x.margin.to_numpy(float), x.total.to_numpy(float)
    out = []
    # handicap
    k = x.L.notna() & x.p_home_cover.notna()
    s = x[k]
    pdec = s.p_home_cover / (1 - s.p_sp_push).clip(lower=1e-9)
    home = pdec >= 0.5
    cov = s.margin + s.L
    res = np.where(cov == 0, np.nan, np.where(home, cov > 0, cov < 0).astype(float))
    out.append(pd.DataFrame(dict(game=s.ix, family="HANDICAP", year=s.year, competition=s.comp, p_side=np.where(home, pdec, 1 - pdec),
                                 y=res, price_avg=np.where(home, s.sp_avg_home, s.sp_avg_away),
                                 price_best=np.where(home, s.sp_best_home, s.sp_best_away),
                                 p_mkt_side=np.where(home, s.sp_pmkt_home, 1 - s.sp_pmkt_home),
                                 p_mkt_home=s.sp_pmkt_home, y_home=np.where(cov == 0, np.nan, (cov > 0).astype(float)),
                                 p_model_home=pdec, books=s.spread_books)))
    k = x.total_line.notna() & x.p_over.notna()
    s = x[k]
    pdec = s.p_over / (1 - s.p_to_push).clip(lower=1e-9)
    over = pdec >= 0.5
    dv = s.total - s.total_line
    res = np.where(dv == 0, np.nan, np.where(over, dv > 0, dv < 0).astype(float))
    out.append(pd.DataFrame(dict(game=s.ix, family="TOTAL", year=s.year, competition=s.comp, p_side=np.where(over, pdec, 1 - pdec),
                                 y=res, price_avg=np.where(over, s.total_avg_a, s.total_avg_b),
                                 price_best=np.where(over, s.total_best_a, s.total_best_b),
                                 p_mkt_side=np.where(over, s.total_pmkt_a, 1 - s.total_pmkt_a),
                                 p_mkt_home=s.total_pmkt_a, y_home=np.where(dv == 0, np.nan, (dv > 0).astype(float)),
                                 p_model_home=pdec, books=s.total_books)))
    return pd.concat(out, ignore_index=True)


def block(b, rng, label):
    """Hit rates at edge thresholds (Wilson), Brier, flat-stake returns with a game bootstrap."""
    rows = []
    dec = b[b.y.notna()]
    base = dict(label=label, games=int(b.game.nunique()), pushes=int(b.y.isna().sum()),
                brier_model=float(((dec.p_model_home - dec.y_home) ** 2).mean()) if len(dec) else np.nan,
                brier_coinflip=0.25,
                brier_market=float(((dec.p_mkt_home - dec.y_home) ** 2).mean()) if len(dec) else np.nan)
    draws = 0
    for thr in THRESHOLDS:
        k = (b.p_side - 0.5).abs() >= thr
        s = b[k]
        sd = s[s.y.notna()]
        n, w = len(sd), int(sd.y.sum())
        lo, hi = wilson(w, n)
        r = dict(base, edge_ge=thr, bets=len(s), decided=n, wins=w, hit=w / n if n else np.nan, wilson_lo=lo, wilson_hi=hi,
                 break_even=BREAK_EVEN, beats_break_even="yes" if n and lo > BREAK_EVEN else "no")
        for pk in ("avg", "best"):
            sp = s[s[f"price_{pk}"].notna()]
            prof = np.where(sp.y.isna(), 0.0, np.where(sp.y == 1, sp[f"price_{pk}"] - 1, -1.0))
            r[f"roi_{pk}_price"] = float(prof.mean()) if len(sp) else np.nan
            r[f"priced_bets_{pk}"] = len(sp)
            if len(sp) >= 2:
                gsum = pd.Series(prof).groupby(sp.game.to_numpy()).agg(["sum", "count"])
                gs, gc = gsum["sum"].to_numpy(), gsum["count"].to_numpy(float)
                idx = rng.integers(0, len(gs), (B_BOOT, len(gs)))
                bs = gs[idx].sum(1) / gc[idx].sum(1)
                draws += idx.size
                r[f"roi_{pk}_lo"], r[f"roi_{pk}_hi"] = float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))
            else:
                r[f"roi_{pk}_lo"] = r[f"roi_{pk}_hi"] = np.nan
        r["mean_price_avg"] = float(s.price_avg.mean()) if len(s) else np.nan
        rows.append(r)
    return rows, draws


# ------------------------------------------------------------------------------------------------------- test
def prepare(mk, d, allg, source):
    j = join(mk, d, allg)
    j["source"] = source
    j["year"] = pd.to_datetime(j.date).dt.year
    j["comp_src"] = j.competition
    m = j[j.ix >= 0].copy()
    m["comp"] = d.competition.to_numpy()[m.ix]
    m["our_date"] = d.date.to_numpy()[m.ix]
    m["year"] = pd.to_datetime(m.our_date).dt.year
    m["margin"], m["total"] = d.margin.to_numpy(float)[m.ix], d.total.to_numpy(float)[m.ix]
    hs, as_ = d.home_score.to_numpy(float)[m.ix], d.away_score.to_numpy(float)[m.ix]
    src_h = np.where(m.flipped, m.away_score, m.home_score).astype(float)
    src_a = np.where(m.flipped, m.home_score, m.away_score).astype(float)
    m["score_agrees"] = (src_h == hs) & (src_a == as_)
    m = oriented(m)
    return j, m


def run_test():
    rng = np.random.default_rng(20261218)
    allg, d = our_games()
    mk = market_table()
    j, m = prepare(mk, d, allg, "kaggle_archangel0x01")
    win = m[m.year.isin(list(TEST_YEARS))].copy()
    win = model_probs(win, d)
    b = bets(win)
    b["period"] = np.where(b.year <= 2020, "2016-2020", "2021-2026")
    # second source: aussportsbetting mirror (Super Rugby, single-book closing line and price), 2016 - Feb 2019
    aj, am = prepare(asb_table(), d, allg, "asb_mirror")
    am = am[am.year.isin(list(TEST_YEARS))].copy()
    am["spread_books"] = am["total_books"] = 1
    am["h2h_p_home"] = np.nan
    am = model_probs(am, d)
    ab = bets(am)

    rows, draws = [], 0
    groups = [("ALL", b), ("2016-2020", b[b.period.eq("2016-2020")]), ("2021-2026", b[b.period.eq("2021-2026")])]
    groups += [(c, b[b.competition.eq(c)]) for c in sorted(b.competition.unique())]
    for fam in ("HANDICAP", "TOTAL", "BOTH"):
        for lab, g in groups:
            gg = g if fam == "BOTH" else g[g.family.eq(fam)]
            if len(gg) == 0:
                continue
            rr, dr = block(gg, rng, lab)
            draws += dr
            for r in rr:
                rows.append(dict(source="kaggle_archangel0x01 (consensus of up to 15 books)", family=fam, scope=lab, **r))
        g = ab if fam == "BOTH" else ab[ab.family.eq(fam)]
        if len(g):
            rr, dr = block(g, rng, "Super Rugby 2016-Feb 2019")
            draws += dr
            for r in rr:
                rows.append(dict(source="aussportsbetting mirror (Pinnacle to Apr 2018, then bet365)", family=fam,
                                 scope="Super Rugby 2016-2019", **r))
    test = pd.DataFrame(rows)
    test.to_csv(RES / "closing_line_test.csv", index=False, float_format="%.4f")

    # ---- summary: match report, line vs model MAE, market calibration, source agreement
    S = []
    add = lambda section, key, value, n=None, note="": S.append(dict(section=section, key=key, value=value, n=n, note=note))
    jw = j[pd.to_datetime(j.date).dt.year.isin(list(TEST_YEARS)) & (j.spread_line.notna() | j.total_line.notna())]
    add("match", "source games with a closing handicap or total, 2016-2026", len(jw))
    add("match", "matched to a games.csv fit-table game (date +-1 day, both teams)", int((jw.ix >= 0).sum()),
        note=f"match rate {(jw.ix >= 0).mean():.3f}")
    for why, n in jw.why.value_counts().items():
        add("match", f"status: {why}", int(n))
    add("match", "matched games whose source score equals games.csv's 80-minute score", int(win.score_agrees.sum()),
        n=len(win), note=f"{win.score_agrees.mean():.3f}")
    add("match", "matched games needing a walk-forward re-run (missing fold prediction)", int(win.refit_needed.sum()))
    add("match", "matched games scored (2016-2026, fold prediction present)", len(win))
    wl = win[win.L.notna() | win.total_line.notna()]
    for c, n in wl.comp.value_counts().items():
        add("matched_games_by_competition", c, int(n), note="games with a closing handicap or total, 2016-2026")
    # unmatched by source competition-season
    um = jw.assign(season=jw.season.astype(str)).groupby(["competition", "season"]).agg(
        games=("game_id", "size"), matched=("ix", lambda s: int((s >= 0).sum())),
        reasons=("why", lambda s: "; ".join(f"{k}={v}" for k, v in s[s != "matched"].value_counts().items())))
    for (c, s_), r in um[um.games > um.matched].iterrows():
        add("unmatched_competition_season", f"{c} {s_}", int(r.games - r.matched), n=int(r.games), note=r.reasons)
    # closing line as a forecast vs the model (same games)
    for lab, g in [("ALL", win), ("2016-2020", win[win.year <= 2020]), ("2021-2026", win[win.year >= 2021])] + \
            [(c, win[win.comp.eq(c)]) for c in sorted(win.comp.unique())]:
        k = g.L.notna()
        if k.sum():
            add("margin_mae", f"{lab}: closing handicap (-line) vs result", float(np.abs(-g.L[k] - g.margin[k]).mean()), int(k.sum()))
            add("margin_mae", f"{lab}: model margin vs result", float(np.abs(g.pm[k] - g.margin[k]).mean()), int(k.sum()))
            add("margin_mae", f"{lab}: model minus line MAE", float(np.abs(g.pm[k] - g.margin[k]).mean() - np.abs(-g.L[k] - g.margin[k]).mean()), int(k.sum()))
        k = g.total_line.notna()
        if k.sum():
            add("total_mae", f"{lab}: closing total line vs result", float(np.abs(g.total_line[k] - g.total[k]).mean()), int(k.sum()))
            add("total_mae", f"{lab}: model total vs result", float(np.abs(g.pt[k] - g.total[k]).mean()), int(k.sum()))
            add("total_mae", f"{lab}: model minus line MAE", float(np.abs(g.pt[k] - g.total[k]).mean() - np.abs(g.total_line[k] - g.total[k]).mean()), int(k.sum()))
    # paired bootstrap of the MAE gap (model minus line), all games
    for fam, a_, b_ in (("margin", np.abs(win.pm - win.margin) - np.abs(-win.L - win.margin), None),
                        ("total", np.abs(win.pt - win.total) - np.abs(win.total_line - win.total), None)):
        v = a_.dropna().to_numpy()
        idx = rng.integers(0, len(v), (2000, len(v)))
        bs = v[idx].mean(1)
        draws += idx.size
        add(f"{fam}_mae", "ALL: model minus line MAE, game-bootstrap 95% interval",
            f"[{np.quantile(bs, 0.025):.3f}, {np.quantile(bs, 0.975):.3f}]", len(v))
    # correlation of model edge with market: how far the model's point sits from the line
    add("disagreement", "mean |model margin - (-line)|", float(np.abs(win.pm + win.L).mean()), int(win.L.notna().sum()))
    add("disagreement", "mean |model total - total line|", float(np.abs(win.pt - win.total_line).mean()), int(win.total_line.notna().sum()))
    # market calibration (reference): no-vig P(home covers) / P(over) at the closing line; 1x2 no-vig P(home win)
    for fam in ("HANDICAP", "TOTAL"):
        g = b[b.family.eq(fam) & b.y_home.notna()]
        q = np.clip((g.p_mkt_home * 10).astype(int), 0, 9)
        for dec in sorted(q.unique()):
            k = q == dec
            add(f"market_calibration_{fam}", f"decile {dec}: mean market p | observed", f"{g.p_mkt_home[k].mean():.3f} | {g.y_home[k].mean():.3f}", int(k.sum()))
        q = np.clip((g.p_model_home * 10).astype(int), 0, 9)
        for dec in sorted(q.unique()):
            k = q == dec
            add(f"model_calibration_{fam}_at_closing_line", f"decile {dec}: mean model p | observed",
                f"{g.p_model_home[k].mean():.3f} | {g.y_home[k].mean():.3f}", int(k.sum()))
    h = win[win.h2h_ph.notna() & (win.margin != 0)]
    yh = (h.margin > 0).astype(float)
    q = np.clip((h.h2h_ph * 10).astype(int), 0, 9)
    for dec in sorted(q.unique()):
        k = q == dec
        add("market_calibration_1x2_home_win", f"decile {dec}: mean market p | observed", f"{h.h2h_ph[k].mean():.3f} | {yh[k].mean():.3f}", int(k.sum()))
    hd = win[win.h2h_ph.notna()]
    ywin = (hd.margin > 0).astype(float)
    add("winner_brier", "market 1x2 no-vig P(home win) Brier (draws count as not home)", float(((hd.h2h_ph - ywin) ** 2).mean()), len(hd))
    add("winner_brier", "model P(margin > 0) Brier (same games)", float(((hd.p_home_win - ywin) ** 2).mean()), len(hd))
    # source agreement: aussportsbetting mirror vs Kaggle consensus on the same games
    both = am.merge(win[["ix", "L", "total_line"]].rename(columns={"L": "L_k", "total_line": "T_k"}), on="ix")
    if len(both):
        dl, dt = (both.L - both.L_k).abs().dropna(), (both.total_line - both.T_k).abs().dropna()
        add("source_agreement", "games in both sources (Super Rugby 2016-2019)", len(both))
        add("source_agreement", "closing handicap equal | within 1 point | mean abs diff",
            f"{(dl == 0).mean():.3f} | {(dl <= 1).mean():.3f} | {dl.mean():.2f}", len(dl))
        add("source_agreement", "closing total equal | within 1 point | mean abs diff",
            f"{(dt == 0).mean():.3f} | {(dt <= 1).mean():.3f} | {dt.mean():.2f}", len(dt))
    add("asb_mirror", "Super Rugby games matched / with closing line 2016-2019",
        f"{int((aj.ix >= 0)[pd.to_datetime(aj.date).dt.year >= 2016].sum())} / {int((pd.to_datetime(aj.date).dt.year >= 2016).sum())}")
    add("simulation", "bootstrap draws in this closing-line test", int(draws))
    add("sources", "main", "Kaggle archangel0x01/rugby-results-closing-odds-and-match-stats (MIT, 2026-10-22)")
    add("sources", "cross-check", "GitHub kieranbd/superrugby-predictor@0a24c8f data/original_dataset.csv (aussportsbetting Super Rugby mirror)")
    add("sources", "blocked", "aussportsbetting.com (Cloudflare challenge 403); oddsportal archive (robots disallow); betexplorer (no rugby)")
    summ = pd.DataFrame(S)
    summ.to_csv(RES / "closing_line_summary.csv", index=False, float_format="%.4f")
    # private per-game tables (prices included) stay out of git
    win.drop(columns=[c for c in win.columns if c.startswith("_")]).to_csv(CL / "joined_private.csv", index=False)
    b.to_csv(CL / "bets_private.csv", index=False)
    j[j.ix < 0].to_csv(CL / "unmatched_private.csv", index=False)
    print(test[test.scope.isin(["ALL", "2016-2020", "2021-2026", "Super Rugby 2016-2019"])][
        ["source", "family", "scope", "edge_ge", "decided", "hit", "wilson_lo", "wilson_hi", "roi_avg_price", "roi_avg_lo",
         "roi_avg_hi", "brier_model", "brier_market"]].to_string(index=False))
    print(summ[~summ.section.str.startswith(("market_cal", "model_cal", "unmatched"))].to_string(index=False))
    return test, summ


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    if what in ("download", "all"):
        download()
    if what in ("test", "all"):
        run_test()
