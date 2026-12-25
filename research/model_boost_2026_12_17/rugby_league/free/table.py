"""The results table of the bookmaker-free rugby league model: the private table of 23 December 2026, the rows of the gap fill (params/added_results.csv.gz) and the corrections (params/table_fixes.json).

    g = load()            the private table with rows added and corrected
    g = load(FILE)        a finished table, such as final_training/training_table.csv.gz: nothing is added to it again

A bounded row is a result whose source prints no day. It stands on the last day it can have been played (a club's second, third ... such game on one day follows a day later each) and carries bounded = True:
it moves the ratings from the next day on and is never scored nor used to choose a setting."""
import datetime as dt
import json
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PAR = os.path.join(HERE, "params")
SPORT = os.path.dirname(HERE)
if SPORT not in sys.path:
    sys.path.insert(0, SPORT)
import model  # noqa: E402

FRENCH = "FR_ELITE1"
_load = model.load_table                          # main's own loader: names, pools, day numbers


def rows(path=None):
    """The merged, corrected table as text columns: the file that final_training/ holds."""
    path = path or os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/rugby_league/tables/GAMES.csv")
    d = pd.read_csv(path, dtype=str, keep_default_na=False)
    if "bounded" in d:
        return d
    d = pd.concat([d, pd.read_csv(os.path.join(PAR, "added_results.csv.gz"), dtype=str, keep_default_na=False)], ignore_index=True).fillna("")
    with open(os.path.join(PAR, "table_fixes.json"), encoding="utf8") as f:
        fix = json.load(f)
    d = d[~d.match_id.isin(fix["listed_twice"])].reset_index(drop=True)
    d["note_fix"] = ""
    for m, s in fix["scores"].items():
        i = d.index[d.match_id == m]
        assert len(i) == 1, m
        d.loc[i, ["home_score", "away_score", "note_fix"]] = [str(s["home_score"]), str(s["away_score"]), "score corrected: " + s["proof"]]
    for pool, keys in fix["keys"].items():
        for c in ("home_key", "away_key"):
            k = (d.pool == pool) & d[c].isin(keys)
            d.loc[k, "note_fix"] = d.loc[k, "note_fix"].where(d.loc[k, "note_fix"] != "", "one key per club")
            d.loc[k, c] = d.loc[k, c].map(keys)
    return d.sort_values(["date", "match_id"], kind="stable").reset_index(drop=True)


def stagger(g):
    """Day of every bounded row: its last possible day, later rows of a club one day apart in the order of the rounds."""
    b = g.index[g.bounded]
    n = g.loc[b, "round"].fillna("").map(lambda r: int((re.findall(r"\d+", r) or [99])[-1]))
    seen, day = {}, g.day.copy()
    for i in sorted(b, key=lambda i: (g.day[i], n[i], g.match_id[i])):
        ks = [(g.pool[i], g[c][i], g.day[i]) for c in ("home", "away")]
        j = max(seen.get(k, 0) for k in ks)
        day[i] = g.day[i] + j
        seen.update({k: j + 1 for k in ks})
    return day


def load(path=None):
    import io
    b = io.StringIO()
    rows(path).to_csv(b, index=False)
    b.seek(0)
    g = _load(b)
    g["bounded"] = g.bounded.astype(str).str.startswith("1")
    if g.bounded.any():
        g["day"] = stagger(g)
        g.loc[g.bounded, "date"] = [dt.date.fromordinal(int(d)).isoformat() for d in g.day[g.bounded]]      # a replay cuts on the date
        g = g.sort_values(["day", "match_id"]).reset_index(drop=True)
    return g
