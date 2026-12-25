"""Full retrain of the bookmaker-free cricket model on one rebuilt table (plan_20261223.md, round two). Research machine only.

    python retrain.py table               r2/table.parquet: the 21 Dec 2026 archive plus the verified added rows, ratings replayed, derived stats
    python retrain.py check               the fitting code on the 17 Dec table must return the stored 17 Dec walk-forward models
    python retrain.py fit ARM [KEY ...]   mean models of an arm, refitted every 1 January 2012..2026 and (2027) on everything
    python retrain.py arm ARM             spreads, chase settings, over-10 correction and probabilities on the served model's test lines
    python retrain.py vht ARM             the Vijay Hazare Trophy serving rule with an arm's models -> results/vht_retrain_20261223.csv
    python retrain.py serve COMP KEY      the same five conditions for any competition, e.g. serve SMAT T20_total -> results/serve_smat_20261225.csv
                                          a third word names a rows file of a competition that is not in the training table (round three)
    python retrain.py final               release, retrain before the gap fill and refit on the same matches and lines
    python retrain.py score               every comparison -> results/retrain_20261223.csv and the verdict

With CRICKET_TRAINING=<folder> every input is read from that folder and every result goes to its work/ subfolder (refit.py does this).

Arms: R plain full retrain; G1, G2, G3 the same with one group of derived stats (derived.py). No price or line is read anywhere."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import derived as DV  # noqa: E402
import free_fit as FF  # noqa: E402
import free_lab as L  # noqa: E402
import lab_run as X  # noqa: E402
import lab_tables as T  # noqa: E402
import lab_vht as V  # noqa: E402
import validate as VA  # noqa: E402

M = L.M
HOME = os.environ.get("CRICKET_TRAINING")                    # the hand-over folder data/cricket/final_training (refit.py)
if HOME:
    IN = Path(HOME).resolve()
    R2 = IN / "work"
    R2.mkdir(exist_ok=True)
    T.DATA, X.OUT, V.CSV = IN, IN / "settings", [IN / "vht_wikipedia_20261223.csv"]
else:
    IN = R2 = T.DATA / "r2"
WF = R2 / "wf"
CUTOFF_UTC = "2026-12-21T13:00:00Z"       # the owner's training cutoff: 22 December 2026, 12:00 AM AEDT. Only matches finished by then count
LAST = "2026-12-21"                      # newest match date that can count; its matches need a start time that proves they were over
ARMS = {"R": [], "G1": DV.GROUPS["G1"], "G2": DV.GROUPS["G2"], "G3": DV.GROUPS["G3"]}
CHOSEN = L.committed()["chosen"]
BASE_KEYS = [k for k in VA.TARGETS if k not in L.KEYS]


# ------------------------------------------------------------------------------------------------ one table
def smat(inn):
    """Usable SMAT matches that Cricsheet does not hold, read from Wikipedia (2016-17 zones, 2025-26). Flashscore rows are not used: its terms forbid it."""
    w = pd.read_csv(T.DATA / "smat_wikipedia_20261223.csv")
    w = w[w.status.isin(["complete", "tie, super over"])].assign(date=lambda d: pd.to_datetime(d.date)).sort_values("date", kind="stable")
    same = {"Jammu and Kashmir": "Jammu & Kashmir", "Hyderabad": "Hyderabad (India)"}
    for c in ("batted_first", "batted_second"):
        w[c] = w[c].replace(same)
        w.loc[w[c].eq("Keralam") & w.season.lt("2024-25"), c] = "Kerala"                 # the names Cricsheet used in those seasons
        w.loc[w[c].eq("Himachal Pradesh") & w.season.lt("2022-23"), c] = "Himachal"
    old = {}
    for r in inn[(inn.comp == "SMAT") & (inn.inns == 1)].itertuples():
        old.setdefault(frozenset((r.bat, r.bowl)), []).append(r.date)
    dup = np.array([any(abs((d - r.date).days) <= 3 for d in old.get(frozenset((r.batted_first, r.batted_second)), [])) for r in w.itertuples()])
    print("SMAT", len(w), "usable, already in Cricsheet within 3 days:", int(dup.sum()), flush=True)
    return w[~dup]


def rows(w, inn, comp, event, fmt="ODI", gender="male", tag=None):
    """Innings rows of matches known by totals only: no over-by-over runs, no players, no invented value (all of those stay missing)."""
    import data as DA
    n_ov = 50 if fmt == "ODI" else 20
    balls = lambda o: int(o) * 6 + round((o % 1) * 10)
    base = inn[(inn.fmt == fmt) & (inn.team_type == "club") & (inn.gender == gender)].iloc[-1].to_dict()
    base.update(comp=comp, event=event, bpo=6, sched_overs=n_ov, gender=gender, toss_winner="", toss_decision="", winner="", result="", method="", city="",
                n_players=11, cum_runs=[], cum_wkts=[], xi_bat=[], xi_bowl=[])
    out = []
    for n, r in enumerate(w.itertuples()):
        a, b = r.batted_first, r.batted_second
        for k, (bat, bowl, tot, wk, ov) in enumerate(((a, b, r.runs_first, r.wkts_first, r.overs_first), (b, a, r.runs_second, r.wkts_second, r.overs_second)), 1):
            out.append(dict(base, match_id=f"{tag or comp.lower()}_{r.season}_{n:04d}", date=pd.Timestamp(r.date), season=r.season, venue="" if pd.isna(r.venue) else str(r.venue), inns=k, bat=bat, bowl=bowl,
                            total=int(tot), wkts=int(wk), legal_balls=balls(ov), last_over=int(np.ceil(ov)), target_runs=np.nan if k == 1 else int(r.runs_first) + 1,
                            target_overs=np.nan if k == 1 else n_ov))
    d = DA.settle(pd.DataFrame(out))
    for c in [c for c in d.columns if c.startswith("valid_o")]:
        d[c] = False
    return d[inn.columns]


def gap_fill(inn, path=None):
    """The rows of the data stage of 24 Dec 2026 (gap_fill_rows.csv.gz, corrections applied): totals, wickets and balls; no over-by-over score and no team sheet.

    valid_total is the file's own: a shortened or unexplained innings settles nothing. Over-by-over targets stay empty."""
    d = pd.read_csv(path or IN / "gap_fill_rows.csv.gz", low_memory=False, dtype={"match_id": str, "season": str}).assign(date=lambda x: pd.to_datetime(x.date))
    assert not set(d.match_id) & set(inn.match_id) and not d.duplicated(["match_id", "inns"]).any() and d.date.max() <= pd.Timestamp(LAST)
    if "in_ratings" in d:                                       # a block that did harm stays in the file, marked, and feeds nothing
        d = d[d.in_ratings.astype(bool)].reset_index(drop=True)
    for c in ("venue", "city", "toss_winner", "toss_decision", "winner", "result", "method"):
        d[c] = d[c].fillna("")
    alloc = np.where(d.fmt.eq("ODI"), 50, 20)
    first = d[d.inns.eq(1)].set_index("match_id")
    full = d.match_id.map(first.valid_total).fillna(False).astype(bool) & d.method.eq("") & d.sched_overs.eq(alloc)
    q = d.inns.eq(2) & full & d.target_runs.isna()                               # the target of a full match without a rain rule (as lab_run.fill_targets)
    d.loc[q, "target_runs"], d.loc[q, "target_overs"] = d.match_id[q].map(first.total) + 1, alloc[q]
    d["season"] = np.where(d.comp.isin(["VHT"]), d.season.str.replace("/", "-"), d.season)
    d["y_total"], d["valid_total"] = d.total, d.valid_total.astype(bool)
    for c in ("cum_runs", "cum_wkts", "xi_bat", "xi_bowl"):
        d[c] = [[] for _ in range(len(d))]
    for c in inn.columns.difference(d.columns):
        assert c[:3] in ("y_o", "w_o") or c.startswith("valid_o"), c
        d[c] = False if c.startswith("valid_o") else np.nan
    return d[inn.columns]


def added(inn):
    out = [rows(smat(inn), inn, "SMAT", "Syed Mushtaq Ali Trophy", "T20")]
    v = V.matches()
    for c in ("batted_first", "batted_second"):
        v[c] = v[c].replace(V.SAME)
    out.append(rows(v, inn, "VHT", "Vijay Hazare Trophy", tag="vht"))
    if (IN / "gap_fill_rows.csv.gz").exists():
        out.append(gap_fill(inn))
    a = pd.concat(out, ignore_index=True)
    assert a.date.max() <= pd.Timestamp(LAST)
    print(a[a.inns.eq(1)].groupby(["comp", "gender"]).agg(matches=("total", "size"), settled=("valid_total", "sum"), first=("date", "min"), last=("date", "max")).to_string(), flush=True)
    club = inn[inn.team_type.eq("club")]
    for (f, g), h in a.groupby(["fmt", "gender"]):                # a new side must not inherit another club's ratings
        k = club[club.fmt.replace("HUN", "T20").eq(f) & club.gender.eq(g)]
        for c, z in h.groupby("comp"):
            clash = (set(z.bat) & set(k[k.comp != c].bat)) | (set(z.bat) & set(h[h.comp != c].bat))
            print("sides shared with another competition:", f, g, c, sorted(clash), flush=True)
    return a


def unfinished(inn):
    """Match ids that were not proved over at the cutoff. A date up to 19 Dec 2026 is over everywhere; later dates need start time + usual length (8.5 h one-day, 4 h T20)."""
    late = inn[inn.date >= pd.Timestamp("2026-12-20")]
    s = pd.read_csv(IN / "last_days_start_times.csv", dtype=str).set_index("match_id")
    over = pd.to_datetime(s.start_utc, utc=True) + pd.to_timedelta(s.hours.astype(float), unit="h")
    good = set(over.index[over <= pd.Timestamp(CUTOFF_UTC)])
    return set(late.match_id) - good


def table():
    inn, pl = pd.read_parquet(IN / "innings.parquet"), pd.read_parquet(IN / "players.parquet")
    inn["match_id"], pl["match_id"] = inn.match_id.astype(str), pl.match_id.astype(str)
    a = added(inn)
    full = pd.concat([inn, a], ignore_index=True)
    late = unfinished(full)
    print("matches from 20 Dec 2026 on:", full[full.date >= "2026-12-20"].match_id.nunique(), "| not proved over at", CUTOFF_UTC, "and left out:", sorted(late), flush=True)
    full[full.match_id.isin(late)].drop(columns=["cum_runs", "cum_wkts", "xi_bat", "xi_bowl"]).to_csv(R2 / "after_cutoff.csv.gz", index=False)
    full, pl = full[~full.match_id.isin(late)].reset_index(drop=True), pl[~pl.match_id.isin(late)]
    t, state = T.build(full, pl)
    t["source_added"] = t.match_id.isin(set(a.match_id))
    t["day"] = t.date.map(lambda d: d.toordinal())
    X_, dst = DV.build(t, FF.phases(t))
    t = pd.concat([t.drop(columns="day"), pd.DataFrame(X_, columns=DV.COLS)], axis=1)
    t.to_parquet(R2 / "table.parquet")
    (R2 / "phase.npy").unlink(missing_ok=True)                                             # made from the old table; phase_inputs rebuilds it
    (R2 / "state.json").write_text(json.dumps(state))
    (R2 / "derived_state.json").write_text(json.dumps(dst))
    print("table", len(t), "innings", t.match_id.nunique(), "matches to", t.date.max().date(), "| settled first innings", int(t.valid_total.sum()), flush=True)


def load(last=LAST):
    t = pd.read_parquet(R2 / "table.parquet")
    t = t[t.date <= pd.Timestamp(last)].reset_index(drop=True)
    t["day"] = t.date.map(lambda d: d.toordinal())
    return VA.prepare(t)


# ------------------------------------------------------------------------------------------------ mean models
def fit(arm, keys=None, years=range(2012, 2028)):
    """validate.walk_forward for one arm: the same settings, the chosen kind of each target, plus the last fit on everything (2027)."""
    from threadpoolctl import threadpool_limits
    t = load()
    year = t.year.to_numpy()
    for key in keys or (list(VA.TARGETS) if arm == "R" else list(L.KEYS)):
        y, ok, cols, naive, level, kinds = VA.target_arrays(t, key)
        cols = list(cols) + ARMS[arm]
        Z = t[cols].to_numpy(float)
        (WF / arm).mkdir(parents=True, exist_ok=True)
        for Y in years:
            p = WF / arm / f"{key}_{Y}.json"
            if p.exists():
                continue
            tr = ok & (year < Y) & (year >= 2003)
            with threadpool_limits(2):
                m = VA.fit_kind(Z[tr], y[tr], cols, naive, level, CHOSEN[key])
            m["rows"] = int(tr.sum())
            p.write_text(json.dumps(m))
        X.log(arm, key, CHOSEN[key], "rows", m["rows"], "columns", len(cols))


def choose():
    """The kind of model per target on 2012-2017 again (validate.py's selection, new table): must it change?"""
    from threadpoolctl import threadpool_limits
    t = load()
    year, i1, out = t.year.to_numpy(), t.inns.eq(1).to_numpy(), []
    for key in L.KEYS:
        y, ok, cols, naive, level, kinds = VA.target_arrays(t, key)
        Z, e = t[cols].to_numpy(float), {k: [] for k in kinds}
        for Y in range(2012, 2018):
            tr, te = ok & (year < Y) & (year >= 2003), ok & i1 & (year == Y)
            if tr.sum() < 300 or not te.any():
                continue
            with threadpool_limits(2):
                m = VA.fit_kind(Z[tr], y[tr], cols, naive, level, "ens"), VA.fit_kind(Z[tr], y[tr], cols, naive, level, "ens_rel")
            for k in kinds:
                b = dict(m[k.endswith("_rel")], kind=k)
                b["gbm"], b["ridge"] = (None if k.startswith("ridge") else b["gbm"]), (None if k.startswith("gbm") else b["ridge"])
                e[k].append(np.abs(M.predict_mean(b, Z[te]) - y[te]))
        r = {k: round(float(np.concatenate(v).mean()), 4) for k, v in e.items()}
        out.append(dict(key=key, before=CHOSEN[key], again=min(r, key=r.get), **r))
        X.log(out[-1])
    pd.DataFrame(out).to_csv(R2 / "choose.csv", index=False)


def check():
    """The same code on the stored 17 Dec table must reproduce the stored 17 Dec models."""
    t = VA.prepare(pd.read_parquet(L.PRIV / "features.parquet"))
    t = t[t.date <= pd.Timestamp("2026-12-16")].reset_index(drop=True)
    year = t.year.to_numpy()
    for key in L.KEYS:
        y, ok, cols, naive, level, _ = VA.target_arrays(t, key)
        Z = t[cols].to_numpy(float)
        for Y in (2016, 2024):
            tr, te = ok & (year < Y) & (year >= 2003), ok & (year == Y)
            new, old = VA.fit_kind(Z[tr], y[tr], cols, naive, level, CHOSEN[key]), json.loads((L.PRIV / "wf_models" / f"{key}_{Y}.json").read_text())[CHOSEN[key]]
            X.log("check", key, Y, "largest difference of a forecast", round(float(np.abs(M.predict_mean(new, Z[te]) - M.predict_mean(old, Z[te])).max()), 6))


# ------------------------------------------------------------------------------------------------ the served layer, refitted
def wf_means(t, arm, key, years=range(2012, 2027)):
    """Year-Y forecasts of every innings: as if batting first, as if chasing."""
    year, grp = t.year.to_numpy(), (t.fmt.eq("ODI") if key.startswith("ODI") else t.fmt.ne("ODI")).to_numpy()
    a = np.full((2, len(t)), np.nan)
    for Y in years:
        r = grp & (year == Y)
        if r.any():
            m = json.loads((WF / arm / f"{key}_{Y}.json").read_text())
            Z = np.array(t.loc[r, m["cols"]].to_numpy(float), copy=True)
            for i in (0, 1):
                if "inns2" in m["cols"]:
                    Z[:, m["cols"].index("inns2")] = i
                a[i, r] = M.predict_mean(m, Z)
    return a


def base_dist(t, key, a, last=None):
    """validate.py's last step: residuals of the forecasts since 2020 (first innings only for totals)."""
    y, ok, *_ = VA.target_arrays(t, key)
    mu = np.where(t.inns.eq(2), a[1], a[0]) if not key.endswith("total") else a[0]
    q = ok & np.isfinite(mu) & (t.year.to_numpy() >= 2020)
    return VA.make_dist(y[q] - mu[q], mu[q])


def base_chase(t, means):
    """simulate.fit_chase on the new forecasts: shift and correlation chosen on 2012-2017, overshoot from matches before 2018."""
    import simulate as S
    (R2 / "results").mkdir(exist_ok=True)
    S.__file__ = str(R2 / "simulate.py")                                     # its table goes to the data folder, not over the 17 Dec one
    S._oos_for_rows = lambda t_, key, kind, rows_: np.where(rows_, means[key][0], np.nan)
    keys = ("T20_total", "ODI_total")
    return S.fit_chase(t, {k: {CHOSEN[k]: np.where(t.inns.eq(1), means[k][0], np.nan)} for k in keys}, CHOSEN, {k: base_dist(t, k, means[k]) for k in keys}, draws_per=5)


class Key(X.K2):
    """lab_run.K2 on the new table and the arm's own models; the test lines stay the served model's."""

    def __init__(self, t, key, a, ch, ids, ph, where):
        self.key, self.t, self.total = key, t, key.endswith("total")
        self.mf, self.mc = a if not self.total else (a[0], a[0])
        self.y, have = X.R.y_have(t, key)
        self.i2 = t.inns2.to_numpy()
        self.mu = np.where(self.i2 > 0, self.mc, self.mf)
        self.have = have & np.isfinite(self.mu) & (self.mu > 0)
        self.r = np.where(self.have, self.y / np.where(self.mu > 0, self.mu, 1) - 1, np.nan)
        self.year, self.fam = t.year.to_numpy(), X.R.fam_of(t)
        if "J" in X.SPEC[key].get("feats", ""):
            self.Z, self.state = FF.states(t, ids, self.r, self.have)
            self.J, self.jlast = FF.joint_ratings(t, ids, np.nan_to_num(self.r), self.have)
            self.ph = ph
        z = np.load(X.OUT / f"frame_{key}.npz")
        self.fr = {k: z[k] for k in z.files}
        self.fr["ow"], self.fr["op"] = where[self.fr["ow"]], where[self.fr["op"]]
        self.ch, self.cache, self.m = ch, {}, np.ones(len(t))
        self.ov = np.array(ch["overshoot"])


def frame_rows():
    """Match and innings of every row the test frames count (the 17 Dec table)."""
    p = X.OUT / "frame_rows.parquet"
    return pd.read_parquet(p) if p.exists() else X.table("A")


def place(t, partial=False):
    """Row of the new table for every row of the 17 Dec table (the test frames count those). partial: a table cut at an earlier day has only the first of them."""
    old = frame_rows()
    at = {k: i for i, k in enumerate(zip(t.match_id.astype(str), t.inns))}
    return np.array([at.get(k, -1) if partial else at[k] for k in zip(old.match_id.astype(str), old.inns)])


def phase_inputs(t):
    p = R2 / "phase.npy"
    if not p.exists():
        ids = FF.ids_of(t)
        np.save(p, np.column_stack([FF.joint_ratings(t, ids, np.nan_to_num(r), np.isfinite(r), start=2012)[0].sum(1) for r in FF.phases(t)]))
    return np.load(p)


def prepare_arm(name):
    t = load()
    means = {k: wf_means(t, name, k) for k in L.KEYS}
    ch = base_chase(t, means)
    X.log(name, "base chase", {g: (ch[g]["shift"], ch[g]["rho"]) for g in ("T20", "ODI")}, "| 17 Dec", {g: (v["shift"], v["rho"]) for g, v in L.committed()["chase"].items() if g in ("T20", "ODI")})
    return t, means, ch


def arm(name):
    t, means, ch = prepare_arm(name)
    ids, ph, where = FF.ids_of(t), phase_inputs(t), place(t)
    old, store = frame_rows(), {}
    for key in L.KEYS:
        K = Key(t, key, means[key], ch["ODI" if key.startswith("ODI") else "T20"], ids, ph, where)
        P, par, f = K.run2("inc")
        store[key], store[key + "|mf"] = P, f[where]
        X.log(name, key, {y: tuple(round(x, 3) for x in v[0]) for y, v in par.items() if y in (2016, 2021, 2026)})
    assert (t.match_id.to_numpy()[where] == old.match_id.astype(str).to_numpy()).all()
    np.savez_compressed(R2 / f"arm_{name}.npz", **store)


# ------------------------------------------------------------------------------------------------ comparison
MAIN = {"T20I men": "T20 internationals men", "T20I women": "T20 internationals women", "ODI men": "one-day men", "ODI women": "one-day women",
        "BBL": "T20 leagues men", "T20 leagues men (other)": "T20 leagues men", "WBBL": "T20 leagues women", "T20 leagues women (other)": "T20 leagues women"}


def losses(new, old, sex):
    """One row per (contract, match): mean log-loss difference over both sides and the five lines, order unknown."""
    out = []
    for key in L.KEYS:
        z = np.load(X.OUT / f"frame_{key}.npz")
        P, Q = new[key], old[key]
        ok = np.isfinite(P).all((0, 2)) & np.isfinite(Q).all((0, 2)) & (z["year"] >= 2016)
        hit = (z["y"][:, None] > z["L"]).astype(float)
        p, q = (np.clip((x[0] + x[1]) / 2, 1e-4, 1 - 1e-4) for x in (P, Q))
        g = z["group"].astype(str)
        out.append(pd.DataFrame(dict(contract=key, mid=z["mid"].astype(str), year=z["year"], group=g, sex=sex[z["ow"]], new=X.SC.logloss(p, hit).mean(1), old=X.SC.logloss(q, hit).mean(1),
                                     said=p.mean(1), was=hit.mean(1)))[ok])
        out[-1]["lost"] = int((~ok & (z["year"] >= 2016) & np.isfinite(Q).all((0, 2))).sum())
    d = pd.concat(out, ignore_index=True)
    d["main"] = [MAIN.get(g) or ("T20 leagues women" if s == "female" else "T20 leagues men") for g, s in zip(d.group, d.sex)]
    assert not d.lost.any()
    return d.groupby(["contract", "mid"], as_index=False).agg(year=("year", "first"), group=("group", "first"), main=("main", "first"), new=("new", "mean"), old=("old", "mean"), said=("said", "mean"), was=("was", "mean"))


def paired(d, reps=4000):
    """Mean difference with whole matches resampled (a match counts once per contract it has)."""
    g = d.assign(diff=d.new - d.old).groupby("mid")["diff"].agg(["sum", "size"]).to_numpy(float)
    r, b = np.random.default_rng(1), []
    for _ in range(reps // 100):
        k = r.integers(0, len(g), (100, len(g)))
        b.append(g[k, 0].sum(1) / g[k, 1].sum(1))
    q = np.quantile(np.concatenate(b), [.025, .975, .0085, .9915])
    return dict(matches=len(g), rows=len(d), new=d.new.mean(), old=d.old.mean(), diff=(d.new - d.old).mean(), lo95=q[0], hi95=q[1], lo98=q[2], hi98=q[3], said=d.said.mean(), was=d.was.mean())


PERIODS = {"2016 to 15 Dec 2026": (2016, 2026), "choosing 2016-22": (2016, 2022), "later 2023 to 15 Dec 2026": (2023, 2026)}


def compare(label, new, old, sex):
    d, out = losses(new, old, sex), []
    for per, (a, b) in PERIODS.items():
        e = d[(d.year >= a) & (d.year <= b)]
        sets = {"overall": e} | {f"main: {g}": e[e.main.eq(g)] for g in sorted(set(MAIN.values()))} | {f"contract: {k}": e[e.contract.eq(k)] for k in L.KEYS}
        sets |= {f"small: {g}": e[e.group.eq(g)] for g in ("BBL", "WBBL", "Hundred")}
        out += [dict(comparison=label, period=per, group=nm, **{k: round(float(v), 5) for k, v in paired(q).items()}) for nm, q in sets.items() if q.mid.nunique() >= 30]
    return pd.DataFrame(out)


def passes_plain(c):
    q = c[c.period.eq("2016 to 15 Dec 2026") & (c.group.eq("overall") | c.group.str.startswith("main: "))]
    assert len(q) == 7
    return bool(((q.lo95 <= 0) & (q["diff"] <= 0.0005)).all()), q


def score():
    sex = X.table("A").gender.to_numpy()
    S = np.load(X.OUT / "arm_A_inc.npz")
    N = {a: np.load(R2 / f"arm_{a}.npz") for a in ARMS if (R2 / f"arm_{a}.npz").exists()}
    C = [compare("R v served", N["R"], S, sex)]
    good, q = passes_plain(C[0])
    print(q.to_string(index=False), "\nPLAIN RETRAIN", "PASSES" if good else "FAILS", flush=True)
    ref, nm = (N["R"], "R") if good else (S, "served")
    for a in [a for a in N if a != "R"]:
        c = compare(f"{a} v {nm}", N[a], ref, sex)
        o = c[c.group.eq("overall")].set_index("period")
        v = compare(f"{a} v served", N[a], S, sex) if good else c
        ok = o.loc["choosing 2016-22", "hi98"] < 0 and o.loc["later 2023 to 15 Dec 2026", "diff"] <= 0 and passes_plain(v)[0]
        print(o.to_string(), "\n", a, "PASSES" if ok else "FAILS", flush=True)
        C += [c] + ([v] if good else []) + ([compare(f"{a} v R", N[a], N["R"], sex)] if not good else [])
    (HERE / "results").mkdir(exist_ok=True)
    pd.concat(C, ignore_index=True).to_csv(HERE / "results" / "retrain_20261223.csv", index=False)


FULL = {"Afghanistan", "Australia", "Bangladesh", "England", "India", "Ireland", "New Zealand", "Pakistan", "South Africa", "Sri Lanka", "West Indies", "Zimbabwe"}


def calibration(arms, sides, where_):
    """Internationals by how many full members play: share over minus forecast (95%, whole matches resampled), slope, and loss against the first arm."""
    out = []
    for key in L.KEYS:
        z = np.load(X.OUT / f"frame_{key}.npz")
        g, n = z["group"].astype(str), sides[z["ow"]]
        hit = (z["y"][:, None] > z["L"]).astype(float)
        P = {a: np.clip((v[key][0] + v[key][1]) / 2, 1e-4, 1 - 1e-4) for a, v in arms.items()}
        for grp in ("T20I men", "T20I women", "ODI men", "ODI women"):
            for lab, k in (("both full members", 2), ("one full member", 1), ("no full member", 0)):
                for per, (a, b) in PERIODS.items():
                    q = (g == grp) & (n == k) & where_[z["ow"]] & (z["year"] >= a) & (z["year"] <= b) & np.all([np.isfinite(p).all(1) for p in P.values()], axis=0)
                    mid = z["mid"][q].astype(str)
                    if len(np.unique(mid)) < 40:
                        continue
                    _, i = np.unique(mid, return_inverse=True)
                    r0 = next(iter(P))
                    for a_, p in P.items():
                        e, d = (hit[q] - p[q]).mean(1), (X.SC.logloss(p[q], hit[q]) - X.SC.logloss(P[r0][q], hit[q])).mean(1)
                        e, d = (np.bincount(i, v) / np.bincount(i) for v in (e, d))
                        rng = np.random.default_rng(5)
                        B = np.concatenate([np.stack([e[m].mean(1), d[m].mean(1)], 1) for m in (rng.integers(0, len(e), (100, len(e))) for _ in range(40))])
                        lo, hi = np.quantile(B, [.025, .975], axis=0)
                        out.append(dict(contract=key, group=grp, sides=lab, period=per, model=a_, matches=len(e), over_minus_forecast=e.mean(), lo95=lo[0], hi95=hi[0],
                                        slope=X.SC.slope(p[q].ravel(), hit[q].ravel())[0], loss_minus_release=d.mean(), loss_lo95=lo[1], loss_hi95=hi[1]))
    return pd.DataFrame(out).round(4)


def final():
    """The three-way comparison of the final refit: release, retrain before the gap fill, refit -> results/final_refit_20261225.csv and final_refit_calibration_20261225.csv."""
    D = HERE.parents[4] / "data" / "cricket"                    # research machine only: the two earlier sets of forecasts
    old = pd.read_parquet(D / "out" / "table_A.parquet", columns=["match_id", "inns", "gender", "bat", "bowl", "team_type", "date"])
    old = old[old.date <= pd.Timestamp("2026-12-15")].reset_index(drop=True)
    ids = frame_rows()
    assert (ids.match_id.to_numpy() == old.match_id.astype(str).to_numpy()).all() and (ids.inns.to_numpy() == old.inns.to_numpy()).all()
    sex = old.gender.to_numpy()
    A = {"release": np.load(D / "out" / "arm_A_inc.npz"), "retrain before the gap fill": np.load(D / "r2" / "arm_R.npz"), "refit": np.load(R2 / "arm_R.npz")}
    C = [compare("refit v release", A["refit"], A["release"], sex), compare("refit v retrain before the gap fill", A["refit"], A["retrain before the gap fill"], sex),
         compare("retrain before the gap fill v release", A["retrain before the gap fill"], A["release"], sex)]
    good, q = passes_plain(C[0])
    pd.set_option("display.width", 250)
    for c in C:
        print(c[c.period.eq("2016 to 15 Dec 2026")].drop(columns=["period", "lo98", "hi98"]).to_string(index=False), flush=True)
    o = C[1][C[1].group.eq("overall") & C[1].period.eq("2016 to 15 Dec 2026")].iloc[0]
    print("REFIT", "PASSES" if good else "FAILS", "against the release;", "CLEARLY WORSE" if o.lo95 > 0 else "not clearly worse", "than the retrain before the gap fill", flush=True)
    pd.concat(C, ignore_index=True).to_csv(HERE / "results" / "final_refit_20261225.csv", index=False)
    n = old.bat.isin(FULL).to_numpy().astype(int) + old.bowl.isin(FULL).to_numpy()
    k = calibration(A, n, old.team_type.eq("international").to_numpy())
    k.to_csv(HERE / "results" / "final_refit_calibration_20261225.csv", index=False)
    print(k[k.contract.isin(["T20_total", "T20_p", "T20_o10"]) & k.group.str.startswith("T20I") & ~k.period.str.startswith("choosing")].to_string(index=False), flush=True)


def full_innings():
    """The innings and players the retrained table was made from (matches over by the cutoff, added rows included)."""
    inn, pl = pd.read_parquet(IN / "innings.parquet"), pd.read_parquet(IN / "players.parquet")
    inn["match_id"], pl["match_id"] = inn.match_id.astype(str), pl.match_id.astype(str)
    inn = pd.concat([inn, added(inn)], ignore_index=True)
    late = unfinished(inn)
    return inn[~inn.match_id.isin(late)].reset_index(drop=True), pl[~pl.match_id.isin(late)]


def vht(name="R"):
    """The unchanged five-condition serving rule for the Vijay Hazare Trophy (lab_vht.score) with this arm's year-Y models, spreads and chase settings."""
    inn, pl = full_innings()
    (F, D), _ = V.replay(inn, pl, True)
    for s in sorted(F.season.unique()):                          # as lab_vht.table: the usual gap, known before the season
        r = np.concatenate([D.loc[D.season < s, c].to_numpy(float) for c in ("rest_bat", "rest_bowl")])
        r = r[r < 30]
        q = F.season.eq(s)
        for c in ("rest_bat", "rest_bowl"):
            F.loc[q & F[c].lt(60), c] = float(np.median(r)) if len(r) >= 20 else 2.0
    F.to_parquet(X.OUT / "vht_frozen.parquet"), D.to_parquet(X.OUT / "vht_daily.parquet")
    t, means, ch = prepare_arm(name)
    K = Key(t, V.KEY, means[V.KEY], ch["ODI"], None, None, place(t))
    f, c, _ = K.means("", 300.0)
    P, start = {}, (0.0, 0.2, 1.0)
    for Y in range(2016, 2027):
        E = K.dist(f, c, Y, False)
        start = K.fit_chase(E, f, c, Y, X.SPEC[V.KEY]["chase"], start)
        P[Y] = (E["*"], tuple(start))
    models = R2 / "wf_as_stored" / "wf_models"                   # lab_vht reads models in the 17 Dec layout: {kind: model}
    models.mkdir(parents=True, exist_ok=True)
    for Y in range(2016, 2027):
        (models / f"{V.KEY}_{Y}.json").write_text(json.dumps({CHOSEN[V.KEY]: json.loads((WF / name / f"{V.KEY}_{Y}.json").read_text())}))
    real = L.PRIV
    try:
        V.L.PRIV, V.parts = Mixed(real, models.parent), lambda: (P, K.ov)
        V.score(f"vht_retrain{'' if name == 'R' else '_' + name}_20261223.csv")
    finally:
        V.L.PRIV = real


def usable(F):
    """Matches the serving test may score: both innings on file, first one settled at full length, second one finished, no rain rule."""
    a, b = (F[F.inns.eq(i)].set_index("match_id") for i in (1, 2))
    b = b.reindex(a.index)
    n_ov = np.where(a.fmt.eq("ODI"), 50, 20)
    done = b.total.gt(a.total) | b.allout.eq(True) | b.full_alloc.eq(True)
    ok = a.valid_total.astype(bool) & b.total.notna() & done & a.method.fillna("").eq("") & b.method.fillna("").eq("") & (b.target_overs.isna() | b.target_overs.eq(n_ov))
    return set(a.index[ok])


def serve(comp, key, extra=None, name="R"):
    """The five conditions of vht() for any competition, on its settled matches (plan_20261223.md, final refit).

    extra: a rows file outside the training table; only the rows of comp are read from it, and only for this test."""
    inn, pl = full_innings()
    if extra:
        z = gap_fill(inn, Path(extra))
        inn = pd.concat([inn, z[z.comp.eq(comp)]], ignore_index=True)
    q = inn.comp.eq(comp)
    inn.loc[q, "season"] = inn.season[q].str.replace("/", "-")
    (F, D), _ = V.replay(inn, pl, True, comp)
    for z in (F, D):
        z[["rest_bat", "rest_bowl"]] = z[["rest_bat", "rest_bowl"]].astype(float)
    for s in sorted(F.season.unique()):
        r = np.concatenate([D.loc[D.season < s, c].to_numpy(float) for c in ("rest_bat", "rest_bowl")])
        r = r[r < 30]
        m = F.season.eq(s)
        for c in ("rest_bat", "rest_bowl"):
            F.loc[m & F[c].lt(60), c] = float(np.median(r)) if len(r) >= 20 else 2.0
    ids, tag = usable(F), comp.lower().replace(" ", "_")
    F, D = (z[z.match_id.isin(ids)].reset_index(drop=True) for z in (F, D))
    F.to_parquet(X.OUT / f"{tag}_frozen.parquet"), D.to_parquet(X.OUT / f"{tag}_daily.parquet")
    print(comp, "usable matches by season", F[F.inns.eq(1)].season.value_counts().sort_index().to_dict(), flush=True)
    t, means, ch = prepare_arm(name)
    K = Key(t, key, means[key], ch[key[:3]], None, None, place(t))
    assert not X.SPEC[key].get("feats")
    f, c, _ = K.means("", 300.0)
    P, start = {}, (0.0, 0.2, 1.0)
    for Y in range(2016, 2027):
        E = K.dist(f, c, Y, False)
        start = K.fit_chase(E, f, c, Y, X.SPEC[key]["chase"], start) if key == "ODI_total" else (float(K.ch["shift"]), K.ch["rho"], 1.0)      # leagues keep the simple chase, as served
        P[Y] = (E["*"], tuple(start))
    models = R2 / "wf_as_stored" / "wf_models"
    models.mkdir(parents=True, exist_ok=True)
    for Y in range(2016, 2027):
        (models / f"{key}_{Y}.json").write_text(json.dumps({CHOSEN[key]: json.loads((WF / name / f"{key}_{Y}.json").read_text())}))
    real = L.PRIV
    try:
        V.KEY, V.L.PRIV, V.parts = key, Mixed(real, models.parent), lambda: (P, K.ov)
        rule = V.score(f"serve_{tag}_{'20261225' if HOME else 'check'}.csv", len(ids), tag, inn.gender[inn.comp.eq(comp)].iloc[0])
    finally:
        V.KEY, V.L.PRIV = "ODI_total", real
    return rule


class Mixed:
    """The private folder, with the retrained year models in place of the stored ones (nothing is written there)."""

    def __init__(self, real, models):
        self.real, self.models = real, models

    def __truediv__(self, x):
        return (self.models if str(x) == "wf_models" else self.real) / x


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "table":
        table()
    elif a[0] == "fit":
        fit(a[1], a[2:] or None)
    elif a[0] == "serve":
        serve(*a[1:4])
    elif a[0] in ("arm", "vht"):
        {"arm": arm, "vht": vht}[a[0]](a[1])
    else:
        {"check": check, "choose": choose, "score": score, "final": final}[a[0]]()
