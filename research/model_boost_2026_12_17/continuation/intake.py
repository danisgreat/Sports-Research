"""Verify private replacement files and audit every source before fitting."""

from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from research.audit_2026_12_17.gap_fill.merge import COLS, NO_FIT_HOSTS, by_host

ROOT = Path(__file__).resolve().parent
DATA = Path.home() / "sports_private_data/claude_20261218/round8"
EXPECTED = {
    "basketball_r7": 1052,
    "coordinator_extra": 12454,
    "soccer_r7a": 42,
    "soccer_r7b": 32,
}
KEY = ["scope", "date", "home", "away"]
SCORES = ["home_score", "away_score"]


def load_data():
    pins = pd.read_csv(ROOT / "replacements.csv").set_index("file")
    if not pins.index.is_unique or set(pins.index) != set(EXPECTED):
        raise ValueError("Expected four unique replacement feeds")
    tables = []
    for folder in EXPECTED:
        path = DATA / folder / "matches.csv"
        if sha256(path.read_bytes()).hexdigest() != pins.loc[folder, "sha256"]:
            raise ValueError(f"Unverified replacement {folder}")
        block = pd.read_csv(path, dtype=str, keep_default_na=False)
        if list(block) != COLS or len(block) != pins.loc[folder, "rows"]:
            raise ValueError(f"Unexpected source schema or length {folder}")
        tables.append(block.assign(replacement=folder))
    return pd.concat(tables, ignore_index=True)


def screen(d):
    d = d.copy()
    for c in SCORES:
        scores = pd.to_numeric(d[c], errors="raise")
        if not (np.isfinite(scores) & scores.ge(0) & scores.mod(1).eq(0)).all():
            raise ValueError("Invalid final score")
    if not (pd.to_datetime(d.date).dt.strftime("%Y-%m-%d") == d.date).all():
        raise ValueError("Invalid dates")
    if (
        d[KEY + ["source_id", "source_ref", "endpoint"]] == ""
    ).any().any() or d.home.eq(d.away).any():
        raise ValueError("Missing match identity or provenance")
    ambiguous = d.duplicated(KEY, keep=False)
    uncertain = d.source_ref.str.contains(
        "Attribution to KCC.*inferred:", regex=True
    ) | d.source_id.eq("prior_annotation")
    d["fit_allowed"] = np.where(
        ~(ambiguous | uncertain | d.source_id.isin(by_host(NO_FIT_HOSTS))), "1", "0"
    )
    d["year"] = d.date.str[:4]
    # These two panels have been reconciled by fixture, including single-match
    # supplements. Keep their original row citations in the private matches files.
    fin = d.scope.eq("Basketball/Finland Men's I Divisioona A")
    sik = d.scope.eq("Soccer/Sikkim SFA A Division S-League") & d.year.eq("2018")
    d.loc[fin, "source_id"] = "finland_reconciled"
    d.loc[sik, "source_id"] = "sikkim_reconciled"
    return d


def combine(raw):
    d = screen(load_data())
    # Require the curated 2018 panel to include both previously known results.
    q = raw[
        raw.scope.eq("Soccer/Sikkim SFA A Division S-League")
        & raw.date.str.startswith("2018")
    ]
    panel = d[d.source_id.eq("sikkim_reconciled") & d.fit_allowed.eq("1")]
    if len(q.merge(panel, on=KEY + SCORES)) != len(q):
        raise ValueError("2018 Sikkim panel does not preserve existing results")
    raw = raw.drop(q.index)
    return pd.concat([raw, d], ignore_index=True)


def audit():
    d = screen(load_data())
    d["in_window"] = d.date.between("2011-12-16", "2026-12-14")
    d["eligible"] = d.in_window & d.fit_allowed.eq("1")
    rows = d.groupby(["replacement", "scope", "year", "endpoint"]).agg(
        rows=("date", "size"),
        in_window=("in_window", "sum"),
        screened=("eligible", "sum"),
    )
    rows.to_csv(ROOT / "source_coverage.csv", lineterminator="\n")
    return rows
