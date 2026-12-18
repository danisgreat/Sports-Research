"""Closing-line test for the tennis model (owner decision of 18 December 2026; evaluation only).

The model (`full_ixcal`, see REPORT.md) is fixed: nothing here fits, tunes or selects anything, and no price enters
the model. The test reads historical closing prices, joins them to the model's walk-forward (out-of-time)
predictions and scores both.

What could be tested
  The model forecasts games handicap and total games. No public archive of historical closing games-handicap or
  total-games lines was found (searched 18 Dec 2026: GitHub, Kaggle listings, web; the only sources are paid
  APIs/scrapers or OddsPortal pages, which are not fetched). So the like-for-like markets are NOT tested.
  What is tested is the match-winner market: tennis-data.co.uk closing match odds (Pinnacle PSW/PSL, Bet365,
  OddsPortal max and average; "the most recent before play starts") against the model's own P(match win) from the
  same exact Markov chain that gives its games distribution.

Sources (raw files private, in ~/sports_private_data/model_boost_2026_12_17/tennis/closing/)
  tennis-data.co.uk itself answers with a Cloudflare block ("Sorry, you have been blocked", 18 Dec 2026) and its
  robots file names AI agents; it was not retried or got round. Its yearly workbooks are used from two public
  third-party GitHub copies (labelled workaround), pinned to commits; the ATP files of the two copies are
  byte-identical (SHA-256), which checks the copies:
    ATP 2016-2026 (to 29 Aug 2026): github.com/levysimon/tennis-elo-project  data/betting/<year>.xlsx
    WTA 2016-2026 (to 27 Jun 2026): github.com/DanielTomaro13/Tennis-Modelling data/raw/td_wta_<year>.xlsx

Out-of-time rule
  The fold predictions on disk hold P(margin > k), P(total > k) and means, not P(match win). P(match win) is
  therefore recomputed with the model's own walk-forward code for each test year: the stage-2 theta and stage-3
  weights of that year's fold (fitted on matches known by 1 January of the year; results/fold_params_full_ix.csv,
  results/stage3_params_full_ixcal.json) applied to the strictly chronological stage-1 features (features.npy),
  exactly as validate.calfolds() does. As a check the same code re-creates the stored fold P(margin > k).

Run:  python3 -I closing.py download | join | predict | test | all
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
CLOSE = PRIVATE / "closing"
RAW = CLOSE / "raw"
RESULTS = HERE / "results"
VARIANT = "full_ixcal"
YEARS = list(range(2016, 2027))
BREAKEVEN_110 = 1 / 1.91  # 52.36%; the spec's 52.38% (-110) is used in the tables
BE = 0.5238

SOURCES = {
    "M": {"repo": "https://github.com/levysimon/tennis-elo-project",
          "commit": "0a054042c496f33e67f326624d6968c91531a034", "path": "data/betting/{y}.xlsx"},
    "W": {"repo": "https://github.com/DanielTomaro13/Tennis-Modelling",
          "commit": "1d02888ce33fddb3afe4eac87254074f5a8af21d", "path": "data/raw/td_wta_{y}.xlsx"},
}
CHECK = {"M": {"repo": "https://github.com/DanielTomaro13/Tennis-Modelling",
               "commit": "1d02888ce33fddb3afe4eac87254074f5a8af21d", "path": "data/raw/td_atp_{y}.xlsx"}}

KEEP = ["Date", "Tournament", "Location", "Series", "Tier", "Court", "Surface", "Round", "Best of", "Winner", "Loser",
        "W1", "L1", "W2", "L2", "W3", "L3", "W4", "L4", "W5", "L5", "Wsets", "Lsets", "Comment",
        "PSW", "PSL", "B365W", "B365L", "MaxW", "MaxL", "AvgW", "AvgL"]

# Explicit aliases: tennis-data spelling (normalised key "surname|initial") -> spelling used by the results table.
# Built from the unmatched list of the first join pass (see join()).
ALIASES = {
    "M": {
        "dolgopolov|o": ["dolgopolov|a"],   # Oleksandr / Alexandr Dolgopolov
        "barrios|m": ["barrios|t"],         # Marcelo Tomas Barrios Vera (table: Tomas Barrios Vera)
        "vallejo|d": ["vallejo|a"],         # Adolfo Daniel Vallejo
    },
    "W": {
        "osorio|m": ["osorio|c"],           # Maria Camila Osorio Serrano (table: Camila Osorio)
        "gavrilova|d": ["saville|d"],       # Daria Gavrilova, later Daria Saville
        "kozlova|k": ["baindl|k"],          # Kateryna Kozlova, later Kateryna Baindl
        "makarova|e": ["makarova|k"],       # Ekaterina Makarova (table mostly 'Kate Makarova')
        "kuzmova|v": ["hruncakova|v"],      # Viktoria Kuzmova, later Viktoria Hruncakova
        "sanders|s": ["hunter|s"],          # Storm Sanders, later Storm Hunter
    },
}


# ------------------------------------------------------------------ download
def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _clone(src):
    name = src["repo"].rstrip("/").split("/", 3)[3].replace("/", "_")
    d = CLOSE / "git" / name
    if not d.exists():
        d.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout", src["repo"], str(d)], check=True)
    subprocess.run(["git", "-C", str(d), "fetch", "-q", "--depth", "1", "origin", src["commit"]], check=False)
    return d


def download():
    """Copy the yearly workbooks out of the pinned public copies (one request batch per repository)."""
    receipts = []
    for tour, srcs in (("M", [SOURCES["M"], CHECK["M"]]), ("W", [SOURCES["W"]])):
        for k, src in enumerate(srcs):
            d = _clone(src)
            paths = [src["path"].format(y=y) for y in YEARS]
            subprocess.run(["git", "-C", str(d), "checkout", "-q", src["commit"], "--"] + paths, check=True)
            for y, pth in zip(YEARS, paths):
                f = d / pth
                dst = RAW / ("td_atp" if tour == "M" else "td_wta") / ("" if k == 0 else "check") / f"{y}.xlsx"
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dst)
                receipts.append({"tour": tour, "year": y, "role": "primary" if k == 0 else "cross-check",
                                 "repo": src["repo"], "commit": src["commit"], "path": pth, "bytes": f.stat().st_size,
                                 "sha256": sha256(dst), "source_type": "workaround (third-party copy of "
                                 "tennis-data.co.uk; original answered a Cloudflare block)",
                                 "fetched_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    r = pd.DataFrame(receipts)
    r.to_csv(CLOSE / "receipt.csv", index=False)
    chk = r[r.tour.eq("M")].pivot(index="year", columns="role", values="sha256")
    print("ATP copies byte-identical:", (chk["primary"] == chk["cross-check"]).to_dict())


# ------------------------------------------------------------------ names
def _ascii(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return s.lower()


def _squash(s: str) -> str:
    return re.sub(r"[^a-z]", "", _ascii(s))


def td_key(name: str) -> tuple[str, str]:
    """'Ugo Carabelli C.' -> ('ugocarabelli', 'c'); 'Del Potro J.M.' -> ('delpotro', 'j')."""
    s = re.sub(r"\s+", " ", str(name).strip())
    toks = s.split(" ")
    i = len(toks)
    while i > 1 and (toks[i - 1].endswith(".") or (len(toks[i - 1]) <= 3 and toks[i - 1][:1].isupper()
                                                    and toks[i - 1].replace("-", "").isupper())):
        i -= 1
    if i == len(toks):  # no initials token: last token is the initial without a dot
        i = len(toks) - 1 if len(toks) > 1 else len(toks)
    sur, ini = " ".join(toks[:i]), " ".join(toks[i:])
    return _squash(sur), _squash(ini)[:1]


def td_alias_spelling(name: str) -> str:
    s = re.sub(r"\s+", " ", str(name).strip())
    toks = s.split(" ")
    sur = " ".join(t for t in toks if not t.endswith("."))
    ini = "".join(t for t in toks if t.endswith("."))
    return f"{_ascii(sur).replace('-', ' ').replace(chr(39), ' ').strip()}|{_squash(ini)[:3]}"


def table_keys(name: str) -> set[str]:
    """All 'surname|initial' keys a results-table name can take: given names first or surname first, and every
    contiguous part of a compound surname ('Giovanni Mpetshi Perricard' -> mpetshiperricard|g, mpetshi|g, ...)."""
    toks = [t for t in re.split(r"[\s]+", _ascii(name).replace("-", " ").replace("'", "").replace(".", " ").strip())
            if t]
    out = set()
    if not toks:
        return out
    for i in range(1, len(toks)):
        sur = toks[i:]
        for a in range(len(sur)):
            for b in range(a + 1, len(sur) + 1):
                out.add(f"{''.join(sur[a:b])}|{toks[0][0]}")  # given names first
        out.add(f"{''.join(toks[:i])}|{toks[i][0]}")  # surname first
    if len(toks) == 1:
        out.add(f"{toks[0]}|")
    return out


def td_keys(name: str) -> list[str]:
    """Workbook-name keys: the whole surname, and each part of a hyphenated or spaced surname (3+ letters)."""
    sur, ini = td_key(name)
    out = {f"{sur}|{ini}"}
    s = re.sub(r"\s+", " ", str(name).strip())
    toks = s.split(" ")
    i = len(toks)
    while i > 1 and toks[i - 1].endswith("."):
        i -= 1
    parts = re.split(r"[\s\-]+", _ascii(" ".join(toks[:i])))
    for p in parts:
        p = re.sub(r"[^a-z]", "", p)
        if len(p) >= 3 and len(parts) > 1:
            out.add(f"{p}|{ini}")
    return sorted(out)


# ------------------------------------------------------------------ join
GROUP = {
    "Grand Slam": "Grand Slam", "Masters 1000": "Masters 1000", "Masters Cup": "Tour Finals", "ATP500": "500",
    "ATP250": "250", "WTA1000": "1000", "Premier Mandatory": "1000", "Premier 5": "1000",
    "WTA500": "500", "Premier": "500", "WTA250": "250", "International": "250",
    "Tour Championships": "Tour Finals", "WTA Finals": "Tour Finals", "Elite Trophy": "250",
}


def group_of(series: str) -> str:
    s = str(series).strip()
    if re.fullmatch(r"WTA2\d\d", s):  # 2021 WTA workbook: 'WTA250' was auto-filled as WTA251, WTA252, ...
        return "250"
    return GROUP.get(s, s)


def read_td():
    rows = []
    for tour, folder in (("M", "td_atp"), ("W", "td_wta")):
        for y in YEARS:
            f = RAW / folder / f"{y}.xlsx"
            if not f.exists():
                continue
            d = pd.read_excel(f)
            d = d[[c for c in KEEP if c in d.columns]].copy()
            d["tour"], d["file_year"] = tour, y
            rows.append(d)
    td = pd.concat(rows, ignore_index=True)
    td["Date"] = pd.to_datetime(td["Date"])
    td["series"] = td["Series"].fillna(td.get("Tier"))
    td["group"] = td["series"].map(group_of)
    td["competition"] = np.where(td.tour.eq("M"), "ATP ", "WTA ") + td["group"]
    td["td_id"] = np.arange(len(td))
    wg = sum(pd.to_numeric(td[f"W{i}"], errors="coerce").fillna(0) for i in range(1, 6))
    lg = sum(pd.to_numeric(td[f"L{i}"], errors="coerce").fillna(0) for i in range(1, 6))
    td["w_games"], td["l_games"] = wg.astype(int), lg.astype(int)
    for c in ["PSW", "PSL", "B365W", "B365L", "MaxW", "MaxL", "AvgW", "AvgL", "Wsets", "Lsets", "Best of"] + \
            [f"{s}{i}" for s in "WL" for i in range(1, 6)]:
        td[c] = pd.to_numeric(td[c], errors="coerce")
    for c in ["Tournament", "Location", "Series", "Tier", "Court", "Surface", "Round", "Winner", "Loser", "Comment",
              "series", "group", "competition"]:
        if c in td.columns:
            td[c] = td[c].astype(str).str.strip()
    return td


def load_table():
    cols = ["row_id", "tour", "level", "round", "tdate", "day", "date_kind", "name_a", "name_b", "ga", "gb", "a_won",
            "complete"]
    return pd.read_parquet(PRIVATE / "table.parquet", columns=cols)


def _explode_keys(t, col, side):
    k = t[["row_id", "tour", col]].copy()
    k["key"] = k[col].map(lambda s: sorted(table_keys(s)))
    k = k.explode("key").dropna(subset=["key"])
    return k[["row_id", "tour", "key"]].rename(columns={"row_id": f"row_{side}", "tour": "tour", "key": "key"})


def join():
    td = read_td()
    t = load_table()
    # note: in the results table a tour quarter-final carries level TQ/GQ (its round 'QF' starts with Q), so
    # levels are not used to drop qualifying; rounds Q1-Q4 are.
    t = t[(pd.to_datetime(t.tdate) >= "2015-12-01") & ~t["round"].astype(str).str.match(r"^Q\d")
          & ~t.level.isin(["ITF", "UTR", "CH", "CHQ", "D"])].copy()
    t["day_ts"], t["tdate_ts"] = pd.to_datetime(t.day), pd.to_datetime(t.tdate)
    A = _explode_keys(t, "name_a", "a")
    B = _explode_keys(t, "name_b", "b")
    td["wk"] = td.Winner.map(lambda s: "|".join(td_key(s)))
    td["lk"] = td.Loser.map(lambda s: "|".join(td_key(s)))
    td["wk_alias"] = td.Winner.map(td_alias_spelling)
    td["lk_alias"] = td.Loser.map(td_alias_spelling)

    def keys_for(r, side):
        out = set(td_keys(r.Winner if side == "w" else r.Loser))
        out.update(ALIASES[r.tour].get(r[f"{side}k_alias"], []))
        return sorted(out)

    td["wks"] = td.apply(lambda r: keys_for(r, "w"), axis=1)
    td["lks"] = td.apply(lambda r: keys_for(r, "l"), axis=1)
    W = td[["td_id", "tour", "wks", "lks"]].explode("wks").explode("lks").rename(columns={"wks": "kw", "lks": "kl"})
    P = A.merge(B, left_on="row_a", right_on="row_b", suffixes=("_a", "_b"))  # all key pairs of each table row
    P = P[P.tour_a == P.tour_b].rename(columns={"tour_a": "tour", "row_a": "row_id"})[["row_id", "tour", "key_a",
                                                                                         "key_b"]]
    cands = []
    for a_is_winner in (True, False):
        on = ["key_a", "key_b"] if a_is_winner else ["key_b", "key_a"]
        m = W.merge(P, left_on=["tour", "kw", "kl"], right_on=["tour"] + on)[["td_id", "tour", "row_id"]]
        m["a_is_td_winner"] = a_is_winner
        cands.append(m.drop_duplicates())
    c = pd.concat(cands, ignore_index=True)
    c = c.merge(td[["td_id", "Date", "w_games", "l_games", "Comment"]], on="td_id")
    c = c.merge(t[["row_id", "day_ts", "tdate_ts", "date_kind", "ga", "gb", "a_won", "complete", "level"]],
                on="row_id")
    dd = (c.Date - c.day_ts).dt.days
    dt = (c.Date - c.tdate_ts).dt.days
    c["date_ok"] = np.where(c.date_kind.eq("MATCH"), dd.abs() <= 1, (dt >= -3) & (dt <= 16))
    c["date_basis"] = np.where(c.date_kind.eq("MATCH"), "match date +-1 day", "within tournament window")
    c["winner_agrees"] = c.a_won.eq(c.a_is_td_winner.astype(int))
    c["games_agree"] = np.where(c.a_is_td_winner, (c.ga == c.w_games) & (c.gb == c.l_games),
                                (c.gb == c.w_games) & (c.ga == c.l_games))
    c = c[c.date_ok & c.winner_agrees].copy()
    c["dist"] = (c.Date - c.day_ts).dt.days.abs()
    c = c.sort_values(["td_id", "games_agree", "dist"], ascending=[True, False, True])
    best = c.drop_duplicates("td_id")
    best = best[~best.row_id.duplicated(keep=False) | best.games_agree]  # one table row per workbook row
    best = best.drop_duplicates("row_id")
    j = td.merge(best[["td_id", "row_id", "a_is_td_winner", "date_basis", "games_agree", "date_kind", "complete",
                       "level"]], on="td_id", how="left")
    j["matched"] = j.row_id.notna()
    j.drop(columns=["wks", "lks"]).to_parquet(CLOSE / "joined.parquet")
    print("rows", len(j), "matched", int(j.matched.sum()), f"{j.matched.mean():.4f}")
    um = j[~j.matched]
    names = pd.concat([um[["tour", "Winner"]].rename(columns={"Winner": "n"}),
                       um[["tour", "Loser"]].rename(columns={"Loser": "n"})]).value_counts().head(40)
    print("most frequent names in unmatched rows:\n", names.to_string())
    print(um.groupby(["tour", "file_year", "Tournament"]).size().sort_values(ascending=False).head(40).to_string())
    return j


# ------------------------------------------------------------------ predict (model's own walk-forward code)
def win_grids():
    """P(A wins the match) on the (pA, pB) lattice of stage 2, total and by number of sets, per format."""
    import stage2 as S2
    import stage3 as S3
    from markov import match_dist
    f = CLOSE / "win_grids.npz"
    if f.exists():
        z = np.load(f)
        return {k: z[k] for k in z.files}
    p = S2.P0 + S2.H * np.arange(S2.NP)
    pa, pb = np.meshgrid(p, p, indexing="ij")
    pa, pb = pa.ravel(), pb.ravel()
    out = {}
    for bo, tb in S2.FORMATS:
        classes = S3.part_classes(bo)
        full = np.zeros(len(pa))
        part = {c: np.zeros(len(pa)) for c in classes}
        for s in range(0, len(pa), 400):
            sl = slice(s, s + 400)
            _, MA, _, parts_a = match_dist(pa[sl], pb[sl], bo, tb, split=True, by_sets=True)
            full[sl] = MA.sum(axis=(1, 2))
            for c in classes:
                if c in parts_a:
                    part[c][sl] = np.asarray(parts_a[c]).sum(axis=(1, 2))
        out[f"{bo}_{tb}_full"] = full.reshape(S2.NP, S2.NP)
        for c in classes:
            out[f"{bo}_{tb}_s{c}"] = part[c].reshape(S2.NP, S2.NP)
        print("win grid", bo, tb, flush=True)
    np.savez(f, **out)
    return out


def predict():
    import stage2 as S2
    import stage3 as S3
    import validate as V
    j = pd.read_parquet(CLOSE / "joined.parquet")
    j = j[j.matched].copy()
    t = V.load_table()
    X = np.load(PRIVATE / "features.npy")
    F, meta, fmt = V.meta_of(t, X)
    PG = S3.PartGrids()
    WG = win_grids()
    G = S2.grids()
    MARG = {k: S2.marginals(v) for k, v in G.items()}
    del G
    pos = pd.Series(np.arange(len(t)), index=t.row_id.to_numpy())
    j["ix"] = pos.loc[j.row_id.astype(int).to_numpy()].to_numpy()
    j["test_year"] = pd.to_datetime(t.day.to_numpy()[j.ix]).year
    fp = pd.read_parquet(PRIVATE / f"fold_pred_{VARIANT}.parquet",
                         columns=["row_id", "year"] + [f"{VARIANT}_pm_{k}" for k in V.MGRID])
    j["in_fold_pred"] = j.row_id.isin(fp.row_id)
    j["p_a_win"] = np.nan
    j["pm_check_absdiff"] = np.nan
    j["mu_m_a"] = np.nan
    exact_checks = []
    for year in YEARS:
        sel = np.flatnonzero(j.test_year.to_numpy() == year)
        if not len(sel):
            continue
        mdl, s3 = V.stage_models_year(VARIANT, year)
        ix = j.ix.to_numpy()[sel]
        pw = np.full(len(ix), np.nan)
        pm = np.full((len(ix), len(V.MGRID)), np.nan)
        mum = np.full(len(ix), np.nan)
        for it in V.cal_inputs(mdl, F, meta, fmt, ix, PG, MARG):
            bo, tb = S2.FORMATS[it["f"]]
            classes = S3.part_classes(bo)
            lam = s3.lam(bo, it["pc"], it["group"])
            e = np.exp(lam) - 1.0
            Z = 1.0 + (e * it["pc"]).sum(axis=1)
            full = S3.interp_scalar(it["pa"], it["pb"], it["W"], WG[f"{bo}_{tb}_full"])
            parts = np.column_stack([S3.interp_scalar(it["pa"], it["pb"], it["W"], WG[f"{bo}_{tb}_s{c}"])
                                     for c in classes])
            pw[it["sel"]] = (full + (e * parts).sum(axis=1)) / Z
            for r in range(min(8, len(it["sel"]))):  # check against the exact chain used by predict.py
                jt, aw = S3.calibrated_joint(it["pa"][r], it["pb"][r], it["W"], bo, tb, s3, it["group"][r])
                exact_checks.append(abs(float(aw.sum() / jt.sum()) - pw[it["sel"][r]]))
            m = S3.reweight(it["pm_full"], it["pm_parts"], it["pc"], lam)
            vm = np.arange(m.shape[1]) - it["off"]
            pm[it["sel"]] = np.stack([m[:, vm > k].sum(axis=1) for k in V.MGRID], axis=1)
            mum[it["sel"]] = m @ vm
        j.loc[j.index[sel], "p_a_win"] = pw
        j.loc[j.index[sel], "mu_m_a"] = mum
        stored = fp.set_index("row_id").reindex(j.row_id.to_numpy()[sel])[[f"{VARIANT}_pm_{k}" for k in V.MGRID]]
        j.loc[j.index[sel], "pm_check_absdiff"] = np.abs(stored.to_numpy() - pm).max(axis=1)
        print(year, len(sel), "max |stored - recomputed| P(margin>k):",
              np.nanmax(j.loc[j.index[sel], "pm_check_absdiff"].to_numpy()), flush=True)
    j["p_w"] = np.where(j.a_is_td_winner, j.p_a_win, 1 - j.p_a_win)  # model P(tennis-data winner wins)
    j["exact_check_max_absdiff"] = float(np.max(exact_checks))
    print("P(win) grid vs exact chain:", len(exact_checks), "rows, max abs diff", np.max(exact_checks),
          "mean", np.mean(exact_checks))
    j.to_parquet(CLOSE / "joined_pred.parquet")


# ------------------------------------------------------------------ test
def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def _ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def logistic_fit(Xm, y, l2=1e-6):
    """Newton logistic regression with standard errors (for the 'does the model add to the market' check)."""
    b = np.zeros(Xm.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-Xm @ b))
        g = Xm.T @ (y - p) - l2 * b
        H = (Xm * (p * (1 - p))[:, None]).T @ Xm + l2 * np.eye(len(b))
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < 1e-10:
            break
    cov = np.linalg.inv(H)
    return b, np.sqrt(np.diag(cov))


def prepare_eval():
    j = pd.read_parquet(CLOSE / "joined_pred.parquet")
    n0 = len(j)
    j = j[j.Comment.astype(str).str.strip().eq("Completed") & j.complete.astype(bool) & j.p_w.notna()]
    j = j[j.in_fold_pred]  # the model's walk-forward test set (completed, usable rows)
    # orient each game on a fixed coin (row_id parity) so that 'side A' is not always the winner
    flip = (j.row_id.astype(int) % 2 == 1).to_numpy()
    out = pd.DataFrame({
        "td_id": j.td_id.to_numpy(), "row_id": j.row_id.astype(int).to_numpy(), "tour": j.tour.to_numpy(),
        "competition": j.competition.to_numpy(), "year": j.Date.dt.year.to_numpy(),
        "date_basis": j.date_basis.to_numpy(), "games_agree": j.games_agree.to_numpy(),
        "p": np.where(flip, 1 - j.p_w, j.p_w), "y": np.where(flip, 0, 1).astype(float),
        "w_games": j.w_games.to_numpy(), "l_games": j.l_games.to_numpy(),
    })
    for bk in ("PS", "B365", "Max", "Avg"):
        ow, ol = j[f"{bk}W"].to_numpy(), j[f"{bk}L"].to_numpy()
        ok = (ow > 1.0) & (ol > 1.0)
        out[f"o_{bk}_a"] = np.where(ok, np.where(flip, ol, ow), np.nan)
        out[f"o_{bk}_b"] = np.where(ok, np.where(flip, ow, ol), np.nan)
    return out, n0


def boot_roi(ret, rng, B=10000):
    n = len(ret)
    if n == 0:
        return np.nan, np.nan, 0
    idx = rng.integers(0, n, (B, n)) if n * B <= 3e8 else None
    if idx is None:
        bs = np.array([ret[rng.integers(0, n, n)].mean() for _ in range(B)])
    else:
        bs = ret[idx].mean(axis=1)
    return float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975)), int(B * n)


def test():
    rng = np.random.default_rng(20261218)
    d, n_joined = prepare_eval()
    draws = 0
    has_ps = d.o_PS_a.notna() & d.o_PS_b.notna()
    q_raw = (1 / d.o_PS_a) / (1 / d.o_PS_a + 1 / d.o_PS_b)  # Pinnacle closing, margin removed proportionally
    q_avg = (1 / d.o_Avg_a) / (1 / d.o_Avg_a + 1 / d.o_Avg_b)
    d["q"] = np.where(has_ps, q_raw, q_avg)
    d["q_src"] = np.where(has_ps, "Pinnacle", "OddsPortal average")
    d = d[d.q.notna()].reset_index(drop=True)
    rows, summ = [], []
    comps = ["ALL", "ATP", "WTA"] + sorted(d.competition.unique())

    def subset(cname):
        if cname == "ALL":
            return d
        if cname in ("ATP", "WTA"):
            return d[d.tour.eq("M" if cname == "ATP" else "W")]
        return d[d.competition.eq(cname)]

    for cname in comps:
        s = subset(cname)
        if len(s) == 0:
            continue
        p, q, y = s.p.to_numpy(), s.q.to_numpy(), s.y.to_numpy()
        base = {"competition": cname, "market": "match winner (closing)", "n_games": len(s),
                "years": f"{s.year.min()}-{s.year.max()}",
                "brier_model": np.mean((p - y) ** 2), "brier_market": np.mean((q - y) ** 2), "brier_coin": 0.25,
                "logloss_model": _ll(p, y).mean(), "logloss_market": _ll(q, y).mean(),
                "fav_hit_model": np.mean((p > 0.5) == (y == 1)), "fav_hit_market": np.mean((q > 0.5) == (y == 1))}
        # spec table: hit rate of the model's side (p > 0.5) at |p - 0.5| >= thr, Wilson vs 52.38%
        for thr in (0.0, 0.03, 0.05, 0.08):
            m = np.abs(p - 0.5) >= thr
            k = int(((p[m] > 0.5) == (y[m] == 1)).sum())
            lo, hi = wilson(k, int(m.sum()))
            rows.append({**{kk: base[kk] for kk in ("competition", "market", "years")}, "table": "model side p>0.5",
                         "threshold": f"|p-0.5|>={thr:.2f}", "n": int(m.sum()), "hits": k,
                         "hit_rate": k / max(m.sum(), 1), "wilson_lo": lo, "wilson_hi": hi, "breakeven": BE,
                         "market_fav_hit_same_games": np.mean((q[m] > 0.5) == (y[m] == 1)) if m.any() else np.nan,
                         "mean_price_breakeven": np.nan, "roi": np.nan, "roi_lo": np.nan, "roi_hi": np.nan,
                         "book": ""})
        # value bets: the side where the model's probability exceeds the market's by >= thr, at closing prices
        edge_a = p - q
        for book in ("PS", "Avg", "Max", "B365"):
            oa, ob = s[f"o_{book}_a"].to_numpy(), s[f"o_{book}_b"].to_numpy()
            okb = np.isfinite(oa) & np.isfinite(ob)
            for thr in (0.0, 0.03, 0.05, 0.08):
                bet_a = edge_a > 0
                m = okb & (np.abs(edge_a) >= max(thr, 1e-12))
                won = np.where(bet_a, y == 1, y == 0)[m]
                price = np.where(bet_a, oa, ob)[m]
                ret = np.where(won, price - 1, -1.0)
                lo_r, hi_r, nd = boot_roi(ret, rng, 10000 if book == "PS" else 2000)
                draws += nd
                k = int(won.sum())
                lo, hi = wilson(k, int(m.sum()))
                rows.append({"competition": cname, "market": "match winner (closing)", "years": base["years"],
                             "table": "value side (model p > market p)", "threshold": f"|p-q|>={thr:.2f}",
                             "n": int(m.sum()), "hits": k, "hit_rate": k / max(m.sum(), 1), "wilson_lo": lo,
                             "wilson_hi": hi, "breakeven": BE,
                             "market_fav_hit_same_games": np.nan,
                             "mean_price_breakeven": float(np.mean(1 / price)) if m.any() else np.nan,
                             "roi": float(ret.mean()) if m.any() else np.nan, "roi_lo": lo_r, "roi_hi": hi_r,
                             "book": {"PS": "Pinnacle closing", "Avg": "OddsPortal average closing",
                                      "Max": "OddsPortal best closing (optimistic)", "B365": "Bet365 closing"}[book]})
        # does the model add information to the closing price? outcome ~ logit(q) + logit(p)
        Xm = np.column_stack([np.ones(len(s)), logit(q), logit(p)])
        b, se = logistic_fit(Xm, y)
        base.update({"coef_market": b[1], "se_market": se[1], "coef_model": b[2], "se_model": se[2],
                     "mean_abs_p_minus_q": np.mean(np.abs(p - q)), "corr_p_q": np.corrcoef(p, q)[0, 1]})
        # paired game bootstrap of the Brier difference model - market
        dB = (p - y) ** 2 - (q - y) ** 2
        idx = rng.integers(0, len(s), (2000, len(s)))
        bs = dB[idx].mean(axis=1)
        draws += idx.size
        base.update({"brier_diff_model_minus_market": dB.mean(), "brier_diff_lo": np.quantile(bs, 0.025),
                     "brier_diff_hi": np.quantile(bs, 0.975)})
        summ.append(base)
    res = pd.DataFrame(rows)
    res.to_csv(RESULTS / "closing_line_test.csv", index=False, float_format="%.5f")
    sm = pd.DataFrame(summ)
    sm.insert(0, "section", "scores")
    # calibration deciles of the market and of the model (reference)
    cal = []
    for name, col in (("market (Pinnacle de-vigged)", "q"), ("model", "p")):
        v = np.concatenate([d[col].to_numpy(), 1 - d[col].to_numpy()])
        yy = np.concatenate([d.y.to_numpy(), 1 - d.y.to_numpy()])
        bins = np.clip((v * 10).astype(int), 0, 9)
        for bnum in range(10):
            m = bins == bnum
            cal.append({"section": "calibration", "competition": "ALL", "market": name,
                        "decile": f"{bnum / 10:.1f}-{(bnum + 1) / 10:.1f}", "n_games": int(m.sum()),
                        "mean_pred": v[m].mean() if m.any() else np.nan, "observed": yy[m].mean() if m.any() else np.nan})
    # coverage of the join
    j = pd.read_parquet(CLOSE / "joined_pred.parquet")
    allj = pd.read_parquet(CLOSE / "joined.parquet")
    cov = allj.groupby(["competition", "file_year"]).agg(td_rows=("td_id", "size"), matched=("matched", "sum")) \
        .reset_index()
    cov["match_rate"] = cov.matched / cov.td_rows
    ev = d.groupby(["competition", "year"]).size().rename("n_test").reset_index().rename(columns={"year": "file_year"})
    cov = cov.merge(ev, on=["competition", "file_year"], how="left").fillna({"n_test": 0})
    cov.insert(0, "section", "coverage")
    um = allj[~allj.matched].groupby(["tour", "file_year", "Tournament"]).size().rename("unmatched_rows").reset_index()
    um.insert(0, "section", "unmatched_competition_season")
    checks = pd.DataFrame([{
        "section": "checks", "competition": "ALL",
        "td_rows": len(allj), "matched": int(allj.matched.sum()), "match_rate": allj.matched.mean(),
        "matched_games_agree": float(j.games_agree.mean()),
        "matched_date_basis_match": int((j.date_basis == "match date +-1 day").sum()),
        "matched_date_basis_window": int((j.date_basis != "match date +-1 day").sum()),
        "max_abs_diff_recomputed_vs_stored_P(margin>k)": float(j.pm_check_absdiff.max()),
        "not_in_fold_pred": int((~j.in_fold_pred).sum()),
        "excluded_not_completed": int((~(j.Comment.astype(str).str.strip().eq("Completed") & j.complete)).sum()),
        "n_test_games": len(d), "price_src_pinnacle": int((d.q_src == "Pinnacle").sum()),
        "bootstrap_draws": int(draws)}])
    by = []
    for (tour, yr), s in d.groupby([d.tour.map({"M": "ATP", "W": "WTA"}), "year"]):
        p, q, y = s.p.to_numpy(), s.q.to_numpy(), s.y.to_numpy()
        oa, ob = s.o_PS_a.to_numpy(), s.o_PS_b.to_numpy()
        okb = np.isfinite(oa) & np.isfinite(ob)
        bet_a = p > q
        won = np.where(bet_a, y == 1, y == 0)[okb]
        price = np.where(bet_a, oa, ob)[okb]
        ret = np.where(won, price - 1, -1.0)
        by.append({"section": "by_year", "competition": tour, "file_year": yr, "n_games": len(s),
                   "brier_model": np.mean((p - y) ** 2), "brier_market": np.mean((q - y) ** 2),
                   "fav_hit_model": np.mean((p > 0.5) == (y == 1)), "fav_hit_market": np.mean((q > 0.5) == (y == 1)),
                   "n_bets_pinnacle": int(okb.sum()), "roi_pinnacle_value_side": ret.mean() if okb.any() else np.nan})
    checks["P(win)_grid_vs_exact_chain_max_absdiff"] = float(j.exact_check_max_absdiff.max())
    out = pd.concat([checks, sm, pd.DataFrame(by), pd.DataFrame(cal), cov, um], ignore_index=True)
    out.to_csv(RESULTS / "closing_line_summary.csv", index=False, float_format="%.5f")
    pd.set_option("display.width", 250)
    print(checks.T.to_string())
    print(sm[["competition", "n_games", "brier_model", "brier_market", "logloss_model", "logloss_market",
              "fav_hit_model", "fav_hit_market", "coef_market", "coef_model", "se_model",
              "brier_diff_model_minus_market", "brier_diff_lo", "brier_diff_hi"]].round(4).to_string())
    print(res[(res.competition == "ALL")].round(4).to_string())
    print("draws", draws)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    steps = {"download": download, "join": join, "predict": predict, "test": test}
    for name in (list(steps) if cmd == "all" else [cmd]):
        steps[name]()
