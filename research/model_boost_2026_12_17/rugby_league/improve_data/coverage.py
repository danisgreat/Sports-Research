"""Committed coverage summary of the improve_data tables (counts only, no names, prices or weather values).

    python coverage.py      # results/coverage.csv, results/receipts_summary.csv
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import features as FX  # noqa: E402
import net  # noqa: E402


def main():
    K = pd.read_csv(net.PRIV / "kickoffs_private.csv")
    W = FX.weather_table()
    L = FX.lineup_table()
    T = FX.teamlist_table()
    K = K.merge(W[["match_id", "station", "pre_wet", "game_wet"]], on="match_id", how="left")
    K["final17"] = K.match_id.isin(L.match_id)
    K["article_list"] = K.match_id.isin(T.match_id)
    K["article_vs_final"] = K.match_id.isin(T.dropna(subset=["tl_any_change"]).match_id)
    mc = net.PRIV / "nrlcom_mc_private.csv"
    C = K.groupby(["pool", "season"]).agg(
        games=("match_id", "size"),
        kickoff_utc=("kickoff_utc", lambda s: int(s.notna().sum())),
        kickoff_from_nrlcom=("kickoff_basis", lambda s: int((s == "nrlcom_startTime").sum())),
        weather_station=("station", lambda s: int(s.notna().sum())),
        weather_pre_wet=("pre_wet", lambda s: int(s.notna().sum())),
        weather_game_wet=("game_wet", lambda s: int(s.notna().sum())),
        wet_share=("game_wet", lambda s: round(float(s.mean()), 3) if s.notna().any() else np.nan),
        final17_lists=("final17", "sum"),
        nrlcom_article_lists=("article_list", "sum"),
        article_compared_with_final17=("article_vs_final", "sum")).reset_index()
    if mc.exists():
        M = pd.read_csv(mc)
        M["pool"] = np.where(M.comp == 161, "NRLW", "NRL")
        m = M.groupby(["pool", "season"]).agg(nrlcom_matchcentre=("key", "size"),
                                              nrlcom_weather_field=("weather", lambda s: int(s.notna().sum()))).reset_index()
        m["season"] = m.season.astype(int)
        C = C.merge(m, on=["pool", "season"], how="left")
    C.to_csv(HERE / "results" / "coverage.csv", index=False)
    print(C.to_string())
    R = pd.read_csv(net.PRIV / "receipts.csv")
    R["host"] = R.url.str.extract(r"https?://([^/]+)/")[0]
    R["ok"] = R.status.astype(str) == "200"
    S = R.groupby("host").agg(requests=("url", "size"), ok=("ok", "sum"),
                              first=("retrieved_at", "min"), last=("retrieved_at", "max")).reset_index()
    S.to_csv(HERE / "results" / "receipts_summary.csv", index=False)
    print(S.to_string())


if __name__ == "__main__":
    main()
