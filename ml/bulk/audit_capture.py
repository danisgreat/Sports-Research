"""Checked, resumable local capture. Run python -m ml.bulk.audit_capture."""

import datetime as dt
import hashlib
import json
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bs4 import BeautifulSoup

from ml import source_access as access

ROOT = Path.home() / "sports_private_data/audit_20261216"
RAW = ROOT / "raw"
K = "https://api.kbl.or.kr/match/"
J = "https://data.j-league.or.jp/SFMS01/search?competition_years={}&competition_frame_ids=1"
B = "https://www.bleague.jp/schedule/?tab=1&year={}&event={}&mon={:02d}&day={:02d}"
OPEN = "https://codeload.github.com/openfootball/football.json/zip/refs/heads/master"


def publish(path, payload):
    """Never expose a partial receipt to a concurrent snapshot."""
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError("Conflicting cache entry")
        return
    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False, suffix=".part"
    ) as tmp:
        tmp.write(payload)
    part = Path(tmp.name)
    try:
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)


def get(url):
    RAW.mkdir(parents=True, exist_ok=True)
    receipt = ROOT / (hashlib.sha256(url.encode()).hexdigest() + ".json")
    if receipt.exists():
        meta = json.loads(receipt.read_bytes())
        body = (RAW / meta["sha256"]).read_bytes()
        if meta["url"] != url or hashlib.sha256(body).hexdigest() != meta["sha256"]:
            raise ValueError("Cache mismatch")
        return body
    try:
        if url.startswith(K):
            access.ensure_allowed(url)
            headers = {
                "Channel": "WEB",
                "TeamCode": "XX",
                "Accept": "application/json",
                "User-Agent": access.source_audit.UA,
            }
            with urllib.request.build_opener(access._CheckedRedirect()).open(
                urllib.request.Request(url, headers=headers), timeout=25
            ) as response:
                body = response.read()
        else:
            body = access.fetch_bytes(url, timeout=35)
        sha = hashlib.sha256(body).hexdigest()
        publish(RAW / sha, body)
        publish(
            receipt,
            json.dumps(
                {
                    "url": url,
                    "sha256": sha,
                    "bytes": len(body),
                    "retrieved_at": dt.datetime.now(dt.timezone.utc).isoformat(),
                }
            ).encode(),
        )
        return body
    except (OSError, ValueError) as exc:
        print(url, exc, flush=True)
        return b""


def calendar():
    return [
        K
        + f"list?fromDate={y}0701&toDate="
        + (f"{y + 1}0630" if y < 2026 else "20261215")
        for y in range(2026, 2010, -1)
    ]


def parallel(urls, workers=3):
    with ThreadPoolExecutor(workers) as pool:
        for _ in pool.map(get, urls):
            pass


if __name__ == "__main__":
    parallel(
        [
            OPEN,
            K + "S47G01N1/player-stat",
            K + "S47G01N1/team-record",
            B.format(2026, 2, 10, 1),
            J.format(2026),
            B.format(2025, 2, 10, 1),
            "https://data.j-league.or.jp/SFMS02/?match_card_id=31361",
        ]
    )
    parallel(calendar() + [J.format(y) for y in range(2025, 2010, -1)])


def schedule_month(ym):
    y, m = ym[:2]
    one = len(ym) == 3
    url = B.replace("tab=1", "tab=2") if one else B
    event = 7 if one else 2
    doc = BeautifulSoup(get(url.format(y, event, m, 1)), "lxml")
    if not selected(doc, y, m, event):
        return
    for day in sorted({int(a["data-day"]) for a in doc.select("a[data-day]")}):
        if (y, m, day) <= (2026, 12, 15) and day != 1:
            get(url.format(y, event, m, day))


def selected(doc, y, m, event):
    return all(
        doc.select_one(f'select[name="{k}"] option[selected][value="{v}"]')
        for k, v in (("year", y), ("mon", f"{m:02d}"), ("event", event))
    )


def details():
    for url in calendar():
        for x in reversed(json.loads(get(url) or b"[]")):
            if (
                x.get("seasonGrade") == 1
                and x.get("isEnded") == 1
                and x["gameCode"] in ("01", "03", "04")
                and "20111216" <= x["gameDate"] <= "20261215"
            ):
                yield K + x["gmkey"] + "/player-stat"
                yield K + x["gmkey"] + "/team-record"


def cards():
    for y in range(2026, 2011, -1):
        doc = BeautifulSoup(get(J.format(y)), "lxml")
        for a in reversed(doc.select('a[href*="SFMS02"]')):
            yield "https://data.j-league.or.jp" + a["href"]


def deep():
    with ThreadPoolExecutor(3) as pool:
        months = [
            (y, m)
            for y in range(2026, 2015, -1)
            for m in (10, 11, 12, 9, 1, 2, 3, 4, 5)
            if y < 2026 or m >= 9
        ]
        list(pool.map(schedule_month, months))


def one_schedule():
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(schedule_month, [(2026, m, 2) for m in (9, 10, 11, 12)]))


def recover():
    """Retry missing details only. Keep a bound per host and pause on access failures."""

    def run(source):
        urls = [
            url
            for url in dict.fromkeys(source())
            if not (
                ROOT / (hashlib.sha256(url.encode()).hexdigest() + ".json")
            ).exists()
        ]
        print(source.__name__, "missing before retry", len(urls), flush=True)
        n = 0
        with ThreadPoolExecutor(3) as pool:
            for i in range(0, len(urls), 12):
                batch = urls[i : i + 12]
                ok = sum(bool(b) for b in pool.map(get, batch))
                n += ok
                if i % 120 == 0:
                    print(source.__name__, "recovered", n, flush=True)
                if not ok:
                    break
        print(source.__name__, "remaining", len(urls) - n, flush=True)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(run, (details, cards)))
