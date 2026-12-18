"""Download raw tennis result files into the private raw/ folder, with a receipt per file.

Sources (public, original): TennisMyLife live database files (stats.tennismylife.org/data/, robots allows /data/;
research use, no redistribution, so files stay private). Pace: 1 request per second per host.
Usage: python3 -I fetch.py tml
"""
import csv, hashlib, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

PRIVATE = Path.home() / "sports_private_data/model_boost_2026_12_17/tennis"
RAW = PRIVATE / "raw"
UA = "sports-research-model/1.0"


def get(url, dest, force=False):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not force:
        return None
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            body, status = r.read(), r.status
    except urllib.error.HTTPError as e:
        body, status = b"", e.code
    if status == 200:
        dest.write_bytes(body)
    log = RAW / "receipts.csv"
    new = not log.exists()
    with log.open("a", newline="") as fp:
        w = csv.writer(fp)
        if new:
            w.writerow(["retrieved_utc", "url", "status", "bytes", "sha256", "file"])
        w.writerow([datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), url, status, len(body),
                    hashlib.sha256(body).hexdigest(), str(dest.relative_to(PRIVATE))])
    time.sleep(1.0)
    return status


def tml():
    base = "https://stats.tennismylife.org/data/"
    names = []
    for y in range(2005, 2027):
        names += [f"{y}.csv", f"{y}_challenger.csv", f"{y}_wta.csv"]
        if y >= 2007:
            names.append(f"atp_quali/{y}_atp_quali.csv")
    names += ["ongoing_tourneys.csv", "challenger_ongoing_tourneys.csv", "wta_ongoing_tourneys.csv"]
    for n in names:
        force = n.startswith("2026") or "ongoing" in n or n.startswith("atp_quali/2026")
        s = get(base + n, RAW / "tml" / n, force=force)
        print(n, s, flush=True)


if __name__ == "__main__":
    {"tml": tml}[sys.argv[1]]()
