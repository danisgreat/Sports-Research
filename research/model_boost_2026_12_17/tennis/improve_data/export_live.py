"""Committed live inputs built from the refreshed table (all < 5 MB), for predict_best / predict_improved:

  state_<LIVE>_refreshed_live.csv.gz   stage-1 rating state with every result played before LIVE (format of
                                       ../state_*_live.csv.gz; derived ratings only, no raw rows)
  recent_matches_refreshed.csv.gz      per-player match log from 1 Aug 2026 (columns of ../edge/recent_matches.csv.gz
                                       plus surface, indoor, minutes, exact)
  surface_dev_refreshed.csv.gz         surface-relative serve/return state at LIVE (format of ../edge/surface_dev.csv.gz)
  live_refreshed.json                  snapshot entry for the state file (date, file relative to the tennis folder,
                                       ctx, players, rule) and coverage_end per tour|level group, where a circuit
                                       counts as covered up to the last day whose trailing 7 days hold at least half
                                       of that circuit's 2025 weekly mean of rows (so a trickle of rows cannot pass
                                       for fresh data)
Usage: OMP_NUM_THREADS=1 python3 -I export_live.py [LIVE=2026-12-18]
"""
from __future__ import annotations

import gzip
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
TENNIS = HERE.parent
for p in (str(TENNIS), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import validate as V  # noqa: E402
import features as FT  # noqa: E402


def coverage_end_strict(t):
    return FT.coverage_end_detail(t)


def main(live="2026-12-18"):
    t = FT.load_table(improved=True)
    live_o = date.fromisoformat(live).toordinal()
    t2 = t[t.day_ord < live_o].copy()
    t2["known_live"] = np.minimum(t2.known_ord, t2.day_ord + 1)
    _, _, snaps = V.M.run_online(t2, V.TUNED, checkpoints=[live_o], known_col="known_live")
    df, ctx = snaps[live_o]
    fn = f"state_{live}_refreshed_live.csv.gz"
    V.write_state(df, HERE / fn)
    # match log for the v2 schedule/form features (same definitions as ../edge export)
    X, _ = V.M.run_online(t, V.TUNED)
    elo_d = X[:, V.M.FEATURES.index("elo_diff")]
    gelo_d = X[:, V.M.FEATURES.index("gelo_diff")]
    keep = np.flatnonzero((t.day_ord.to_numpy() >= date(2026, 8, 1).toordinal()) & (t.day_ord.to_numpy() < live_o))
    ga, gb = t.ga.to_numpy(), t.gb.to_numpy()
    st = t.status.to_numpy()
    won_a = t.a_won.to_numpy()
    comp = t.complete.to_numpy() & ~t.winner_conflict.fillna(False).to_numpy().astype(bool)
    dec = (t.nsets.to_numpy() == t.best_of.to_numpy()).astype(int)
    src = np.where(t.new_row.to_numpy(bool), t.src_new.to_numpy(), t.src_list.to_numpy())
    ind = pd.to_numeric(t.indoor, errors="coerce").to_numpy()
    mins = pd.to_numeric(t.minutes, errors="coerce").to_numpy()
    exact = t.exact_day.notna().to_numpy()
    recs = []
    for side in (0, 1):
        k = (t.tour + "|" + (t.pa if side == 0 else t.pb)).to_numpy()
        o = (t.tour + "|" + (t.pb if side == 0 else t.pa)).to_numpy()
        won = won_a if side == 0 else 1 - won_a
        my = ga if side == 0 else gb
        ed = elo_d if side == 0 else -elo_d
        gd = gelo_d if side == 0 else -gelo_d
        g = ga + gb
        for i in keep:
            ew_ = 1 / (1 + 10 ** (-ed[i] / 400))
            eg_ = 1 / (1 + 10 ** (-gd[i] / 400))
            gs = my[i] / g[i] if g[i] > 0 else 0.5
            recs.append((k[i], o[i], date.fromordinal(int(t.day_ord.iat[i])).isoformat(),
                         date.fromordinal(int(t.known_ord.iat[i])).isoformat(), int(g[i]), int(t.n_tb.iat[i]),
                         int(dec[i]), round(float(won[i] - ew_), 4), round(float(gs - eg_), 4), int(st[i] == "WO"),
                         int(comp[i]), int(st[i] in ("RET", "WO", "DEF") and won[i] == 0), src[i],
                         t.surface.iat[i], "" if np.isnan(ind[i]) else int(ind[i]),
                         "" if np.isnan(mins[i]) else int(mins[i]), int(exact[i])))
    cols = ["key", "opp", "day", "known", "games", "n_tb", "decider", "res_win", "res_gs", "wo", "complete", "gave_up",
            "source", "surface", "indoor", "minutes", "exact"]
    rec = pd.DataFrame(recs, columns=cols).sort_values(["key", "day"])
    with open(HERE / "recent_matches_refreshed.csv.gz", "wb") as raw, \
            gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as fp:
        fp.write(rec.to_csv(index=False).encode())
    # surface-relative serve/return state at the live date (format of ../edge/surface_dev.csv.gz)
    if str(TENNIS / "edge") not in sys.path:
        sys.path.insert(0, str(TENNIS / "edge"))
    import edge as E  # noqa: E402
    sn = E.surface_snapshots(t, [live_o])
    srows = [[live, *r] for r in sn[live_o]]
    scol = ["snapshot", "key"] + [f"{a}{s_}" for s_ in range(4) for a in ("sv", "rt")]
    with open(HERE / "surface_dev_refreshed.csv.gz", "wb") as raw, \
            gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as fp:
        fp.write(pd.DataFrame(srows, columns=scol).to_csv(index=False).encode())
    cov, detail = coverage_end_strict(t)
    meta = {"snapshot": {"date": live, "file": f"improve_data/{fn}", "live": True, "ctx": ctx, "players": len(df),
                         "rule": f"every result in the refreshed table played before {live} (known the day after)"},
            "coverage_end": cov, "coverage_detail": detail,
            "recent_matches": "improve_data/recent_matches_refreshed.csv.gz (from 2026-08-01)",
            "surface_dev": "improve_data/surface_dev_refreshed.csv.gz (snapshot = the live date)",
            "sources": "committed table (Sackmann CC BY-NC-SA 4.0, TennisMyLife, ESPN, Wikipedia) + Flashscore "
                       "results pages (ITF, 2026); only derived ratings and a per-player match log are committed"}
    (HERE / "live_refreshed.json").write_text(json.dumps(meta, indent=1))
    for f in (fn, "recent_matches_refreshed.csv.gz", "surface_dev_refreshed.csv.gz", "live_refreshed.json"):
        print(f, (HERE / f).stat().st_size)
    print(json.dumps(cov))


if __name__ == "__main__":
    main(*(sys.argv[1:2]))
