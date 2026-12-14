"""Offline readback for the supplemental sources and final selections."""

import hashlib
import json
from urllib.parse import urlsplit

import numpy as np
import pandas as pd

from ..verify import require
from . import BASE, DATA, OUT, REPORT, save
from .register import KEY, eur_ok, read, scoring_ok


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify():
    denied = set(
        pd.read_csv(OUT / "source_readback.csv").query("status=='BLOCKED_FOR_AI'").url
    )
    ledger = {}
    for p in sorted((DATA / "cache").glob("*.json")):
        rec = json.loads(p.read_text())
        u = rec["url"]
        require(
            u not in denied
            and hashlib.sha256(u.encode()).hexdigest() == p.stem
            and sha(p.with_suffix("")) == rec["sha256"],
            "invalid receipt",
        )
        ledger[u] = rec["sha256"]
    for f in sorted(REPORT.glob("*_log.csv")):
        for r in pd.read_csv(f).dropna(subset=["sha256"]).itertuples():
            require(ledger.get(r.url) == r.sha256, "log mismatch")
    t = read("active_samples")
    s = pd.read_csv(REPORT / "active_coverage.csv")
    require(
        len(s) == 1400
        and not s.duplicated(KEY).any()
        and s.groupby(["sport", "year"]).size().eq(20).all(),
        "rank scope",
    )
    require(
        s[s.newly_dated].direct_sample_max.gt(0).all()
        and not s.complete_schedule_verified.any(),
        "coverage overclaim",
    )
    require(
        t.source.isin(ledger).all()
        and pd.to_datetime(t.date).dt.year.eq(t.year).all()
        and t.year.between(2015, 2021).all()
        and t.score_a.ge(0).all()
        and t.score_b.ge(0).all(),
        "fixture integrity",
    )
    require(not t[t.event.notna()].duplicated(["feed", "event"]).any(), "repeated ID")
    require(
        len(t) == pd.read_csv(REPORT / "active_annual.csv").samples.sum(),
        "aggregate mismatch",
    )
    require(
        t.verified_with.count() == len(pd.read_csv(REPORT / "resolutions.csv")),
        "review log",
    )
    for g in t[t.scoring_log_ok].itertuples():
        require(scoring_ok(g.detail, g.score_a, g.score_b), "event totals")
    for g in t[t.feed.eq("euro")].itertuples():
        require(eur_ok(g.detail, g.score_a, g.score_b), "periods")
    sources = (
        set(t.source)
        | set(t[t.feed.isin(["tennis", "rio"])].reference.dropna())
        | set(t.stats_source.dropna())
    )
    for n in [
        "nfl_reviewed",
        "reports_late",
        "tour_weeks",
        "doubles_finals",
        "edition_results",
        "club_evidence",
    ]:
        sources.update(read(n).source.dropna())
    nba = read("reports_late")
    require(
        (pd.to_datetime(nba.date) - pd.to_datetime(nba.report_time.str[:10]))
        .dt.days.between(0, 1)
        .all()
        and not nba.duplicated(
            ["report_time", "date", "match", "team", "player"]
        ).any(),
        "bulletin identity",
    )
    m = read("nba_minutes_late")
    require(
        m.gap.gt(0).all()
        and m[m.status.notna()].lead.between(15, 2880, inclusive="left").all(),
        "pregame cutoff",
    )
    require(
        np.allclose(m.groupby(["team", "game_id"]).minutes.sum(), 240),
        "NBA workload budget",
    )
    for n in ("predictions_active", "innings_check"):
        z = read(n)
        require(
            z.through.lt(z.date).all()
            and z.date.str.startswith("2021").all()
            and z.crps.ge(0).all(),
            "holdout",
        )
        if n == "predictions_active":
            require(
                (z.p_tie + z.p_a_win).between(0, 1.0000001).all()
                and t.loc[z.example_path, "year"].lt(2021).all(),
                "probability or path",
            )
            require(
                t.loc[z["sample"], "date"].to_list() == z.date.to_list(),
                "holdout index",
            )
    require(read("tennis_check").p.between(0, 1).all(), "tennis probabilities")
    w = read("weather_final")
    require(
        w.error_f.notna().all()
        and np.allclose(w.error_f, (w.tmp - w.temperature_f).abs()),
        "gamebook temperature",
    )
    for col in ["start", "runtime", "ftime"]:
        w[col] = pd.to_datetime(w[col], utc=True)
    require(
        w.groupby("game_id").model.nunique().eq(2).all()
        and not w.duplicated(["game_id", "model"]).any(),
        "forecast identity",
    )
    require(
        (w.start - w.runtime).ge(pd.Timedelta(hours=8)).all()
        and (w.start - w.ftime).abs().le(pd.Timedelta(minutes=90)).all(),
        "forecast timing",
    )
    require(
        read("nfl_reviewed")[["referee", "home_coach", "away_coach"]]
        .notna()
        .all()
        .all(),
        "NFL referee or coach",
    )
    sources.update(w.forecast_url.dropna())
    require(sources <= set(ledger), "source not receipted")
    save(
        "used_sources",
        pd.DataFrame([{"url": u, "sha256": ledger[u]} for u in sorted(sources)]),
    )
    failed = []
    for f in sorted((BASE / "attempts").glob("*.json")):
        r = json.loads(f.read_text())
        failed.append(
            {
                "host": urlsplit(r["url"]).netloc,
                "reason": r["error"].split("https:")[0][:70].strip(),
            }
        )
    save(
        "failed_requests",
        pd.DataFrame(failed)
        .value_counts()
        .rename("requests")
        .reset_index()
        .sort_values(["host", "reason"])
        .reset_index(drop=True),
    )
    rows = []
    for p in sorted([*BASE.glob("*.csv.gz"), *REPORT.glob("*.csv")]):
        if p.name in {"manifest.csv", "verified_manifest.csv"}:
            continue
        rows.append(
            {
                "file": p.name,
                "private": p.parent == BASE,
                "bytes": p.stat().st_size,
                "sha256": sha(p),
            }
        )
    save("verified_manifest", pd.DataFrame(rows))
    print(
        len(ledger),
        "cache receipts",
        len(sources),
        "sources used",
        len(rows),
        "data products",
        len(failed),
        "failed URLs",
    )


if __name__ == "__main__":
    verify()
