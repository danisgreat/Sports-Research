"""One training table for the ice hockey model: the 17 leagues of the release plus the leagues with permitted sources. No price is read.

python table.py GAMES.csv FRESH.csv ADDED.csv ADDED_AFTER.csv OUTDIR     writes training_table.csv.gz and after_cutoff.csv.gz

Day of a game: the UTC day for the release's 17 leagues (as they are served), the league's local day for the others.
Cutoff: 22 December 2026, 12:00 AM AEDT = 2026-12-21T13:00Z. A game counts only if start + 2 h 45 min is not later than that; with a date only, 20 December or earlier."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import predict_leagues as N                             # noqa: E402  (local_day: the date an added league's games are filed under)

CUTOFF, LENGTH = 1797858000, 2.75 * 3600
LAST_FULL_DAY = 20807                                   # 20 December 2026, days since 1970
COLS = "comp day date ts stage home away reg_h reg_a final_h final_a decided neutral xg_h xg_a sa_h sa_a source source_url".split()
# the release's results file writes these clubs another way than the release's table
SPELT = {("Czech U20 Extraliga", "Ceske Budejovice U20"): "J České Budějovice", ("Czech U20 Extraliga", "Jihlava U20"): "J Jihlava", ("Czech U20 Extraliga", "Karlovy Vary U20"): "J Karlovy Vary",
         ("Czech U20 Extraliga", "Kladno U20"): "J Kladno", ("Czech U20 Extraliga", "Kometa Brno U20"): "J Kometa Brno", ("Czech U20 Extraliga", "Liberec U20"): "J Liberec",
         ("Czech U20 Extraliga", "Mlada Boleslav U20"): "J Mladá Boleslav", ("Czech U20 Extraliga", "Mountfield HK U20"): "J Hradec Králové", ("Czech U20 Extraliga", "Pardubice U20"): "J Pardubice",
         ("Czech U20 Extraliga", "Plzen U20"): "J Škoda Plzeň", ("Czech U20 Extraliga", "Poruba U20"): "J Poruba", ("Czech U20 Extraliga", "Slavia Prague U20"): "J Slavia Praha",
         ("Czech U20 Extraliga", "Sparta Prague U20"): "J Sparta Praha", ("Czech U20 Extraliga", "Trinec U20"): "J Třinec", ("Czech U20 Extraliga", "Vitkovice U20"): "J Vítkovice",
         ("Czech U20 Extraliga", "Litvinov U20"): "J Litvínov", ("NHL", "Montréal Canadiens"): "Montreal Canadiens"}
NAMED = {"NHL": "NHL", "GERMANY: DEL": "DEL", "RUSSIA: KHL": "KHL", "SWITZERLAND: National League": "Swiss National League"}


def finished(ts, date):
    return (ts + LENGTH <= CUTOFF).where(ts.notna(), date <= "2026-12-20").astype(bool)


def check_dates(a):
    """The added leagues' rows: one row per game, and the date is the league's local day of the start time wherever that is known."""
    if a.duplicated(["comp", "date", "home", "away"]).any():
        raise ValueError("the same game twice")
    t = a[a.ts.notna()]
    wrong = [str(N.local_day(c, x)) != str(d)[:10] for c, x, d in zip(t.comp, t.ts, t.date)]
    if any(wrong):
        raise ValueError(f"{sum(wrong)} games are not filed under the league's local day")


def release(games, fresh):
    g = pd.read_csv(games, low_memory=False).rename(columns=dict(hg="final_h", ag="final_a", ref="source_url"))
    f = pd.read_csv(fresh, low_memory=False)
    f = f[f.sport == "Ice Hockey"]
    f["comp"] = f.comp_model.where(f.comp_model.notna(), f.competition.map(NAMED)).astype(str).str.replace("Ice Hockey/", "")
    f = f[f.comp.isin(set(g.comp))].copy()
    for z in ("home", "away"):
        f[z] = [SPELT.get((c, n), n) for c, n in zip(f.comp, f[z])]
    R = []
    recent = g[g.date >= "2026-07-01"]
    known = {c: set(x.home) | set(x.away) for c, x in recent.groupby("comp")}
    unknown = set()
    for r in f.itertuples():
        j = json.loads(r.extra_json) if isinstance(r.extra_json, str) else {}
        t, a, b = pd.Timestamp(r.start_utc), int(r.home_score), int(r.away_score)
        how = str(j.get("decided_in") or "").upper()
        dec = "SO" if "SO" in how or "PEN" in how or "SHOOT" in how else "OT" if "OT" in how or "OVER" in how else "REG"
        rh, ra = (int(j["reg_home"]), int(j["reg_away"])) if j.get("reg_home") is not None else ((a, b) if dec == "REG" else (min(a, b),) * 2)
        unknown |= {(r.comp, n) for n in (r.home, r.away) if n not in known[r.comp]}
        R.append(dict(comp=r.comp, ts=t.timestamp(), date=str(t.date()), stage="REG", home=r.home, away=r.away, reg_h=rh, reg_a=ra, final_h=a, final_a=b, decided=dec,
                      neutral=int(str(r.neutral).lower() in ("1", "true", "1.0")), source="release results file 22 Dec: " + str(r.source), source_url=r.source_ref))
    n = pd.DataFrame(R)
    if unknown:
        raise SystemExit(f"names not in the release's table: {sorted(unknown)}")
    g = pd.concat([g, n], ignore_index=True)
    g["day"] = (g.ts // 86400).astype(int)
    twice = g.duplicated(["comp", "day", "home", "away"], keep="first") & (g.ts >= 1797292800)      # only the overlap of the two files, 15-16 December
    return g[~twice], int(twice.sum())


def main(games, fresh, added, after, out):
    g, twice = release(games, fresh)
    a = pd.concat([pd.read_csv(added, low_memory=False), pd.read_csv(after, low_memory=False)]).rename(columns=dict(competition="comp", url="source_url"))
    check_dates(a)
    a["day"] = pd.to_datetime(a.date).map(lambda t: t.toordinal()) - 719163
    d = pd.concat([g, a], ignore_index=True)
    for c in COLS:
        if c not in d:
            d[c] = np.nan
    d = d[COLS].sort_values(["day", "comp", "home", "away"], kind="stable")
    ok = finished(d.ts, d.date)
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    d[ok].to_csv(out / "training_table.csv.gz", index=False, compression=dict(method="gzip", mtime=0))
    d[~ok].to_csv(out / "after_cutoff.csv.gz", index=False, compression=dict(method="gzip", mtime=0))
    print("overlap dropped", twice, "| training rows", ok.sum(), "leagues", d.comp.nunique(), "| after the cutoff", (~ok).sum())
    print(d[~ok].groupby("comp").size().to_dict())
    print(d[ok].groupby("source").size().sort_values(ascending=False).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:6])
