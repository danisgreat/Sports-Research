"""Extra result rows for competition-seasons games.csv lacks (private tables/extra_games.csv, games.csv schema):
- Pro D2 2020-21 .. 2026-27 (games.csv has none: the Wikipedia articles use a format the old parser does not read)
- Japan League One 2021-22 games present in the Kaggle table but not in games.csv
Source: Kaggle archangel0x01/rugby-results-closing-odds-and-match-stats games.parquet v4 (MIT; the latest version,
checked 18 Dec 2026: lastUpdated 2026-10-22, so Pro D2 2026-27 stops at 17 Oct 2026).
Team names are mapped onto games.csv names by votes over joined games (join_kaggle.py), so a club keeps one key
across Pro D2 and Top 14. Cross-check: Kaggle Pro D2 vs the games.csv Wikipedia Pro D2 rows on the seasons both hold
(results/checks.csv). Kaggle scores include extra time: Pro D2 knock-out games (after the last regular round) whose
score is level after 80 minutes cannot be told apart, so knock-out rows are kept with fit_ok=1 only when the margin
is not 0..3 points (a tight knock-out may have gone to extra time); others get fit_ok=0, extra_time=NaN.
"""
from __future__ import annotations

import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
from join_kaggle import KG, PRIV, ROOT, toks  # noqa: E402


def name_votes(d, k, J):
    votes = defaultdict(Counter)
    x = J.merge(k[["game_id", "home_team", "away_team"]], on="game_id").merge(d[["source_ref", "home", "away"]], on="source_ref")
    for r in x.itertuples():
        h, a = (r.away, r.home) if r.flipped else (r.home, r.away)
        votes[r.home_team][h] += 1
        votes[r.away_team][a] += 1
    return {kn: c.most_common(1)[0][0] for kn, c in votes.items()}


def build():
    d = M.load_games()
    k = pd.read_parquet(KG)
    k = k[k.sport.eq("union")].copy()
    J = pd.read_csv(PRIV / "tables/kaggle_join.csv")
    kmap = name_votes(d, k, J)
    joined = set(J.game_id)
    rows, checks = [], []
    # cross-check on overlapping Pro D2 seasons
    pj = J.merge(k[["game_id", "competition", "season", "home_score", "away_score"]], on="game_id")
    pj = pj[pj.competition.eq("Pro D2")].merge(d[["source_ref", "home_score", "away_score", "source"]], on="source_ref",
                                                suffixes=("_k", ""))
    agree = np.where(pj.flipped, (pj.home_score_k == pj.away_score) & (pj.away_score_k == pj.home_score),
                     (pj.home_score_k == pj.home_score) & (pj.away_score_k == pj.away_score))
    checks.append(dict(check="Kaggle Pro D2 vs games.csv Wikipedia Pro D2 (both scores equal)", games=len(pj),
                       agree=float(agree.mean()) if len(pj) else np.nan))
    seasons_pd2 = ["2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]
    pick = k[(k.competition.eq("Pro D2") & k.season.isin(seasons_pd2)) |
             (k.competition.eq("League One") & k.season.eq("2021-22"))]
    pick = pick[~pick.game_id.isin(joined)].copy()
    # League One: drop any game whose teams already meet within 3 days in games.csv (duplicate under other names)
    dd = d.assign(day=d.day)
    for r in pick.itertuples():
        comp = "Pro D2" if r.competition == "Pro D2" else "Japan League One"
        h, a = kmap.get(r.home_team, r.home_team), kmap.get(r.away_team, r.away_team)
        day = date.fromisoformat(r.date).toordinal()
        if comp == "Japan League One":
            near = d[(d.day - day).abs().le(3) & d.competition.eq(comp)]
            dup = any((toks(h) & (toks(x.home) | toks(x.away))) and (toks(a) & (toks(x.home) | toks(x.away)))
                      for x in near.itertuples())
            if dup:
                continue
        lab = r.season
        if comp == "Japan League One":
            lab = "2021"
        ko = None
        rows.append(dict(source="kaggle_archangel0x01", source_ref=f"kaggle:{r.game_id}", league_id="", competition=comp,
                         lane="15s", season_label=lab,
                         kickoff_utc=(r.start_time_utc.strftime("%Y-%m-%dT%H:%MZ") if pd.notna(r.start_time_utc) else ""),
                         date=r.date, home=h, away=a, home_id="", away_id="", home_score=float(r.home_score),
                         away_score=float(r.away_score), neutral=0, extra_time=0, venue="", ht_home=np.nan,
                         ht_away=np.nan, tries_home=np.nan, tries_away=np.nan, pens_home=np.nan, pens_away=np.nan,
                         score_note="", year=int(r.date[:4]), fit_ok=1, kaggle_home=r.home_team, kaggle_away=r.away_team))
    E = pd.DataFrame(rows)
    # Pro D2 knock-outs: games after the season's last round date with >= 4 games (regular rounds have 8 games)
    if len(E):
        E["season_key"] = E.competition + E.season_label
        for sk, t in E.groupby("season_key"):
            if not sk.startswith("Pro D2"):
                continue
            cnt = t.groupby("date").size()
            # last regular-season weekend: last date window holding a full round (8 games within 3 days)
            dts = sorted(t.date.unique())
            full = [x for x in dts if t[(pd.to_datetime(t.date) - pd.Timestamp(x)).dt.days.between(0, 2)].shape[0] >= 8]
            last_reg = max(full) if full else dts[-1]
            ko = t.index[pd.to_datetime(t.date) > pd.Timestamp(last_reg) + pd.Timedelta(days=2)]
            tight = (E.loc[ko, "home_score"] - E.loc[ko, "away_score"]).abs().le(3)
            E.loc[ko, "score_note"] = "knock-out"
            E.loc[tight[tight].index, "fit_ok"] = 0
            E.loc[tight[tight].index, "extra_time"] = np.nan
        E = E.drop(columns="season_key")
    E.to_csv(PRIV / "tables/extra_games.csv", index=False)
    new_names = sorted(set(E.home) | set(E.away))
    known = set(d.home) | set(d.away)
    checks.append(dict(check="extra games: team names already in games.csv", games=len(new_names),
                       agree=float(np.mean([n in known for n in new_names])) if new_names else np.nan))
    return E, pd.DataFrame(checks), [n for n in new_names if n not in known]


if __name__ == "__main__":
    E, C, unknown = build()
    print(E.groupby(["competition", "season_label"]).agg(n=("date", "size"), fit=("fit_ok", "sum"), a=("date", "min"), b=("date", "max")))
    print(C.to_string())
    print("names new to games.csv:", unknown)
    C.to_csv(PRIV / "tables/checks_extra.csv", index=False)
