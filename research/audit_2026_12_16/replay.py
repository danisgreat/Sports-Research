"""Check routing against original requests. No probabilities issued, no grading or training."""

import csv
from pathlib import Path

from threadpoolctl import threadpool_limits

from ml.sport_models import lines
from ml.sport_models.refresh.verify import NOW

BASE = Path(__file__).resolve().parent


def replay():
    records = []
    for source in ("games", "supplemental_games"):
        with (BASE / "logs" / (source + ".csv")).open(encoding="utf8", newline="") as f:
            for row in csv.DictReader(f):
                text = row["original_request"]
                correction = ""
                if (
                    "Northern Colarado" in text
                    and row.get("team_1") == "Northern Colorado"
                ):
                    text = text.replace("Northern Colarado", "Northern Colorado")
                    correction = "Northern Colarado -> Northern Colorado"
                if (
                    "CAR hurricans" in text
                    and row.get("team_1") == "Carolina Hurricanes"
                ):
                    text = text.replace("CAR hurricans", "Carolina Hurricanes").replace(
                        "CLB Blue Jackets", "Columbus Blue Jackets"
                    )
                    correction = "CAR hurricans -> Carolina Hurricanes, CLB Blue Jackets -> Columbus Blue Jackets"
                (result,) = lines.run(text, NOW)
                e = result.get("estimate", {})
                rec = {
                    "fixture_id": row["fixture_id"],
                    "competition": row["competition"],
                    "reviewed_spelling": correction,
                    "status": "ROUTED" if e else "HELD",
                    "priced_sides": len(e.get("sides", [])),
                    "joint_tables":len(e.get("distributions", [])),
                    "unavailable":str(e.get("unavailable", [])),
                    "method": e.get("method", "FITTED" if e else ""),
                    "group": result.get("group", ""),
                    "reason": result.get("error", ""),
                    "reference_sha256": e.get("reference_sha256", ""),
                    "model_sha256": result.get("model_sha256", ""),
                    "prospective": False,
                }
                if row["fixture_id"].startswith("REQUEST:TENNIS"):
                    rec["reason"] = (
                        "Date conflict, November predates release. " + rec["reason"]
                    )
                records.append(rec)
                print(rec["fixture_id"], rec["method"], rec["reason"], flush=True)
    assert len(records) == len({r["fixture_id"] for r in records}) == 33
    with (BASE / "routing.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        replay()
