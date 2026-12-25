"""EVALUATION ONLY: the served Big Bash forecast against Betfair's last pre-match first-innings lines. Nothing here is read by the model.

    python betfair_check.py [folder]          default folder: the swarm's data/cricket/closing_eval_only

Not downloaded by Claude: Betfair's written terms forbid automated or manual collection of its data. If the owner supplies the files
"BBL.. / WBBL.. All Markets" (*.csv), put them in that folder and run the command. Columns are taken from the same publisher's rugby league
files (rugby_league/closing.py); the cricket files have never been opened, so the script stops with the columns it found if they differ.
Two layouts are read: Over/Under runners with a HANDICAP, or a "line" market whose back and lay prices ARE runs (then P(over) = 0.5).
Actual runs come from cricsheet, never from the price file. Order known for 1 and 30 minutes before the start, unknown for 60."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import free_fit as FF  # noqa: E402
import free_lab as L  # noqa: E402
import lab_run as X  # noqa: E402
import lab_tables as T  # noqa: E402

NEED = ["EVENT_DATE", "PATH", "EVENT_ID", "MARKET_NAME", "MARKET_ID", "RUNNER_NAME", "HANDICAP"]
KEY = {20: "T20_total", 10: "T20_o10", 6: "T20_p"}
SIDES = ("Adelaide Strikers", "Brisbane Heat", "Hobart Hurricanes", "Melbourne Renegades", "Melbourne Stars", "Perth Scorchers", "Sydney Sixers", "Sydney Thunder")


def overs_of(name):
    """20, 10 or 6 for a first-innings runs market at that over; None for anything else (15 overs is not served)."""
    s = str(name).lower()
    if not re.search(r"(1st|first)\s+inn", s) or not re.search(r"run|line|total", s) or re.search(r"wicket|boundar|six(es)?\b|four", s):
        return None
    m = re.search(r"\b(\d+)\s*(?:st|nd|rd|th)?\s*over", s)
    n = int(m[1]) if m else 20
    return n if n in KEY else None


def lines(d, mins):
    """One row per event and over: line and the market's P(over) from both sides of the book, minutes before the start."""
    b, l = f"BEST_BACK_PRICE_{mins}_MIN_PRIOR", f"BEST_LAY_PRICE_{mins}_MIN_PRIOR"
    miss = [c for c in [*NEED, b, l] if c not in d.columns]
    if miss:
        raise SystemExit(f"columns {miss} not found; the file has {list(d.columns)}")
    d = d.assign(n=d.MARKET_NAME.map(overs_of))
    d = d[d.n.notna() & (d[b] > 0) & (d[l] > 0)]
    out = []
    for (ev, n, mk), g in d.groupby(["EVENT_ID", "n", "MARKET_ID"]):
        who = f"{g.PATH.iloc[0]} {g.get('EVENT_NAME', pd.Series([''])).iloc[0]}"
        base = dict(event=ev, n=int(n), date=pd.to_datetime(g.EVENT_DATE.iloc[0], dayfirst=False).normalize(), teams=tuple(s for s in SIDES if s.lower() in who.lower()),
                    women="wbbl" in str(g.file.iloc[0]).lower())
        if (g[b] > 15).all() and (g[l] > 15).all():                 # a line market: the prices are runs
            r = g.iloc[0]
            out.append(dict(base, line=(r[b] + r[l]) / 2, q=0.5, gap=abs(r[l] - r[b])))
            continue
        g = g.assign(side=g.RUNNER_NAME.str.lower().str.extract(r"\b(over|under)\b", expand=False))
        for h, k in g[g.side.notna()].groupby("HANDICAP"):
            o, u = k[k.side == "over"], k[k.side == "under"]
            if len(o) == 1 and len(u) == 1:
                f = [2 / (x[b].iloc[0] + x[l].iloc[0]) for x in (o, u)]
                out.append(dict(base, line=float(h), q=f[0] / sum(f), gap=float(o[l].iloc[0] - o[b].iloc[0])))
    out = pd.DataFrame(out)
    if len(out):                                                  # the line nearest even money is the market's own forecast
        out = out.assign(a=(out.q - 0.5).abs()).sort_values("a").drop_duplicates(["event", "n"]).drop(columns="a")
    return out


def main(folder):
    files = sorted(Path(folder).glob("*.csv"))
    if not files:
        raise SystemExit(f"no price files in {folder}: nothing measured")
    d = pd.concat([pd.read_csv(f, encoding="utf-8-sig", low_memory=False).assign(file=f.name) for f in files], ignore_index=True)
    t = X.table("V1", last="2026-12-31")
    t = t[t.fmt != "ODI"].reset_index(drop=True)
    ids = FF.ids_of(t)
    ph = np.column_stack([FF.joint_ratings(t, ids, np.nan_to_num(r), np.isfinite(r), start=2012)[0].sum(1) for r in FF.phases(t)])
    a = np.flatnonzero(t.comp.isin(["BBL", "WBBL"]) & t.inns.eq(1))
    rows = []
    for n, key in KEY.items():
        K = X.K2(t, key, *((ids, ph) if n == 10 else ()))
        f, c, _ = K.means(X.SPEC[key].get("feats", ""), 300.0)
        y, ok = (t.y_total, t.valid_total) if n == 20 else (t.y_o6, t.valid_o6) if n == 6 else (t.y_o10, t.valid_o10)
        opp = {(m, i): k for k, (m, i) in enumerate(zip(t.match_id, t.inns))}
        for mins in (1, 30, 60):
            q = lines(d, mins)
            for r in q[q.n == n].itertuples() if len(q) else ():
                hit = [i for i in a if t.comp[i] == ("WBBL" if r.women else "BBL") and {t.bat[i], t.bowl[i]} == set(r.teams) and abs((t.date[i] - r.date).days) <= 1]
                if len(hit) != 1 or not ok[hit[0]]:
                    continue
                i = hit[0]
                D = K.dist(f, c, int(t.year[i]), False)["*"]
                D["tab"] = L.dist_table(D)
                who = [i] + ([opp[(t.match_id[i], 2)]] if mins == 60 and (t.match_id[i], 2) in opp else [])   # 60 min: toss not known
                g = np.arange(20, 320) + 0.5
                S = np.mean([L.p_first(D["tab"], f[[w]], L.sd_of(D, f[[w]]), g[None, :])[0] for w in who], axis=0)
                x = float(np.floor(r.line) + 0.5)                 # whole-run lines are read as the half point above
                rows.append(dict(n=n, mins=mins, match=t.match_id[i], comp=t.comp[i], year=int(t.year[i]), line=x, y=float(y[i]), market=r.q,
                                 model=float(np.interp(x, g, S)), median=float(np.interp(-0.5, -S, g))))
    s = pd.DataFrame(rows)
    if s.empty:
        raise SystemExit("no price could be matched to a match; market names found: " + ", ".join(sorted(map(str, d.MARKET_NAME.unique()))[:40]))
    s.to_csv(X.OUT / "betfair_rows.csv", index=False)
    print("EVALUATION ONLY. Log loss at the market's own line; negative change = our model better. Runs error = mean |actual - forecast|")
    for (n, mins), h in s.groupby(["n", "mins"]):
        z = (h.y > h.line).to_numpy(float)[:, None]
        r = X.paired(np.clip(h[["model"]].to_numpy(), 1e-4, 1 - 1e-4), np.clip(h[["market"]].to_numpy(), 1e-4, 1 - 1e-4), z, h.match.to_numpy())
        e = (h.y - h["median"]).abs() - (h.y - h.line).abs()
        print(f"over {n:2d}, {mins:2d} min before: {len(h):4d} matches  model {r['new']:.4f}  market {r['old']:.4f}  change {r['diff']:+.4f} ({r['lo95']:+.4f}, {r['hi95']:+.4f})"
              f"  runs error model {(h.y - h['median']).abs().mean():.1f} market {(h.y - h.line).abs().mean():.1f} (difference {e.mean():+.2f} +- {1.96 * e.std() / max(len(e), 1) ** 0.5:.2f})")
    return s


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else T.DATA / "closing_eval_only")
