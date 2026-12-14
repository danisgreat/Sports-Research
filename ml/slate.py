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


def recent(raw, league, url, start, end):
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
    strings = lambda r: {k: str(v) for k, v in r.items()}
    return ch.combine([], list(map(strings, matches)), list(map(strings, rows)))


def update(league, now, days):
    url = cricket.DOWNLOADS + T20[league] + "_json.zip"
    receipts = []
    raw = fetch(url, PRIVATE / "slate" / "raw", league, receipts)
    end = now.date()
    rows = recent(
        raw, league, url, (end - timedelta(days=days)).isoformat(), end.isoformat()
    )
    if not rows:
        return {"league": league, "status": "NO_RECENT_COMPLETED_INNINGS"}
    additions = ch.new_rows(ch.history(ROOT), rows)
    if additions:
        payload = json.dumps(
            {"receipt": receipts[0], "innings": additions}, sort_keys=True
        ).encode()
        folder = ROOT / ch.UPDATES
        folder.mkdir(parents=True, exist_ok=True)
        with (folder / (hashlib.sha256(payload).hexdigest() + ".json")).open("xb") as f:
            f.write(payload)
    return {
        "league": league,
        "status": "CHECKED",
        "added_innings": len(additions),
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
