"""Owner-run freshness check and incremental T20 data acquisition for research packs."""

import argparse
import hashlib
import io
import json
import re
import zipfile
from datetime import datetime, timedelta, timezone

from ml import cricket_history as ch
from ml.bulk import cricket
from ml.bulk_history import ROOT, fetch
from ml.sport_models.data import PRIVATE

T20 = {
    comp.partition("/")[2]: stem
    for stem, comp in cricket.ARCHIVES
    if comp.partition("/")[2]
    in {
        "BBL",
        "WBBL",
        "ILT20",
        "IPL",
        "PSL",
        "T20 Blast",
        "SA20",
        "WPL",
        "CPL",
        "BPL",
        "MLC",
        "LPL",
        "Men's T20I",
        "Women's T20I",
    }
}


def lines(result):
    """Team sheets and player lines of one parsed match, as the T20 inputs read them."""
    sheets = {}
    for r in result["xi"]:
        if r["role"] == "listed" and r["player_id"]:
            sheets.setdefault(r["team"], []).append(r["player_id"])
    return {
        "sheets": sheets,
        "batting": [
            [r["player_id"], float(r["runs"]), float(r["balls"]), float(r["dismissed"] == "Y")]
            for r in result["bat"]
            if r["player_id"] and r["balls"] not in ("", None)
        ],
        "bowling": [
            [r["player_id"], float(r["runs_conceded"]), float(r["legal_balls"]), float(r["wickets"])]
            for r in result["bowl"]
            if r["player_id"] and r["legal_balls"] not in ("", None)
        ],
    }


def recent(raw, league, url, start, end, players=None):
    rows, matches = [], []
    source = {
        "source": "cricsheet",
        "source_url": url,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
    }
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for item in z.infolist():
            if not re.fullmatch(r"[0-9]+\.json", item.filename):
                continue
            data = json.loads(z.read(item))
            info = data["info"]
            dates = info["dates"]
            if not start <= dates[0] <= dates[-1] < end:
                continue
            result = cricket.parse_match(
                data, item.filename[:-5], "Cricket/" + league, False, source
            )
            if result["match"]["format"] != "T20":
                raise ValueError("Unexpected match format")
            matches.append(result["match"])
            rows.extend(result["innings"])
            if players is not None:
                players[str(result["match"]["match_id"])] = lines(result)
    strings = lambda r: {k: str(v) for k, v in r.items()}
    return ch.combine([], list(map(strings, matches)), list(map(strings, rows)))


def update(league, now, days):
    url = cricket.DOWNLOADS + T20[league] + "_json.zip"
    receipts = []
    raw = fetch(url, PRIVATE / "slate" / "raw", league, receipts)
    end = now.date()
    players = {}
    rows = recent(
        raw, league, url, (end - timedelta(days=days)).isoformat(), end.isoformat(), players
    )
    if not rows:
        return {"league": league, "status": "NO_RECENT_COMPLETED_INNINGS"}
    additions = ch.new_rows(ch.history(ROOT), rows)
    # Team sheets and player lines for stored matches that lack them, including matches stored earlier.
    stored, held = set(), set()
    for path in ch.additions(ROOT):
        data = json.loads(path.read_bytes())
        stored.update(str(r["match_id"]) for r in data["innings"])
        held.update(data.get("players", {}))
    stored.update(str(r["match_id"]) for r in additions)
    sheets = {k: v for k, v in players.items() if k in stored and k not in held and v["sheets"]}
    if additions or sheets:
        payload = json.dumps(
            {"receipt": receipts[0], "innings": additions, "players": sheets}, sort_keys=True
        ).encode()
        folder = ROOT / ch.UPDATES
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / (hashlib.sha256(payload).hexdigest() + ".json")).open("xb") as f:
            f.write(payload)
    return {
        "league": league,
        "status": "CHECKED",
        "added_innings": len(additions),
        "added_team_sheets": sum(len(v["sheets"]) for v in sheets.values()),
        "latest_source_date": max(r["start_date"] for r in rows),
        "model_updated": False,
        "carried_into_t20_forecasts": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", nargs="+", choices=sorted(T20))
    parser.add_argument("--days", type=int, choices=range(1, 32), default=14)
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    failed = False
    for league in dict.fromkeys(args.refresh or []):
        try:
            print(json.dumps(update(league, now, args.days)))
        except (ValueError, OSError, KeyError, zipfile.BadZipFile) as exc:
            print(
                json.dumps({"league": league, "status": "REFUSED", "reason": str(exc)})
            )
            failed = True
    import csv

    with (ROOT / "research/sport_models/refresh_2026_12_14/sports.csv").open() as f:
        for row in csv.DictReader(f):
            age = (now.date() - datetime.fromisoformat(row["last"]).date()).days
            print(row["sport"], row["last"], age, "REVIEW" if age > 3 else "RECENT")
    if failed:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
