"""Write the committed live state (params/): recent_starters_refreshed.csv.gz (starters of every team's lineups in
the 400 days before the newest lineup), team_countries.csv, venues.csv (World Rugby venue name -> country, unique
names only), referees_state.csv (referee shrunk residuals over every game to the data end). Public facts only: no
prices, no scores beyond what is already committed."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
import features as F  # noqa: E402
import build_features as BF  # noqa: E402
from join_kaggle import PRIV, ROOT, norm  # noqa: E402


def main():
    P = HERE / "params"
    P.mkdir(exist_ok=True)
    d = M.load_games()
    L = pd.read_parquet(PRIV / "tables/lineups.parquet")
    L = L[L.jn.between(1, 15)].merge(d[["source_ref", "home", "away"]], on="source_ref")
    L["team"] = np.where(L.side.eq("home"), L.home, L.away)
    last = pd.to_datetime(L.date).max()
    S = L[pd.to_datetime(L.date) > last - pd.Timedelta(days=400)]
    S = S[["team", "date", "source_ref", "player_id", "player_name", "jn"]].sort_values(["date", "source_ref", "team", "jn"])
    S["jn"] = S.jn.astype(int)
    S.to_csv(P / "recent_starters_refreshed.csv.gz", index=False, compression="gzip")
    G = F.load_game_features()
    x = d[["source_ref", "home", "away"]].merge(G[["source_ref", "country_h", "country_a"]], on="source_ref")
    tc = pd.concat([x[["home", "country_h"]].set_axis(["team", "country"], axis=1),
                    x[["away", "country_a"]].set_axis(["team", "country"], axis=1)]).dropna()
    tc = tc.groupby("team").country.agg(lambda s: s.mode().iat[0]).reset_index()
    tc.to_csv(P / "team_countries.csv", index=False)
    W = pd.read_parquet(PRIV / "tables/wr_list.parquet").dropna(subset=["venue", "venue_country"])
    W = W.assign(venue_norm=W.venue.map(norm), country=W.venue_country.map(BF.cn))
    V = W.groupby("venue_norm").agg(country=("country", lambda s: s.iat[0] if s.nunique() == 1 else None),
                                    games=("country", "size")).dropna().reset_index()
    W2 = W.dropna(subset=["city"]).assign(venue_norm=W.city.map(norm))
    Cc = W2.groupby("venue_norm").agg(country=("country", lambda s: s.iat[0] if s.nunique() == 1 else None),
                                      games=("country", "size")).dropna().reset_index()
    Cc = Cc[~Cc.venue_norm.isin(V.venue_norm)].assign(kind="city")
    V = pd.concat([V.assign(kind="venue"), Cc], ignore_index=True)
    V.to_csv(P / "venues.csv", index=False)
    R = pd.read_parquet(PRIV / "tables/referees.parquet")
    fp = np.load(ROOT / "fold_predictions.npz")
    d["pm"], d["pt"] = fp["pm"], fp["pt"]
    x = d.merge(R.drop_duplicates("source_ref"), on="source_ref")
    x = x[np.isfinite(x.pm) & np.isfinite(x.pt) & x.extra_time.fillna(0).eq(0)]
    x["rm"], x["rt"] = x.margin - x.pm, x.total - x.pt
    st = x.groupby("ref_id").agg(ref_name=("ref_name", "last"), ref_country=("ref_country", "last"), n=("rm", "size"),
                                 sm=("rm", "sum"), stt=("rt", "sum"), last_game=("date", "max")).reset_index()
    st["res_m"] = st.sm / (st.n + F.K_REF)
    st["res_t"] = st.stt / (st.n + F.K_REF)
    st[["ref_id", "ref_name", "ref_country", "n", "res_m", "res_t", "last_game"]].round(4).to_csv(P / "referees_state.csv", index=False)
    for f in P.iterdir():
        print(f.name, f.stat().st_size)


if __name__ == "__main__":
    main()
