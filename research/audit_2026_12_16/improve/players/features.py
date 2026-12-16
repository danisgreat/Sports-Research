"""Lagged team rotation summaries. No current lineups enter historical rows."""

import hashlib
import io
import json
from bisect import bisect_left
from collections import defaultdict
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

PRIVATE = Path.home() / "sports_private_data/audit_20261216"
BULK = Path(__file__).resolve().parents[4] / "research/bulk_history/basketball/v30.1"
START = date(2011, 12, 16).toordinal()
END = date(2026, 12, 15).toordinal()
FIELDS = (
    "available",
    "history_fraction",
    "age_fraction",
    "previous_overlap",
    "recent_continuity",
    "starter_evidence",
    "core_minutes_share",
    "leading_scorer_share",
)
NAMES = tuple(f"{side}_{field}" for side in ("a", "b") for field in FIELDS)
ZERO = (0.0,) * len(FIELDS)
GROUPS = {
    "basketball": {
        "Basketball/KBL",
        "Basketball/NBA",
        "Basketball/WNBA",
        "Basketball/NBL",
    },
    "soccer": {"Soccer/J1 League"},
    "soccer_ft": {"Soccer/J1 League"},
    "corners": {"Soccer/J1 League"},
}


def read(name, cols):
    path = PRIVATE / "tables" / name
    manifest = json.loads((PRIVATE / "tables/SHA256.json").read_bytes())
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest[name]:
        raise ValueError("Player snapshot changed")
    return pd.read_csv(io.BytesIO(raw), usecols=cols, dtype=str, keep_default_na=False)


def sources(group):
    cols = [
        "competition",
        "date",
        "game_id",
        "team",
        "player_id",
        "player",
        "starter",
        "minutes",
        "pts",
    ]
    if group == "Soccer/J1 League":
        x = read(
            "soccer/STARTING_XI.csv",
            ["competition", "date", "match_id", "team", "player"],
        )
        yield x.rename(columns={"match_id": "game_id"}).assign(
            starter=1, minutes=1, pts=0, player_id=""
        )
    elif group == "Basketball/KBL":
        yield read("basketball/PLAYER_GAME_STATS.csv", cols)
    else:
        name = group.split("/")[1]
        yield pd.read_csv(
            BULK / f"PLAYER_GAME_STATS_{name}.csv",
            usecols=cols,
            dtype=str,
            keep_default_na=False,
        )
        if name == "NBA":
            x = pd.read_csv(
                PRIVATE / "early/NBA_PLAYER_BOXES.csv.gz",
                usecols=[
                    "date",
                    "game_id",
                    "teamTricode",
                    "personId",
                    "personName",
                    "minutes",
                    "points",
                ],
                dtype=str,
                keep_default_na=False,
            )
            parts = x.minutes.str.extract(r"^(\d+):(\d+)$").astype(float)
            x["minutes"] = parts[0] + parts[1] / 60
            yield x.rename(
                columns={
                    "teamTricode": "team",
                    "personId": "player_id",
                    "personName": "player",
                    "points": "pts",
                }
            ).assign(competition=group, starter="")


def rotations(group, data):
    """One complete team sheet per day. Leave doubleheaders ambiguous."""
    x = data.copy()
    x = x[x.competition.eq(group)].copy()
    x["day"] = pd.to_datetime(x.date, errors="coerce").map(
        lambda d: d.toordinal() if pd.notna(d) else 0
    )
    x = x[x.day.between(START, END)].copy()
    x["pid"] = x.player_id.where(x.player_id.ne(""), x.player).str.strip()
    for col in ("starter", "minutes", "pts"):
        x[col] = pd.to_numeric(x[col], errors="coerce")
    x = x[x.minutes.gt(0)].sort_values(
        ["day", "game_id", "team", "minutes", "pid"],
        ascending=[True, True, True, False, True],
    )
    grouped = defaultdict(list)
    for row in x[
        ["team", "day", "game_id", "pid", "minutes", "starter", "pts"]
    ].itertuples(index=False, name=None):
        grouped[row[:2]].append(row[2:])
    size = 11 if group.startswith("Soccer/") else 5
    for (team, day), members in grouped.items():
        if len({r[0] for r in members}) != 1:
            continue
        pids = [r[1] for r in members]
        if not all(pids) or len(set(pids)) != len(members) or len(members) < size:
            continue
        if size == 11 and len(members) != 11:
            continue
        total = sum(r[2] for r in members)
        if size == 5 and not 190 <= total <= 350:
            continue
        starters = frozenset(r[1] for r in members if r[3] == 1)
        confirmed = len(starters) == size
        core = starters if confirmed else frozenset(pids[:size])
        minute_share = sum(r[2] for r in members if r[1] in core) / total
        points = [r[4] for r in members]
        score_share = max(points) / sum(points) if sum(points) > 0 else 0.0
        yield team, day, core, float(confirmed), minute_share, score_share


def index(group, frames):
    by_team = defaultdict(list)
    for team, *row in rotations(group, pd.concat(frames, ignore_index=True)):
        by_team[team].append(row)
    return {team: ([r[0] for r in rows], rows) for team, rows in by_team.items()}


@lru_cache(maxsize=5)
def history(group):
    return index(group, list(sources(group)))


def side(store, team, day):
    if team not in store:
        return ZERO
    dates, rows = store[team]
    i = bisect_left(dates, min(day, END))
    earlier = rows[max(0, i - 5) : i]
    earlier = [r for r in earlier if 0 < day - r[0] <= 90]
    if not earlier:
        return ZERO
    n = len(earlier)
    last = earlier[-1][1]
    overlaps = [len(last.intersection(r[1])) / len(last) for r in earlier[:-1]]
    return (
        1.0,
        n / 5,
        (day - earlier[-1][0]) / 90,
        overlaps[-1] if overlaps else 0.0,
        sum(overlaps) / max(1, n - 1),
        *[sum(r[j] for r in earlier) / n for j in (2, 3, 4)],
    )


def query(lane, group, a, b, day):
    """Return 16 values in A then B order. Day is the event date ordinal."""
    if group not in GROUPS.get(lane, ()):
        return np.zeros(len(NAMES))
    store = history(group)
    return np.array(side(store, a, int(day)) + side(store, b, int(day)), dtype=float)


def features(lane, d):
    """Rows align with input position, independent of index labels and ordering."""
    out = np.zeros((len(d), len(NAMES)))
    if lane not in GROUPS:
        return out
    groups = d["group"].to_numpy()
    for group in GROUPS[lane]:
        ix = np.flatnonzero(groups == group)
        if not len(ix):
            continue
        store = history(group)
        for i, (a, b, day) in zip(
            ix,
            d.iloc[ix][["a", "b", "day"]].itertuples(index=False, name=None),
            strict=True,
        ):
            out[i] = side(store, a, int(day)) + side(store, b, int(day))
    return out


if __name__ == "__main__":
    report = []
    for lane, groups in GROUPS.items():
        d = pd.read_parquet(
            PRIVATE / f"gaps/models/{lane}_observations.parquet",
            columns=["a", "b", "day", "group"],
        )
        x = features(lane, d)
        assert np.isfinite(x).all()
        for g in sorted(groups):
            ix = np.flatnonzero(d.group.eq(g).to_numpy())
            mask = x[ix][:, [0, 8]].sum(axis=1)
            report.append(
                {
                    "lane": lane,
                    "group": g,
                    "games": len(ix),
                    "either_prior": int((mask > 0).sum()),
                    "both_prior": int((mask == 2).sum()),
                }
            )
        print(lane, report[-1], flush=True)
    pd.DataFrame(report).to_csv(Path(__file__).with_name("coverage.csv"), index=False)
