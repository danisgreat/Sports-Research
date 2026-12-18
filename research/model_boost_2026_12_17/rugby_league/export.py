"""Build the committed parameters and team state (params/) from the private results table, and the same state for
any earlier as-of date (used by predict.py's leakage-safe replay).

    python export.py            # writes params/params.json, params/state_elo.csv, params/state_massey.csv,
                                #        params/state_engine.json (team state as of the last result, 15 Dec 2026)
"""
from __future__ import annotations

import csv
import json
import os
import sys
from datetime import date
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
import model  # noqa: E402

PARAMS = HERE / "params"
STATE_DATE = "2026-12-15"


def build_state(rows: pd.DataFrame, sel: dict, year: int, pools: list | None = None) -> dict:
    """Team state after every row in `rows` (results known before the as-of date), for the selections of `year`.
    sel: the selection json (per year and pool: elo margin/total config ids, massey config, blend weights).
    pools: restrict the rating passes to these pools (pools never interact in either rating method); the engine
    ridge is always fitted on all pools, as in validation."""
    ys = sel["years"][str(year)]
    allrows = rows
    if pools:
        ys = {p: v for p, v in ys.items() if p in pools}
        rows = rows[rows.pool.isin(pools)].reset_index(drop=True)
    elo_ids = sorted({int(c) for p in ys.values() for c in p["elo_m"] + p["elo_t"]})
    elo = {}
    for cid in elo_ids:
        prm = model.Params(**sel["elo_configs"][str(cid)])
        st = model.rating_pass(rows, prm, record_state=True)["state"]
        elo[cid] = st
    mas = {}
    for key in sorted({tuple(p["massey_m"]) for p in ys.values()} | {tuple(p["massey_t"]) for p in ys.values()}):
        tau, lam = key
        _, _, states = model.massey_pass(rows, tau, lam, tau, lam, return_state=True)
        mas[f"{tau}|{lam}"] = states
    from ml.sport_models import engine
    import baseline
    d = baseline.frame(allrows.reset_index(drop=True))
    x, ok, est = engine.design("rugby_league", d, [])
    known = d.known.to_numpy()
    train = ok & (known <= date(year, 1, 1).toordinal())
    eng = engine.fit("rugby_league", x[train], d[["u", "v"]].to_numpy(float)[train]) if train.sum() >= 100 else None
    return dict(elo=elo, massey=mas, engine_state=est, engine_model=eng, last_day=int(allrows.day.max()))


def write(sel: dict, state: dict, keep_since_day: int):
    PARAMS.mkdir(exist_ok=True)
    # Elo team state (only teams that played since keep_since_day), group-level terms in params
    with open(PARAMS / "state_elo.csv", "w", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cfg", "key", "S", "T", "N", "last_day", "tier"])
        for cid, st in state["elo"].items():
            for k in st["S"]:
                if st["LAST"][k] >= keep_since_day:
                    w.writerow([cid, k, round(st["S"][k], 4), round(st["T"][k], 4), st["N"][k], st["LAST"][k],
                                st["TIER"].get(k, "")])
    elo_groups = {cid: {n: {k: round(v, 5) for k, v in st[n].items()} for n in ("H", "MU", "OFF", "NEWS", "NEWT", "NG")}
                  for cid, st in state["elo"].items()}
    with open(PARAMS / "state_massey.csv", "w", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["cfg", "pool", "kind", "name", "value", "weight"])
        for cfg, states in state["massey"].items():
            for pool, s in states.items():
                for t, a, b, wt in zip(s["teams"], s["s"], s["t"], s["weight"]):
                    w.writerow([cfg, pool, "team", t, round(a, 4), round(wt, 3)])
                    w.writerow([cfg, pool, "team_total", t, round(b, 4), round(wt, 3)])
                for gname, h, mu in zip(s["groups"], s["h"], s["mu"]):
                    w.writerow([cfg, pool, "group_home", gname, round(h, 4), ""])
                    w.writerow([cfg, pool, "group_mu", gname, round(mu, 4), ""])
    est = state["engine_state"]
    teams = {pool: {k: v for k, v in tt.items() if v["last"] >= keep_since_day} for pool, tt in est["teams"].items()}
    (PARAMS / "state_engine.json").write_text(json.dumps(dict(teams=teams, groups=est["groups"],
                                                              model=state["engine_model"]), separators=(",", ":")),
                                              encoding="utf8")
    sel = dict(sel)
    sel["elo_group_state"] = elo_groups
    sel["state_date"] = STATE_DATE
    sel["state_last_result_day"] = state["last_day"]
    (PARAMS / "params.json").write_text(json.dumps(sel, separators=(",", ":")), encoding="utf8")


def main():
    g = model.load_table()
    sel = json.loads((PARAMS / "selection.json").read_text())
    rows = g[g.date <= STATE_DATE]
    st = build_state(rows, sel, 2027)
    write(sel, st, keep_since_day=date(2019, 1, 1).toordinal())
    for p in sorted(PARAMS.iterdir()):
        print(p.name, p.stat().st_size)


if __name__ == "__main__":
    main()
