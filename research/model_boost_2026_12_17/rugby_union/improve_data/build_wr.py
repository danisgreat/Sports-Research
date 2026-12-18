"""World Rugby match listings -> private tables/wr_matches.parquet, joined to games.csv (+ extra games).

Join: same day (+-1, UTC or local label) and both teams (exact normalised name, alias, or token overlap), either
orientation; the score must agree unless one side has no score. Output columns: matchId, source_ref, flipped,
venue, city, venue_country, competition_wr, score_agrees.
"""
from __future__ import annotations

import glob
import gzip
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
from join_kaggle import PRIV, norm, toks  # noqa: E402

ALIAS = {"usa": "united states", "united states of america": "united states", "uae": "united arab emirates",
         "british irish lions": "british and irish lions", "british and irish lions": "british and irish lions",
         "the lions": "british and irish lions", "south africa a": "south africa a", "ivory coast": "cote d ivoire",
         "czechia": "czech republic", "hong kong china": "hong kong", "chinese taipei": "taiwan", "korea": "south korea",
         "republic of korea": "south korea", "pacific islanders": "pacific islanders"}


def an(s):
    n = norm(s)
    return ALIAS.get(n, n)


def wr_table():
    rows = []
    for f in sorted(glob.glob(str(PRIV / "raw/wr_list/*.json.gz"))):
        for m in json.loads(gzip.decompress(open(f, "rb").read()))["content"]:
            t = m.get("teams") or []
            if len(t) != 2:
                continue
            v = m.get("venue") or {}
            ms = (m.get("time") or {}).get("millis")
            sc = m.get("scores") or [None, None]
            rows.append(dict(matchId=str(m["matchId"]), label=(m.get("time") or {}).get("label"),
                             utc=datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d") if ms else None,
                             kick_utc=datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%MZ") if ms else None,
                             home=t[0].get("name"), away=t[1].get("name"), home_id=t[0].get("id"), away_id=t[1].get("id"),
                             hs=sc[0] if len(sc) > 0 else None, as_=sc[1] if len(sc) > 1 else None,
                             venue=v.get("name"), city=v.get("city"), venue_country=v.get("country"),
                             competition_wr=m.get("competition"), phase=m.get("eventPhase"), status=m.get("status"),
                             sport=m.get("sport")))
    W = pd.DataFrame(rows).drop_duplicates("matchId")
    return W


def join(W, d):
    W = W.copy()
    W["days"] = [sorted({date.fromisoformat(x).toordinal() for x in (a, b) if x}) for a, b in zip(W.label, W.utc)]
    byday = defaultdict(list)
    for i, dd in enumerate(d.day.to_numpy()):
        byday[int(dd)].append(i)
    dh = [an(x) for x in d.home]
    da = [an(x) for x in d.away]
    th = [toks(x) for x in d.home]
    ta = [toks(x) for x in d.away]
    out = []
    for r in W.itertuples():
        h, a = an(r.home), an(r.away)
        tH, tA = toks(r.home), toks(r.away)
        cands = sorted({i for dd in r.days for k in (dd - 1, dd, dd + 1) for i in byday.get(k, [])})
        best = None
        for i in cands:
            if dh[i] == h and da[i] == a:
                sc, fl = 3, False
            elif dh[i] == a and da[i] == h:
                sc, fl = 3, True
            else:
                s1 = (len(tH & th[i]) / max(len(tH | th[i]), 1)) + (len(tA & ta[i]) / max(len(tA | ta[i]), 1))
                s2 = (len(tH & ta[i]) / max(len(tH | ta[i]), 1)) + (len(tA & th[i]) / max(len(tA | th[i]), 1))
                ok1 = len(tH & th[i]) > 0 and len(tA & ta[i]) > 0
                ok2 = len(tH & ta[i]) > 0 and len(tA & th[i]) > 0
                if not (ok1 or ok2):
                    continue
                sc, fl = (s1, False) if (ok1 and (s1 >= s2 or not ok2)) else (s2, True)
            if best is None or sc > best[0]:
                best = (sc, i, fl)
        if best is None:
            continue
        sc, i, fl = best
        ys = (d.home_score.iat[i], d.away_score.iat[i])
        ws = (r.as_, r.hs) if fl else (r.hs, r.as_)
        agree = None if (ws[0] is None or pd.isna(ys[0]) or (ws[0] == 0 and ws[1] == 0)) else bool(float(ws[0]) == ys[0] and float(ws[1]) == ys[1])
        out.append(dict(matchId=r.matchId, source_ref=d.source_ref.iat[i], flipped=fl, how=("name" if sc == 3 else "tokens"),
                        score_agrees=agree, jscore=sc))
    X = pd.DataFrame(out)
    X = X.sort_values(["source_ref", "jscore"], ascending=[True, False]).drop_duplicates("source_ref")
    X = X.sort_values("jscore", ascending=False).drop_duplicates("matchId")
    return X


def build():
    d = M.load_games()
    from features import load_extra_games
    E = load_extra_games()
    if len(E):
        E = E.copy()
        E["day"] = pd.to_datetime(E.date).map(date.toordinal)
        d = pd.concat([d[["source_ref", "date", "day", "home", "away", "home_score", "away_score", "competition"]],
                       E[["source_ref", "date", "day", "home", "away", "home_score", "away_score", "competition"]]],
                      ignore_index=True)
    W = wr_table()
    W.to_parquet(PRIV / "tables/wr_list.parquet", index=False)
    X = join(W, d)
    X = X.merge(W, on="matchId")
    X.to_parquet(PRIV / "tables/wr_join.parquet", index=False)
    return W, X, d


if __name__ == "__main__":
    W, X, d = build()
    print(len(W), len(X), X.how.value_counts().to_dict(), "score agrees", X.score_agrees.mean(), X.score_agrees.notna().sum())
    dd = d.merge(X[["source_ref"]], on="source_ref", how="left", indicator=True)
    dd["y"] = dd.date.str[:4]
    print(dd[dd.y >= "2016"].groupby("competition")._merge.apply(lambda s: (s == "both").mean()).round(3).to_string())
