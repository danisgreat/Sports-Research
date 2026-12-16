import csv

from .capture import CAP, ROOT, URLS, ThreadPoolExecutor, probe

URLS.update(
    sac3="https://www.nba.com/pelicans/game/0022600354-pelicans-vs-kings-sacramento-ca-12-13-2026/event-details"
)
for file in sorted((ROOT / "research/one_chat/outcomes").glob("*/OUTCOMES.csv")):
    for row in csv.DictReader(file.open(encoding="utf8")):
        if not (CAP.parent / row["final_capture_path"]).exists():
            URLS["old_" + row["final_capture_sha256"]] = row["final_source"]
if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(probe, [k for k in URLS if k.startswith("old_") or k == "sac3"]))
