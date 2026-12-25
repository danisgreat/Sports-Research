"""What the served free model says, replayed day by day, for the leagues it already prices from old results (round two, part b).
python extra_served.py DATA_FOLDER [max games per league]  -> DATA_FOLDER/served_replay.csv"""
import sys, warnings
from datetime import date
from pathlib import Path
import pandas as pd
warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[4]; sys.path[:0] = [str(ROOT)]
from ml import boost as B                                                         # noqa: E402
D = Path(sys.argv[1]); cap = int(sys.argv[2]) if len(sys.argv) > 2 else 10 ** 9
KEYS = ["Liga ACB", "LBA Serie A", "Israel Super League"]
mod = B.model("Basketball", "free"); g = pd.read_csv(D / "all_games.csv", low_memory=False)
g = g[g.competition.isin(["Basketball/" + k for k in KEYS]) & (g.date >= "2026-01-02") & (g.date <= "2026-12-22")].sort_values("date").groupby("competition").head(cap).sort_values("date")
out = []
with B._folder(Path(mod.__file__).parent):
    for r in g.itertuples():
        x = dict(sport="Basketball", competition=r.competition.split("/")[1], home=r.home, away=r.away, scheduled_start=r.date, neutral=bool(r.neutral))
        row = dict(competition=r.competition, day=date.fromisoformat(r.date).toordinal(), date=r.date, home=r.home, away=r.away, m=r.hs - r.as_, t=r.hs + r.as_)
        try:
            S = mod._means(x, r.date); row |= dict(SERVED_m=S["mu"][0], SERVED_t=S["mu"][1], SERVED_sm=S["sd"][0], SERVED_st=S["sd"][1], names="|".join(map(str, S["names"])))
        except mod.Refuse as e:
            row |= dict(why=str(e)[:150])
        out.append(row)
        if len(out) % 200 == 0: pd.DataFrame(out).to_csv(D / "served_replay.csv", index=False); print(len(out), r.date, flush=True)
o = pd.DataFrame(out); o.to_csv(D / "served_replay.csv", index=False); print(o.groupby("competition").agg(n=("m", "size"), priced=("SERVED_m", "count"), t=("t", "mean"), said=("SERVED_t", "mean")).round(1).to_string())
