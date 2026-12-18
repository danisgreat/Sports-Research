"""Assemble the walk-forward feature table (private tables/game_features.parquet; columns = features.FEATURES).

venue: World Rugby venue.country for joined games; else the games-table venue name looked up in World Rugby's
       venue-name -> country table (only names with one country).
team country: national sides by name; every team (model team key) also by the mode of the venue country of its
       home games (>= 3 games, mode share >= 0.6). Name wins for national sides.
neutral_wr: 0 if the venue country is the home or away side's country, 1 if both countries are known and neither
       is the venue's, NaN otherwise.
referees: World Rugby match summaries (officials, position 'Referee'); residuals from the model's walk-forward
       predictions (fold_predictions.npz, aligned to model.load_games()).
"""
from __future__ import annotations

import glob
import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
import features as F  # noqa: E402
from join_kaggle import PRIV, ROOT, norm  # noqa: E402

CEQ = {"northern ireland": "ireland", "russian federation": "russia", "hong kong china": "hong kong",
       "korea": "south korea", "republic of korea": "south korea", "moldova republic of": "moldova",
       "trinidad tobago": "trinidad and tobago", "cote d ivoire": "ivory coast", "usa": "united states",
       "united states of america": "united states", "czechia": "czech republic", "uae": "united arab emirates",
       "chinese taipei": "taiwan", "great britain": "england"}


INTL = ["Tests", "Rugby World Cup", "Six Nations", "The Rugby Championship"]


def cn(s):
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return None
    n = norm(s)
    return CEQ.get(n, n) or None


def venue_table(d, X, W):
    vc = pd.Series(index=d.source_ref.to_numpy(), dtype=object)
    vmap = X.set_index("source_ref").venue_country.map(cn)
    vc.loc[vmap.index.intersection(vc.index)] = vmap.loc[vmap.index.intersection(vc.index)]
    # venue name -> country, unique only
    nm = W.dropna(subset=["venue", "venue_country"]).assign(v=lambda t: t.venue.map(norm), c=lambda t: t.venue_country.map(cn))
    u = nm.groupby("v").c.agg(lambda s: s.iat[0] if (s.nunique() == 1 and len(s) >= 3) else None).dropna()
    intl = d.competition.isin(INTL).to_numpy()
    fill = pd.Series([u.get(norm(v)) if (isinstance(v, str) and ok) else None for v, ok in zip(d.venue, intl)])
    vc2 = np.array(vc.to_numpy(), dtype=object)
    miss = pd.isna(vc2)
    vc2[miss] = fill.to_numpy()[miss]
    src = np.where(~miss, "wr", np.where(pd.notna(vc2), "venue name", ""))
    return vc2, src


def team_countries(d, vcountry, nations):
    by = defaultdict(Counter)
    for k, c in zip(d.home_key, vcountry):
        if isinstance(c, str) and c:
            by[k][c] += 1
    tc = {}
    for k, cnt in by.items():
        n = sum(cnt.values())
        c, m = cnt.most_common(1)[0]
        if n >= 3 and m / n >= 0.6:
            tc[k] = c
    # national sides by name
    for side in ("home", "away"):
        for k, nmv in zip(d[side + "_key"], d[side]):
            c = cn(nmv)
            if c in nations:
                tc[k] = c
    return tc


def venue_features(d, X, W):
    vcountry, vsrc = venue_table(d, X, W)
    nations = {cn(x) for x in W.venue_country.dropna().unique()}
    tc = team_countries(d, vcountry, nations)
    ch = d.home_key.map(tc).to_numpy(dtype=object)
    ca = d.away_key.map(tc).to_numpy(dtype=object)
    neutral = np.full(len(d), np.nan)
    host_away = np.full(len(d), np.nan)
    for i, (v, h, a) in enumerate(zip(vcountry, ch, ca)):
        if not isinstance(v, str) or not v:
            continue
        h = h if isinstance(h, str) else None
        a = a if isinstance(a, str) else None
        if h == v:
            neutral[i], host_away[i] = 0, 0
        elif a == v:
            neutral[i], host_away[i] = 0, (1 if h else np.nan)
        elif h and a:
            neutral[i], host_away[i] = 1, 0
    out = pd.DataFrame(dict(source_ref=d.source_ref.to_numpy(), venue_country=vcountry, venue_src=vsrc,
                            country_h=ch, country_a=ca, neutral_wr=neutral, away_is_host=host_away))
    old = d.neutral.to_numpy(float)
    out["neutral_fix"] = np.where(np.isfinite(neutral), neutral, old)
    out["neutral_old"] = old
    return out


def referees(X):
    rows = []
    for mid, ref in zip(X.matchId, X.source_ref):
        p = PRIV / f"raw/wr_summary/{mid}.json.gz"
        if not p.exists():
            continue
        js = json.loads(gzip.decompress(p.read_bytes()))
        for o in js.get("officials") or []:
            if (o.get("position") or "").lower() == "referee":
                of = o.get("official") or {}
                nm = (of.get("name") or {}).get("display")
                rows.append(dict(source_ref=ref, matchId=mid, ref_id=str(of.get("id")), ref_name=nm,
                                 ref_country=of.get("country")))
                break
    return pd.DataFrame(rows, columns=["source_ref", "matchId", "ref_id", "ref_name", "ref_country"])


def referee_features(d, R, pm, pt, k=F.K_REF):
    """Walk-forward shrunk referee residuals: only games of that referee dated before the game's own date."""
    m = d.margin.to_numpy(float) - pm
    t = d.total.to_numpy(float) - pt
    rid = d.source_ref.map(R.drop_duplicates("source_ref").set_index("source_ref").ref_id).to_numpy(dtype=object)
    ok_fit = d.get("extra_time", pd.Series(0, index=d.index)).fillna(0).to_numpy() == 0
    n = np.full(len(d), np.nan)
    rm = np.full(len(d), np.nan)
    rt = np.full(len(d), np.nan)
    acc = {}
    order = np.argsort(d.day.to_numpy(), kind="stable")
    day = d.day.to_numpy()
    i0 = 0
    pending = []
    for idx in order:
        # release earlier days' games into the accumulator
        while pending and pending[0][0] < day[idx]:
            _, r_, mm, tt = pending.pop(0)
            a = acc.setdefault(r_, [0, 0.0, 0.0])
            a[0] += 1
            a[1] += mm
            a[2] += tt
        r = rid[idx]
        if r is None or (isinstance(r, float) and np.isnan(r)):
            continue
        a = acc.get(r, [0, 0.0, 0.0])
        n[idx] = a[0]
        rm[idx] = a[1] / (a[0] + k)
        rt[idx] = a[2] / (a[0] + k)
        if np.isfinite(m[idx]) and np.isfinite(t[idx]) and ok_fit[idx]:
            pending.append((day[idx], r, m[idx], t[idx]))
            pending.sort(key=lambda z: z[0])
    return pd.DataFrame(dict(source_ref=d.source_ref.to_numpy(), ref_id=rid, ref_n=n, ref_res_m=rm, ref_res_t=rt))


def build():
    d = M.load_games()
    X = pd.read_parquet(PRIV / "tables/wr_join.parquet")
    W = pd.read_parquet(PRIV / "tables/wr_list.parquet")
    V = venue_features(d, X, W)
    R = referees(X)
    R.to_parquet(PRIV / "tables/referees.parquet", index=False)
    fp = np.load(ROOT / "fold_predictions.npz")
    RF = referee_features(d, R, fp["pm"], fp["pt"])
    S = pd.read_parquet(PRIV / "tables/selection.parquet")
    G = V.merge(RF, on="source_ref", how="left").merge(S, on="source_ref", how="left")
    G["dsel"] = G.sel_h - G.sel_a
    G.to_parquet(PRIV / "tables/game_features.parquet", index=False)
    # checks
    C = []
    xj = X.merge(d[["source_ref", "competition", "home_score", "away_score"]], on="source_ref")
    xi = xj[xj.competition.isin(INTL) & xj.score_agrees.notna()]
    C.append(dict(check="World Rugby score = games.csv score, international games (join check)", games=len(xi),
                  agree=float(xi.score_agrees.astype(bool).mean())))
    xc = xj[~xj.competition.isin(INTL) & xj.score_agrees.notna()]
    C.append(dict(check="World Rugby score = games.csv score, club games where World Rugby lists a score (its club scores are often partial)",
                  games=len(xc), agree=float(xc.score_agrees.astype(bool).mean())))
    o = G.assign(old=d.neutral.to_numpy(), y=d.year.to_numpy())
    o = o[(o.y <= 2015) & o.neutral_wr.notna()]
    C.append(dict(check="neutral_wr = old games.csv flag, 2005-2015 games with both (old flag from ESPN neutralSite / gap fill)",
                  games=len(o), agree=float((o.neutral_wr == o.old).mean())))
    o1 = o[o.old.eq(1)]
    C.append(dict(check="... of the old neutral=1 games, share neutral_wr=1", games=len(o1), agree=float((o1.neutral_wr == 1).mean())))
    pd.DataFrame(C).to_csv(PRIV / "tables/checks_wr.csv", index=False)
    return d, G, R


if __name__ == "__main__":
    d, G, R = build()
    G["year"] = d.year.to_numpy()
    G["comp"] = d.competition.to_numpy()
    G["old"] = d.neutral.to_numpy()
    print("referees", len(R), R.ref_id.nunique())
    t = G[G.comp.isin(["Tests", "Rugby World Cup", "Six Nations", "The Rugby Championship"])]
    print(t.groupby("year").agg(n=("source_ref", "size"), known=("neutral_wr", lambda s: s.notna().sum()),
                                 neu=("neutral_wr", "sum"), old=("old", "sum"), hostaway=("away_is_host", "sum")).loc[2005:].to_string())
    print(G.groupby("comp").agg(n=("source_ref", "size"), vc=("venue_country", lambda s: s.notna().mean()),
                                neu=("neutral_wr", "sum"), known=("neutral_wr", lambda s: s.notna().mean())).to_string())
