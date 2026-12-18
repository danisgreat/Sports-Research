"""Closing-line test for the soccer model (evaluation only; added 18 December 2026).

Owner decision of 18 December 2026: historical bookmaker closing lines and prices may be downloaded and stored for
EVALUATION only. Nothing here feeds the model: the model, its parameters and its walk-forward fold predictions were
fixed before this file was written, and this file only reads them. Raw price files stay private in
~/sports_private_data/model_boost_2026_12_17/soccer/closing/ ; git gets only summary tables (no per-game prices).

Source: football-data.co.uk main-division CSVs (22 divisions). From the 2019-20 season they carry closing over/under
2.5 goals prices (PC>2.5 / PC<2.5 Pinnacle, AvgC>2.5 / AvgC<2.5 market average, MaxC>2.5 / MaxC<2.5 best price,
B365C>2.5 / B365C<2.5) and closing Asian-handicap lines (AHCh). Earlier seasons carry only pre-closing prices (P>2.5,
B365>2.5, BbAv>2.5, Avg>2.5, ...): those are reported separately as PRE-MATCH, never as closing. The extra-league files
(new/XXX.csv) carry closing 1X2 prices only (no over/under), so they cannot test this model's families. No public
historical source of corner or first-half goal closing prices was found (see REPORT.md), so only 90-minute total goals
over/under 2.5 is tested. Asian handicap is a match-margin market; this model forecasts totals only, so it is skipped.

Robots note: as in fetch_fdcouk.py, the owner's typed instruction of 17 Dec 2026 is applied to football-data.co.uk's
robots.txt; pages answer normally (no 403/429/CAPTCHA/login), requests are spaced >= 1.3 s.

Predictions used: folds/model_probs.parquet written by experiments.py evaluate (walk-forward: stage-1 ratings walk
only earlier results, stage-2 refit each 1 January on earlier games, dispersion + Platt calibrators fitted on the five
earlier years' out-of-sample predictions). The chosen 90-minute variant is results/choice.json["ft"]["model"].

  python closing.py download     # fetch CSVs to the private closing/raw folder (cached; --refresh re-fetches 2627)
  python closing.py join         # parse prices, alias table, match to games and fold predictions (private parquet)
  python closing.py test         # results/closing_line_test.csv, results/closing_line_summary.csv
  python closing.py all
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PRIV = Path.home() / "sports_private_data/model_boost_2026_12_17/soccer"
CL = PRIV / "closing"
RAW = CL / "raw"
RES = HERE / "results"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
BASE = "https://www.football-data.co.uk"
MAIN_DIVS = ("E0", "E1", "E2", "E3", "EC", "SC0", "SC1", "SC2", "SC3", "D1", "D2", "I1", "I2", "SP1", "SP2",
             "F1", "F2", "N1", "B1", "P1", "T1", "G1")
SEASONS = tuple("%02d%02d" % (y % 100, (y + 1) % 100) for y in range(2015, 2027))  # 1516 .. 2627 (test years 2016+)
EXTRA = ("ARG", "AUT", "BRA", "CHN", "DNK", "FIN", "IRL", "JPN", "MEX", "NOR", "POL", "ROU", "RUS", "SWE", "SWZ", "USA")
BREAK_EVEN = 1 / 1.91
THRESHOLDS = (0.0, 0.03, 0.05, 0.08)

# football-data.co.uk division -> competition name in the model's games table
DIV_COMP = {"E0": "Premier League", "E1": "EFL Championship", "E2": "EFL League One", "E3": "EFL League Two",
            "EC": "National League", "SC0": "Scottish Premiership", "SC1": "Scottish Championship",
            "SC2": "Scottish League One", "SC3": "Scottish League Two", "D1": "Bundesliga", "D2": "2. Bundesliga",
            "I1": "Serie A", "I2": "Serie B", "SP1": "La Liga", "SP2": "Segunda Division", "F1": "Ligue 1",
            "F2": "Ligue 2", "N1": "Eredivisie", "B1": "Belgium First Division A", "P1": "Primeira Liga",
            "T1": "Super Lig", "G1": "Greek Super League"}

# Explicit alias table: football-data.co.uk team name -> the model's team key, for names that the automatic rules
# (identical name in the games table's football-data rows; then a date+score+opponent match for competition-years the
# games table took from another source) do not resolve. Filled from the unmatched list printed by `join`.
ALIASES: dict[tuple[str, str], str] = {
    ("B1", "Mouscron-Peruwelz"): "belgium|mouscron",   # 2015-16 name; found by the date+score vote (30/30 games)
}

# price columns (closing and pre-match), over/under 2.5 total goals
CLOSE_OU = {"pin": ("PC>2.5", "PC<2.5"), "avg": ("AvgC>2.5", "AvgC<2.5"), "max": ("MaxC>2.5", "MaxC<2.5"),
            "b365": ("B365C>2.5", "B365C<2.5")}
PRE_OU = {"pin": ("P>2.5", "P<2.5"), "avg": ("Avg>2.5", "Avg<2.5"), "max": ("Max>2.5", "Max<2.5"),
          "b365": ("B365>2.5", "B365<2.5"), "bbav": ("BbAv>2.5", "BbAv<2.5"), "bbmx": ("BbMx>2.5", "BbMx<2.5")}


# ----------------------------------------------------------------------------------------------- download
def _get(url):
    for wait in (0, 30, 120):
        if wait:
            time.sleep(wait)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "sports-research-batch/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 401, 403, 404, 410):
                return e.code, b""   # never get round a refusal
        except Exception:
            pass
    return -1, b""


def download(refresh=False):
    RAW.mkdir(parents=True, exist_ok=True)
    rec_path = CL / "receipts.csv"
    done = {}
    if rec_path.exists():
        for r in csv.DictReader(open(rec_path)):
            if r["status"] in ("200", "404"):
                done[r["url"]] = r
    urls = [f"{BASE}/mmz4281/{s}/{d}.csv" for s in SEASONS for d in MAIN_DIVS] + [f"{BASE}/new/{x}.csv" for x in EXTRA]
    new = not rec_path.exists()
    with open(rec_path, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["url", "retrieved_at", "status", "bytes", "sha256", "file"])
        for url in urls:
            current = "/2627/" in url or "/new/" in url
            if url in done and not (refresh and current):
                continue
            status, raw = _get(url)
            now = datetime.now(timezone.utc).isoformat(timespec="seconds")
            name = url.split("football-data.co.uk/")[1].replace("/", "_")
            if status == 200 and raw:
                (RAW / name).write_bytes(raw)
                w.writerow([url, now, status, len(raw), hashlib.sha256(raw).hexdigest(), name])
            else:
                w.writerow([url, now, status, 0, "", ""])
            fh.flush()
            print(status, url, flush=True)
            if status == 429:
                print("429 -> stop", flush=True)
                break
            time.sleep(1.3)
    print("download done", flush=True)


# ----------------------------------------------------------------------------------------------- parse + join
def _read_raw(path: Path) -> pd.DataFrame:
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig") if raw[:3] == b"\xef\xbb\xbf" else raw.decode("latin-1")
    rows = list(csv.reader(io.StringIO(text)))
    head = [h.strip() for h in rows[0]]
    body = [r + [""] * (len(head) - len(r)) for r in rows[1:] if any(c.strip() for c in r)]
    d = pd.DataFrame([r[:len(head)] for r in body], columns=head)
    d = d.loc[:, ~pd.Index(head).duplicated()]
    return d


def parse_prices() -> pd.DataFrame:
    out = []
    for s in SEASONS:
        for div in MAIN_DIVS:
            p = RAW / f"mmz4281_{s}_{div}.csv"
            if not p.exists():
                continue
            d = _read_raw(p)
            if "HomeTeam" not in d or d.empty:
                continue
            r = pd.DataFrame({"div": div, "season": s, "comp": "Soccer/" + DIV_COMP[div],
                              "date": pd.to_datetime(d.Date.str.strip(), dayfirst=True, errors="coerce", format="mixed"),
                              "home": d.HomeTeam.str.strip(), "away": d.AwayTeam.str.strip(),
                              "fthg": pd.to_numeric(d.FTHG, errors="coerce"), "ftag": pd.to_numeric(d.FTAG, errors="coerce")})
            for kind, cols in (("c", CLOSE_OU), ("pre", PRE_OU)):
                for book, (o, u) in cols.items():
                    r[f"{kind}_{book}_o"] = pd.to_numeric(d[o], errors="coerce") if o in d else np.nan
                    r[f"{kind}_{book}_u"] = pd.to_numeric(d[u], errors="coerce") if u in d else np.nan
            r["ahch"] = pd.to_numeric(d["AHCh"], errors="coerce") if "AHCh" in d else np.nan
            out.append(r)
    X = pd.concat(out, ignore_index=True)
    X = X[X.date.notna() & X.home.ne("") & X.away.ne("")].reset_index(drop=True)
    return X


def build_aliases(X: pd.DataFrame, g: pd.DataFrame):
    """name -> team key. 1) identical name on the games table's own football-data rows (same competition first, then
    any competition); 2) explicit ALIASES; 3) for names still open, a vote over games in the same competition within
    +-1 day with the same full-time score whose other team is already resolved (needs >= 3 votes, >= 90% agreement)."""
    fd = g[g.src == "fd_main"]
    by_comp = {}
    for side in ("home", "away"):
        k = "kh" if side == "home" else "ka"
        t = fd[["comp", side, k]].rename(columns={side: "name", k: "key"})
        for (c, n), grp in t.groupby(["comp", "name"]):
            by_comp[(c, n)] = grp.key.mode().iloc[0]
    any_comp = {}
    for (c, n), k in by_comp.items():
        any_comp.setdefault(n, k)
    table = {}
    basis = {}
    names = pd.concat([X[["div", "comp", "home"]].rename(columns={"home": "name"}),
                       X[["div", "comp", "away"]].rename(columns={"away": "name"})]).drop_duplicates()
    for r in names.itertuples():
        key = (r.div, r.name)
        if (r.div, r.name) in ALIASES:
            table[key], basis[key] = ALIASES[(r.div, r.name)], "explicit"
        elif (r.comp, r.name) in by_comp:
            table[key], basis[key] = by_comp[(r.comp, r.name)], "same name, same competition (games table fd rows)"
        elif r.name in any_comp:
            table[key], basis[key] = any_comp[r.name], "same name, other competition (games table fd rows)"
    # score vote for the rest
    open_names = [k for k in names.itertuples() if (k.div, k.name) not in table]
    if open_names:
        gi = g[g.comp.isin(X.comp.unique())][["comp", "date", "kh", "ka", "ft_h", "ft_a"]]
        votes = {}
        for side, other in (("home", "away"), ("away", "home")):
            sub = X[[(d, n) not in table for d, n in zip(X["div"], X[side])]]
            sub = sub[[(d, n) in table for d, n in zip(sub["div"], sub[other])]]
            for r in sub.itertuples():
                ok = table[(r.div, getattr(r, other))]
                cand = gi[(gi.comp == r.comp) & ((gi.date - r.date).abs() <= pd.Timedelta(days=1)) &
                          (gi.ft_h == r.fthg) & (gi.ft_a == r.ftag) & (gi["ka" if side == "home" else "kh"] == ok)]
                if len(cand) == 1:
                    votes.setdefault((r.div, getattr(r, side)), []).append(cand.iloc[0]["kh" if side == "home" else "ka"])
        for key, v in votes.items():
            s = pd.Series(v).value_counts()
            if len(v) >= 3 and s.iloc[0] / len(v) >= 0.9:
                table[key], basis[key] = s.index[0], f"date+score vote {s.iloc[0]}/{len(v)}"
    alias = pd.DataFrame([dict(div=d, fd_name=n, team_key=table.get((d, n), ""), basis=basis.get((d, n), "UNRESOLVED"))
                          for d, n in sorted({(r.div, r.name) for r in names.itertuples()})])
    return table, alias


def join():
    CL.mkdir(parents=True, exist_ok=True)
    X = parse_prices()
    g = pd.read_parquet(PRIV / "tables/games.parquet")
    g["gid"] = np.arange(len(g))          # same order experiments.load() / folds use (asserted sorted there)
    table, alias = build_aliases(X, g)
    alias.to_csv(CL / "alias_table.csv", index=False)
    X["kh"] = [table.get((d, n), "") for d, n in zip(X["div"], X.home)]
    X["ka"] = [table.get((d, n), "") for d, n in zip(X["div"], X.away)]
    # games by (kh, ka) with date +-1 day
    gg = g[["gid", "date", "kh", "ka", "comp", "ft_h", "ft_a"]]
    m = X.reset_index().merge(gg, on=["kh", "ka"], how="left", suffixes=("", "_g"))
    m = m[(m.date_g - m.date).abs() <= pd.Timedelta(days=1)]
    m["dd"] = (m.date_g - m.date).abs()
    m = m.sort_values(["index", "dd"]).drop_duplicates("index")
    X["gid"] = -1
    X.loc[m["index"].to_numpy(), "gid"] = m.gid.to_numpy()
    X["date_shift_days"] = np.nan
    X.loc[m["index"].to_numpy(), "date_shift_days"] = (m.date_g - m.date).dt.days.to_numpy()
    X["score_agrees"] = np.nan
    X.loc[m["index"].to_numpy(), "score_agrees"] = ((m.ft_h == m.fthg) & (m.ft_a == m.ftag)).astype(float).to_numpy()
    # fold predictions (90-minute goals), chosen variant + readiness info
    choice = json.loads((RES / "choice.json").read_text())["ft"]["model"]
    P = pd.read_parquet(PRIV / "folds/model_probs.parquet")
    P = P[P.family == "ft"][["gid", "year", "y", f"{choice}_mean", f"{choice}_p2.5", "stage1_poisson_p2.5",
                             "stage2_nb_p2.5", "blend_nb_platt_p2.5"]]
    P = P.rename(columns={f"{choice}_mean": "model_mean", f"{choice}_p2.5": "p_model"})
    F = pd.read_parquet(PRIV / "folds/model.parquet", columns=["gid", "ngh", "nga", "m2_ft"])
    X = X.merge(P, on="gid", how="left").merge(F, on="gid", how="left")
    X["chosen_variant"] = choice
    X.to_parquet(CL / "joined.parquet", index=False)
    unres = alias[alias.basis == "UNRESOLVED"]
    print("rows", len(X), "matched to games", int((X.gid >= 0).sum()), "with fold p", int(X.p_model.notna().sum()))
    print("unresolved names", len(unres))
    print(unres.to_string())
    return X


# ----------------------------------------------------------------------------------------------- test
def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def demargin(o, u):
    """Proportional de-margining of a two-way price; prices <= 1 (missing / placeholder) give NaN."""
    o = o.where(o > 1)
    u = u.where(u > 1)
    io, iu = 1 / o, 1 / u
    return io / (io + iu), io + iu - 1


def implied_mean(q, r):
    """Mean of NB(r) (Poisson if r huge) whose P(X > 2.5) equals q."""
    import model as M
    grid = np.linspace(0.3, 7.0, 6701)
    pg, _ = M.over_prob(grid, r, 2.5)
    return np.interp(q, pg, grid)


def logit_fit(y, Z):
    """Logistic regression by Newton; returns coefficients and standard errors."""
    Z = np.column_stack([np.ones(len(y)), Z])
    b = np.zeros(Z.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-Z @ b))
        H = (Z * (p * (1 - p))[:, None]).T @ Z
        step = np.linalg.solve(H, Z.T @ (y - p))
        b += step
        if np.abs(step).max() < 1e-10:
            break
    se = np.sqrt(np.diag(np.linalg.inv(H)))
    return b, se


class Draws:
    n = 0


def boot_mean(x, rng, B=10000, chunk=200):
    """Bootstrap (one row = one game) 95% interval of the mean of x."""
    x = np.asarray(x, float)
    if len(x) == 0:
        return np.nan, np.nan
    out = []
    for lo in range(0, B, chunk):
        nb = min(chunk, B - lo)
        idx = rng.integers(0, len(x), size=(nb, len(x)))
        out.append(x[idx].mean(1))
        Draws.n += idx.size
    out = np.concatenate(out)
    return float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))


def null_roi_p(q_side, price, obs, rng, B=10000, chunk=200):
    """P(ROI >= observed) if outcomes follow the de-margined market probability of the chosen side."""
    q_side, price = np.asarray(q_side, float), np.asarray(price, float)
    if len(q_side) == 0:
        return np.nan
    ge = 0
    for lo in range(0, B, chunk):
        nb = min(chunk, B - lo)
        win = rng.random((nb, len(q_side))) < q_side
        Draws.n += win.size
        roi = np.where(win, price - 1, -1.0).mean(1)
        ge += int((roi >= obs).sum())
    return ge / B


def side_table(d, q, label, basis, rng, by=None):
    """Model side vs market (p vs de-margined q) and vs 0.5; hit rates, returns at closing prices."""
    rows = []
    over = (d.y.to_numpy() >= 3)
    p = d.p_model.to_numpy()
    for rule in ("vs_market", "vs_0.5"):
        ref = q if rule == "vs_market" else np.full(len(p), 0.5)
        pick_over = p > ref
        edge = np.abs(p - ref)
        win = np.where(pick_over, over, ~over)
        for thr in THRESHOLDS:
            m = (edge >= thr) & (edge > 0)
            n, k = int(m.sum()), int(win[m].sum())
            lo, hi = wilson(k, n)
            r = dict(price_basis=basis, subset=label, side_rule=rule, threshold=thr, n_games=n, wins=k,
                     hit=k / n if n else np.nan, wilson_lo=lo, wilson_hi=hi, break_even_1_91=BREAK_EVEN,
                     share_over=float(pick_over[m].mean()) if n else np.nan)
            q_side = np.where(pick_over, q, 1 - q)[m]
            r["mean_market_p_side"] = float(q_side.mean()) if n else np.nan
            for book in ("pin", "avg", "max"):
                pref = "c" if basis.startswith("closing") else "pre"
                o = d[f"{pref}_{book}_o"].to_numpy()
                u = d[f"{pref}_{book}_u"].to_numpy()
                price = np.where(pick_over, o, u)[m]
                ok = np.isfinite(price) & (price > 1)
                prof = np.where(win[m][ok], price[ok] - 1, -1.0)
                r[f"n_{book}"] = int(ok.sum())
                r[f"roi_{book}"] = float(prof.mean()) if ok.sum() else np.nan
                if book == "pin" and ok.sum() and thr in (0.0, 0.03, 0.05, 0.08) and by is None:
                    r["roi_pin_lo"], r["roi_pin_hi"] = boot_mean(prof, rng)
                    r["roi_pin_p_null_market"] = null_roi_p(q_side[ok], price[ok], prof.mean(), rng)
                    r["mean_price_pin"] = float(price[ok].mean())
                if book == "avg" and ok.sum() and by is None:
                    r["roi_avg_lo"], r["roi_avg_hi"] = boot_mean(prof, rng)
                    r["roi_avg_p_null_market"] = null_roi_p(q_side[ok], price[ok], prof.mean(), rng)
                    r["mean_price_avg"] = float(price[ok].mean())
            rows.append(r)
    return rows


def test(B=10000, seed=11):
    rng = np.random.default_rng(seed)
    X = pd.read_parquet(CL / "joined.parquet")
    choice = json.loads((RES / "choice.json").read_text())["ft"]
    summ = []

    def S(section, key, metric, value):
        summ.append(dict(section=section, key=key, metric=metric, value=value))

    # ---------------- coverage by competition-season
    X["has_close"] = X.c_pin_o.notna() | X.c_avg_o.notna()
    X["has_pre"] = X[[c for c in X if c.startswith("pre_") and c.endswith("_o")]].notna().any(axis=1)
    X["matched"] = X.gid >= 0
    X["predicted"] = X.p_model.notna()
    for (comp, season), grp in X.groupby(["comp", "season"]):
        key = f"{comp.replace('Soccer/', '')} {season}"
        S("coverage", key, "fd_rows", len(grp))
        S("coverage", key, "with_closing_ou25", int(grp.has_close.sum()))
        S("coverage", key, "matched_to_games_table", int(grp.matched.sum()))
        S("coverage", key, "with_walkforward_prediction", int(grp.predicted.sum()))
        S("coverage", key, "not_predicted_team_lt3_prior_games",
          int((grp.matched & ~grp.predicted & ((grp.ngh < 3) | (grp.nga < 3))).sum()))
        S("coverage", key, "not_predicted_other", int((grp.matched & ~grp.predicted & ~((grp.ngh < 3) | (grp.nga < 3))).sum()))
    tot = len(X)
    S("coverage", "ALL", "fd_rows", tot)
    S("coverage", "ALL", "matched_to_games_table", int(X.matched.sum()))
    S("coverage", "ALL", "match_rate", float(X.matched.mean()))
    S("coverage", "ALL", "with_walkforward_prediction", int(X.predicted.sum()))
    S("coverage", "ALL", "score_agrees_share", float(X.loc[X.matched, "score_agrees"].mean()))
    S("coverage", "ALL", "date_shift_nonzero", int((X.date_shift_days.fillna(0) != 0).sum()))
    ok = X.predicted & X.fthg.notna()
    S("coverage", "ALL", "fd_total_equals_fold_y_share", float(((X.fthg + X.ftag)[ok] == X.y[ok]).mean()))
    alias = pd.read_csv(CL / "alias_table.csv")
    for b, n in alias.basis.str.replace(r" \d+/\d+", "", regex=True).value_counts().items():
        S("alias_table", b, "team_names", int(n))
    for r in alias[~alias.basis.str.startswith("same name")].itertuples():
        S("alias_table_entries", f"{r.div}:{r.fd_name}", r.basis, r.team_key)

    rows = []
    # ---------------- closing test: seasons with closing O/U prices
    for basis, pref in (("closing_pinnacle_else_avg", "c"), ("pre_match_not_closing", "pre")):
        d = X[X.predicted].copy()
        if pref == "c":
            qp, mp = demargin(d.c_pin_o, d.c_pin_u)
            qa, ma = demargin(d.c_avg_o, d.c_avg_u)
        else:
            qp, mp = demargin(d.pre_pin_o, d.pre_pin_u)
            qa0, ma0 = demargin(d.pre_avg_o, d.pre_avg_u)
            qb, mb = demargin(d.pre_bbav_o, d.pre_bbav_u)
            qa, ma = qa0.fillna(qb), ma0.fillna(mb)
            d["pre_avg_o"] = d.pre_avg_o.fillna(d.pre_bbav_o)
            d["pre_avg_u"] = d.pre_avg_u.fillna(d.pre_bbav_u)
            d["pre_max_o"] = d.pre_max_o.fillna(d.pre_bbmx_o)
            d["pre_max_u"] = d.pre_max_u.fillna(d.pre_bbmx_u)
        d["q"] = qp.fillna(qa)
        d["q_src"] = np.where(qp.notna(), "pinnacle", np.where(qa.notna(), "average", ""))
        d["margin"] = mp.fillna(ma)
        d = d[d.q.notna() & d.y.notna()].copy()
        if pref == "pre":     # pre-match only where no closing price exists (seasons before 2019-20), kept apart
            d = d[~d.has_close]
        if not len(d):
            continue
        if pref == "c":
            dc = d
        q = d.q.to_numpy()
        lab = "ALL"
        rows += side_table(d, q, lab, basis, rng)
        for comp, grp in d.groupby("comp"):
            rows += side_table(grp, grp.q.to_numpy(), comp.replace("Soccer/", ""), basis, rng, by="comp")
        for yr, grp in d.groupby("year"):
            rows += side_table(grp, grp.q.to_numpy(), f"year {int(yr)}", basis, rng, by="year")
        # forecast quality on the same games
        o = (d.y.to_numpy() >= 3).astype(float)
        p = d.p_model.to_numpy()
        for name, f in (("model", p), ("market", q), ("constant_0.5", np.full(len(p), 0.5)),
                        ("stage1_poisson", d["stage1_poisson_p2.5"].to_numpy()),
                        ("blend_nb_platt", d["blend_nb_platt_p2.5"].to_numpy()), ("stage2_nb", d["stage2_nb_p2.5"].to_numpy())):
            f = np.clip(f, 1e-6, 1 - 1e-6)
            S(basis, name, "brier_over2.5", float(((f - o) ** 2).mean()))
            S(basis, name, "logloss_over2.5", float(-(o * np.log(f) + (1 - o) * np.log(1 - f)).mean()))
        S(basis, "ALL", "games", len(d))
        S(basis, "ALL", "share_pinnacle_price", float((d.q_src == "pinnacle").mean()))
        S(basis, "ALL", "mean_margin_pinnacle_or_avg", float(d.margin.mean()))
        S(basis, "ALL", "observed_over2.5_rate", float(o.mean()))
        S(basis, "ALL", "mean_market_q", float(q.mean()))
        S(basis, "ALL", "mean_model_p", float(p.mean()))
        S(basis, "ALL", "corr_model_market", float(np.corrcoef(p, q)[0, 1]))
        S(basis, "ALL", "mean_abs_p_minus_q", float(np.abs(p - q).mean()))
        diff = (p - o) ** 2 - (q - o) ** 2
        lo, hi = boot_mean(diff, rng, B)
        S(basis, "model_minus_market", "brier_diff", float(diff.mean()))
        S(basis, "model_minus_market", "brier_diff_lo95", lo)
        S(basis, "model_minus_market", "brier_diff_hi95", hi)
        # MAE: model mean vs the market's implied mean (NB with the model's own dispersion), and both via p2.5
        r = choice["r"]
        y = d.y.to_numpy()
        mk_mean = implied_mean(q, r)
        md_mean_from_p = implied_mean(p, r)
        for name, mu in (("model_mean_goals", d.model_mean.to_numpy()), ("model_implied_from_p2.5", md_mean_from_p),
                         ("market_implied_from_q2.5", mk_mean),
                         ("average_of_model_and_market", 0.5 * (md_mean_from_p + mk_mean))):
            S(basis, name, "mae_total_goals", float(np.abs(mu - y).mean()))
            S(basis, name, "rmse_total_goals", float(np.sqrt(((mu - y) ** 2).mean())))
        dm = np.abs(d.model_mean.to_numpy() - y) - np.abs(mk_mean - y)
        lo, hi = boot_mean(dm, rng, B)
        S(basis, "model_mean_minus_market_implied", "mae_diff", float(dm.mean()))
        S(basis, "model_mean_minus_market_implied", "mae_diff_lo95", lo)
        S(basis, "model_mean_minus_market_implied", "mae_diff_hi95", hi)
        # encompassing: does the model add information beyond the market?
        zq = np.log(q / (1 - q))
        zp = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
        b, se = logit_fit(o, np.column_stack([zq, zp]))
        for nm, bi, si in zip(("intercept", "logit_market", "logit_model"), b, se):
            S(basis, "encompassing_logit", nm, float(bi))
            S(basis, "encompassing_logit", nm + "_se", float(si))
        # calibration deciles: market and model on the same games
        for name, f in (("market", q), ("model", p)):
            dec = pd.qcut(f, 10, labels=False, duplicates="drop")
            for k in np.unique(dec):
                mm = dec == k
                S(basis + "_calibration", f"{name} decile {int(k)}", "mean_forecast", float(f[mm].mean()))
                S(basis + "_calibration", f"{name} decile {int(k)}", "observed_over", float(o[mm].mean()))
                S(basis + "_calibration", f"{name} decile {int(k)}", "n", int(mm.sum()))
    # ---------------- by competition: games and MAE / Brier, closing only
    for comp, grp in dc.groupby("comp"):
        o = (grp.y >= 3).astype(float).to_numpy()
        key = comp.replace("Soccer/", "")
        S("closing_by_competition", key, "games", len(grp))
        S("closing_by_competition", key, "brier_model", float(((grp.p_model - o) ** 2).mean()))
        S("closing_by_competition", key, "brier_market", float(((grp.q - o) ** 2).mean()))
        mk = implied_mean(grp.q.to_numpy(), choice["r"])
        S("closing_by_competition", key, "mae_model_mean", float(np.abs(grp.model_mean - grp.y).mean()))
        S("closing_by_competition", key, "mae_market_implied", float(np.abs(mk - grp.y).mean()))
    S("simulation", "closing_test", "draws", int(Draws.n))
    T = pd.DataFrame(rows)
    T.to_csv(RES / "closing_line_test.csv", index=False)
    pd.DataFrame(summ).to_csv(RES / "closing_line_summary.csv", index=False)
    print("draws", Draws.n)
    return T, pd.DataFrame(summ)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("download", "all"):
        download(refresh="--refresh" in sys.argv)
    if cmd in ("join", "all"):
        join()
    if cmd in ("test", "all"):
        test()
