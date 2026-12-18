"""Book-line test (final exam, never tuned on): the owner's logged soccer lines in BOOK_LINES.csv.

For every row in families PERIOD / TOTAL / CORNERS the model gives p(side wins | decided) from data before the game:
the game is added to the games table as a query row dated one day before its listed date (no result, never learned
from), stage 1 walks all games, the 2026 stage-2 fold model (fitted on games before 1 Jan 2026) and the calibration
fitted on 2021-2025 give the probability. Columns used: card_id, competition, date, home, away, family, side, line,
result (WIN/LOSS), game_key.

  python booklines.py   -> results/booklines_rows.csv, results/booklines_summary.csv
"""
from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
import experiments as X  # noqa: E402
import predict as PR  # noqa: E402

BOOK = Path("/tmp/claude-0/s/040641852826/scratchpad/book_lines/BOOK_LINES.csv")
PRIV = X.PRIV
RES = HERE / "results"
FAM = {"PERIOD": "fh", "TOTAL": "ft", "CORNERS": "corners"}
BREAK_EVEN = 1 / 1.91
# rows whose date is only an upper bound (game that day or up to 4 days earlier): query 5 days before the listed date,
# so only results dated at least 5 days before it (one day before the earliest possible game day) are used
LAG = {"REPORTING_DATE_UPPER_BOUND": 5, "NEIGHBOUR_CARD_REPORTING_DATE": 5}


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def load_book(path=BOOK):
    b = pd.read_csv(path)
    b = b[(b.sport == "Soccer") & b.family.isin(FAM) & b.result.isin(["WIN", "LOSS"])].copy()
    b["fam"] = b.family.map(FAM)
    b["date"] = pd.to_datetime(b.date)
    return b.reset_index(drop=True)


def resolve(b, g):
    """Resolve competition and team keys with the same resolver predict.py uses (identity only, no ratings)."""
    import export
    P = M.Params(**json.loads((HERE / "params/stage1_params.json").read_text()))
    teams = pd.read_csv(PRIV / "tables/teams.csv")
    recent = g[g.date >= pd.Timestamp("2023-01-01")]
    tc = pd.concat([recent[["kh", "comp", "date"]].rename(columns={"kh": "k"}),
                    recent[["ka", "comp", "date"]].rename(columns={"ka": "k"})])
    comps_of = tc.groupby("k").comp.agg(lambda x: ";".join(pd.unique(x)))
    last = tc.groupby("k").date.max()
    lastc = tc.sort_values("date").groupby("k").comp.last()
    trows = [dict(key=r.key, name=str(r.name), names=str(r.names) if isinstance(r.names, str) else str(r.name), comps=comps_of.get(r.key, ""), ng=int(r.n),
                  last=int((last.get(r.key, pd.Timestamp("2000-01-01")) - pd.Timestamp("1970-01-01")).days),
                  last_comp=lastc.get(r.key, "")) for r in teams.itertuples()]
    crows = [dict(comp=c) for c in sorted(g.comp.unique())]
    R = PR.Resolver(trows, crows)
    games = b.drop_duplicates("game_key")[["game_key", "competition", "date", "home", "away", "neutral", "date_basis"]].copy()
    out = []
    for r in games.itertuples():
        comp = R.comp(r.competition)
        women = bool(pd.Series([r.competition]).str.contains("Women|Femenil|NWSL", case=False).iloc[0])
        hi, hb = R.team(r.home, comp, None, women)
        ai, ab = R.team(r.away, comp, None, women)
        kh = trows[hi]["key"] if hi is not None else "unknown|" + PR.norm(r.home)
        ka = trows[ai]["key"] if ai is not None else "unknown|" + PR.norm(r.away)
        c = comp
        if c is None:
            c = (trows[hi]["last_comp"] if hi is not None else "") or (trows[ai]["last_comp"] if ai is not None else "")
            c = c or "__unknown__"
        out.append(dict(game_key=r.game_key, comp=c, comp_matched=comp is not None, kh=kh, ka=ka,
                        home_how=hb, away_how=ab, home_name=trows[hi]["name"] if hi is not None else "",
                        away_name=trows[ai]["name"] if ai is not None else "",
                        neutral=int(r.neutral) if pd.notna(r.neutral) else 0,
                        qdate=r.date - pd.Timedelta(days=LAG.get(r.date_basis, 1))))
    return pd.DataFrame(out)


def run():
    b = load_book()
    g = X.load()
    q = resolve(b, g)
    flags = g.groupby("comp").agg(intl_club=("intl_club", "max"), cup=("cup", "max"), women=("women", "max"))
    qr = pd.DataFrame({"comp": q.comp, "country": "", "date": q.qdate, "home": q.kh, "away": q.ka, "kh": q.kh,
                       "ka": q.ka, "ft_h": np.nan, "ft_a": np.nan, "ht_h": np.nan, "ht_a": np.nan, "c_h": np.nan,
                       "c_a": np.nan, "s_h": np.nan, "s_a": np.nan, "st_h": np.nan, "st_a": np.nan,
                       "neutral": q.neutral, "src": "query", "ref": q.game_key})
    qr["women"] = qr.comp.map(flags.women).fillna(False).astype(bool)
    qr["intl_club"] = qr.comp.map(flags.intl_club).fillna(False).astype(bool)
    qr["cup"] = qr.comp.map(flags.cup).fillna(False).astype(bool)
    gg = pd.concat([g[g.date <= q.qdate.max()], qr], ignore_index=True)
    gg["_q"] = gg.src == "query"
    gg = gg.sort_values(["date", "_q", "comp", "kh"], kind="stable").reset_index(drop=True)
    P = M.Params(**json.loads((HERE / "params/stage1_params.json").read_text()))
    e, *_ = M.encode(gg)
    o, _ = M.run(e, P)
    Xf = M.features(o, gg)
    qi = np.flatnonzero(gg._q.to_numpy())
    qkey = gg.ref.to_numpy()[qi]
    choice = json.loads((HERE / "results/choice.json").read_text())
    cal = json.loads((HERE / "results/choice_2026.json").read_text())   # calibration fitted on 2021-2025
    means = {}
    for f in M.FAMILIES:
        m1 = {"ft": o["lh"] + o["la"], "fh": o["lfh"], "corners": o["lch"] + o["lca"]}[f][qi]
        mode = choice[f]["mean"]
        if mode in ("m2", "mb"):
            reg = pickle.loads((PRIV / f"folds/stage2_2026_{f}.pkl").read_bytes())
            m2 = reg.predict(Xf.iloc[qi])
            m = m2 if mode == "m2" else 0.5 * (m1 + m2)
        else:
            m = m1
        means[f] = dict(zip(qkey, m))
    rows = []
    for r in b.itertuples():
        f = r.fam
        mean = means[f][r.game_key]
        po, pu, push = PR.line_probs(mean, cal[f], r.line)
        p = po if r.side == "OVER" else pu
        pd_ = p / max(1e-9, 1 - push)
        rows.append(dict(card_id=r.card_id, game_key=r.game_key, competition=r.competition, date=r.date.date(),
                         home=r.home, away=r.away, family=r.family, side=r.side, line=r.line, result=r.result,
                         synthetic_side=r.synthetic_side, mean=round(mean, 4), p=round(pd_, 5), p_push=round(push, 5),
                         y=int(r.result == "WIN")))
    R = pd.DataFrame(rows).merge(q[["game_key", "comp", "comp_matched", "kh", "ka", "home_how", "away_how", "qdate"]],
                                 on="game_key")
    R["query_lag_days"] = (pd.to_datetime(R.date) - R.qdate).dt.days
    # naive benchmark: the side's frequency in the same competition over the three years before the game
    Y = X.targets(g)
    base = []
    for r in R.itertuples():
        f = FAM[r.family]
        m = (g.comp.to_numpy() == r.comp) & np.isfinite(Y[f]) & (g.date >= r.qdate - pd.Timedelta(days=1095)).to_numpy() \
            & (g.date < r.qdate).to_numpy()
        if m.sum() < 50:
            m = np.isfinite(Y[f]) & (g.date >= r.qdate - pd.Timedelta(days=1095)).to_numpy() & (g.date < r.qdate).to_numpy()
        y = Y[f][m]
        over, under = (y > r.line).mean(), (y < r.line).mean()
        p = over / max(1e-9, over + under) if r.side == "OVER" else under / max(1e-9, over + under)
        base.append(min(max(p, 1e-4), 1 - 1e-4))
    R["p_base_rate"] = np.round(base, 5)
    R = R.drop(columns=["qdate"])
    R.to_csv(RES / "booklines_rows.csv", index=False)
    S = summary(R)
    S.to_csv(RES / "booklines_summary.csv", index=False)
    subsets(R).to_csv(RES / "booklines_subsets.csv", index=False)
    print(S.to_string(), flush=True)
    return R, S


def summary(R, groups=("ALL", "PERIOD", "TOTAL", "CORNERS", "LOGGED_SIDES_ONLY", "UPPER_BOUND_DATES")):
    out = []
    for grp in groups:
        if grp == "ALL":
            d = R
        elif grp == "LOGGED_SIDES_ONLY":      # synthetic complements dropped: p>0.5 means the model backs the logged side
            d = R[R.synthetic_side == 0]
        elif grp == "UPPER_BOUND_DATES":
            d = R[R.query_lag_days > 1]
        else:
            d = R[R.family == grp]
        if not len(d):
            continue
        brier = float(((d.p - d.y) ** 2).mean())
        row = dict(group=grp, rows=len(d), contracts=int((d.p > 0.5).sum()), brier=round(brier, 4), brier_half=0.25,
                   logloss=round(float(-(d.y * np.log(d.p) + (1 - d.y) * np.log(1 - d.p)).mean()), 4))
        if "p_base_rate" in d:
            pb = d.p_base_rate
            row["brier_base_rate"] = round(float(((pb - d.y) ** 2).mean()), 4)
            row["logloss_base_rate"] = round(float(-(d.y * np.log(pb) + (1 - d.y) * np.log(1 - pb)).mean()), 4)
            sb = d[pb > 0.5]
            row["hit_base_rate_pick"] = round(float(sb.y.mean()), 4) if len(sb) else np.nan
            row["agree_with_base_rate_pick"] = round(float(((d.p > 0.5) == (pb > 0.5)).mean()), 4)
        for thr in (0.0, 0.03, 0.05, 0.08):
            s = d[(d.p > 0.5) & ((d.p - 0.5) >= thr)] if thr > 0 else d[d.p > 0.5]
            k, n = int(s.y.sum()), len(s)
            lo, hi = wilson(k, n)
            row[f"n_{thr}"] = n
            row[f"hit_{thr}"] = round(k / n, 4) if n else np.nan
            row[f"lo_{thr}"] = round(lo, 4) if n else np.nan
            row[f"hi_{thr}"] = round(hi, 4) if n else np.nan
            row[f"mean_p_{thr}"] = round(float(s.p.mean()), 4) if n else np.nan
        out.append(row)
    return pd.DataFrame(out)


def subsets(R):
    """Where does the model differ from the naive base rate, and lines near even (where 1.91 pricing is plausible)."""
    pk = R[R.p > 0.5]
    tests = [("model pick differs from base-rate pick", pk.p_base_rate < 0.5),
             ("model pick = base-rate pick", pk.p_base_rate > 0.5),
             ("model p - base-rate p >= 0.05 (same side)", (pk.p - pk.p_base_rate >= 0.05) & (pk.p_base_rate > 0.5)),
             ("lines near even: 0.4 <= base-rate p <= 0.6", (pk.p_base_rate >= 0.4) & (pk.p_base_rate <= 0.6)),
             ("lines near even, logged sides only", (pk.p_base_rate >= 0.4) & (pk.p_base_rate <= 0.6) & (pk.synthetic_side == 0))]
    rows = []
    for name, m in tests:
        d = pk[m]
        k, n = int(d.y.sum()), len(d)
        lo, hi = wilson(k, n)
        rows.append(dict(subset=name, contracts=n, games=d.game_key.nunique(), hit=round(k / n, 4) if n else np.nan,
                         lo=round(lo, 4), hi=round(hi, 4), mean_p=round(float(d.p.mean()), 4) if n else np.nan,
                         mean_p_base_rate=round(float(d.p_base_rate.mean()), 4) if n else np.nan))
    return pd.DataFrame(rows)


def versus_base_rate(R, boot=200_000, seed=11):
    """Game-level bootstrap of the model minus the naive base rate on the same rows: Brier difference (all rows, logged
    sides) and hit-rate difference of the two picks. Negative Brier difference = model better. Adds its resample count
    to results/simulation.json."""
    rng = np.random.default_rng(seed)
    out, used = [], 0
    for name, d in (("all rows", R), ("logged sides only", R[R.synthetic_side == 0]),
                    ("lines near even (base 0.4-0.6)", R[(R.p_base_rate >= 0.4) & (R.p_base_rate <= 0.6)])):
        keys = d.game_key.unique()
        gi = pd.Categorical(d.game_key, categories=keys).codes
        db = (d.p - d.y) ** 2 - (d.p_base_rate - d.y) ** 2
        hm = ((d.p > 0.5) * d.y).to_numpy(float); nm = (d.p > 0.5).to_numpy(float)
        hb = ((d.p_base_rate > 0.5) * d.y).to_numpy(float); nb_ = (d.p_base_rate > 0.5).to_numpy(float)
        sums = [np.bincount(gi, weights=w, minlength=len(keys)) for w in (db.to_numpy(), np.ones(len(d)), hm, nm, hb, nb_)]
        res = {"brier": [], "hit": []}
        for lo in range(0, boot, 20000):
            nb = min(20000, boot - lo)
            idx = rng.integers(0, len(keys), size=(nb, len(keys)))
            S = [x[idx].sum(1) for x in sums]
            res["brier"].append(S[0] / S[1])
            res["hit"].append(S[2] / np.maximum(S[3], 1) - S[4] / np.maximum(S[5], 1))
            used += idx.size
        bd, hd = np.concatenate(res["brier"]), np.concatenate(res["hit"])
        out.append(dict(subset=name, rows=len(d), games=len(keys), brier_model=round(float(((d.p - d.y) ** 2).mean()), 4),
                        brier_base_rate=round(float(((d.p_base_rate - d.y) ** 2).mean()), 4),
                        brier_diff=round(float(db.mean()), 4), brier_diff_lo=round(float(np.quantile(bd, 0.025)), 4),
                        brier_diff_hi=round(float(np.quantile(bd, 0.975)), 4), p_model_not_better=round(float((bd >= 0).mean()), 4),
                        hit_model_pick=round(float(hm.sum() / nm.sum()), 4), hit_base_pick=round(float(hb.sum() / nb_.sum()), 4),
                        hit_diff_lo=round(float(np.quantile(hd, 0.025)), 4), hit_diff_hi=round(float(np.quantile(hd, 0.975)), 4),
                        resamples=boot))
    T = pd.DataFrame(out)
    T.to_csv(RES / "booklines_vs_base_rate.csv", index=False)
    sj = RES / "simulation.json"
    if sj.exists():
        J = json.loads(sj.read_text())
        J["draws"] = int(J["draws"]) + used
        J["booklines_vs_base_rate_resample_draws"] = used
        sj.write_text(json.dumps(J, indent=1))
    return T


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "versus":
        print(versus_base_rate(pd.read_csv(RES / "booklines_rows.csv")).to_string())
    elif len(sys.argv) > 1 and sys.argv[1] == "subsets":
        R = pd.read_csv(RES / "booklines_rows.csv")
        subsets(R).to_csv(RES / "booklines_subsets.csv", index=False)
        summary(R).to_csv(RES / "booklines_summary.csv", index=False)
    else:
        run()
