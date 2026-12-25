"""Final refit of the no-odds American football model on the completed data, 24 Dec 2026 (last section of plan_20261223.md). No price is read.
    python completed.py table     # data/american_football/final_training/games.csv.gz and bounded_rows.csv.gz, from final_training_before_gap_fill and gap_fill
    python completed.py walk      # ridge and trees refitted every 1 January 2013-2026 on the full table                    (about 3 minutes)
    python completed.py score     # results/completed.csv: release, retrain of 23 December and full refit on the same games (about 5 minutes)
    python completed.py final     # free/params/retrain_20261223.json on every game that had finished by 2026-12-21T13:00Z    (about 2 minutes)
    python completed.py verify    # refit from final_training alone, largest difference from the shipped file
The leagues with their own pool are in new_leagues.py."""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

import retrain as T
import lines as Z

M, E, W, V1, FT, NEW, log = T.M, T.E, T.W, T.V1, T.FT, T.NEW, T.log
BEFORE = NEW + "final_training_before_gap_fill"
KEY = ["comp", "date", "home", "away"]
MAIN = ["NFL", "NCAA", "CFL"]
POOL = {"USFL": "SPRING", "XFL": "SPRING", "UFL": "SPRING", "American Football League Europe": "AFLE", "European Football Alliance": "EFA"}
SAME = {"Samsung Frankfurt Universe": "Frankfurt Universe", "Dallas Renegades": "Arlington Renegades"}
ID = {"home": str, "away": str}


def table():
    o = pd.read_csv(BEFORE + "/games.csv.gz", low_memory=False, dtype=ID)
    n = pd.read_csv(NEW + "gap_fill/new_rows.csv.gz", low_memory=False, dtype=ID)
    b = pd.read_csv(NEW + "gap_fill/bounded_rows.csv.gz", low_memory=False, dtype=ID)
    # college rows of ESPN's API: is the same game in the cfbfastR schedules? They are built from ESPN's feeds too, so this is agreement, not proof, and the source stays ESPN
    fs = sorted(glob.glob(W.Path.home().as_posix() + "/sports_private_data/model_boost_2026_12_17/american_football/improve_data/raw/cfbr_sched/*.parquet"))
    s = pd.concat([pd.read_parquet(f) for f in fs] + [pd.read_csv(glob.glob(NEW + "raw/gap/*cfb_schedules_2026.csv")[0])]).drop_duplicates("game_id", keep="last")
    s = s[s.home_points.notna()]
    day, look = pd.to_datetime(s.start_date.astype(str).str[:10]), {}
    for h, a, x, y, t, i in zip(s.home_id.astype(int), s.away_id.astype(int), s.home_points, s.away_points, day, s.game_id):
        look[(f"e{h}", f"e{a}", int(x), int(y), str(t.date()))] = i
    k, moved = o.source.eq("espn_site_api") & o.pool.eq("NCAA"), 0
    o["same_score_in"] = None
    for i in o.index[k]:
        r = o.loc[i]
        for off in (0, 1, -1):
            t = str((pd.Timestamp(r.date) + pd.Timedelta(days=off)).date())
            g = look.get((r.home, r.away, int(r.hs), int(r["as_"]), t)) or look.get((r.away, r.home, int(r["as_"]), int(r.hs), t))      # the other way round on neutral grounds
            if g is not None:
                o.loc[i, "same_score_in"] = f"cfbfastR-data schedules (CC BY 4.0), game {int(g)}"
                moved += 1
                break
    print("ESPN college rows:", int(k.sum()), "| same score in the cfbfastR schedules:", moved, "| all ESPN rows:", o[o.source.eq("espn_site_api")].groupby("comp").size().to_dict(), "| with the same score:", o[o.same_score_in.notna()].groupby("comp").size().to_dict())
    for x in (n, b):
        x["pool"] = x.comp.map(POOL).fillna(x.pool)
        x["stage"] = x.stage.replace("PO", "POST")
        x["neutral"], x["conf_game"] = x.neutral.astype(str).isin(["True", "1", "1.0"]), 0
        x[["home", "away"]] = x[["home", "away"]].replace(SAME)
        x["source_ref"] = x.source_ref.fillna(x.source_url)
        x["note"] = x.proof.fillna(x.terms_note)
    held = set(o.home + o.pool) | set(o.away + o.pool)
    for p, g in n[n.pool.isin(MAIN)].groupby("pool"):
        c = set(g.home) | set(g.away)
        print(p, "clubs of the new rows:", len(c), "with an existing key:", sum(x + p in held for x in c))
    both = pd.concat([o, n[[c for c in o.columns if c in n] + ["source_url", "note"]]], ignore_index=True)
    for c in ("hs", "as_", "conf_game"):
        both[c] = both[c].astype(int)
    assert not both.duplicated(KEY).any() and both.date.max() <= T.LAST_DAY and both.source.notna().all() and not set(both.columns) & W.ODDS and (b.date_to <= T.LAST_DAY).all()
    both.to_csv(FT + "/games.csv.gz", index=False)
    b.drop(columns=["read_at_utc", "terms_note", "proof", "round2"]).to_csv(FT + "/bounded_rows.csv.gz", index=False)
    print(len(o), "+", len(n), "=", len(both), "| bounded", len(b))
    print(both.groupby(["pool", "comp", "source"]).size().to_string())


def main_games():
    """The pools the release prices; every other league has its own pool in new_leagues.py."""
    d = M.load(FT + "/games.csv.gz")
    return d[d.pool.isin(MAIN)].reset_index(drop=True)


def walk():
    d, F = E.features(main_games())
    s = E.stage2(d, F)
    s = pd.concat([d[KEY], F[["Psum", "early"]], s], axis=1)
    s.to_parquet(FT + "/out_of_time_means.parquet", index=False)
    old = pd.concat([M.load(BEFORE + "/games.csv.gz")[KEY], pd.read_parquet(BEFORE + "/out_of_time_means.parquet")], axis=1).dropna(subset=["comp", "ridge_m"])
    k = old.merge(s, on=KEY, suffixes=("_o", "_n"))
    k["dm"], k["dt"] = ((k.ridge_m_o + k.hgb_m_o - k.ridge_m_n - k.hgb_m_n) / 2).abs(), ((k.ridge_t_o + k.hgb_t_o - k.ridge_t_n - k.hgb_t_n) / 2).abs()
    print("means of the full refit against the earlier walk, points:\n", k.groupby("comp")[["dm", "dt"]].agg(["count", "mean", "max"]).round(3).to_string())


def _means():
    """One row per judged game: means of the three arms, and what the spread needs."""
    o = M.load(BEFORE + "/games.csv.gz")
    o = o.iloc[:len(pd.read_parquet(BEFORE + "/out_of_time_means.parquet"))]
    assert o.date.max() == "2026-12-15"
    _, F = E.features(o)
    a = pd.read_parquet(BEFORE + "/out_of_time_means.parquet")
    x = pd.concat([o[KEY + ["hs", "as_", "day"]], F[["Psum", "early"]]], axis=1)
    x["S_m"], x["S_t"] = (a.ridge_m + a.hgb_m) / 2, (a.ridge_t + a.hgb_t) / 2
    B = pd.read_pickle(W.WORK + "/base.pkl")
    q = pd.read_parquet(W.WORK + "/retrain_means.parquet")
    B = pd.concat([B[KEY + ["n_mu_m", "n_mu_t", "mu_m", "mu_t"]], q[["S_m", "S_t", "R_m", "R_t"]].add_prefix("b")], axis=1)
    x = x.merge(B, on=KEY, how="left")
    has = x.bS_m.notna()
    x["R_m"], x["R_t"] = np.where(has, x.bR_m, x.S_m), np.where(has, x.bR_t, x.S_t)          # outside NFL, FBS and FCS the retrain had no new row, so it is the release's walk
    x["S_m"], x["S_t"] = np.where(has, x.bS_m, x.S_m), np.where(has, x.bS_t, x.S_t)
    x["am"], x["at"] = (x.n_mu_m - x.mu_m).fillna(0.0), (x.n_mu_t - x.mu_t).fillna(0.0)       # quarterback, travel and usual weather of a bare NFL request, the same in every arm
    s = pd.read_parquet(FT + "/out_of_time_means.parquet")
    s["N_m"], s["N_t"] = (s.ridge_m + s.hgb_m) / 2, (s.ridge_t + s.hgb_t) / 2
    x = x.merge(s[KEY + ["N_m", "N_t", "Psum", "early"]].rename(columns=dict(Psum="N_P", early="N_e")), on=KEY, how="left", validate="1:1")
    x["year"] = x.date.str[:4].astype(int)
    x = x[(x.year >= 2017) & x.S_m.notna()].reset_index(drop=True)
    assert x[["R_m", "N_m", "N_P"]].notna().all().all()
    x["post"] = [float(V1._stage_of("NFL" if c == "NFL" else "CFL" if c == "CFL" else "NCAA" if c.startswith("NCAA") else "NFLPRE", y) == "POST") for c, y in zip(x.comp, x.day)]
    return x


def score():
    x = _means()
    cm, ct, L = x.R_m.to_numpy() + x.am.to_numpy(), x.R_t.to_numpy() + x["at"].to_numpy(), {a: [] for a in "SRN"}
    for i in range(0, len(x), 3000):                                                          # in parts, to stay small
        q = x.iloc[i:i + 3000].reset_index(drop=True)
        for a in "SRN":
            B = q.assign(Psum=q.N_P, early=q.N_e) if a == "N" else q
            pm, pt = W.pmfs(B, (q[a + "_m"] + q.am).to_numpy(), (q[a + "_t"] + q["at"]).to_numpy())
            p, km, kt = Z.at_lines(pm, pt, cm[i:i + 3000], ct[i:i + 3000])
            L[a].append(Z.ll(p, Z.outcomes(B, km, kt)))
    L, rows, ok = {a: np.vstack(v) for a, v in L.items()}, [], []
    for new, old in (("N", "S"), ("N", "R"), ("R", "S")):
        for w in ("all games", *M.COMPS):
            for per, k in (("2017-26", x.year >= 2017), ("2023-26", x.year >= 2023)):
                k = (k & (x.comp.eq(w) | (w == "all games"))).to_numpy()
                e, lo, hi = Z.boot((L[new] - L[old])[k])
                rows.append(dict(new=new, old=old, where=w, years=per, games=int(k.sum()), old_loss=round(float(np.nanmean(L[old][k])), 5), diff=round(e, 5), lo=round(lo, 5), hi=round(hi, 5)))
                if (new, old, per) == ("N", "S", "2017-26"):
                    ok.append(bool(lo <= 0 and e <= 0.0005))
    R = pd.DataFrame(rows)
    R.to_csv(Z.RES + "/completed.csv", index=False)
    print(R.to_string())
    print("FULL REFIT:", "serve" if all(ok) else "do not serve as it is", ok)


def _fit():
    d, F = E.features(main_games())
    s2 = pd.read_parquet(FT + "/out_of_time_means.parquet")
    assert (s2[KEY].to_numpy() == d[KEY].to_numpy()).all()
    X = pd.read_parquet(FT + "/nfl_inputs.parquet")
    X = d[KEY].merge(X, on=KEY, how="left", validate="1:1", indicator=True)
    miss = (X.pop("_merge") == "left_only").to_numpy()
    g = pd.read_csv(FT + "/nfl_games.csv.gz", low_memory=False)
    _, R = M.rate(d, E.stage1_params(), return_state=True)
    out = T.fit_all(d, F, R, X.drop(columns=KEY), s2, g[g.home_score.notna() & (g.gameday <= T.LAST_DAY)].reset_index(drop=True), pd.Timestamp(T.LAST_DAY).toordinal(), miss=miss)
    return d, g, out


def _shipped(d, g, n):
    C = V1._load()
    r = T._shipped(n, g)                                                                       # weights, spreads, NFL block and weather averages
    keep = ("O", "D", "P", "pO", "pD", "prevS", "n", "games", "last")
    r["teams"] = {p: {k: {f: (round(v, 6) if isinstance(v, float) else v) for f, v in t.items()} for k, t in x.items()
                      if k in C["teams"].get(p, {}) and any(abs(float(t[f]) - float(C["teams"][p][k][f])) > 1e-3 for f in keep if f in C["teams"][p][k] and C["teams"][p][k][f] is not None)} for p, x in n["ratings"].items()}
    gone = (pd.Timestamp("2024-01-01") - M.EPOCH).days                                          # the release keeps no rating of clubs that have not played since 2023
    assert not [(p, k) for p, x in n["ratings"].items() for k, t in x.items() if k not in C["teams"].get(p, {}) and t["last"] >= gone]
    late = d[d.date > "2026-12-15"]
    r.update(note="Full refit of 24 Dec 2026 on the completed table. No price was read. Rebuilt by free/swarm_20261223/completed.py final.", games=int(len(d)), games_after_15_dec=late.comp.value_counts().to_dict())
    return json.loads(json.dumps(r))


def final():
    out = _shipped(*_fit())
    with open(T.SHIPPED, "w", encoding="utf8", newline="\n") as h:
        json.dump(out, h, separators=(",", ":"))
    print(T.SHIPPED, os.path.getsize(T.SHIPPED), "bytes; sides whose rating changed", {p: len(x) for p, x in out["teams"].items()})


def verify():
    a, b = _shipped(*_fit()), json.load(open(T.SHIPPED, encoding="utf8"))
    print("refit from final_training against the shipped file, largest difference:", {k: float(f"{T.gap(a[k], b[k]):.2g}") for k in b if k != "note"})


def keys():
    """nfl_inputs.parquet had no key, only the order of the release's table: give it the key of each game."""
    X, o = pd.read_parquet(BEFORE + "/nfl_inputs.parquet"), M.load(BEFORE + "/games.csv.gz")
    k = o.iloc[:len(X)][KEY].reset_index(drop=True)
    X = pd.concat([k, X.reset_index(drop=True)], axis=1)
    X[X.comp.eq("NFL")].to_parquet(FT + "/nfl_inputs.parquet", index=False)


if __name__ == "__main__":
    for step in sys.argv[1:]:
        globals()[step]()
