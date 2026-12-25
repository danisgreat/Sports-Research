"""Set C. python study.py choose   -> fits links, scores C1, writes choice.json
             python study.py holdout  -> scores C2 once (refuses to run without choice.json, or a second time)
Every rule sees chances only. Results are joined after the picks are fixed."""
import datetime, hashlib, json, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.optimize import minimize
from rules import RULES, both_from, choose

HERE = Path(__file__).resolve().parent
SPORTS = ["soccer", "ice_hockey", "baseball", "american_football", "basketball", "rugby_league", "rugby_union", "australian_rules", "tennis", "cricket"]
SPLIT, SEED, DRAWS = pd.Timestamp("2025-07-01"), 20261223, 10000
PAIRS = {2: [(1, 2)], 3: [(1, 2), (1, 3), (2, 3)]}
SIDES = [(1, 1), (1, 0), (0, 1), (0, 0)]  # 1 = home or over
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()  # noqa: E731


def fit_link(p, q, raw, a, b, slope):
    """Link strength from past games: log odds ratio = shift + slope * the model's own log odds ratio. A light pull towards (0, 1)."""
    def loss(z):
        r = np.exp(np.clip(z[0] + (z[1] * raw if slope else raw), -6, 6)); c = both_from(p, q, r)
        cell = np.where(a & b, c, np.where(a, p - c, np.where(b, q - c, 1 - p - q + c)))
        return -np.log(np.maximum(cell, 1e-6)).sum() + 5 * (z[0] ** 2 + ((z[1] - 1) ** 2 if slope else 0))
    z = minimize(loss, [0.0, 1.0] if slope else [0.0], method="Nelder-Mead", options=dict(xatol=1e-3, fatol=1e-2, maxiter=200)).x
    return (float(z[0]), float(z[1]) if slope else 1.0)


def add_joint(d, sport):
    """Chance of both sides (home/over with home/over) under the new model. Games of year Y use links from earlier years; C2 uses C1 only."""
    fits = []
    for i, j in PAIRS[3 if "n3" in d else 2]:
        raw = d[f"link{i}{j}"].to_numpy(float); slope = bool(np.ptp(raw) > 1e-6)
        p, q = d[f"n{i}"].to_numpy(float), d[f"n{j}"].to_numpy(float); a, b = d[f"y{i}"].to_numpy() > 0.5, d[f"y{j}"].to_numpy() > 0.5
        out = np.full(len(d), np.nan); year = d.date.dt.year.to_numpy(); c2 = d.set.eq("C2").to_numpy()
        for s in sorted(set(year[~c2])) + ["C2"]:
            now = c2 if s == "C2" else (~c2 & (year == s)); past = ~c2 if s == "C2" else (~c2 & (year < s))
            z = (0.0, 1.0)
            if past.sum() >= 1000:
                k = np.flatnonzero(past); k = k[np.linspace(0, len(k) - 1, min(len(k), 40000)).astype(int)]
                z = fit_link(p[k], q[k], raw[k], a[k], b[k], slope)
            fits.append(dict(sport=sport, pair=f"{d[f'kind{i}'].iloc[0]} + {d[f'kind{j}'].iloc[0]}", used_for=str(s), past_games=int(past.sum()), shift=z[0], slope=z[1]))
            out[now] = both_from(p[now], q[now], np.exp(np.clip(z[0] + z[1] * raw[now], -6, 6)))
        d[f"j{i}{j}"] = out
    return fits


def menu(d):
    """All legal pairs, in a fixed order: reference chances, new chances, chance of both. Nothing here reads a result."""
    three = "n3" in d; cols = [(i, j, s, t) for i, j in PAIRS[3 if three else 2] for s, t in SIDES]
    side = lambda v, s: v if s else 1 - v  # noqa: E731
    A = {k: np.empty((len(d), len(cols))) for k in ("rp", "rq", "p", "q", "b")}
    for c, (i, j, s, t) in enumerate(cols):
        p, q, b = (d[k].to_numpy(float) for k in (f"n{i}", f"n{j}", f"j{i}{j}"))
        A["rp"][:, c], A["rq"][:, c] = side(d[f"r{i}"].to_numpy(float), s), side(d[f"r{j}"].to_numpy(float), t)
        A["p"][:, c], A["q"][:, c] = side(p, s), side(q, t)
        A["b"][:, c] = b if s and t else (p - b if s else (q - b if t else 1 - p - q + b))
    return cols, A


def play(d, sport):
    """One row per game and rule: chances of the chosen pair and how many of its picks won."""
    cols, A = menu(d); ch = choose(**A); r = np.arange(len(d)); out = []
    win = np.stack([(d[f"y{i}"].to_numpy() == s).astype(int) + (d[f"y{j}"].to_numpy() == t).astype(int) for i, j, s, t in cols], 1)
    first = np.stack([(d[f"y{i}"].to_numpy() == s).astype(int) for i, j, s, t in cols], 1)
    names = np.array([f"{d[f'kind{i}'].iloc[0]}:{'A' if s else 'B'} + {d[f'kind{j}'].iloc[0]}:{'A' if t else 'B'}" for i, j, s, t in cols])
    for rule in RULES:
        c = ch[rule]; p, q, b = (A[k][r, c] for k in ("p", "q", "b"))
        rp, rq = A["rp"][r, c], A["rq"][r, c]
        out.append(pd.DataFrame(dict(game=d.index, rule=rule, pick=c, p=p, q=q, any_p=p + q - b, both_p=b, rp=rp, rq=rq, ref_any=1 - (1 - rp) * (1 - rq), ref_both=rp * rq, w=win[r, c], w1=first[r, c])))
    x = pd.concat(out, ignore_index=True); x["pair"] = names[x.pick]
    return x


def load(which, link_rows):
    G, X = [], []; base = 0
    for s in SPORTS:
        f = HERE / f"work/{s}.parquet"
        if not f.exists(): continue
        d = pd.read_parquet(f); link_rows += add_joint(d, s); d = d[d.set == which].reset_index(drop=True)
        if s == "cricket" and which == "C2" and len(d) < 300: continue
        d.index = np.arange(base, base + len(d)); base += len(d); X.append(play(d, s))
        G.append(d[["sport", "comp", "date", "src"]])
    g = pd.concat(G); g["week"] = g.date.dt.to_period("W-SUN").astype(str); g["quarter"] = g.date.dt.to_period("Q").astype(str)
    return g, pd.concat(X, ignore_index=True)


def wide(x, col):
    return x.pivot(index="game", columns="rule", values=col)[list(RULES)]


def choose_c1():
    links = []; g, x = load("C1", links); w = wide(x, "w"); rows = []
    for r in RULES:
        a, b = (w[r] > 0).mean(), (w[r] == 2).mean(); da, db = a - (w.R0 > 0).mean(), b - (w.R0 == 2).mean()
        rows.append(dict(rule=r, games=len(w), any=a, both=b, d_any=da, d_both=db, smaller_gain=min(da, db)))
    t = pd.DataFrame(rows); t.to_csv(HERE / "c1_table.csv", index=False); pd.DataFrame(links).to_csv(HERE / "links.csv", index=False)
    s = []
    for sp, k in g.groupby("sport").groups.items():
        for r in RULES: s.append(dict(sport=sp, rule=r, games=len(k), any=(w.loc[k, r] > 0).mean(), both=(w.loc[k, r] == 2).mean(), d_any=(w.loc[k, r] > 0).mean() - (w.loc[k, "R0"] > 0).mean(), d_both=(w.loc[k, r] == 2).mean() - (w.loc[k, "R0"] == 2).mean()))
    pd.DataFrame(s).to_csv(HERE / "c1_by_sport.csv", index=False)
    best = t[t.rule != "R0"].sort_values("smaller_gain", ascending=False).iloc[0]
    choice = dict(chosen=best.rule, rule="largest min(change in any, change in both) against R0 on C1, all sports together, each game one unit",
                  written_at=datetime.datetime.now().astimezone().isoformat(timespec="seconds"), c1_games=len(w), c1=t.round(5).to_dict("records"), c2_scored=False,
                  plan_sha256=sha(HERE / "PLAN_2026-12-23.md"), code_sha256={f: sha(HERE / f) for f in ("ref.py", "prep.py", "rules.py", "study.py", "score.py")},
                  tables_sha256={f"{s}.parquet": sha(HERE / f"work/{s}.parquet") for s in SPORTS if (HERE / f"work/{s}.parquet").exists()})
    (HERE / "choice.json").write_text(json.dumps(choice, indent=1), encoding="utf8")
    print(t.round(4).to_string(index=False)); print("chosen on C1:", best.rule)


if __name__ == "__main__":
    if sys.argv[1] == "choose": choose_c1()
    elif sys.argv[1] == "holdout":
        import score; score.holdout()
