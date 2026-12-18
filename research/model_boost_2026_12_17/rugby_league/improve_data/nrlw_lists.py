"""NRLW team lists 2018-2026 from three free sources, joined on the RLP match id and cross-checked.

    python nrlw_lists.py     # private nrlw_teamlists_private.csv (match, side, player, number, position, sources)
                             # results/nrlw_teamlists.csv (committed: games per season per source, agreement rates)

Sources: (1) RLP match pages (final 17 who took the field; rlp_lineups.py), (2) NRL.com match centre
(nrlcom_mc.py; the match centre's list as fetched after the game: final 17 plus any reserves it still shows),
(3) NRL.com team-list articles (teamlists_nrlcom.py; named squad, timing unknown: possibly updated).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import net  # noqa: E402
import rlp_lineups  # noqa: E402
from tl_join import NICK_W, same_player  # noqa: E402


def mc_match_ids() -> pd.DataFrame:
    M = pd.read_csv(net.PRIV / "nrlcom_mc_private.csv")
    M = M[(M.comp == 161) & M.home_score.notna() & M.startTime.notna()]
    g = rlp_lineups.games()
    g = g[g.pool == "NRLW"]
    out = []
    for r in M.itertuples():
        d = pd.Timestamp(r.startTime).tz_convert("Australia/Sydney").tz_localize(None).normalize()
        hk, ak = NICK_W.get(str(r.home).lower()), NICK_W.get(str(r.away).lower())
        c = g[(pd.to_datetime(g.date) - d).abs().dt.days.le(1) &
              (((g.home_key == hk) & (g.away_key == ak)) | ((g.home_key == ak) & (g.away_key == hk)))]
        if len(c) == 1:
            out.append(dict(key=r.key, match_id=int(c.match_id.iloc[0]), swap=int(c.home_key.iloc[0] != hk)))
    return pd.DataFrame(out)


def main():
    J = mc_match_ids()
    P = pd.read_csv(net.PRIV / "nrlcom_mc_players_private.csv").merge(J, on="key")
    P["side_tab"] = [("away" if s == "home" else "home") if sw else s for s, sw in zip(P.side, P.swap)]
    R = pd.read_csv(net.PRIV / "rlp_players_private.csv")
    R = R[R.pool == "NRLW"]
    N = pd.read_csv(net.PRIV / "tl_named_private.csv")
    N = N[N.pool == "NRLW"]
    g = rlp_lineups.games().set_index("match_id")
    rows, summ = [], []
    for mid in sorted(set(R.match_id) | set(P.match_id) | set(N.match_id)):
        season = int(g.season.get(mid, 0)) if mid in g.index else None
        for side in ("home", "away"):
            rf = list(R[(R.match_id == mid) & (R.side == side)].player)
            mc = P[(P.match_id == mid) & (P.side_tab == side)]
            mc17 = list(mc[~mc.position.isin(["Replacement", "Reserve"])].player) if len(mc) else []
            tk = R[(R.match_id == mid) & (R.side == side)].team_key
            na = N[(N.match_id == mid) & (N.team_key.astype(str) == (str(tk.iloc[0]) if len(tk) else "?"))]
            for src, L in (("rlp_final17", rf), ("nrlcom_matchcentre", list(mc.player)), ("nrlcom_article", list(na.player))):
                for pl in L:
                    rows.append(dict(match_id=mid, season=season, side=side, source=src, player=pl,
                                     in_rlp_final17=int(same_player(pl, rf)) if rf else None))
            summ.append(dict(match_id=mid, season=season, side=side, rlp=len(rf) > 0, mc=len(mc) > 0, article=len(na) > 0,
                             mc17_equal_rlp=(len(rf) > 0 and len(mc17) > 0 and
                                             sum(not same_player(x, rf) for x in mc17) == 0 and
                                             sum(not same_player(x, mc17) for x in rf) == 0) if rf and mc17 else None))
    pd.DataFrame(rows).to_csv(net.PRIV / "nrlw_teamlists_private.csv", index=False)
    S = pd.DataFrame(summ)
    T = S.groupby("season").agg(team_lists=("match_id", "size"), rlp_final17=("rlp", "sum"), nrlcom_matchcentre=("mc", "sum"),
                                nrlcom_article=("article", "sum"),
                                matchcentre17_equals_rlp=("mc17_equal_rlp", lambda s: round(float(s.dropna().mean()), 3)
                                                          if s.notna().any() else None)).reset_index()
    T.to_csv(HERE / "results" / "nrlw_teamlists.csv", index=False)
    print(T.to_string())


if __name__ == "__main__":
    main()
