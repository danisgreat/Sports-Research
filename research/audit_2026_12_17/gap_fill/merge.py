"""Check each gap-fill folder's normalised rows and write the coverage overlay.

Run from the repository root: python -m research.audit_2026_12_17.gap_fill.merge
Reads ~/sports_private_data/audit_20261217/gap_fill/<key>/matches.csv (not in Git).
Writes combined.csv there, and coverage_after.csv, checks.csv and manifest.csv here.
"""

from hashlib import sha256
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
PRIVATE = Path.home() / "sports_private_data/audit_20261217/gap_fill"
BASE = HERE.parents[1] / "audit_2026_12_16/settlement/coverage.csv"
START, END = "2011-12-16", "2026-12-15"
COLS = "scope,sport,season,date,home,away,home_score,away_score,neutral,stage,endpoint,source_id,source_ref".split(",")
# The repository's own access audit (research/source_routes/SOURCE_ACCESS_AUDIT.csv) records site.api.espn.com as
# RULES_UNKNOWN: its robots file answers 403. Rows fetched directly from it in this round are held apart, not admitted.
HELD_HOSTS = ("site.api.espn.com",)
# api-web.nhle.com's robots file carries "ai-train=no": its rows count as coverage but never enter a fit.
NO_FIT_HOSTS = ("api-web.nhle.com",)
BANNED = ("odds", "spread", "moneyline", "closing", "salary", "price", "bet")


def by_host(hosts):
    found = set()
    for p in HERE.glob("*/sources.csv"):
        s = pd.read_csv(p, dtype=str, keep_default_na=False)
        text = s.astype(str).agg(" ".join, axis=1)
        found |= set(s.source_id[text.map(lambda t: any(h in t for h in hosts))])
    return found


def load():
    parts, checks = [], []
    held = by_host(HELD_HOSTS)
    scopes = set(pd.read_csv(BASE).competition)
    # Owner decision, 17 December 2026: "admitting even single source is now fine". Rows an agent held in
    # unverified.csv for want of a second source are read too; source_ref is tagged single_source_by_owner.
    paths = sorted(PRIVATE.glob("*/matches.csv")) + sorted(PRIVATE.glob("*/unverified.csv"))
    for path in paths:
        key = path.parent.name
        d = pd.read_csv(path, dtype=str, keep_default_na=False)
        if path.name == "unverified.csv":
            if not len(d):
                continue
            d["source_ref"] = d["source_ref"] + " | single_source_by_owner_2026-12-17"
        bad_cols = [c for c in d.columns if any(b in c.lower() for b in BANNED)]
        missing = [c for c in COLS if c not in d.columns]
        if missing or bad_cols:
            checks.append({"key": key, "check": "columns", "failed_rows": len(d), "note": f"missing {missing} banned {bad_cols}"})
            continue
        d = d[COLS].copy()
        d["key"] = key
        n = len(d)
        date_ok = d.date.str.fullmatch(r"\d{4}-\d{2}-\d{2}") & d.date.between(START, END)
        hs, as_ = pd.to_numeric(d.home_score, errors="coerce"), pd.to_numeric(d.away_score, errors="coerce")
        score_ok = hs.ge(0) & as_.ge(0)
        scope_ok = d.scope.isin(scopes)
        names_ok = d.home.str.strip().ne("") & d.away.str.strip().ne("") & d.home.ne(d.away)
        dup = d.duplicated(["scope", "date", "home", "away", "source_id", "stage", "home_score", "away_score"], keep="first")
        for name, ok in [("date_in_window", date_ok), ("scores_numeric", score_ok), ("known_scope", scope_ok), ("two_named_sides", names_ok), ("not_duplicate", ~dup)]:
            checks.append({"key": key, "check": name, "failed_rows": int((~ok).sum()), "note": f"of {n}"})
        not_held = ~d.source_id.isin(held)
        # Owner decision, 17 December 2026: "If the stats are good and accurate then include them". A held row is
        # admitted when its competition passed held_check (held_admitted.csv: at least 30 rows compared with
        # other sources and at least 98.5% agreeing). held_admitted.csv is made from a merge run without it.
        allow = HERE / "held_admitted.csv"
        if allow.exists():
            a = pd.read_csv(allow)
            ok_scopes = set(a.scope[a.admitted.eq(1) & a.key.eq(key)])
            # Same day: groups with fewer than 30 comparable rows are single-source in effect and are admitted;
            # a group that was compared on 30 or more and agreed under 98.5% stays held.
            not_held |= d.scope.isin(ok_scopes)
        checks.append({"key": key, "check": "source_rules_known", "failed_rows": int((~not_held).sum()), "note": f"of {n}; held apart, source rules unreadable and accuracy not shown"})
        if path.name == "matches.csv":
            d[~not_held].to_csv(path.parent / "held_rules_unknown.csv", index=False)
        keep = not_held & date_ok & score_ok & scope_ok & names_ok & ~dup
        checks.append({"key": key, "check": "admitted", "failed_rows": int((~keep).sum()), "note": f"{int(keep.sum())} of {n} rows admitted"})
        parts.append(d[keep])
    return pd.concat(parts, ignore_index=True), pd.DataFrame(checks)


def main():
    d, checks = load()
    d["year"] = d.date.str[:4]
    d["fit_allowed"] = (~d.source_id.isin(by_host(NO_FIT_HOSTS))).astype(int)
    d.drop(columns="key").to_csv(PRIVATE / "combined.csv", index=False)
    checks.to_csv(HERE / "checks.csv", index=False)
    by = d.groupby(["scope", "year"]).agg(rows=("date", "size"), sources=("source_id", lambda s: " ".join(sorted(set(s)))), first=("date", "min"), last=("date", "max")).reset_index()
    by.to_csv(HERE / "coverage_by_year.csv", index=False)
    base = pd.read_csv(BASE)
    filled = d.groupby("scope").year.agg(set)
    rows = []
    for r in base.itertuples():
        before = str(r.missing_slices).split() if isinstance(r.missing_slices, str) else []
        got = filled.get(r.competition, set())
        after = [y for y in before if y not in got]
        rows.append({"competition": r.competition, "missing_before": len(before), "filled_now": len(before) - len(after), "missing_after": len(after), "rows_added": int((d.scope == r.competition).sum()), "years_still_missing": " ".join(after)})
    out = pd.DataFrame(rows)
    out.to_csv(HERE / "coverage_after.csv", index=False)
    files = sorted(PRIVATE.glob("*/matches.csv")) + [p for p in sorted(PRIVATE.glob("*/unverified.csv")) if p.stat().st_size > 200] + [PRIVATE / "combined.csv"]
    pd.DataFrame([{"file": str(p.relative_to(PRIVATE)), "bytes": p.stat().st_size, "sha256": sha256(p.read_bytes()).hexdigest()} for p in files]).to_csv(HERE / "manifest.csv", index=False)
    print(len(d), "rows;", d.scope.nunique(), "scopes; scope-years missing", out.missing_before.sum(), "->", out.missing_after.sum(), "; scopes with no dated year:", int((out.missing_before == 16).sum()), "->", int((out.missing_after == 16).sum()))


if __name__ == "__main__":
    main()
