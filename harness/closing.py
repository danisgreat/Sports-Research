"""New and old models against DraftKings closing lines on fresh games. Evaluation only: no model, fit or correction reads this file or its output.
python harness/closing.py price SPORT | report"""
import json, os, sys; sys.path[:0] = [".", "harness"]
from pathlib import Path
import numpy as np, pandas as pd, exam as e, score as s, ml.boost as b
from ml.boost import schedule, pairs
OUT = Path("fresh/exam/closing"); OUT.mkdir(exist_ok=True, parents=True)
FAM = {"HANDICAP": "HANDICAP", "TOTAL": "TOTAL", "WINNER_INCL_OT": "WINNER"}


def price(sport):
    L = pd.read_csv("fresh/lines_eval_only.csv", low_memory=False)
    L = L[(L.sport == sport) & (L.open_or_close == "close") & L.family.isin(FAM)].dropna(subset=["price_side1", "price_side2"])
    f = e.fresh(sport).set_index("source_ref"); _, T = e.template(sport); T = {c["family"]: c for c in T}; rows, no = [], 0
    mods = {m: b.model(sport, m) for m in ("base", "free")}
    for ref, x in L.groupby("result_source_ref"):
        if ref not in f.index:
            no += 1; continue
        r = f.loc[ref]; comp = r.comp_model.split("/", 1)[1] if isinstance(r.comp_model, str) else r.competition
        g = dict(sport=sport, home=r.home, away=r.away, competition=comp, scheduled_start=r.start_utc); g["scheduled_start"] = schedule.local_start(g) or r.start_utc
        if str(r.neutral) in ("1", "1.0", "True"): g["neutral"] = True
        g = schedule.fill(g)[0]; x = x[x.family.map(FAM).isin(T)]
        C = [{**T[FAM[k.family]], "line": None if FAM[k.family] == "WINNER" else float(k.line)} for k in x.itertuples()]
        if not C: continue
        p = {}
        for m, mod in mods.items():
            try: p[m], _ = e.ask(mod, g, C)
            except Exception: p[m] = np.full(len(C), np.nan)
        t, d = r.home_score + r.away_score, r.home_score - r.away_score
        for j, k in enumerate(x.itertuples()):
            z = t - k.line if k.family == "TOTAL" else d + k.line if k.family == "HANDICAP" else d
            if z == 0: continue
            a, c = 1 / k.price_side1, 1 / k.price_side2
            rows.append(dict(sport=sport, competition=r.competition, game=ref, family=FAM[k.family], line=k.line, y=int(z > 0), market=a / (a + c), o1=k.price_side1, o2=k.price_side2, base=p["base"][j], free=p["free"][j]))
    pd.DataFrame(rows).to_csv(OUT / f"{sport.lower().replace(' ', '_')}.csv", index=False); print(sport, "rows", len(rows), "no result", no)


def report():
    d = pd.concat(pd.read_csv(p) for p in OUT.glob("*.csv") if p.stem != "report").dropna(subset=["base", "free"]); out = []
    d["record"] = np.where(d.family == "WINNER", d.free, pairs.shrink(d.free.to_numpy()))
    for n, x in [("ALL", d)] + list(d.groupby("sport")) + [(" / ".join(k), v) for k, v in d.groupby(["sport", "family"])]:
        r = dict(part=n, games=x.game.nunique(), rows=len(x), market=s.logloss(x.market, x.y).mean())
        for m in ("base", "free", "record"):
            q = s.paired(x[m].to_numpy(), x.market.to_numpy(), x.y.to_numpy(), x.game); r |= {m: q["new"], f"{m}_minus_market": f"{q['diff']:+.4f} ({q['lo']:+.4f}, {q['hi']:+.4f})"}
        fav = np.where(x.free > .5, x.y, 1 - x.y); r |= dict(new_said=np.maximum(x.free, 1 - x.free).mean(), favoured_won=fav.mean(), corrected=np.maximum(x.record, 1 - x.record).mean())
        edge = np.where(x.free * x.o1 > (1 - x.free) * x.o2, x.y * x.o1, (1 - x.y) * x.o2) - 1; bet = np.maximum(x.free * x.o1, (1 - x.free) * x.o2) > 1.03
        r |= dict(bets=int(bet.sum()), profit_per_unit=edge[bet].mean() if bet.any() else np.nan)
        out.append(r)
    o = pd.DataFrame(out).round(4); o.to_csv(OUT / "report.csv", index=False); print(o.to_string(index=False))


if __name__ == "__main__":
    price(sys.argv[2]) if sys.argv[1] == "price" else report()
