"""Private historical expansion, 2015-2021, with source-level provenance."""

import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import pandas as pd

from ml import source_access
from ml.sport_models.data import PRIVATE, ROOT

DATA = PRIVATE / "expansion_20261213"
OLD = PRIVATE / "history_2015_2021"
AUDIT = ROOT / "research/sport_models/data_audit_2021"
OUT = ROOT / "research/sport_models/extension_2026_12_13"
YEARS = range(2015, 2022)


def fetch(url):
    key = hashlib.sha256(url.encode()).hexdigest()
    base = DATA / "cache"
    base.mkdir(exist_ok=True, parents=True)
    path = base / key
    receipt = base / (key + ".json")
    if receipt.exists():
        recorded = json.loads(receipt.read_text())
        raw = path.read_bytes()
        if (
            recorded["url"] != url
            or recorded["sha256"] != hashlib.sha256(raw).hexdigest()
        ):
            raise ValueError("Changed download")
        return raw
    raw, resolved = source_access.fetch(url)
    if not raw:
        raise ValueError("Empty response")
    if path.exists() and path.read_bytes() != raw:
        raise ValueError("Unreceipted file")
    if not path.exists():
        with path.open("xb") as f:
            f.write(raw)
    with receipt.open("x") as f:
        json.dump(
            {
                "url": url,
                "resolved_host": resolved.split("/")[2],
                "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
                "retrieved": datetime.now(timezone.utc).isoformat(),
            },
            f,
        )
    return raw


def save(name, frame, private=False):
    folder = DATA if private else OUT
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / (name + (".csv.gz" if private else ".csv"))
    body = frame.to_csv(index=False, lineterminator="\n").encode()
    if private:
        import gzip

        body = gzip.compress(body, mtime=0)
    if path.exists():
        if path.read_bytes() == body:
            return
        raise FileExistsError(f"Changed output requires new version {path}")
    with path.open("xb") as f:
        f.write(body)


def batch(name, items, parse):
    def one(q):
        try:
            raw = fetch(q[-1])
            data = parse(q, raw)
            return data, {
                "url": q[-1],
                "sha256": hashlib.sha256(raw).hexdigest(),
                "records": len(data),
                "error": "",
            }
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(name, q[:-1], str(e)[:130], flush=True)
            return [], {"url": q[-1], "sha256": "", "records": 0, "error": str(e)[:150]}

    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(one, items))
    log = pd.DataFrame([r for _, r in results])
    df = pd.DataFrame([r for part, _ in results for r in part])
    print(name, len(df), len(log), log.error.ne("").sum(), flush=True)
    return df, log


def csv(raw):
    try:
        return pd.read_csv(io.BytesIO(raw), low_memory=False, encoding="utf-8-sig")
    except UnicodeDecodeError:
        return pd.read_csv(io.BytesIO(raw), low_memory=False, encoding="latin1")
