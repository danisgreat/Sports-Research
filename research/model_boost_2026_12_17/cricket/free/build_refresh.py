"""Newer ratings beside the saved ones: params/refresh.json. Research machine only. Nothing is refitted: the 15 Dec 2026 models read newer ratings.

    python build_refresh.py check       rebuild the saved 15 Dec state from the innings tables; must equal the committed files
    python build_refresh.py 2026-12-21  write params/refresh.json with every result up to that day (data/cricket/innings_ext.parquet)

The owner's training cutoff is 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z: matches of 21 December count because their start times prove they
were over by then (data/cricket/r2/last_days_start_times.csv). Later days are refused here until the owner sets a new cutoff.

../params/state.json and params/free_params.json stay as they are and still serve every game up to the refresh date."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import build_free as B  # noqa: E402
import free_fit as FF  # noqa: E402
import free_lab as L  # noqa: E402
import lab_run as X  # noqa: E402
import lab_tables as T  # noqa: E402


CUT = {"aedt": "2026-12-22T00:00:00+11:00", "utc": "2026-12-21T13:00:00Z"}


def compact(state):
    """As validate.compact_state: only players on a current team sheet, five decimals."""
    keep = {p for xi in state["sheet"].values() for p in xi}

    def rnd(x):
        return round(x, 5) if isinstance(x, float) else [rnd(v) for v in x] if isinstance(x, list) else {k: rnd(v) for k, v in x.items()} if isinstance(x, dict) else x
    s = {k: v for k, v in state.items()}
    for p in ("bat", "bowl"):
        s[p] = {k: v for k, v in state[p].items() if k.split("|")[0] in keep}
    return json.loads(json.dumps(rnd(s)))


def make(last):
    inn, pl = pd.read_parquet(T.DATA / "innings_ext.parquet"), pd.read_parquet(T.DATA / "players_ext.parquet")
    inn, pl = inn[inn.date <= last].reset_index(drop=True), pl[pl.date <= last]
    t, state = T.build(inn, pl)
    t.to_parquet(X.OUT / "table_refresh.parquet")
    t = X.table("refresh", last)
    ids, key = FF.ids_of(t), "T20_o10"
    ph = [FF.joint_ratings(t, ids, np.nan_to_num(r), np.isfinite(r), start=2012) for r in FF.phases(t)]
    K = X.K2(t, key, ids, np.column_stack([p[0].sum(1) for p in ph]))
    return {"cutoff": str(last), "training_cutoff": CUT, "state": compact(state), "targets": {key: {"state": B.num(K.state, 4), "joint": B.slim(K.jlast)}},
            "phases": [B.slim(FF.joint_ratings(t, ids, np.nan_to_num(r), np.isfinite(r), start=2026)[1]) for r in FF.phases(t)]}


def differs(a, b, tol, path=""):
    """Every place two nested records disagree by more than tol."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in a.keys() | b.keys():
            if k in a and k in b:
                yield from differs(a[k], b[k], tol, f"{path}/{k}")
            else:                                                 # joint ratings drop entries at 5e-4: an absent one is a zero
                v = a.get(k, b.get(k))
                if not (isinstance(v, (int, float)) and abs(v) <= 6e-4):
                    yield f"{path}/{k} only on one side"
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from differs(x, y, tol, f"{path}[{i}]")
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if abs(a - b) > tol:
            yield f"{path}: {a} / {b}"
    elif a != b:
        yield f"{path}: {str(a)[:40]} / {str(b)[:40]}"


if __name__ == "__main__":
    if sys.argv[1] == "check":
        new, old = make("2026-12-15"), json.loads((HERE.parent / "params" / "state.json").read_text())
        P = json.loads((HERE / "params" / "free_params.json").read_text(encoding="utf8"))
        rec = P["targets"]["T20_o10"]
        for nm, a, b, tol in (("state", new["state"], old, 2e-5), ("over-10 state", new["targets"]["T20_o10"]["state"], rec["state"], 2e-4),
                              ("over-10 joint", new["targets"]["T20_o10"]["joint"], rec["joint"], 2e-4), ("phases", new["phases"], P["phases"], 2e-4)):
            d = list(differs(a, b, tol))
            print(nm, "EQUAL" if not d else f"{len(d)} DIFFERENCES", d[:5], flush=True)
    elif sys.argv[1] > "2026-12-21":
        raise SystemExit(f"{sys.argv[1]} is after the training cutoff {CUT['aedt']} = {CUT['utc']}; the owner has to set a new one first")
    else:
        r = make(sys.argv[1])
        p = HERE / "params" / "refresh.json"
        p.write_text(json.dumps(r, separators=(",", ":"), ensure_ascii=False), encoding="utf8")
        print("written", r["cutoff"], p.stat().st_size // 1000, "kB")
