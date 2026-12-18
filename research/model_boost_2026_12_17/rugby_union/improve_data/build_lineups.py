"""Refreshed starting-XV table and the selection index (private tables/lineups.parquet, tables/selection.parquet).

Sources, one per game: club games use the Kaggle archangel0x01 lineups table (v4, MIT, to 18 Oct 2026; joined by
join_kaggle.py) and, for games the Kaggle table lacks (all games after 18 Oct 2026 and earlier gaps), the ESPN match
roster (fetch_espn.py); both carry ESPN athlete ids, so a player keeps one id across sources. Internationals (Tests,
World Cup, Six Nations, Rugby Championship) use World Rugby match-summary team lists only (src=3, ids 'wr:...').
Starters are shirts 1-15.
Agreement check on games both hold: results/checks.csv.

Selection index (the best model's, unchanged): per team and game, mean over today's starters of
(starts in the team's previous 10 lineups within 400 days) / (number of those lineups); needs >= 5 earlier lineups.
Teams are the model's team keys (model.load_games home_key/away_key), so a club keeps one identity across sources.
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
from join_kaggle import PRIV, ROOT, norm  # noqa: E402

KLU = ROOT / "best/raw_kaggle_lineups/lineups.parquet"


def kaggle_rows(J):
    lu = pd.read_parquet(KLU)
    lu = lu.merge(J[["game_id", "source_ref", "flipped"]], on="game_id")
    lu["side"] = np.where(lu.flipped, lu.side.map({"home": "away", "away": "home"}), lu.side)
    lu["jn"] = pd.to_numeric(lu.jersey, errors="coerce")
    lu["src"] = 1
    return lu[["source_ref", "side", "player_id", "player_name", "jn", "src"]]


def espn_rows(refs, d):
    out = []
    names = d.set_index("source_ref")[["home", "away"]]
    for ref in refs:
        _, lg, ev = ref.split(":")
        p = PRIV / f"raw/espn_summary/{lg}_{ev}.json.gz"
        if not p.exists():
            continue
        js = json.loads(gzip.decompress(p.read_bytes()))
        for t in js.get("rosters", []) or []:
            side = t.get("homeAway")
            for pl in t.get("roster", []) or []:
                a = pl.get("athlete", {})
                jn = pd.to_numeric(pl.get("jersey"), errors="coerce")
                out.append(dict(source_ref=ref, side=side, player_id=str(a.get("id")), player_name=a.get("displayName"),
                                jn=jn, src=2, team_name=(t.get("team") or {}).get("displayName")))
    E = pd.DataFrame(out)
    if len(E):
        # orientation check: ESPN homeAway against the games-table home name
        x = E.drop_duplicates(["source_ref", "side"]).merge(names, left_on="source_ref", right_index=True)
        x["ok"] = np.where(x.side.eq("home"), x.team_name.eq(x.home), x.team_name.eq(x.away))
        E.attrs["orientation_agree"] = float(x.ok.mean())
    return E


INTL = ["Tests", "Rugby World Cup", "Six Nations", "The Rugby Championship"]


def wr_rows():
    """World Rugby match-summary team lists (internationals; player ids prefixed 'wr:')."""
    X = pd.read_parquet(PRIV / "tables/wr_join.parquet")[["matchId", "source_ref", "flipped"]]
    out = []
    for mid, ref, fl in zip(X.matchId, X.source_ref, X.flipped):
        p = PRIV / f"raw/wr_summary/{mid}.json.gz"
        if not p.exists():
            continue
        js = json.loads(gzip.decompress(p.read_bytes()))
        for k, t in enumerate((js.get("teams") or [])[:2]):
            lst = ((t or {}).get("teamList") or {}).get("list") or []
            side = ("home" if k == 0 else "away") if not fl else ("away" if k == 0 else "home")
            for e in lst:
                pl = e.get("player") or {}
                out.append(dict(source_ref=ref, side=side, player_id="wr:" + str(pl.get("id")),
                                player_name=(pl.get("name") or {}).get("display"),
                                jn=pd.to_numeric(e.get("number"), errors="coerce"), src=3))
    return pd.DataFrame(out, columns=["source_ref", "side", "player_id", "player_name", "jn", "src"])


def selection(L, d, hist_until=None):
    """L: source_ref, side, player_id, jn. Returns per source_ref: sel_h, sel_a.
    hist_until (ordinal day): lineups after this day are scored but never become history (a frozen table of
    regulars, as the best model's recent_starters.csv.gz ending 18 Oct 2026)."""
    s = L[L.jn.between(1, 15)].copy()
    meta = d.set_index("source_ref")[["home_key", "away_key", "day"]]
    s = s.merge(meta, left_on="source_ref", right_index=True)
    s["team"] = np.where(s.side.eq("home"), s.home_key, s.away_key)
    out = []
    for team, t in s.groupby("team"):
        games = t.groupby(["source_ref", "day", "side"]).player_id.apply(lambda z: set(z.astype(str))).reset_index()
        games = games.sort_values(["day", "source_ref"])
        hist = []
        for r in games.itertuples():
            prev = [h for h in hist if h[0] < r.day and r.day - h[0] <= 400][-10:]
            if len(prev) >= 5 and len(r.player_id) >= 13:
                cnt = {}
                for _, ps in prev:
                    for p_ in ps:
                        cnt[p_] = cnt.get(p_, 0) + 1
                sel = float(np.mean([cnt.get(p_, 0) / len(prev) for p_ in r.player_id]))
            else:
                sel = np.nan
            out.append(dict(source_ref=r.source_ref, side=r.side, sel=sel, n_prev=len(prev)))
            if hist_until is None or r.day <= hist_until:
                hist.append((r.day, r.player_id))
    S = pd.DataFrame(out)
    W = S.pivot_table(index="source_ref", columns="side", values="sel", aggfunc="first")
    W = W.rename(columns={"home": "sel_h", "away": "sel_a"}).reset_index()
    return W


def build():
    d = M.load_games()
    J = pd.read_csv(PRIV / "tables/kaggle_join.csv")
    K = kaggle_rows(J)
    have = set(K.source_ref)
    refs = [r for r in d.source_ref if r.startswith("espn:") and
            (PRIV / f"raw/espn_summary/{r.split(':')[1]}_{r.split(':')[2]}.json.gz").exists()]
    E = espn_rows(refs, d)
    checks = []
    if len(E):
        checks.append(dict(check="ESPN roster homeAway = games-table side (team name equal)", games=E.source_ref.nunique(),
                           agree=E.attrs.get("orientation_agree")))
        both = sorted(set(E.source_ref) & have)
        if both:
            a = K[K.source_ref.isin(both) & K.jn.between(1, 15)].groupby(["source_ref", "side"]).player_id.apply(lambda z: frozenset(z.astype(str)))
            b = E[E.source_ref.isin(both) & E.jn.between(1, 15)].groupby(["source_ref", "side"]).player_id.apply(frozenset)
            x = pd.concat([a.rename("k"), b.rename("e")], axis=1).dropna()
            same = [len(p & q) / max(len(p), 1) for p, q in zip(x.k, x.e)]
            checks.append(dict(check="starting XV: Kaggle vs ESPN roster, share of Kaggle starters also ESPN starters",
                               games=len(both), agree=float(np.mean(same))))
            checks.append(dict(check="starting XV: identical sets", games=len(both),
                               agree=float(np.mean([p == q for p, q in zip(x.k, x.e)]))))
    E2 = E[~E.source_ref.isin(have)] if len(E) else E
    L = pd.concat([K, E2[["source_ref", "side", "player_id", "player_name", "jn", "src"]] if len(E2) else None])
    # internationals: World Rugby team lists take priority (one id space for every national side's history)
    Wr = wr_rows()
    intl = set(d.source_ref[d.competition.isin(INTL)])
    Wr = Wr[Wr.source_ref.isin(intl)]
    wr_games = Wr.groupby("source_ref").jn.apply(lambda z: z.between(1, 15).sum()).loc[lambda z: z >= 26].index
    Wr = Wr[Wr.source_ref.isin(wr_games)]
    both = sorted(set(wr_games) & set(L.source_ref))
    if both:
        a = L[L.source_ref.isin(both) & L.jn.between(1, 15)].groupby(["source_ref", "side"]).player_name.apply(lambda z: frozenset(map(norm, z)))
        b = Wr[Wr.source_ref.isin(both) & Wr.jn.between(1, 15)].groupby(["source_ref", "side"]).player_name.apply(lambda z: frozenset(map(norm, z)))
        x = pd.concat([a.rename("k"), b.rename("w")], axis=1).dropna()
        checks.append(dict(check="starting XV: World Rugby team list vs Kaggle/ESPN, share of names equal (internationals)",
                           games=len(both), agree=float(np.mean([len(p & q) / max(len(p), 1) for p, q in zip(x.k, x.w)]))))
    # internationals use World Rugby lists only (97-100% of them have one), so a national side's history never
    # mixes two id spaces; clubs use Kaggle, then ESPN
    L = pd.concat([L[~L.source_ref.isin(intl)], Wr])
    L = L.merge(d[["source_ref", "date"]], on="source_ref")
    L.to_parquet(PRIV / "tables/lineups.parquet", index=False)
    W = selection(L, d)
    src = L.groupby("source_ref").src.max()
    W["lu_src"] = W.source_ref.map(src)
    W.to_parquet(PRIV / "tables/selection.parquet", index=False)
    return L, W, pd.DataFrame(checks)


if __name__ == "__main__":
    L, W, C = build()
    print(L.groupby("src").source_ref.nunique(), len(W), W[["sel_h", "sel_a"]].notna().all(axis=1).sum())
    print(C.to_string())
    C.to_csv(PRIV / "tables/checks_lineups.csv", index=False)
