"""Join NRL.com article team lists to the results table (RLP match ids) and compare them with the final 17 (RLP).

    python tl_join.py        # private tl_named_private.csv (one row per match/side/player named), tl_games_private.csv
                             # results/teamlist_vs_final.csv (committed summary: how often an article equals the final 17)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import net  # noqa: E402
import rlp_lineups  # noqa: E402

NICK = {"broncos": "brisbane-broncos", "raiders": "canberra-raiders", "bulldogs": "canterbury-bankstown-bulldogs",
        "sharks": "cronulla", "titans": "gold-coast-titans", "sea eagles": "manly-warringah-sea-eagles",
        "storm": "melbourne", "knights": "newcastle-knights", "cowboys": "north-queensland-cowboys",
        "eels": "parramatta-eels", "panthers": "penrith-panthers", "rabbitohs": "south-sydney-rabbitohs",
        "dragons": "st-george-illawarra-dragons", "roosters": "sydney-roosters", "warriors": "warriors",
        "wests tigers": "wests-tigers", "tigers": "wests-tigers", "dolphins": "dolphins"}
NICK_W = {"broncos": "brisbane-broncos-w", "raiders": "canberra-raiders-w", "bulldogs": "canterbury-bankstown-bulldogs-w",
          "sharks": "cronulla-sutherland-sharks-w", "titans": "gold-coast-titans-w", "knights": "newcastle-knights-w",
          "cowboys": "north-qld-cowboys-cowgirls-w", "eels": "parramatta-eels-w", "dragons": "st-george-illawarra-dragons-w",
          "roosters": "sydney-roosters-w", "warriors": "warriors-w", "wests tigers": "wests-tigers-w",
          "tigers": "wests-tigers-w"}
ORI = {"blues": "NSW", "new south wales": "NSW", "nsw": "NSW", "maroons": "QLD", "queensland": "QLD", "qld": "QLD"}


def team_key(label: str, comp: str):
    s = str(label).lower().replace("women", "").replace("nrlw", "").strip()
    if comp == "ORIGIN":
        for k, v in ORI.items():
            if s.endswith(k) or s == k:
                return v
        return None
    d = NICK_W if comp == "NRLW" else NICK
    for k in sorted(d, key=len, reverse=True):
        if s.endswith(k):
            return d[k]
    return None


def norm(s: str) -> str:
    s = re.sub(r"\((?:c|cc|vc)\)", "", str(s).lower())
    return re.sub(r"[^a-z]", "", s)


def surname_key(s: str) -> str:
    p = re.sub(r"\((?:c|cc|vc)\)", "", str(s)).strip().split()
    return (norm(p[0])[:1] + norm(" ".join(p[1:]))) if len(p) > 1 else norm(s)


def last(s: str) -> str:
    p = re.sub(r"\((?:c|cc|vc)\)", "", str(s)).strip().split()
    return norm(p[-1]) if p else ""


def same_player(x: str, ref: list[str]) -> bool:
    """Full name, initial + surname, or a surname that appears once in the reference list (nicknames such as
    'Junior Pauga' / 'Fetalaiga Pauga')."""
    if norm(x) in {norm(r) for r in ref} or surname_key(x) in {surname_key(r) for r in ref}:
        return True
    if [last(r) for r in ref].count(last(x)) == 1 and len(last(x)) >= 3:
        return True
    # hyphenated / changed surnames (women's lists: 'Nita Maynard' / 'Nita Maynard-Perrin', 'Evania Pelite' /
    # 'Evania Isa'ako'): same first name and either a shared surname part or a first name unique in the list
    def parts(s):
        p = re.sub(r"\((?:c|cc|vc)\)", "", str(s)).strip().split()
        return (norm(p[0]) if p else "", {norm(q) for q in re.split(r"[-\s]", " ".join(p[1:])) if len(norm(q)) >= 3})
    f, sp = parts(x)
    same_first = [parts(r) for r in ref if parts(r)[0] == f and len(f) >= 3]
    return any(sp & s2 for _, s2 in same_first) or len(same_first) == 1


def build():
    P = pd.read_csv(net.PRIV / "tl_players_private.csv")
    P = P[P.comp.isin(["NRL", "NRLW", "ORIGIN"]) & P.kind.isin(["team_list", "preview"])].copy()
    g = rlp_lineups.games()
    g = g[g.pool.isin(["NRL", "NRLW", "ORIGIN", "W_ORIGIN"]) & (g.season >= 2012)].drop_duplicates("match_id")
    g["d"] = pd.to_datetime(g.date)
    # origin teams: RLP keys per pool
    okeys = {("ORIGIN", "NSW"): "28", ("ORIGIN", "QLD"): "27", ("W_ORIGIN", "NSW"): "1131", ("W_ORIGIN", "QLD"): "1132"}
    P["tkey"] = [team_key(l, c) for l, c in zip(P.team_label, P.comp)]
    P = P[P.tkey.notna()]
    rows = []
    for (url, mno), G in P.groupby(["url", "match_no"], sort=False):
        comp = G.comp.iloc[0]
        teams = list(dict.fromkeys(G.tkey))
        if len(teams) != 2:
            continue
        ko = G.kickoff_utc.dropna()
        if len(ko):
            day = pd.Timestamp(ko.iloc[0]).tz_convert("Australia/Sydney").tz_localize(None).normalize()
            lo, hi = day - pd.Timedelta(days=1), day + pd.Timedelta(days=1)
        else:
            pub = pd.Timestamp(G.published_utc.iloc[0]).tz_convert("Australia/Sydney").tz_localize(None).normalize() \
                if isinstance(G.published_utc.iloc[0], str) else pd.Timestamp(url[6:16].replace("/", "-"))
            lo, hi = pub - pd.Timedelta(days=2), pub + pd.Timedelta(days=9)
        pools = ["ORIGIN", "W_ORIGIN"] if comp == "ORIGIN" else [comp]
        cand = []
        for pool in pools:
            keys = [okeys.get((pool, t), t) for t in teams]
            c = g[(g.pool == pool) & g.d.between(lo, hi) & (((g.home_key.astype(str) == keys[0]) & (g.away_key.astype(str) == keys[1])) |
                                                           ((g.home_key.astype(str) == keys[1]) & (g.away_key.astype(str) == keys[0])))]
            if comp == "ORIGIN" and len(c) and pool == "W_ORIGIN" and "women" not in url:
                continue
            cand += [(r.match_id, pool, keys) for r in c.itertuples()]
        if len(cand) != 1:
            continue
        mid, pool, keys = cand[0]
        for r in G.itertuples():
            rows.append(dict(match_id=mid, pool=pool, url=url, era=r.era, team_key=okeys.get((pool, r.tkey), r.tkey),
                             jersey=r.jersey, slot=getattr(r, "slot", np.nan), section=getattr(r, "section", None), role=r.role,
                             player=r.player,
                             published_utc=r.published_utc, kickoff_utc=r.kickoff_utc,
                             widget_updated_utc=r.widget_updated_utc, possibly_updated=r.possibly_updated))
    N = pd.DataFrame(rows)
    # keep one article per match (the latest published, which is the one a reader would have seen last)
    N = N.sort_values("published_utc", kind="stable")
    last = N.groupby("match_id").url.transform("last")
    N = N[N.url == last]
    N.to_csv(net.PRIV / "tl_named_private.csv", index=False)
    # compare with final 17
    R = pd.read_csv(net.PRIV / "rlp_players_private.csv")
    R["team_key"] = R.team_key.astype(str)
    out = []
    for mid, G in N.groupby("match_id"):
        F = R[R.match_id == mid]
        rec = dict(match_id=mid, tl_era=G.era.iloc[0], tl_possibly_updated=int(G.possibly_updated.iloc[0]),
                   tl_published_utc=G.published_utc.iloc[0], pool=G.pool.iloc[0], url=G.url.iloc[0])
        ok = len(F) > 0
        for side in ("home", "away"):
            Fs = F[F.side == side]
            if not len(Fs):
                ok = False
                continue
            tk = Fs.team_key.iloc[0]
            Gs = G[G.team_key.astype(str) == tk]
            if not len(Gs):
                ok = False
                continue
            # named 1-17: text era by slot <= 17, widget era by jersey <= 17
            named17 = Gs[Gs.slot.fillna(Gs.jersey) <= 17]
            if "section" in Gs and Gs.section.notna().any():
                named17 = named17[~named17.section.fillna("").str.contains("reserve")]
            fl, nl = list(Fs.player), list(named17.player)
            rec[f"tl_{side}_named17_not_final"] = sum(not same_player(x, fl) for x in nl)
            rec[f"tl_{side}_final_not_named"] = sum(not same_player(x, nl) for x in fl)
            rec[f"tl_{side}_n_named"] = len(Gs)
        if ok:
            rec["tl_any_change"] = int(rec["tl_home_named17_not_final"] + rec["tl_away_named17_not_final"] > 0)
        out.append(rec)
    T = pd.DataFrame(out)
    T.to_csv(net.PRIV / "tl_games_private.csv", index=False)
    T["season"] = T.match_id.map(g.set_index("match_id").season)
    S = T.dropna(subset=["tl_any_change"]).groupby(["pool", "tl_era", "season"]).agg(
        games=("match_id", "size"), possibly_updated=("tl_possibly_updated", "mean"),
        share_equal_final17=("tl_any_change", lambda s: 1 - s.mean()),
        mean_named_not_final=("tl_home_named17_not_final", "mean")).reset_index()
    S.to_csv(HERE / "results" / "teamlist_vs_final.csv", index=False)
    print("matched games", T.match_id.nunique(), "with final 17", int(T.tl_any_change.notna().sum()))
    print(S.to_string())


if __name__ == "__main__":
    build()
