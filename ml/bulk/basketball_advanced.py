"""Every field pbpstats gives per NBA/WNBA player per game (shot zones, assisted shares, rebound rates, ...), from cache.

Offline only: reads the bodies ``ml.bulk.basketball`` already downloaded. One file per league and season:
``research/bulk_history/basketball/v30.1/advanced/PBPSTATS_PLAYER_GAME_<league>_<season>.csv`` (wide: one column per field,
blank where pbpstats gives none, which for counts usually means zero). ``row_type`` TEAM is pbpstats' row for events
credited to no player (team rebounds and the like); it is **not** a side total. Sum the PLAYER and TEAM rows for totals.

    python -m ml.bulk.basketball_advanced --cache ~/sports_bulk_cache/basketball
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

from ml.bulk.basketball import Getter, pbp_game_url, pbp_lists
from ml.bulk_history import _write

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "research" / "bulk_history" / "basketball" / "v30.1" / "advanced"
KEYS = ("league", "season", "phase", "game_id", "date", "home_team", "away_team", "side", "row_type")
PRICE = re.compile(r"odds|spread|moneyline|price|implied", re.I)


def game_rows(body: dict, meta: dict) -> list[dict]:
    out = []
    stats = body.get("stats", body)
    for side in ("Home", "Away"):
        block = stats.get(side) or {}
        for row in block.get("FullGame", []) if isinstance(block, dict) else block:
            fields = {k: v for k, v in row.items() if not PRICE.search(k) and not isinstance(v, (dict, list))}
            team_row = str(row.get("EntityId", row.get("Name", ""))) in ("0", "Team")
            out.append(dict(meta, side=side.lower(), row_type="TEAM" if team_row else "PLAYER", **fields))
    return out


def build(cache: Path, out: Path = OUT, log=print) -> dict:
    g = Getter(cache, offline=True)
    groups = defaultdict(list)
    done = missing = 0
    for league, season, stype, games in pbp_lists(g, offline=True):
        for gm in games:
            raw = g.cached(pbp_game_url(gm["GameId"]))
            if raw is None:
                missing += 1
                continue
            meta = dict(league=league.upper(), season=season, phase=stype, game_id=gm["GameId"], date=gm.get("Date", ""),
                        home_team=gm.get("HomeTeamAbbreviation", ""), away_team=gm.get("AwayTeamAbbreviation", ""))
            groups[(league.upper(), season)] += game_rows(json.loads(raw), meta)
            done += 1
    for (league, season), rows in sorted(groups.items()):
        fields = list(KEYS) + sorted({k for r in rows for k in r} - set(KEYS))
        _write(out / f"PBPSTATS_PLAYER_GAME_{league}_{season}.csv", fields, rows)
        log(f"{league} {season}: {len(rows)} rows, {len(fields)} columns")
    return dict(games=done, games_not_yet_downloaded=missing, rows=sum(map(len, groups.values())))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--cache", type=Path, default=(Path.home() / "sports_bulk_cache/basketball"))
    a = ap.parse_args(argv)
    print(json.dumps(build(a.cache)))


if __name__ == "__main__":
    main()
