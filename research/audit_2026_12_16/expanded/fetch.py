"""Acquire a new gated snapshot, keeping prior ungated inputs quarantined."""

import concurrent.futures as cf
import csv
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parents[2]))
from ml import source_access, source_audit

P = Path.home() / "sports_private_data/audit_20261216/expanded"
RAW = P / "raw"


def download(entry):
    name, url = entry
    try:
        payload, final = source_access.fetch(url, timeout=20)
        if (
            not payload
            or (name.endswith(".xlsx") and not payload.startswith(b"PK"))
            or (name.endswith(".csv") and b"<" in payload[:12])
        ):
            raise ValueError("Unexpected format")
        (RAW / name).write_bytes(payload)
        return (
            name,
            url,
            sha256(payload).hexdigest(),
            "OK",
            final,
            datetime.now(timezone.utc).isoformat(),
        )
    except (OSError, ValueError) as exc:
        return name, url, "", str(exc), "", datetime.now(timezone.utc).isoformat()


if __name__ == "__main__":
    RAW.mkdir(exist_ok=True, parents=True)
    jobs = {
        "international.csv": "https://raw.githubusercontent.com/martj42/international_results/master/results.csv"
    }
    with (P / "source_paths.txt").open(encoding="utf8") as stream:
        urls = {line.strip() for line in stream if line.strip()}
    urls.update(jobs.values())
    audit = source_audit.audit(sorted(urls))
    with (P / "admission.csv").open("w", encoding="utf8", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=source_audit.FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(audit)
    with (
        cf.ThreadPoolExecutor(4) as pool,
        (P / "downloads.csv").open("w", newline="", encoding="utf8") as stream,
    ):
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(("name", "url", "sha256", "status", "final", "retrieved"))
        for result in pool.map(download, jobs.items()):
            print(result[0], result[3][:70], flush=True)
            w.writerow(result)
            stream.flush()
