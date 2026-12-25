"""Feature tables for the 23 Dec 2026 tests (plan_20261223.md). Research only; writes only to the swarm data folder.

    python lab_tables.py A | V1 | wcup | other | smat | lag7 | lag30 | lag90

A     the 17 Dec table rebuilt as it was (must equal the stored one) plus the sides' T20 ratings on one-day rows (V3 inputs)
V1    women's CPL on its own key and one rating history for renamed sides, extended with the matches cricsheet added to 21 Dec 2026
wcup  as A, but the women's One-Day Cup is asked for under the English men's cup, as the live code did (fault F1)
other as A, but one-day matches of nations without ODI status are asked for as ODIs (fault F3)
smat  as A, with the 2025-26 Syed Mushtaq Ali Trophy (absent from cricsheet, read from Wikipedia) added to the ratings
lagN  as A, but every result reaches the ratings N days late (what old ratings cost); rest days stay the true ones"""
from __future__ import annotations

import os
import sys
from collections import deque
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import free_lab as L  # noqa: E402
import model as M  # noqa: E402

DATA = Path(os.environ.get("CRICKET_DATA", HERE.parents[4] / "data" / "cricket"))
OUT = DATA / "out"
RENAMED_2026 = {"Kerala": "Keralam", "Himachal": "Himachal Pradesh", "Kathmandu Gurkhas": "Kathmandu Gorkhas",
                "Birmingham Bears": "Warwickshire", "Swaziland": "Eswatini"}
EXTRA = ["x_bat20", "x_bowl20", "x_nbat20", "x_nbowl20"]


def fix_keys(inn):
    w = inn.event.str.contains("Women's Caribbean Premier League", regex=False)
    inn.loc[w, "comp"] = "WCPL"
    return inn


def smat_rows(inn):
    """SMAT 2025-26 as innings rows: totals, wickets and balls; no over-by-over runs and no players."""
    import data as DA
    w = pd.read_csv(DATA / "smat_wikipedia_20261223.csv")             # Wikipedia only: Flashscore's terms forbid using its rows
    w = w[w.season.isin(["2024-25", "2025-26"]) & w.status.isin(["complete", "tie, super over"])].sort_values("date", kind="stable")
    assert not w.duplicated(["date", "batted_first"]).any()
    same = {"Jammu and Kashmir": "Jammu & Kashmir", "Hyderabad": "Hyderabad (India)"}
    balls = lambda o: int(o) * 6 + round((o % 1) * 10)
    base = inn[inn.comp == "SMAT"].iloc[-1].to_dict()
    out = []
    for n, r in enumerate(w.itertuples()):
        a, b = (same.get(x, x) for x in (r.batted_first, r.batted_second))
        for k, (bat, bowl, tot, wk, ov) in enumerate(((a, b, r.runs_first, r.wkts_first, r.overs_first), (b, a, r.runs_second, r.wkts_second, r.overs_second)), 1):
            out.append(dict(base, match_id=f"wiki_smat_{n:03d}", date=pd.Timestamp(r.date), season=r.season, venue="" if pd.isna(r.venue) else str(r.venue), city="", inns=k, bat=bat, bowl=bowl, toss_winner="", toss_decision="",
                            total=int(tot), wkts=int(wk), legal_balls=balls(ov), last_over=int(np.ceil(ov)), target_runs=np.nan if k == 1 else int(r.runs_first) + 1, target_overs=np.nan if k == 1 else 20,
                            winner="", result="", method="", n_players=11, cum_runs=[], cum_wkts=[], xi_bat=[], xi_bowl=[]))
    d = DA.settle(pd.DataFrame(out))
    for c in [c for c in d.columns if c.startswith("valid_o")]:
        d[c] = False
    d = d[inn.columns]
    print("added", d.match_id.nunique(), "matches; sides new to SMAT:", sorted(set(d.bat) - set(inn[inn.comp == "SMAT"].bat)), flush=True)
    return d


def build(inn, pl, lag=0, serve_as=None):
    """model.build_table with a results delay and the T20 ratings of one-day sides. Returns (table, final state)."""
    state = M.blank_state()
    inn = inn.sort_values(["date", "match_id", "inns"]).reset_index(drop=True)
    meta = inn[["match_id", "comp", "fmt"]].drop_duplicates("match_id").set_index("match_id")
    pl = pl[pl.match_id.isin(meta.index)].copy()
    pl["comp"], pl["fmt"] = meta.comp.reindex(pl.match_id).to_numpy(), meta.fmt.reindex(pl.match_id).to_numpy()
    by_day = {d: g.to_dict("records") for d, g in pl.groupby(pl.date.map(lambda t: t.toordinal()))}
    odi, hun = inn.fmt.eq("ODI"), inn.fmt.eq("HUN")
    yp = np.select([odi, hun], [inn.y_o10, inn.y_o5], inn.y_o6)
    vp = np.select([odi, hun], [inn.valid_o10, inn.valid_o5], inn.valid_o6).astype(bool)
    recs = inn.assign(day=inn.date.map(lambda t: t.toordinal()), y_p=yp, valid_p=vp,
                      intl=inn.team_type.eq("international")).to_dict("records")
    X, E = np.full((len(recs), len(M.FEATURES)), np.nan), np.zeros((len(recs), 4))
    wait, k = deque(), state["P"]["k_team"]
    i = 0
    while i < len(recs):
        j, day = i, recs[i]["day"]
        while j < len(recs) and recs[j]["day"] == day:
            j += 1
        while wait and wait[0][0] + lag < day:                     # lag 0: everything before today
            d, a, b = wait.popleft()
            M.update(state, recs[a:b], by_day.get(d))
        for q in range(i, j):
            g = recs[q]
            X[q] = M.features(state, dict(g, comp=(serve_as or {}).get(g["comp"], g["comp"])))
            if g["fmt"] == "ODI":
                a, b = (state["team"].get(M.team_key(g[s], "T20", g["gender"])) for s in ("bat", "bowl"))
                E[q] = [a["bt"] * a["nbt"] / (a["nbt"] + k) if a else 0.0, b["wt"] * b["nwt"] / (b["nwt"] + k) if b else 0.0,
                        a["nbt"] if a else 0, b["nwt"] if b else 0]
        wait.append((day, i, j))
        i = j
    while wait:
        d, a, b = wait.popleft()
        M.update(state, recs[a:b], by_day.get(d))
    t = pd.concat([inn.drop(columns=["cum_runs", "cum_wkts", "xi_bat", "xi_bowl"]), pd.DataFrame(X, columns=M.FEATURES),
                   pd.DataFrame(E, columns=EXTRA)], axis=1)
    return t, state


def main(name):
    import json
    OUT.mkdir(parents=True, exist_ok=True)
    if name == "V1":
        inn, pl = fix_keys(pd.read_parquet(DATA / "innings_ext.parquet")), pd.read_parquet(DATA / "players_ext.parquet")
        M.RENAMED.update(RENAMED_2026)
    else:
        inn, pl = pd.read_parquet(L.PRIV / "innings.parquet"), pd.read_parquet(L.PRIV / "players.parquet")
        inn["match_id"], pl["match_id"] = inn.match_id.astype(str), pl.match_id.astype(str)
    if name == "smat":
        inn = pd.concat([inn, smat_rows(inn)], ignore_index=True)
    t, state = build(inn, pl, int(name[3:]) if name.startswith("lag") else 0,
                     {"wcup": {"ODM ECB Women's One-Day Cup": "Eng One-Day Cup"},
                      "other": {"Men's ODM intl-other": "Men's ODI", "Women's ODM intl-other": "Women's ODI"}}.get(name))
    if name == "smat":                                             # the added matches feed the ratings only; they are not test rows
        t = t[~t.match_id.str.startswith("wiki_smat_")].reset_index(drop=True)
    if name != "V1":
        s = pd.read_parquet(L.PRIV / "features.parquet")
        assert (s.match_id.astype(str).to_numpy() == t.match_id.to_numpy()).all() and (s.inns.to_numpy() == t.inns.to_numpy()).all()
        a, b = s[M.FEATURES].to_numpy(float), t[M.FEATURES].to_numpy(float)
        if name == "A":
            gap = np.nanmax(np.abs(a - b))
            print("largest gap to the stored table", gap, "| missing pattern equal", bool((np.isfinite(a) == np.isfinite(b)).all()), flush=True)
            assert gap < 1e-6
        else:
            for c in ("rest_bat", "rest_bowl"):
                t[c] = s[c].to_numpy()
    t.to_parquet(OUT / f"table_{name}.parquet")
    if name == "V1":
        (OUT / "state_V1.json").write_text(json.dumps(state))
    print(name, len(t), t.date.max().date(), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
