"""Fresh-game exam (rules: fresh/EXAM_PLAN.md).  python harness/exam.py price SPORT [i/n] | time SPORT | report"""
import hashlib, json, sys, time, warnings
from pathlib import Path
sys.path[:0] = [".", "harness"]
import numpy as np, pandas as pd, score as s
warnings.filterwarnings("ignore")
import ml.boost as b
from ml.boost import schedule
from ml.one_chat_ops import contracts_for, parse_message
import os
OUT = Path(os.environ.get("EXAM_OUT", "fresh/exam")); OUT.mkdir(exist_ok=True, parents=True)
Q = (.25, .4, .5, .6, .75)
g = lambda a, z, k=1: [float(x) + .5 for x in range(a, z, k)]
STD = "Alpha -1.5\nBeta +1.5\nCombined Total: Over/Under 5.5\nAlpha ML\nBeta ML"
CRI = "Alpha 1st Innings Runs at end of {n} overs Total: Over/Under 5.5 Runs\nBeta 1st Innings Runs at end of {n} overs Total: Over/Under 5.5 Runs\nAlpha 1st Innings Runs at the end of 6 overs: Over/Under 5.5 Runs\nBeta 1st Innings Runs at the end of 6 overs: Over/Under 5.5 Runs"
SPEC = {  # request header word, lines, total grid, margin grid
    "Basketball": ("Basketball Game", STD, g(90, 300), g(-50, 50)), "Ice Hockey": ("Ice Hockey Game", STD, g(0, 14), g(-6, 6)), "Baseball": ("Baseball Game", STD, g(2, 26), g(-9, 9)),
    "American Football": ("American Football Game", STD, g(15, 100), g(-50, 50)), "Rugby Union": ("Rugby Union Game", STD, g(10, 110), g(-60, 60)), "Rugby League": ("Rugby League Game", STD, g(10, 110), g(-60, 60)),
    "Tennis": ("Tennis Match", STD.replace("Alpha -1.5\nBeta +1.5", "Alpha Handicap Games Spread: -1.5\nBeta Handicap Games Spread: +1.5").replace("\nAlpha ML\nBeta ML", ""), g(12, 42), g(-12, 12)),
    "Soccer": ("Soccer/Football Game", "Combined First Half Goals: Over/Under 5.5 Goals;\nCombined Total Goals: Over/Under 5.5 Goals;\nCombined Total Corners: Over/Under 5.5 Corners;", g(0, 10), []),
    "Cricket": ("Cricket Game", CRI, [], [])}


def template(sport, n=20):
    word, lines, *_ = SPEC[sport]
    game = parse_message(f"Upcoming {word}: Alpha vs Beta, League,\nEstimated Game Time Start: 23 December 2026, 7:15 PM AEDT\n{lines.format(n=n)}")
    return game, [c for c in contracts_for(game, mark_supplied=True) if c["side"] in ("OVER", "HOME")]


def fresh(sport):
    f = pd.read_csv("fresh/results.csv", low_memory=False)
    f = f[(f.sport == sport) & (f.start_utc >= "2026-12-16")].dropna(subset=["home_score", "away_score"]).drop_duplicates(["start_utc", "home", "away"])
    return f[~f.endpoint.isin(["MATCH_RETIRED", "MULTI_DAY_MATCH_TOTALS", "T10_INNINGS_TOTALS"])].sort_values("start_utc").reset_index(drop=True)


def truths(r, sport, tpl):
    """For each template contract: (grid of lines, actual value of the quantity the line is about) or None when the result is not known."""
    x = json.loads(r.extra_json) if isinstance(r.extra_json, str) else {}
    out = []
    for c in tpl:
        fam, val, grid = c["family"], None, None
        if sport == "Soccer":
            val, grid = {"TOTAL": (r.home_score + r.away_score, g(0, 9)), "PERIOD": (r.ht_home + r.ht_away, g(0, 5)), "CORNERS": (r.corners_home + r.corners_away, g(2, 24))}[fam]
            val = np.nan if fam == "CORNERS" and x.get("corners_may_include_extra_time") else val
        elif sport == "Cricket":
            who = r.home if "ALPHA" in c["period"] else r.away
            inn = [i for i in x.get("innings", []) if i.get("team") == who]
            odi = r.endpoint.startswith("ODI")
            if len(inn) != 1 or "D/L" in str(x.get("method", "")) or "D/L" in str(x.get("result", "")) or "DLS" in str(x.get("result", "")):
                val = np.nan
            elif fam == "TEAM_TOTAL":
                val, grid = float(inn[0]["runs"]), g(100, 420, 8) if odi else g(60, 250, 6)
            else:
                val, grid = (np.nan if odi else over(inn[0], 6)), g(16, 90, 2)
        elif fam == "TOTAL":
            val, grid = (x["games_home"] + x["games_away"] if sport == "Tennis" else r.home_score + r.away_score), SPEC[sport][2]
        else:
            val = x["games_home"] - x["games_away"] if sport == "Tennis" else r.home_score - r.away_score
            grid = [None] if fam == "WINNER" else SPEC[sport][3]
        out.append(None if val is None or val != val else (grid, float(val)))
    return out


def over(inn, n):
    v = inn.get(f"runs_after_{n}")
    return float(v) if v not in (None, "") else np.nan


def ask(mod, game, C):
    with b._folder(Path(mod.__file__).parent):
        rows = mod.predict(dict(game), [dict(c) for c in C])
    p = np.array([np.nan if v.get("p") is None else v["p"] for v in rows], float)
    why = "; ".join(sorted({str(v.get("basis"))[:110] for v in rows if v.get("p") is None}))
    return s.decided(p, [v.get("p_push") or 0 for v in rows]), why


def price(sport, part="0/1", limit=None):
    i, n = map(int, part.split("/"))
    slug = sport.lower().replace(" ", "_")
    f = fresh(sport).iloc[i::n]
    f = f.head(limit) if limit else f
    path = OUT / f"{slug}_{i}of{n}.csv"
    if path.exists() and not limit:
        sys.exit(f"{path} exists: each sport is priced once")
    mods = {r: b.model(sport, r) for r in ("base", "free")}
    folder = Path(mods["free"].__file__).parent
    digest = hashlib.sha256(b"".join(p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file() and p.suffix in (".py", ".json", ".csv", ".npz", ".gz") and "results" not in p.parts and "tests" not in p.parts)).hexdigest()
    rows, log = [], []
    for r in f.itertuples():
        base, tpl = template(sport, 50 if r.endpoint.startswith("ODI") else 20)
        comp = r.comp_model.split("/", 1)[1] if isinstance(r.comp_model, str) and "/" in r.comp_model else r.competition
        game = dict(sport=sport, home=r.home, away=r.away, competition=comp, scheduled_start=r.start_utc)
        game["scheduled_start"] = schedule.local_start(game) or r.start_utc
        if str(r.neutral) in ("1", "1.0", "True"):
            game["neutral"] = True
        if sport == "Tennis":
            x = json.loads(r.extra_json); game["surface"] = {"hard": "Hard", "clay": "Clay", "grass": "Grass"}.get(str(x.get("surface", "")).split()[0].lower() if x.get("surface") else "", None)
            game["best_of"] = 3; game = {k: v for k, v in game.items() if v is not None}
        if sport in ("Cricket", "Australian Rules", "Rugby Union", "Rugby League") and isinstance(r.venue, str):
            game["venue"] = r.venue
        game, _ = schedule.fill(game)
        known = truths(r, sport, tpl)
        C, where = [], []
        for k, (c, t) in enumerate(zip(tpl, known)):
            for x in t[0] if t else ():
                C.append({**c, "line": x, **({"period": c["period"].replace("ALPHA", b_slug(r.home)).replace("BETA", b_slug(r.away))} if sport == "Cricket" else {})}); where.append(k)
                if sport == "Cricket":
                    C[-1]["request_excerpt"] = c["request_excerpt"].replace("Alpha", r.home).replace("Beta", r.away)
        if not C:
            log.append((r.competition, "result needed for these markets not known")); continue
        p, bad = {}, False
        for m, mod in mods.items():
            try:
                p[m], why = ask(mod, game, C)
                if np.isnan(p[m]).all():
                    log.append((r.competition, f"{m}: {why}")); bad = True
            except Exception as e:  # noqa: BLE001 - failures are part of the report
                log.append((r.competition, f"{m} {type(e).__name__}: {str(e)[:120]}")); bad = True
        if bad:
            continue
        where = np.array(where); mid = (p["base"] + p["free"]) / 2
        for k, t in enumerate(known):
            ix = np.flatnonzero((where == k) & np.isfinite(mid))
            for j in sorted({ix[np.abs(mid[ix] - q).argmin()] for q in Q}) if len(ix) else ():
                line, fam = C[j]["line"], C[j]["family"]
                y = t[1] > 0 if fam == "WINNER" else t[1] + line > 0 if fam == "HANDICAP" else t[1] > line
                identity = {}
                if sport == "Cricket":
                    # Use the same original template key as truths(), before name replacement.
                    home = "ALPHA" in tpl[k]["period"]
                    identity = dict(team_side="home" if home else "away",
                                    team=r.home if home else r.away,
                                    period=C[j]["period"])
                rows.append(dict(sport=sport, competition=r.competition, start=r.start_utc, game=f"{r.start_utc}|{r.home}|{r.away}", family=fam + ("_" + C[j]["endpoint"] if sport == "Cricket" else ""), line=line, y=int(y), base=p["base"][j], free=p["free"][j], **identity))
    if limit:
        return len(f), len(rows), log[:3]
    pd.DataFrame(rows).to_csv(path, index=False)
    pd.DataFrame(log, columns=["competition", "why"]).value_counts().to_csv(OUT / f"{slug}_{i}of{n}_refused.csv")
    (OUT / f"{slug}_{i}of{n}.json").write_text(json.dumps(dict(free_model_sha256=digest, games=len(f), priced=len({x["game"] for x in rows}), refused_or_no_result=len(log), at=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()))))
    print(sport, part, "games", len(f), "priced", len({x["game"] for x in rows}), "log", len(log))


def b_slug(name):
    from ml import one_chat_ops as o
    return o.O._slug(name).upper().replace("-", "_")


def report():
    d = pd.concat([pd.read_csv(p) for p in sorted(OUT.glob("*of*.csv")) if not p.stem.endswith("_refused") and p.stat().st_size > 5]); out = []
    d.to_csv(OUT / "all_rows.csv.gz", index=False)
    for name, x in [("ALL", d)] + [(k, v) for k, v in d.groupby("sport")] + [(" / ".join(k), v) for k, v in d.groupby(["sport", "family"])]:
        r = s.paired(x.free.to_numpy(), x.base.to_numpy(), x.y.to_numpy(), x.game)
        out.append(dict(part=name, games=r["games"], rows=r["rows"], old=r["old"], new=r["new"], change=r["diff"], low=r["lo"], high=r["hi"], verdict="better" if r["hi"] < 0 else "worse" if r["lo"] > 0 else "no difference shown", slope_old=s.slope(x.base, x.y)[0], slope_new=s.slope(x.free, x.y)[0]))
    o = pd.DataFrame(out).round(4); o.to_csv(OUT / "report.csv", index=False); print(o.to_string(index=False))


if __name__ == "__main__":
    if sys.argv[1] == "time":
        t = time.time(); print(sys.argv[2], len(fresh(sys.argv[2])), price(sys.argv[2], limit=4), round(time.time() - t, 1), "s for 4")
    else:
        price(sys.argv[2].replace("_", " "), *sys.argv[3:]) if sys.argv[1] == "price" else report()
