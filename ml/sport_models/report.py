"""Regenerate shareable aggregate diagnostics without copying private match archives."""

import json

import numpy as np
import pandas as pd

from .cricket import EXAMPLE, REPORT
from .engine import DEFAULT
from .forecast import read, verify
from .replay import run


def report(folder=DEFAULT, out=REPORT):
    verify(folder)
    out.mkdir(parents=True, exist_ok=True)
    competitors = pd.read_csv(folder / "competitions.csv")
    competitors.to_csv(out / "competitions.csv", index=False)
    rows = []
    for name, g in competitors.groupby("sport"):
        rows.append(
            {
                "model": name,
                "test_year": g.test_year.iloc[0],
                "groups": len(g),
                "games": g.test_games.sum(),
                "joint_brier": np.average(g.joint_brier, weights=g.test_games),
                "flat_brier": np.average(g.flat_brier, weights=g.test_games),
            }
        )
    pd.DataFrame(rows).to_csv(out / "sports.csv", index=False)
    summary = read(folder, "t20_report.json")
    t = pd.DataFrame(summary["tests"])
    t.to_csv(out / "t20_tests.csv", index=False)
    r = run(folder)
    r.to_csv(out / "replay.csv", index=False)
    sample = pd.read_csv(folder / "men_t20i_replay.csv")
    always_under = (sample.six < 58.5) & (sample.twenty < 192.5)
    high = sample.p_both.ge(0.90)
    aus_eng = sample.bat.isin(["Australia", "England"]) | sample.bowl.isin(["Australia", "England"])
    assert sample.both.sum() == summary["threshold_study"]["both"]
    assert (
        len(sample) == t[(t.year == 2026) & (t.competition == EXAMPLE) & (t.model == summary["chosen"])].n.item()
    )
    summary.pop("tests")
    summary["fixed_line_checks"] = {
        "always_under_both": int(always_under.sum()),
        "high_both": int(sample.loc[high, "both"].sum()),
        "aus_or_eng_games": int(aus_eng.sum()),
        "aus_or_eng_high": int((high & aus_eng).sum()),
        "predicted_pair_counts": sample.pair.value_counts().to_dict(),
    }
    (out / "t20_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    matched = r.dropna(subset=["model_wins", "original_wins"])
    print(
        "Comparable",
        len(matched),
        "original both",
        matched.original_wins.eq(2).sum(),
        "model both",
        matched.model_wins.eq(2).sum(),
    )
    print(summary["fixed_line_checks"])


if __name__ == "__main__":
    report()
