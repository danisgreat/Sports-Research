"""Prepare and check the next private snapshot before switching the local prior."""

import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from threadpoolctl import threadpool_limits

from ml.bulk import audit_check, audit_tables
from ml.bulk.audit_capture import ROOT
from ml.sport_models import prior
from research.audit_2026_12_16 import replay


def detail_counts(tables):
    """Count verified matches once, even if a game has dozens of player rows."""

    def read(name):
        return pd.read_csv(tables / (name + ".csv"), low_memory=False)

    games = read("basketball/GAMES")
    games = games[games.competition.eq("Basketball/KBL")]
    soccer = read("soccer/MATCHES")
    xi = read("soccer/STARTING_XI")
    p = read("basketball/PLAYER_GAME_STATS")
    t = read("basketball/TEAM_GAME_STATS")
    for frame in (p, t):
        for side in ("home", "away"):
            scores = frame.groupby(["game_id", "team"]).pts.sum()
            check = games[games.game_id.isin(frame.game_id)]
            ix = list(zip(check.game_id, check[side + "_team"], strict=True))
            if not (
                scores.reindex(ix).to_numpy() == check[side + "_pts"].to_numpy()
            ).all():
                raise ValueError("Basketball detail score mismatch")
    if not set(xi.match_id) <= set(soccer.match_id):
        raise ValueError("Unlinked J1 lineup")
    return {
        "KBL schedule": len(games),
        "KBL team statistics": t.game_id.nunique(),
        "KBL player statistics": p.game_id.nunique(),
        "KBL both statistics": len(set(p.game_id) & set(t.game_id)),
        "J1 schedule": len(soccer),
        "J1 both half-time scores": len(soccer.dropna(subset=["ht_home", "ht_away"])),
        "J1 scores and corners": len(
            soccer.dropna(subset=["ht_home", "ht_away", "corners_home", "corners_away"])
        ),
        "J1 two starting lineups": int(
            xi.groupby(["match_id", "team"])
            .size()
            .eq(11)
            .groupby(level=0)
            .sum()
            .eq(2)
            .sum()
        ),
    }


def publish_counts(tables, report):
    counts = detail_counts(tables)
    print(counts, flush=True)
    dest = report / "detail"
    dest.mkdir(exist_ok=True)
    digest = hashlib.sha256((tables / "SHA256.json").read_bytes()).hexdigest()
    data = pd.DataFrame(
        [
            {
                "measure": k,
                "games": v,
                "scheduled": counts[k.split()[0] + " schedule"],
                "manifest_sha256": digest,
            }
            for k, v in counts.items()
        ]
    )
    temp = dest / "coverage.part"
    data.to_csv(temp, index=False)
    temp.replace(dest / "coverage.csv")


def refresh():
    report = audit_tables.REPORT
    tables = audit_tables.OUT
    original = (tables / "SHA256.json").read_bytes()
    staging = Path(tempfile.mkdtemp(prefix="verified_", dir=ROOT))
    output = staging / "tables"
    shutil.copytree(report / "history", staging / "history")
    (staging / "logs").mkdir()
    for name in ("games.csv", "supplemental_games.csv"):
        shutil.copyfile(report / "logs" / name, staging / "logs" / name)
    with (
        patch.object(audit_tables, "OUT", output),
        patch.object(audit_tables, "REPORT", staging),
        patch.object(audit_check, "OUT", output),
        patch.object(audit_check, "REPORT", staging),
        patch.object(prior, "TABLES", output),
        patch.object(replay, "BASE", staging),
    ):
        audit_tables.build()
        audit_check.check()
        old_counts, new_counts = detail_counts(tables), detail_counts(output)
        if any(new_counts[k] < n for k, n in old_counts.items()):
            raise ValueError("Refusing a snapshot with reduced coverage")
        with threadpool_limits(limits=1):
            replay.replay()
    for name in json.loads(original):
        if (
            hashlib.sha256((tables / name).read_bytes()).hexdigest()
            != json.loads(original)[name]
        ):
            raise ValueError("Current snapshot changed during processing")
    if original != (tables / "SHA256.json").read_bytes():
        raise ValueError("Local snapshot changed")
    old = staging / "previous"
    shutil.copytree(tables, old)
    for name in (
        "coverage.csv",
        "supplement.csv",
        "routing.csv",
        "source_coverage.csv",
    ):
        shutil.copyfile(report / name, old / name)
    for name in [*json.loads((output / "SHA256.json").read_bytes()), "SHA256.json"]:
        (output / name).replace(tables / name)
    for name in (
        "coverage.csv",
        "supplement.csv",
        "routing.csv",
        "source_coverage.csv",
    ):
        part = report / (name + ".part")
        shutil.copyfile(staging / name, part)
        part.replace(report / name)
    for name, expected in json.loads((tables / "SHA256.json").read_bytes()).items():
        if hashlib.sha256((tables / name).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Installed snapshot failed readback: {name}")
    publish_counts(tables, report)
    print("Verified and installed", staging)


if __name__ == "__main__":
    refresh()
