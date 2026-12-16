"""Freeze the eligible, reconciled historical base separately from deployed models."""

import json
import sys
from datetime import date
from pathlib import Path

from ml.sport_models import corrected, cricket, data

HERE = Path(__file__).resolve().parent
D = Path.home() / "sports_private_data/audit_20261216"
OUT = D / "gaps/models"
CUT = date(2026, 12, 15)
START = "2011-12-16"


def prepare(s):
    if s in ("baseball", "basketball", "soccer"):
        d, fields = data.load(s, corrected.CUTOFF)
        d, _ = corrected.reconcile(s, d, fields)
    elif s == "cricket":
        d, *_ = cricket.observations(CUT)
        fields = ["early_wickets", "boundary_runs", "dots"]
    else:
        d, fields = data.load(s, CUT)
    d = d.loc[d.date.ge(START) & d.known.le(CUT.toordinal())].copy()
    print(
        s,
        len(d),
        d.date.min(),
        d.date.max(),
        list(d.competition.unique())[:12],
        flush=True,
    )
    d.to_parquet(OUT / (s + ".parquet"), index=False)
    (OUT / (s + ".json")).write_text(json.dumps(fields))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    for s in sys.argv[1:] or data.SPORTS:
        prepare(s)
