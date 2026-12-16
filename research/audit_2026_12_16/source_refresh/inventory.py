"""List every prior coverage item and excluded replay entry after this refresh."""

import pandas as pd

from ..improve.train import HERE as OLD
from .capture import HERE


def run():
    old = pd.read_csv(OLD.parent / "gaps/coverage.csv")
    raw = pd.read_csv(HERE / "normalized.csv").rename(columns={"group": "competition"})
    fits = pd.read_csv(HERE / "admission.csv")
    counts = fits.groupby("group")["count"].sum()
    out = old[["competition", "first", "last", "observed", "trained", "reason"]].merge(
        raw[["competition", "dataset", "rows", "first", "last", "half", "corners"]],
        on="competition",
        how="outer",
        suffixes=("_previous", "_refresh"),
    )
    out["added_lane_observations"] = out.competition.map(counts).fillna(0).astype(int)
    out["status"] = "PREVIOUS_COVERAGE"
    out.loc[out.observed.fillna(0).eq(0), "status"] = "OPEN"
    out.loc[out.rows.notna(), "status"] = "SOURCE_BACKFILLED"
    out.loc[out.dataset.eq("test"), "status"] = "FORMAT_PRIOR_BACKFILLED"
    out.to_csv(HERE / "coverage_inventory.csv", index=False)
    gaps = pd.read_csv(OLD / "resolved.csv", keep_default_na=False)
    now = pd.read_csv(HERE / "top_two.csv")
    lookup = now.set_index("card").both
    gaps["scored_after_refresh"] = gaps.canonical_card.isin(lookup.index)
    gaps["both_won_after_refresh"] = gaps.canonical_card.map(lookup)
    gaps.to_csv(HERE / "register_status.csv", index=False)


if __name__ == "__main__":
    run()
