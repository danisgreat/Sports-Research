"""Evidence tables: every step against the model kept before it, and the chosen model against main's by tier and year."""
import sys

import pandas as pd

from score_free import HERE, compare

STEPS = [("A", "B0"), ("C1", "B0"), ("C2", "C1"), ("C2", "C2nr"), ("C3", "C2"), ("C4", "C3"), ("C5", "C3"), ("C6", "C5")]


def save(rows, name):
    d = pd.concat(rows)
    d["slope_old"], d["slope_new"] = d.slope_old.round(3), d.slope_new.round(3)
    d.round(6).to_csv(HERE / "results" / name, index=False)
    print(d[["family", "slice", "years", "old", "new", "games", "ll_old", "ll_new", "d_ll", "lo", "hi", "slope_new"]].round(5).to_string())


if __name__ == "__main__":
    (HERE / "results").mkdir(exist_ok=True)
    if "steps" in sys.argv:
        save([compare("B0", old, new, yr) for new, old in STEPS for yr in ((2018, 2022), (2023, 2026))], "steps.csv")
    if "final" in sys.argv:
        save([compare("B0", "B0", "C5", yr, True) for yr in ((2018, 2022), (2023, 2026))], "final_by_tier.csv")
        save([compare("B0", "B0", "C5", (y, y)) for y in range(2016, 2027)], "final_by_year.csv")
    if "load" in sys.argv:
        save([compare("B0", "C2nr", "C2", yr, True) for yr in ((2018, 2022), (2023, 2026))], "schedule_load_test.csv")
    if "exact" in sys.argv:
        save([compare("B0", old, new, yr, True) for old, new in (("C3", "C3_exact"), ("C5", "C5_exact"), ("B0", "C5_exact"))
              for yr in ((2025, 2025), (2026, 2026))], "exact_dates.csv")
