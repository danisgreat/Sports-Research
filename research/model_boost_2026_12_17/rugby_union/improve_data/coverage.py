"""Committed coverage summary (aggregates only): results/coverage_summary.csv, coverage_by_comp_year.csv,
checks.csv, sources.csv."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import model as M  # noqa: E402
import features as F  # noqa: E402
from join_kaggle import PRIV  # noqa: E402

RES = HERE / "results"


def main():
    RES.mkdir(exist_ok=True)
    d = M.load_games()
    G = F.load_game_features()
    x = d[["source_ref", "competition", "year", "neutral"]].merge(G, on="source_ref", how="left")
    by = x.groupby(["competition", "year"]).agg(
        games=("source_ref", "size"),
        venue_country=("venue_country", lambda s: int(s.notna().sum())),
        neutral_known=("neutral_wr", lambda s: int(s.notna().sum())),
        neutral_new=("neutral_wr", lambda s: int((s == 1).sum())),
        neutral_old=("neutral", lambda s: int((s == 1).sum())),
        away_is_host=("away_is_host", lambda s: int((s == 1).sum())),
        referee=("ref_id", lambda s: int(s.notna().sum())),
        lineup_index=("dsel", lambda s: int(s.notna().sum())),
        lineup_espn=("lu_src", lambda s: int((s == 2).sum()))).reset_index()
    E = F.load_extra_games()
    if len(E):
        e = E.groupby(["competition", "year"]).agg(extra_games=("source_ref", "size"), extra_fit=("fit_ok", "sum")).reset_index()
        by = by.merge(e, on=["competition", "year"], how="outer").fillna(0)
    by = by[by.year >= 2005].sort_values(["competition", "year"])
    by.to_csv(RES / "coverage_by_comp_year.csv", index=False)
    L = pd.read_parquet(PRIV / "tables/lineups.parquet")
    R = pd.read_parquet(PRIV / "tables/referees.parquet")
    W = pd.read_parquet(PRIV / "tables/wr_list.parquet")
    X = pd.read_parquet(PRIV / "tables/wr_join.parquet")
    rows = [
        dict(table="wr_list.parquet", rows=len(W), games=W.matchId.nunique(), first=W.label.min(), last=W.label.max(),
             note="World Rugby men's 15s match listings (venue, venue country)"),
        dict(table="wr_join.parquet", rows=len(X), games=X.source_ref.nunique(), first=X.label.min(), last=X.label.max(),
             note="World Rugby matches joined to games.csv"),
        dict(table="referees.parquet", rows=len(R), games=R.source_ref.nunique(), first="", last="",
             note=f"{R.ref_id.nunique()} referees (World Rugby match summaries)"),
        dict(table="lineups.parquet", rows=len(L), games=L.source_ref.nunique(), first=L.date.min(), last=L.date.max(),
             note=f"clubs: Kaggle v4 {L[L.src.eq(1)].source_ref.nunique()} games + ESPN rosters {L[L.src.eq(2)].source_ref.nunique()} games; internationals: World Rugby team lists {L[L.src.eq(3)].source_ref.nunique()} games"),
        dict(table="extra_games.csv", rows=len(E), games=len(E), first=E.date.min() if len(E) else "",
             last=E.date.max() if len(E) else "", note="Pro D2 2020-21..2026-27 and League One 2021-22 (Kaggle v4)"),
        dict(table="game_features.parquet", rows=len(G), games=G.source_ref.nunique(), first="", last="",
             note="features.FEATURES per games.csv game"),
    ]
    pd.DataFrame(rows).to_csv(RES / "coverage_summary.csv", index=False)
    C = pd.concat([pd.read_csv(PRIV / f"tables/{f}") for f in ("checks_extra.csv", "checks_lineups.csv", "checks_wr.csv")
                   if (PRIV / f"tables/{f}").exists()])
    C.to_csv(RES / "checks.csv", index=False)
    rc = pd.read_csv(PRIV / "raw/receipts.csv", on_bad_lines="skip")
    rc["host"] = rc.url.str.extract(r"https?://([^/]+)/")
    s = rc.groupby(["host", "source_type"]).agg(requests=("url", "size"), ok=("status", lambda z: int((z.astype(str) == "200").sum())),
                                                bytes=("bytes", "sum"), first=("at_utc", "min"), last=("at_utc", "max")).reset_index()
    s["licence_or_basis"] = s.host.map({"api.wr-rims-prod.pulselive.com": "World Rugby public match API; no robots file (SOURCE_ACCESS_AUDIT NO_RULES_FILE)",
                                        "site.api.espn.com": "ESPN site API; robots unreadable (RULES_UNKNOWN), owner override 17 Dec 2026 with cross-check"})
    extra = pd.DataFrame([dict(host="www.kaggle.com", source_type="original (Kaggle dataset, re-used file)", requests=0, ok=0,
                               bytes=0, first="2026-12-18", last="2026-12-18",
                               licence_or_basis="archangel0x01/rugby-results-closing-odds-and-match-stats v4 (MIT); latest version checked 18 Dec 2026 (lastUpdated 2026-10-22), files already in the private closing/ and best/ folders")])
    pd.concat([s, extra]).to_csv(RES / "sources.csv", index=False)
    print(pd.read_csv(RES / "coverage_summary.csv").to_string())
    print(C.to_string())


if __name__ == "__main__":
    main()
