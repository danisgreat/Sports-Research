"""Recover game leaders only, never impute individual totals for nonleaders."""

import csv
import hashlib
import re
from collections import defaultdict

import pandas as pd

from ml.bulk import basketball
from research.audit_2026_12_16.gaps.basketball.build import BASE, ROOT

STATS = ("points", "rebounds", "assist", "rating")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key(row):
    return row["source_url"], str(row["home_pts"]), str(row["away_pts"]), row["leaders"]


def source_fields(games):
    """Rejoin the published boxes using the full leader text and both scores."""
    wanted = {key(row) for row in games}
    assert len(wanted) == len(games)
    hits = {}
    urls = {r["source_url"] for r in games}
    with (BASE / "receipts.csv").open(encoding="utf8") as f:
        for entry in csv.DictReader(f):
            url = entry["url"]
            if url not in urls:
                continue
            page = ROOT / (hashlib.sha256(url.encode()).hexdigest() + ".html")
            if digest(page) != entry["sha256"]:
                raise ValueError("Source receipt mismatch")
            for box in basketball.wiki_boxes(page.read_text(encoding="utf8")):
                prm = box["params"]
                row = basketball.box_game(
                    entry["competition"], "", prm, box["heading"], "", url
                )
                if not row or key(row) not in wanted:
                    continue
                if key(row) in hits:
                    raise ValueError("Ambiguous box identity")
                hits[key(row)] = prm, entry["sha256"]
    assert hits.keys() == wanted
    return hits


def parse(raw):
    if re.search(r"\]\]\s+(?:\[\[|[^\W\d_])", raw):
        return [], None
    value = basketball._wt_plain(raw).strip()
    match = re.fullmatch(r"(.+?)\s*[–:−-]?\s*(\d+)(?: each)?", value)
    if match:
        names, number = match.groups()
    else:
        match = re.fullmatch(r"(\d+)\s+(.+)", value)
        if not match:
            return [], None
        number, names = match.groups()
    if re.search(r"players?|[\d{}\[\]|;]", names, re.IGNORECASE):
        return [], int(number)
    names = [n.strip() for n in names.split(",")]
    if len(set(names)) != len(names) or any(
        not any(c.isalpha() for c in n) for n in names
    ):
        return [], int(number)
    return names, int(number)


def build():
    before = digest(ROOT / "matches.csv")
    with (ROOT / "boxes.csv").open(encoding="utf8") as f:
        games = list(csv.DictReader(f))
    assert len(games) == 1479
    hits = source_fields(games)
    observations, exceptions = [], []
    for game in games:
        params, sha = hits[key(game)]
        for idx, side in enumerate(("home", "away"), 1):
            base = {
                k: game[k]
                for k in ("game_id", "date", "competition", "season", "source_url")
            }
            base.update(
                team=game[side + "_team"],
                team_points=int(game[side + "_pts"]),
                source_sha256=sha,
            )
            links = defaultdict(set)
            for metric in STATS:
                for link in re.findall(
                    r"\[\[([^\]]+)\]\]", params.get(metric + str(idx), "")
                ):
                    target, _, display = link.partition("|")
                    links[display.strip() or target.strip()].add(target.strip())
            for metric in STATS:
                raw = params.get(metric + str(idx), "")
                if not raw:
                    continue
                names, number = parse(raw)
                if not names or (
                    metric == "points" and number * len(names) > base["team_points"]
                ):
                    exceptions.append(
                        {
                            **base,
                            "metric": metric,
                            "raw": raw,
                            "reason": "Unnamed, incomplete or inconsistent",
                        }
                    )
                    continue
                for player in names:
                    targets = links.get(player, set())
                    if len(targets) > 1:
                        exceptions.append(
                            {
                                **base,
                                "metric": metric,
                                "raw": raw,
                                "reason": "Multiple page targets for the same label",
                            }
                        )
                        continue
                    observations.append(
                        {
                            **base,
                            "player": player,
                            "wiki_target": next(iter(targets))
                            if len(targets) == 1
                            else "",
                            "metric": metric,
                            "value": number,
                            "shared_lead": len(names) > 1,
                            "raw": raw,
                            "review_metric": metric == "assist" and number >= 14,
                            "scope": "REPORTED_LEADER_ONLY",
                        }
                    )
    obs = pd.DataFrame(observations)
    assert not obs.duplicated(["game_id", "team", "player", "metric"]).any()
    wide = obs.pivot(
        index=[
            "competition",
            "season",
            "date",
            "game_id",
            "team",
            "team_points",
            "player",
            "wiki_target",
            "source_url",
            "source_sha256",
        ],
        columns="metric",
        values="value",
    ).reset_index()
    wide["reported_scoring_leader_share"] = wide.points / wide.team_points
    wide["scope"] = "REPORTED_LEADER_ONLY"
    assert wide.reported_scoring_leader_share.dropna().between(0, 1).all()
    obs.to_csv(ROOT / "leader_observations.csv", index=False)
    pd.DataFrame(exceptions).to_csv(ROOT / "leader_exceptions.csv", index=False)
    wide.to_csv(ROOT / "player_game_leaders.csv", index=False)
    summary = wide.groupby("competition").agg(
        games=("game_id", "nunique"),
        player_game_labels=("player", "size"),
        scoring=("points", "count"),
        rebounding=("rebounds", "count"),
        assists=("assist", "count"),
        rating=("rating", "count"),
        with_wiki_target=("wiki_target", lambda s: s.ne("").sum()),
    )
    summary.to_csv(BASE / "leader_coverage.csv")
    print(summary, summary.sum(), len(obs), len(exceptions))
    assert digest(ROOT / "matches.csv") == before


if __name__ == "__main__":
    build()
