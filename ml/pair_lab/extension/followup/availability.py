"""MLB roster evidence. Date-level sensitivity only, never a historical publication timestamp."""

import json
import re

import numpy as np
import pandas as pd

from ..depth.mlb import TEAMS
from ..depth.players import register
from . import cached, read, save
from .intake import transactions


def ledger():
    rows = []
    for url in transactions():
        doc = json.loads(cached(url))
        for r in doc["transactions"]:
            team = r.get("toTeam", {}).get("id")
            if team not in TEAMS or team in (159, 160):
                continue
            if "person" not in r:
                continue
            text = r.get("description", "")
            if not re.search(r"\b(injured|disabled) list\b", text, re.IGNORECASE):
                continue
            kind = re.search(r"\b(placed|activated|transferred)\b", text, re.IGNORECASE)
            if not kind:
                raise ValueError(r["id"])
            duration = re.search(
                r"(\d+)-day (?:injured|disabled) list", text, re.IGNORECASE
            )
            rows.append(
                {
                    "transaction": r["id"],
                    "team": TEAMS[team],
                    "pid": r["person"]["id"],
                    "name": r["person"]["fullName"],
                    "record_date": r["date"],
                    "effective": r["effectiveDate"],
                    "resolution": r.get("resolutionDate"),
                    "action": kind[1].lower(),
                    "days": int(duration[1]) if duration else None,
                    "detail": text,
                    "source": url,
                }
            )
    d = pd.DataFrame(rows)
    assert d.drop(columns="source").drop_duplicates().transaction.is_unique
    d = d.drop_duplicates("transaction").copy()
    d["year"] = d.record_date.str[:4].astype(int)
    d["uncertain_date"] = d.effective.gt(d.record_date)
    d["dated"] = d[["record_date", "effective"]].max(axis=1)
    return d.sort_values(["dated", "team", "pid", "transaction"])


def prior_status(trial, log):
    """Join strictly earlier day. An ambiguous same-day update clears eligibility."""
    keys = ["team", "pid"]
    z = log.copy()
    z["ambiguous"] = z.duplicated([*keys, "dated"], keep=False)
    z["asof"] = pd.to_datetime(z.dated)
    x = trial.assign(asof=pd.to_datetime(trial.day)).sort_values("asof")
    j = pd.merge_asof(
        x, z.sort_values("asof"), on="asof", by=keys, allow_exact_matches=False
    )
    if not j.dated.dropna().lt(j.loc[j.dated.notna(), "day"]).all():
        raise ValueError("future row")
    age = (j["asof"] - pd.to_datetime(j.effective)).dt.days
    j["listed_out"] = (
        j.action.eq("placed")
        & age.gt(0)
        & age.lt(j.days)
        & j.ambiguous.eq(False)
        & j.uncertain_date.eq(False)
    )
    return j


def main():
    d = ledger()
    print(
        len(d),
        d.action.value_counts(),
        d.uncertain_date.sum(),
        d.pid.nunique(),
        d.team.nunique(),
        flush=True,
    )
    save("roster_moves", d, True)
    save(
        "roster_counts",
        d.groupby(["year", "action"])
        .agg(
            entries=("transaction", "size"),
            players=("pid", "nunique"),
            teams=("team", "nunique"),
            date_conflicts=("uncertain_date", "sum"),
            specified=("days", "count"),
        )
        .reset_index(),
    )
    tr = read("batter_trials", "depth")
    tr["pid"] = tr.player.map(register()).astype("int64")
    j = prior_status(tr, d)
    g = [j.team, j.game]
    old = j.expected_pa
    v = old.where(~j.listed_out, 0.0)
    share = v.groupby(g).transform("sum")
    if share.le(0).any():
        raise ValueError("no available batters")
    j["updated"] = v * old.groupby(g).transform("sum") / share
    assert np.allclose(j.updated.groupby(g).sum(), old.groupby(g).sum())
    j["affected"] = j.listed_out.groupby(g).transform("any")
    j["new_error"] = (j.updated - j.actual).abs()
    j["contradiction"] = j.listed_out & j.actual.gt(0)
    a = (
        j.groupby("affected")
        .agg(
            rows=("day", "size"),
            games=("game", "nunique"),
            blocked=("listed_out", "sum"),
            contradictions=("contradiction", "sum"),
            original=("error", "mean"),
            adjusted=("new_error", "mean"),
        )
        .reset_index()
    )
    print(a.to_string(index=False))
    save("batter_adjusted", j, True)
    save("batter_error", a)


if __name__ == "__main__":
    main()
