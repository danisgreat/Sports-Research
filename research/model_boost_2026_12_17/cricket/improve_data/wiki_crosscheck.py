"""Cross-check of the Wikipedia scorecard parser against Cricsheet, and day/night flags (DATA agent; research only).

Every Wikipedia article cached by afghanistan.py (no new requests) is parsed for ALL limited-overs scorecard templates.
Templates whose two teams and date (+-1 day) match exactly one Cricsheet match are compared: team batting first, first-
and second-innings runs and wickets. The agreement rate is the accuracy evidence for the Afghanistan rows (which cannot
be compared, Cricsheet having none). The same templates carry 'time' (local start) and 'daynight' fields, which give a
day/night flag for the matched Cricsheet matches (Cricsheet has no start time).

    python research/model_boost_2026_12_17/cricket/improve_data/wiki_crosscheck.py

Writes results/wiki_crosscheck.csv (summary, committed) and private improve_data/wiki_daynight.parquet.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import afghanistan as A  # noqa: E402

PRIV = Path(os.path.expanduser("~/sports_private_data/model_boost_2026_12_17/cricket"))
ALIAS = {"UAE": "United Arab Emirates", "U.A.E.": "United Arab Emirates", "USA": "United States of America",
         "United States": "United States of America", "PNG": "Papua New Guinea"}


def norm(t: str) -> str:
    t = (t or "").strip()
    t = t.title() if t.isupper() and len(t) > 4 else t
    return ALIAS.get(t, t)


def main():
    rows = []
    for f in sorted(A.RAW.glob("*.html")):
        h = f.read_text(errors="replace")
        m = re.search(r"<title>(.*?) - Wikipedia</title>", h)
        title = m[1] if m else f.stem
        rows += A.parse_page(title, h, only_afg=False)
    w = pd.DataFrame(rows).dropna(subset=["date"])
    w["team1"], w["team2"] = w.team1.map(norm), w.team2.map(norm)
    w = w.drop_duplicates(["date", "team1", "team2", "score1", "score2"])
    inn = pd.read_parquet(PRIV / "innings.parquet", columns=["match_id", "date", "inns", "bat", "bowl", "total", "wkts",
                                                             "team_type", "gender", "fmt"])
    inn = inn[inn.team_type.eq("international") & inn.gender.eq("male")]
    i1 = inn[inn.inns == 1].set_index("match_id")
    i2 = inn[inn.inns == 2].set_index("match_id")
    by = {}
    for mid, r in i1.iterrows():
        for dd in (-1, 0, 1):
            by.setdefault((r.date + pd.Timedelta(days=dd), frozenset((r.bat, r.bowl))), []).append(mid)
    out = []
    for r in w.itertuples(index=False):
        if r.runs1 is None or not np.isfinite(r.runs1):
            continue
        key = (pd.Timestamp(r.date), frozenset((r.team1, r.team2)))
        c = by.get(key, [])
        c = list(dict.fromkeys(c))
        if len(c) != 1:
            continue
        mid = c[0]
        a = i1.loc[mid]
        b = i2.loc[mid] if mid in i2.index else None
        dn = str(r.daynight or "").strip().lower()
        out.append(dict(match_id=mid, date=a.date, fmt=a.fmt, wiki_title=r.source_title,
                        same_first=a.bat == r.team1, runs1_ok=int(a.total) == int(r.runs1),
                        wk1_ok=int(a.wkts) == int(r.wk1) if r.wk1 == r.wk1 else np.nan,
                        runs2_ok=(int(b.total) == int(r.runs2)) if (b is not None and r.runs2 == r.runs2
                                                                    and r.runs2 is not None) else np.nan,
                        time=r.time, daynight=(1.0 if dn in ("y", "yes") else (0.0 if dn in ("n", "no") else np.nan))))
    x = pd.DataFrame(out).drop_duplicates("match_id")
    summ = pd.DataFrame([dict(item="Wikipedia scorecards matched to one Cricsheet men's international", n=len(x)),
                         dict(item="team batting first agrees", n=int(x.same_first.sum()),
                              share=round(float(x.same_first.mean()), 4)),
                         dict(item="first-innings runs agree", n=int(x.runs1_ok.sum()),
                              share=round(float(x.runs1_ok.mean()), 4)),
                         dict(item="first-innings wickets agree", n=int(x.wk1_ok.sum()),
                              share=round(float(x.wk1_ok.dropna().mean()), 4)),
                         dict(item="second-innings runs agree", n=int(x.runs2_ok.sum()),
                              share=round(float(x.runs2_ok.dropna().mean()), 4)),
                         dict(item="day/night field present", n=int(x.daynight.notna().sum())),
                         dict(item="start time present", n=int(x.time.fillna("").ne("").sum()))])
    (HERE / "results").mkdir(exist_ok=True)
    summ.to_csv(HERE / "results" / "wiki_crosscheck.csv", index=False)
    x[["match_id", "date", "time", "daynight"]].to_parquet(PRIV / "improve_data" / "wiki_daynight.parquet")
    print(summ.to_string())
    bad = x[~x.runs1_ok | ~x.same_first]
    print(bad.head(10).to_string())


if __name__ == "__main__":
    main()
