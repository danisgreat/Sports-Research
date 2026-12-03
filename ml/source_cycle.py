"""SRC-CYCLE-v2: try every source live, in order, until one both permits access and holds the field (v29.8, 1 Dec 2026).

Owner order of 1 December 2026: "can you at least try and access them instead of outright blocking them, and then
cycle through the other websites if the first access wasn't permitted". Nothing is excluded in advance: each source
the caller lists, including one that refused last time, is asked again at the moment of use.

For each URL, in the order given:
1. Ask the site now: its robots.txt is read live by ``source_audit`` (SRC-ALT-v3). If the site refuses AI agents or its
   rules cannot be read, the attempt is logged as ``REFUSED_BY_SITE`` with the site's answer and the next URL is tried.
   A refusal is never worked around (no proxy, cache, mirror or other agent name).
2. Fetch it through ``source_access.fetch_bytes``, which re-checks every redirect. A network or HTTP error is logged
   as ``FETCH_FAILED`` and the next URL is tried.
3. If ``--find`` is given, the page (its raw text or its visible text, tags removed) must match it; otherwise the attempt is ``FIELD_NOT_FOUND`` and the next URL
   is tried. The first page that matches is saved, hashed and logged as ``FOUND``, and the cycle stops (``--all``
   keeps going and saves every match, for a second lineage).

Every attempt is appended to ``<out>/ATTEMPTS.csv`` with its time, so the trail shows what was asked and answered.

    python -m ml source-cycle --out <capture folder> --find "End of over 6" --url <first> --url <second> ...
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from ml import source_access, source_audit

FIELDS = ("attempted_at", "url", "host", "site_answer", "outcome", "detail", "capture", "bytes", "sha256")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _name(url: str, n: int, body: bytes, out: Path) -> str:
    """A capture name that never overwrites: position, host and path, a hash of the full URL (query included), the
    retrieval time and a hash of the bytes. An existing name gets a counter rather than being replaced."""
    parsed = urlparse(url)
    slug = re.sub(r"[^A-Za-z0-9]+", "_", parsed.netloc + parsed.path).strip("_")[:70] or "page"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    base = f"{n:02d}_{slug}_{hashlib.sha256(url.encode()).hexdigest()[:8]}_{stamp}_{hashlib.sha256(body).hexdigest()[:8]}"
    name, k = f"{base}.html", 1
    while (out / name).exists():
        k += 1
        name = f"{base}_{k}.html"
    return name


def cycle(urls, out, *, find=None, keep_going: bool = False, audit=None, fetch=None) -> list[dict]:
    """Try each URL in order; return every attempt. ``audit``/``fetch`` are injectable for tests. ``find`` is a pattern,
    or a function ``(url, raw text, visible text) -> ''`` when the page holds the field, else the reason it does not."""
    audit = audit or (lambda u: source_audit.audit([u])[0])
    fetch = fetch or source_access.fetch_bytes
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    pattern = re.compile(find, re.I) if isinstance(find, str) and find else None
    attempts, found = [], False
    for n, url in enumerate(urls, start=1):
        row = dict(attempted_at=_now(), url=url, host=urlparse(url).netloc, site_answer="", outcome="", detail="",
                   capture="", bytes="", sha256="")
        try:
            answer = audit(url)
            row["site_answer"] = answer["status"]
            if answer["status"] not in source_audit.OPEN:
                row.update(outcome="REFUSED_BY_SITE", detail=(answer.get("agents_blocked") or answer.get("robots_http") or "")[:300])
                attempts.append(row)
                continue
            body = fetch(url)
        except Exception as exc:  # network, HTTP or redirect refusal: logged, then the next source
            row.update(outcome="FETCH_FAILED", detail=repr(exc)[:300])
            attempts.append(row)
            continue
        text = body.decode("utf-8", errors="replace")
        visible = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", text))))
        missing = find(url, text, visible) if callable(find) else ""
        if pattern and not (pattern.search(text) or pattern.search(visible)):
            missing = f"no match for {find!r}"
        if missing:
            row.update(outcome="FIELD_NOT_FOUND", detail=missing[:300], bytes=len(body))
            attempts.append(row)
            continue
        name = _name(url, n, body, out)
        with (out / name).open("xb") as fh:  # exclusive create: an earlier capture is never overwritten
            fh.write(body)
        row.update(outcome="FOUND", capture=name, bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
        attempts.append(row)
        found = True
        if not keep_going:
            break
    log = out / "ATTEMPTS.csv"
    new = not log.exists()
    with log.open("a", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, FIELDS, lineterminator="\n")
        if new:
            w.writeheader()
        w.writerows(attempts)
    if not found:
        attempts.append(dict(attempted_at=_now(), url="", host="", site_answer="", outcome="EXHAUSTED",
                             detail="no listed source both permitted access and held the field", capture="", bytes="", sha256=""))
    return attempts


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", action="append", required=True, help="a source to try, in order (repeat)")
    parser.add_argument("--out", required=True, help="capture folder (outside the repository)")
    parser.add_argument("--find", help="regular expression the page must contain (the field you need)")
    parser.add_argument("--all", action="store_true", help="keep going after the first match (second lineage)")
    args = parser.parse_args(argv)
    attempts = cycle(args.url, args.out, find=args.find, keep_going=args.all)
    for a in attempts:
        print(f"{a['outcome']:<16} {a['site_answer']:<15} {a['url']}  {a['capture'] or a['detail']}")
    if not any(a["outcome"] == "FOUND" for a in attempts):
        # Raised, not returned: `python -m ml source-cycle` dispatches through ml.run, which discards return values.
        raise SystemExit(1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
