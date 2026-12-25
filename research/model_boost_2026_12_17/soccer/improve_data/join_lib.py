"""Join outside soccer tables to the model's games table (gid) by date, score and voted team keys.

Pure pandas; reads nothing by itself. Used by build_tables.py.

match_source(S, G, ...) takes
    S: one row per source game with columns sid, date (datetime64), hid, aid (source team identities: id or name),
       hs, as_ (full-time goals as given by the source), optional ctry (a games-table country or None)
    G: games table rows with gid, date, kh, ka, ft_h, ft_a, country
and returns (matches, team_map):
    matches: sid, gid, swapped (source home = games-table away), score_agree, date_diff
    team_map: source team identity -> games-table team key, with votes and share
Team identities are voted: every source game whose score and date (+-1 day) agree with a games-table game casts one
vote for (source home -> games home) and (source away -> games away). A source team is mapped to the key with the most
votes if it has at least MIN_VOTES votes, at least MIN_SHARE of that team's source games, and twice the runner-up.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_VOTES = 3
MIN_SHARE = 0.35


def _cands(S, G, use_ctry=True):
    out = []
    Gk = G[["gid", "date", "kh", "ka", "ft_h", "ft_a", "country"]]
    for off in (-1, 0, 1):
        s = S[["sid", "date", "hid", "aid", "hs", "as_", "ctry"]].copy()
        s["date"] = s["date"] + pd.Timedelta(days=off)
        m = s.merge(Gk, left_on=["date", "hs", "as_"], right_on=["date", "ft_h", "ft_a"], how="inner")
        m["dd"] = off
        if use_ctry:
            ok = m.ctry.isna() | (m.ctry == m.country)
            m = m[ok]
        out.append(m)
    return pd.concat(out, ignore_index=True)


def vote_map(S, G):
    C = _cands(S, G)
    v = pd.concat([C[["hid", "kh"]].set_axis(["tid", "key"], axis=1), C[["aid", "ka"]].set_axis(["tid", "key"], axis=1)])
    cnt = v.value_counts().rename("votes").reset_index()
    ngames = pd.concat([S.hid, S.aid]).value_counts().rename("ngames")
    cnt = cnt.sort_values(["tid", "votes"], ascending=[True, False])
    first = cnt.groupby("tid").head(1).set_index("tid")
    second = cnt.groupby("tid").nth(1).set_index("tid").votes.rename("second")
    T = first.join(second).join(ngames)
    T["second"] = T.second.fillna(0)
    T["share"] = T.votes / T.ngames
    T["ok"] = (T.votes >= MIN_VOTES) & (T.share >= MIN_SHARE) & (T.votes >= 2 * T.second)
    return T.reset_index()


def match_source(S, G, team_map=None):
    S = S.copy()
    if "ctry" not in S:
        S["ctry"] = None
    S["hs"] = S.hs.astype("int64")
    S["as_"] = S.as_.astype("int64")
    S["date"] = pd.to_datetime(S.date).dt.normalize().astype("datetime64[ms]")
    G = G.copy()
    G["date"] = pd.to_datetime(G.date).astype("datetime64[ms]")
    if team_map is None:
        team_map = vote_map(S, G)
    tm = team_map[team_map.ok].set_index("tid").key
    S["kh"] = S.hid.map(tm)
    S["ka"] = S.aid.map(tm)
    Sm = S.dropna(subset=["kh", "ka"])
    out = []
    Gk = G[["gid", "date", "kh", "ka", "ft_h", "ft_a"]]
    for off in (0, -1, 1, -2, 2):
        for sw in (False, True):
            s = Sm[["sid", "date", "kh", "ka", "hs", "as_"]].copy()
            s["date"] = s["date"] + pd.Timedelta(days=off)
            if sw:
                s = s.rename(columns={"kh": "ka", "ka": "kh", "hs": "as_", "as_": "hs"})
            m = s.merge(Gk, on=["date", "kh", "ka"], how="inner")
            m["date_diff"] = off
            m["swapped"] = sw
            out.append(m)
    M = pd.concat(out, ignore_index=True)
    M["score_agree"] = (M.hs == M.ft_h) & (M.as_ == M.ft_a)
    M["pri"] = (~M.score_agree).astype(int) * 10 + M.date_diff.abs() + M.swapped.astype(int) * 5
    M = M.sort_values(["sid", "pri"]).drop_duplicates("sid")
    M = M.sort_values(["gid", "pri"]).drop_duplicates("gid")
    return M[["sid", "gid", "swapped", "score_agree", "date_diff"]].reset_index(drop=True), team_map
