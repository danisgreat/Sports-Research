"""Score the served model on matches after its saved ratings, against the 17 Dec model with the batting order averaged. Reporting only.

    python lab_new.py <innings table> <from date> <to date> <output csv>

Each side's innings total and first 6 and 10 overs, at the 17 Dec model's own 35, 50 and 65% lines (never from results or prices)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[3])]
import lab_run as X  # noqa: E402
from ml import boost  # noqa: E402

NAME = {"Men's ODI": "One Day International", "Women's ODI": "Women's One Day International", "Men's T20I": "T20 International", "Women's T20I": "Women's T20 International",
        "ODM ECB Women's One-Day Cup": "ECB Women's One-Day Cup"}


def main(src, a, b, out):
    t = pd.read_parquet(src)
    t = t[(t.date >= a) & (t.date <= b)]
    free, base, rows = boost.model("Cricket", "free"), boost.model("Cricket"), []
    for mid, m in t.groupby("match_id"):
        r1 = m[m.inns == 1].iloc[0]
        n = 50 if r1.fmt == "ODI" else 20
        w = " Women" if r1.gender == "female" else ""
        g = {"sport": "Cricket", "competition": NAME.get(r1.comp, r1.comp), "home": r1.bat + w, "away": r1.bowl + w, "overs": n, "scheduled_start": f"{r1.date.date()}T12:00:00+00:00",
             "venue": r1.venue, "city": r1.city or ""}
        for r in m[m.inns <= 2].itertuples():
            side = r.bat + w
            tag = "FIRST_INNINGS_" + side.upper().replace(" ", "_")
            alloc_ok = r.sched_overs == n and r.method == "" and (r.inns == 1 or r.target_overs == n or np.isnan(r.target_overs))
            y = {"total": r.total if alloc_ok and (r.valid_total if r.inns == 1 else (r.total >= r.target_runs or r.allout or r.full_alloc)) else np.nan,
                 "over 6": r.y_o6 if r.valid_o6 and n == 20 else np.nan, "over 10": r.y_o10 if r.valid_o10 else np.nan}
            for what, v in y.items():
                if not np.isfinite(v):
                    continue
                ov = {"total": None, "over 6": 6, "over 10": 10}[what]

                def ask(mod, folder, xs):
                    cs = [dict(family="PERIOD" if ov else "TEAM_TOTAL", period=f"{tag}_OVER_{ov}" if ov else tag, side="OVER", line=str(x),
                               endpoint=f"END_OF_COMPLETED_OVER_{ov}" if ov else f"SCHEDULED_{n}_OVERS_OR_ALL_OUT",
                               request_excerpt=f"{side} 1st Innings Runs at the end of over {ov or n}: Over {x}") for x in xs]
                    with boost._folder(folder):
                        return mod.predict(g, cs)
                grid = np.arange(15, 130 if ov else 420, 1 if ov else 3) + 0.5
                old = np.array([o.get("p_pre_toss") if o.get("p_pre_toss") is not None else np.nan for o in ask(base, HERE.parent, grid)], float)
                if not np.isfinite(old).any():
                    rows.append(dict(match=mid, comp=r1.comp, date=r1.date.date(), side=side, what=what, p=None, why="no 17 Dec forecast"))
                    continue
                pick = [int(np.nanargmin(np.abs(old - q))) for q in (0.35, 0.5, 0.65)]
                for k, f in zip(pick, ask(free, HERE, grid[pick])):
                    rows.append(dict(match=mid, comp=r1.comp, date=r1.date.date(), side=side, bats=r.inns, what=what, line=grid[k], y=v, p=f["p"],
                                     p_known=f.get("p_if_first" if r.inns == 1 else "p_if_chasing"), old=old[k], mean=f.get("mean"),
                                     why="" if f["p"] is not None else str(f.get("basis") or f.get("info_missing"))[:160]))
    d = pd.DataFrame(rows)
    d.to_csv(out, index=False)
    print("matches", t.match_id.nunique(), "rows", len(d), "refused matches", d[d.p.isna()].match.nunique())
    print(d[d.p.isna()].drop_duplicates("match")[["comp", "date", "side", "why"]].to_string() if d.p.isna().any() else "")
    s = d[d.p.notna() & d.old.notna()].copy()
    s["fmt"] = np.where(s.comp.isin(["Men's ODI", "Women's ODI"]), "one-day", "20 overs")
    for (f, w), h in [(("all", "all"), s), *s.groupby(["fmt", "what"]), *[((c, "all"), h) for c, h in s.groupby("comp")]]:
        hit = (h.y > h.line).to_numpy(float)[:, None]
        r = X.paired(np.clip(h[["p"]].to_numpy(float), 1e-4, 1 - 1e-4), np.clip(h[["old"]].to_numpy(float), 1e-4, 1 - 1e-4), hit, h.match.to_numpy())
        print(f"{f:12s} {w:8s} matches {r['matches']:3d}  model {r['new']:.4f}  17 Dec {r['old']:.4f}  change {r['diff']:+.4f} ({r['lo95']:+.4f}, {r['hi95']:+.4f})  said {h.p.mean():.3f} was {hit.mean():.3f}")


if __name__ == "__main__":
    main(*sys.argv[1:5])
